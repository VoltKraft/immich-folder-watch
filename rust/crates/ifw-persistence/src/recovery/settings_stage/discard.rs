//! Discard the checked private copy while retaining both hard links to its original inode.
use super::{DISCARDING, FILES, OpenStage, PROPOSED, Payload, VerifiedSettingsStage, WITNESS};
use crate::{
    config_file::{ConfigFileError, PrivateProfileWriter},
    recovery::{
        AdmittedConfig, CONFIG, CheckpointError, RecoveryDestination, RecoveryError, RecoveryFile,
        check_bytes, verify_generation,
    },
};
use safe_fs::{PublishError, VerifiedFile};
use std::{ffi::OsStr, io, path::Path};

/// Status of the selected private copy. The proposed digest and length always
/// identify the originally checked YAML, including after its file becomes empty.
#[derive(Debug, Eq, PartialEq)]
pub enum SettingsDiscard {
    NotStarted(VerifiedSettingsStage),
    Discarded(VerifiedSettingsStage),
}

#[derive(Clone, Copy, Eq, PartialEq)]
pub(crate) enum DiscardRequest {
    Begin,
    Resume,
}

impl PrivateProfileWriter {
    /// Explicitly abandon one verified private copy. The host selects this
    /// profile, a separate private backup root and its associated sequence and
    /// ID independently of on-disk transaction names. It excludes all other
    /// writers and keeps both roots and their aliases stable throughout.
    /// This consumes the staged YAML and leaves the active profile intact.
    /// Windows requires a private inherited ACL. Recovery after process termination
    /// does not establish directory-entry durability across a loss of power.
    pub fn begin_discard(
        &self,
        private_backup_root: &Path,
        sequence: u64,
        profile_id: [u8; 32],
    ) -> Result<SettingsDiscard, CheckpointError> {
        self.discard_selected(
            private_backup_root,
            sequence,
            profile_id,
            DiscardRequest::Begin,
        )
    }

    /// Resume only a previously recorded discard under the same ownership
    /// contract. An intact stage returns NotStarted without starting a discard.
    /// The original receipt and both links to the emptied file remain reserved.
    pub fn resume_discard(
        &self,
        private_backup_root: &Path,
        sequence: u64,
        profile_id: [u8; 32],
    ) -> Result<SettingsDiscard, CheckpointError> {
        self.discard_selected(
            private_backup_root,
            sequence,
            profile_id,
            DiscardRequest::Resume,
        )
    }

    fn discard_selected(
        &self,
        root: &Path,
        sequence: u64,
        profile_id: [u8; 32],
        request: DiscardRequest,
    ) -> Result<SettingsDiscard, CheckpointError> {
        self.check_current().map_err(CheckpointError::Profile)?;
        let root =
            RecoveryDestination::open(root, profile_id).map_err(CheckpointError::Recovery)?;
        root.discard(self, None, sequence, request)
    }
}

fn check_live(
    owner: &PrivateProfileWriter,
    live: &mut VerifiedFile,
    expected: &RecoveryFile,
) -> Result<(), CheckpointError> {
    owner.check_current().map_err(CheckpointError::Profile)?;
    check_bytes(live, expected).map_err(CheckpointError::Recovery)
}

fn rename_error(error: PublishError) -> CheckpointError {
    CheckpointError::Recovery(match error {
        PublishError::BeforeRename(e) if e.kind() == io::ErrorKind::AlreadyExists => {
            RecoveryError::Collision
        }
        PublishError::BeforeRename(_) => RecoveryError::InvalidFile,
        PublishError::RenameOutcomeUnknown(_) | PublishError::AfterRename(_) => {
            RecoveryError::DiscardUncertain
        }
    })
}

