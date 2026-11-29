//! Keep an admitted desktop configuration and its original file together across checks.
use ifw_persistence::{
    config_file::{ActiveConfigFile, ConfigDirectory, ConfigFileError},
    config_yaml::{
        DecodedConfig, EditableConfig, Failure, LegacyTextProfile, LossyDecoding, RuntimeConfig,
    },
};
use std::fmt;

enum Draft {
    Editable(EditableConfig),
    ReadOnly(DecodedConfig),
}

/// The current editor values and the original configuration file in its pinned directory.
pub struct SettingsSession {
    source: ActiveConfigFile,
    profile: ConfigDirectory,
    draft: Draft,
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
    /// The host checks the selected directory through its handle and identifies the
    /// source installation's text profile. Config reads follow that directory handle.
    /// The original spelling only supplies the base for normalizing relative settings.
    pub fn open(
        profile: ConfigDirectory,
        text_profile: LegacyTextProfile,
    ) -> Result<Self, SettingsError> {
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

    /// Compare the current entry and bytes with the pinned original. This observes
    /// the file at the time of the call and grants no authority to publish a change.
    pub fn recheck_original(&mut self) -> Result<(), ConfigFileError> {
        self.source.recheck_original()
    }
}
