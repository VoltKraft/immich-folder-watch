//! Keep an admitted desktop configuration and its original file together across checks.
use crate::{DraftAccess, storage_session::QuiescedStorage};
use ifw_persistence::{
    config_file::{
        ActiveConfigFile, ConfigDirectory, ConfigFileError, PrivateProfileWriter,
        require_settings_transaction_absent,
    },
    config_yaml::{
        DecodedConfig, EditableConfig, Failure, LegacyTextProfile, LossyDecoding,
        PreparedConfigSave, RuntimeConfig,
    },
    recovery::{CheckpointError, SettingsDiscard, VerifiedGeneration, VerifiedSettingsStage},
};
use std::{fmt, path::Path, ptr, sync::Arc};

enum Draft {
    Editable(EditableConfig),
    ReadOnly(DecodedConfig),
}

/// The current editor values and the original configuration file in its pinned directory.
pub struct SettingsSession {
    source: ActiveConfigFile,
    profile: ConfigDirectory,
    draft: Draft,
    applying: Option<Arc<RuntimeConfig>>,
}

/// A completed access check could not prepare the current editor for saving.
#[derive(Debug, PartialEq, Eq)]
pub enum PrepareApplyError {
    Superseded,
    Blocked(Vec<String>),
    Serialize(Failure),
    Source(ConfigFileError),
}

impl fmt::Display for PrepareApplyError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Superseded => {
                f.write_str("the checked draft is no longer the active apply attempt")
            }
            Self::Blocked(_) => f.write_str("the access check reported blocking errors"),
            Self::Serialize(error) => error.fmt(f),
            Self::Source(error) => error.fmt(f),
        }
    }
}

impl std::error::Error for PrepareApplyError {}

/// Checked, serialized settings held in memory with exclusive access to the editor.
/// Dropping this value releases the editor. A later apply starts a fresh check.
#[must_use = "dropping the preparation abandons the save"]
pub struct PreparedSettingsApply<'a> {
    session: &'a mut SettingsSession,
    save: PreparedConfigSave,
}

impl<'editor> PreparedSettingsApply<'editor> {
    pub fn original_sha256(&self) -> [u8; 32] {
        self.save.original_sha256()
    }

    pub fn yaml_byte_length(&self) -> usize {
        self.save.yaml().len()
    }

    /// Seal a rollback generation for this edit on the stopped worker's profile.
    /// The returned value holds both the editor and the drained writer until drop.
    /// After a failure, inspect any reserved generation. A later attempt
    /// rechecks the edit and uses a fresh sequence.
    pub fn back_up<'worker>(
        self,
        storage: &'worker mut QuiescedStorage,
        sequence: u64,
    ) -> Result<BackedUpSettingsApply<'editor, 'worker>, CheckpointError> {
        let prepared = self.recheck_source().map_err(CheckpointError::Profile)?;
        storage
            .check_editor(&prepared.session.profile, &prepared.session.source)
            .map_err(CheckpointError::Profile)?;
        let generation = storage.backup(sequence)?;
        let prepared = prepared
            .recheck_source()
            .map_err(CheckpointError::Profile)?;
        Ok(BackedUpSettingsApply {
            prepared,
            storage,
            generation,
        })
    }

    /// Recheck the selected directory, the original entry and its exact bytes.
    /// A publisher must first exclude other writers, consume this preparation and
    /// repeat this check under that ownership before replacing the file. A failed
    /// recheck consumes the preparation, even if the original bytes later return.
    pub fn recheck_source(self) -> Result<Self, ConfigFileError> {
        let selected = &self.session.profile;
        require_settings_transaction_absent(selected.directory())?;
        let current = ConfigDirectory::open(selected.logical_path())?;
        if !selected.directory().same_directory(current.directory())? {
            return Err(ConfigFileError::DirectoryChanged);
        }
        self.session.source.verify_source(&self.save)?;
        Ok(self)
    }
}

/// A specific verified generation kept with the checked edit and its original
/// drained worker. Dropping this value leaves the recovery generation intact.
#[must_use]
pub struct BackedUpSettingsApply<'editor, 'worker> {
    prepared: PreparedSettingsApply<'editor>,
    storage: &'worker mut QuiescedStorage,
    generation: VerifiedGeneration,
}

impl BackedUpSettingsApply<'_, '_> {
    pub fn generation(&self) -> &VerifiedGeneration {
        &self.generation
    }

    pub fn failed_writes(&self) -> u64 {
        self.storage.failed_writes()
    }