impl RecoveryDestination {
    pub(crate) fn discard(
        &self,
        owner: &PrivateProfileWriter,
        admitted: Option<&AdmittedConfig>,
        sequence: u64,
        request: DiscardRequest,
    ) -> Result<SettingsDiscard, CheckpointError> {
        use CheckpointError::Recovery;
        owner.check_current().map_err(CheckpointError::Profile)?;
        self.check_directory().map_err(Recovery)?;
        self.require_separate_backup(owner.directory())
            .map_err(Recovery)?;
        let (mut stage, candidate) = OpenStage::open(self, sequence, true).map_err(Recovery)?;
        let recorded = self.stages.get(&sequence);
        if let Some(original) = recorded {
            use sha2::{Digest, Sha256};
            if <[u8; 32]>::from(Sha256::digest(stage.bytes)) != original.record {
                return Err(Recovery(RecoveryError::WrongGeneration));
            }
        }
        let mut live = owner
            .directory()
            .open_single_link_file(OsStr::new(CONFIG))
            .map_err(|_| Recovery(RecoveryError::InvalidFile))?;
        if admitted.is_some_and(|original| {
            original.file.identity() != live.identity()
                || original.original != stage.evidence.generation.config
        }) {
            return Err(CheckpointError::Profile(ConfigFileError::DifferentOriginal));
        }
        stage.check(self, candidate).map_err(Recovery)?;
        check_live(owner, &mut live, &stage.evidence.generation.config)?;
        match (request, candidate) {
            (DiscardRequest::Resume, PROPOSED) => {
                return Ok(SettingsDiscard::NotStarted(stage.evidence));
            }
            (DiscardRequest::Begin, DISCARDING) => {
                return Err(Recovery(RecoveryError::DiscardInProgress));
            }
            (DiscardRequest::Begin, PROPOSED) => {
                stage
                    .directory
                    .directory
                    .rename_link_noreplace(
                        OsStr::new(PROPOSED),
                        OsStr::new(WITNESS),
                        OsStr::new(DISCARDING),
                        FILES.len(),
                        stage.id,
                    )
                    .map_err(rename_error)?;
                stage.check(self, DISCARDING).map_err(Recovery)?;
                check_live(owner, &mut live, &stage.evidence.generation.config)?;
            }
            (DiscardRequest::Resume, DISCARDING) => {}
            _ => return Err(Recovery(RecoveryError::IncompleteSet)),
        }

        #[cfg(windows)]
        if stage
            .directory
            .directory
            .is_local_ntfs()
            .map_err(|_| Recovery(RecoveryError::DiscardUncertain))?
        {
            // A previous process may have stopped immediately after the rename.
            // Persist the decision before clearing the still-selected file.
            stage
                .directory
                .directory
                .sync_local_ntfs_at(&stage.directory.path)
                .map_err(|_| Recovery(RecoveryError::DiscardUncertain))?;
        }
        // The namespace records explicit consent. Re-read the bytes on the
        // selected handle before allowing the filesystem adapter to truncate.
        let mut rejected = None;
        let cleared = stage.directory.directory.clear_linked_file(
            OsStr::new(DISCARDING),
            OsStr::new(WITNESS),
            FILES.len(),
            stage.id,
            |file| {
                stage
                    .check_payload(file, DISCARDING)
                    .map(|_| ())
                    .map_err(|error| {
                        rejected = Some(error);
                        io::Error::new(
                            io::ErrorKind::InvalidData,
                            "settings payload differs from the receipt",
                        )
                    })
            },
        );
        if let Some(error) = rejected {
            return Err(Recovery(error));
        }
        cleared.map_err(|_| Recovery(RecoveryError::DiscardUncertain))?;
        if stage.check(self, DISCARDING).map_err(Recovery)? != Payload::Empty
            || verify_generation(&self.path, sequence, self.profile_id).map_err(Recovery)?
                != stage.evidence.generation
        {
            return Err(Recovery(RecoveryError::DiscardUncertain));
        }
        check_live(owner, &mut live, &stage.evidence.generation.config)?;
        if let Some(original) = recorded {
            original.discard_confirmed.set(true);
        }
        Ok(SettingsDiscard::Discarded(stage.evidence))
    }
}