    pub fn yaml_byte_length(&self) -> usize {
        self.prepared.yaml_byte_length()
    }

    /// The exact proposed bytes the host can identify independently during recovery.
    pub fn proposed_sha256(&self) -> [u8; 32] {
        self.prepared.save.proposed_sha256()
    }

    /// Apply the checked YAML to the current private Linux profile. The host has
    /// drained and excluded all legacy writers. Keep the rollback generation and
    /// published digest for recovery. After success reopen the editor and restart
    /// the worker using the new configuration. The old worker stays drained.
    #[cfg(target_os = "linux")]
    pub fn publish(self) -> Result<ifw_persistence::recovery::AppliedSettings, CheckpointError> {
        let prepared = self
            .prepared
            .recheck_source()
            .map_err(CheckpointError::Profile)?;
        self.storage
            .check_editor(&prepared.session.profile, &prepared.session.source)
            .map_err(CheckpointError::Profile)?;
        self.storage
            .publish_settings(&self.generation, &prepared.save)
    }

    /// Keep a second NTFS name for the original settings before a private Windows
    /// cutover. The host retains the backup sequence, profile ID and approved digest
    /// for inspection or withdrawal after process exit. The active YAML stays in place.
    #[cfg(windows)]
    pub fn reserve_original(self) -> Result<(), CheckpointError> {
        let prepared = self
            .prepared
            .recheck_source()
            .map_err(CheckpointError::Profile)?;
        self.storage
            .check_editor(&prepared.session.profile, &prepared.session.source)
            .map_err(CheckpointError::Profile)?;
        self.storage
            .reserve_original(&self.generation, &prepared.save)
    }

    /// Persist the checked YAML beside its recovery generation under the original
    /// drained writer lease. The live settings and database keep their contents.
    /// If this fails, keep any private stage for inspection before retrying.
    pub fn stage(self) -> Result<VerifiedSettingsStage, CheckpointError> {
        let prepared = self
            .prepared
            .recheck_source()
            .map_err(CheckpointError::Profile)?;
        self.storage
            .check_editor(&prepared.session.profile, &prepared.session.source)
            .map_err(CheckpointError::Profile)?;
        let staged = self
            .storage
            .stage_settings(&self.generation, &prepared.save)?;
        drop(
            prepared
                .recheck_source()
                .map_err(CheckpointError::Profile)?,
        );
        Ok(staged)
    }
}

/// Opening the file, editing its contents or normalizing the current draft failed.
#[derive(Debug, PartialEq, Eq)]
pub enum SettingsError {
    Source(ConfigFileError),
    ReadOnly(LossyDecoding),
    Normalize(Failure),
}

impl fmt::Display for SettingsError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Source(error) => error.fmt(f),
            Self::ReadOnly(error) => error.fmt(f),
            Self::Normalize(error) => error.fmt(f),
        }
    }
}
impl std::error::Error for SettingsError {}

impl SettingsSession {
    /// Discard a staged proposal before starting a worker. The host supplies
    /// the private backup root, settings sequence and profile ID selected for
    /// that edit. It keeps the shipping writer excluded throughout recovery.
    pub fn begin_discard(
        &mut self,
        backup_root: &Path,
        sequence: u64,
        profile_id: [u8; 32],
    ) -> Result<SettingsDiscard, CheckpointError> {
        self.discard_writer()?
            .begin_discard(backup_root, sequence, profile_id)
    }

    /// Continue only when the previous owner recorded a discard. On a
    /// normally staged proposal this returns NotStarted with its verified facts.
    pub fn resume_discard(
        &mut self,
        backup_root: &Path,
        sequence: u64,
        profile_id: [u8; 32],
    ) -> Result<SettingsDiscard, CheckpointError> {
        self.discard_writer()?
            .resume_discard(backup_root, sequence, profile_id)
    }

    fn discard_writer(&mut self) -> Result<PrivateProfileWriter, CheckpointError> {
        let owner = PrivateProfileWriter::acquire_selected(&self.profile)
            .map_err(CheckpointError::Profile)?;
        self.source
            .recheck_original()
            .map_err(CheckpointError::Profile)?;
        Ok(owner)
    }

    /// The host checks the selected directory through its handle and identifies the
    /// source installation's text profile. Config reads follow that directory handle.
    /// The original spelling only supplies the base for normalizing relative settings.
    pub fn open(
        profile: ConfigDirectory,
        text_profile: LegacyTextProfile,
    ) -> Result<Self, SettingsError> {
        require_settings_transaction_absent(profile.directory()).map_err(SettingsError::Source)?;
        let (source, document) = ActiveConfigFile::open(profile.directory(), text_profile)
            .map_err(SettingsError::Source)?;
        let draft = if document.had_decoding_errors() {
            Draft::ReadOnly(document)
        } else {
            Draft::Editable(
                document
                    .into_desktop_draft()
                    .map_err(SettingsError::ReadOnly)?,
            )
        };
        Ok(Self {
            source,
            profile,
            draft,
            applying: None,
        })
    }

    /// Inspect current settings, encoding and original digest even after lossy decoding.
    pub fn document(&self) -> &DecodedConfig {
        match &self.draft {
            Draft::Editable(editable) => editable.document(),
            Draft::ReadOnly(original) => original,
        }
    }

    /// Set the two editable connection fields, retaining the loaded HTTP policy.
    pub fn set_immich_connection(
        &mut self,
        server_api_url: &str,
        api_key: &str,
    ) -> Result<(), LossyDecoding> {
        let Draft::Editable(editable) = &mut self.draft else {
            return Err(LossyDecoding);
        };
        editable.set_immich_connection(server_api_url, api_key);
        self.applying = None;
        Ok(())
    }

    /// Take an independent normalized snapshot for the product connection check.
    /// Earlier snapshots keep their own values after further edits. The host admits
    /// metadata lookup for the configured paths, including DOS name expansion on Windows.
    pub fn runtime_settings(&self) -> Result<RuntimeConfig, SettingsError> {
        let Draft::Editable(editable) = &self.draft else {
            return Err(SettingsError::ReadOnly(LossyDecoding));
        };
        editable
            .runtime_settings(self.profile.logical_path())
            .map_err(SettingsError::Normalize)
    }

    /// Begin a fresh Save and Apply attempt. Pass this immutable snapshot to
    /// `check_apply_access` or `check_apply_access_http`. The editor remains
    /// available during the check. Any edit or new attempt supersedes this one.
    pub fn begin_apply(&mut self) -> Result<Arc<RuntimeConfig>, SettingsError> {
        self.applying = None;
        require_settings_transaction_absent(self.profile.directory())
            .map_err(SettingsError::Source)?;
        let snapshot = Arc::new(self.runtime_settings()?);
        self.applying = Some(Arc::clone(&snapshot));
        Ok(snapshot)
    }

    /// Abandon this editor's pending Save and Apply. Even a successful access
    /// report already in transit can no longer prepare this attempt. A delayed
    /// cancellation for an older attempt leaves the current attempt available.
    /// The caller can also drop the HTTP future to stop its pending requests.
    pub fn cancel_apply(&mut self, attempt: &RuntimeConfig) -> bool {
        self.take_apply_attempt(attempt)
    }

    fn take_apply_attempt(&mut self, attempt: &RuntimeConfig) -> bool {
        self.applying
            .take_if(|current| ptr::eq(current.as_ref(), attempt))
            .is_some()
    }

    /// Consume the complete result for the current attempt exactly once. Inspect
    /// its permission rows before this call if the desktop displays diagnostics.
    /// Blocking errors stop before serialization. Successful preparation keeps
    /// the bytes private until a publisher can establish exclusive writer access.
    ///
    /// ```compile_fail
    /// use immich_folder_watch::{DraftConnection, settings_session::SettingsSession};
    /// fn prepare_connection_only(editor: &mut SettingsSession, connection: DraftConnection<'_>) {
    ///     let _ = editor.prepare_apply(connection);
    /// }
    /// ```
    pub fn prepare_apply(
        &mut self,
        checked: DraftAccess<'_>,
    ) -> Result<PreparedSettingsApply<'_>, PrepareApplyError> {
        if !self.take_apply_attempt(checked.draft()) {
            return Err(PrepareApplyError::Superseded);
        }
        let blocking = checked
            .result()
            .blocking_errors()
            .map(|s| s.into_owned())
            .collect::<Vec<_>>();
        if !blocking.is_empty() {
            return Err(PrepareApplyError::Blocked(blocking));
        }
        let save = checked
            .draft()
            .prepare_save()
            .map_err(PrepareApplyError::Serialize)?;
        PreparedSettingsApply {
            session: self,
            save,
        }
        .recheck_source()
        .map_err(PrepareApplyError::Source)
    }

    /// Compare the current entry and bytes with the pinned original. This observes
    /// the file at the time of the call and grants no authority to publish a change.
    pub fn recheck_original(&mut self) -> Result<(), ConfigFileError> {
        self.source.recheck_original()
    }
}

#[cfg(test)]
mod tests;
