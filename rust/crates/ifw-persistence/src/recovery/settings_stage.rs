//! A private, independently verifiable settings copy beside a sealed checkpoint.
use super::{
    AdmittedConfig, MANIFEST_LEN, PrivateDirectory, RecoveryDestination, RecoveryError,
    RecoveryFile, VerifiedGeneration, check_bytes, create_private, measure_bytes, require_private,
    single_link, sync_directory, verify_generation,
};
use crate::{backup::reserve_directory, config_yaml::PreparedConfigSave};
use safe_fs::{Directory, FileIdentity, VerifiedFile};
use sha2::{Digest, Sha256};
use std::{
    ffi::OsStr,
    fs,
    io::{self, Read, Seek, Write},
    path::Path,
};

const PROPOSED: &str = "proposed.yaml";
const WITNESS: &str = "proposed.witness";
const RECEIPT: &str = "settings.manifest";
const FILES: [&str; 3] = [PROPOSED, WITNESS, RECEIPT];
const STAGE_MAGIC: &[u8; 8] = b"IFWSTG01";
const GENERATION_END: usize = 8 + MANIFEST_LEN;
const ID_OFFSET: usize = GENERATION_END + 8 + 32;
const RECORD_LEN: usize = ID_OFFSET + 24;
const MAX_PROPOSED: u64 = yaml_codec::codec::MAX_TEXT_BYTES as u64;

/// The original sealed recovery generation and the digest of the checked copy.
/// Verification grants no authority over the live profile or either hard link.
#[derive(Debug, PartialEq, Eq)]
pub struct VerifiedSettingsStage {
    pub generation: VerifiedGeneration,
    pub proposed: RecoveryFile,
}

fn stage_name(sequence: u64) -> String {
    // The paired backup already reserves this sequence across the entire root.
    format!("ifw-settings-{sequence:016x}")
}

fn record(
    generation: &VerifiedGeneration,
    proposed: &RecoveryFile,
    id: FileIdentity,
) -> [u8; RECORD_LEN] {
    let mut bytes = [0; RECORD_LEN];
    bytes[..8].copy_from_slice(STAGE_MAGIC);
    bytes[8..GENERATION_END].copy_from_slice(&generation.encode());
    bytes[GENERATION_END..GENERATION_END + 8].copy_from_slice(&proposed.bytes.to_be_bytes());
    bytes[GENERATION_END + 8..ID_OFFSET].copy_from_slice(&proposed.sha256);
    bytes[ID_OFFSET..].copy_from_slice(&id.to_bytes());
    bytes
}

fn pair(
    stage: &PrivateDirectory,
    id: [u8; 24],
) -> Result<(VerifiedFile, VerifiedFile), RecoveryError> {
    stage
        .directory
        .open_linked_pair(OsStr::new(PROPOSED), OsStr::new(WITNESS), FILES.len(), id)
        .map_err(|_| RecoveryError::InvalidFile)
}

impl RecoveryDestination {
    pub(crate) fn confirm_drained_checkpoint(&mut self, generation: &VerifiedGeneration) {
        self.last_drained_checkpoint = Some(Sha256::digest(generation.encode()).into());
    }

    pub(crate) fn stage_settings(
        &self,
        live_profile: &Directory,
        config: &mut AdmittedConfig,
        generation: &VerifiedGeneration,
        save: &PreparedConfigSave,
    ) -> Result<VerifiedSettingsStage, RecoveryError> {
        self.check_directory()?;
        if self.last_drained_checkpoint != Some(Sha256::digest(generation.encode()).into())
            || generation.profile_id != self.profile_id
            || verify_generation(&self.path, generation.sequence, self.profile_id)? != *generation
        {
            return Err(RecoveryError::WrongGeneration);
        }
        if save.original_sha256() != config.original.sha256 || generation.config != config.original
        {
            return Err(RecoveryError::ConfigApprovalMismatch);
        }
        check_bytes(&mut config.file, &config.original)?;
        // Include the root itself and use directory identities for case aliases.
        for ancestor in self.path.ancestors() {
            if live_profile.same_directory(&Directory::open_root(ancestor)?)? {
                return Err(RecoveryError::InvalidDirectory);
            }
        }
        let name = stage_name(generation.sequence);
        reserve_directory(&self.path.join(&name)).map_err(|error| {
            if error.kind() == io::ErrorKind::AlreadyExists {
                RecoveryError::Collision
            } else {
                error.into()
            }
        })?;
        // Once reserved, any partial operation remains in place. No path is
        // opened for overwrite or removed, including on a failed verification.
        sync_directory(&self.path)?;
        let stage = PrivateDirectory::child(&self.directory, &self.path, &name)?;
        stage.inventory(&[])?;
        let proposed_path = stage.path.join(PROPOSED);
        let mut output = create_private(&proposed_path)?;
        let id = FileIdentity::from_file(&output)?;
        output.write_all(save.yaml())?;
        output.sync_all()?;
        fs::hard_link(&proposed_path, stage.path.join(WITNESS))?;
        let (_held, _witness) = pair(&stage, id.to_bytes())?;
        stage.sync()?;
        let proposed = RecoveryFile {
            bytes: save.yaml().len() as u64,
            sha256: Sha256::digest(save.yaml()).into(),
        };
        let mut receipt = create_private(&stage.path.join(RECEIPT))?;
        receipt.write_all(&record(generation, &proposed, id))?;
        receipt.sync_all()?;
        stage.sync()?;
        let verified = self.verify_stage(generation.sequence, Some(id))?;
        if verified.generation != *generation || verified.proposed != proposed {
            return Err(RecoveryError::ContentMismatch);
        }
        check_bytes(&mut config.file, &config.original)?;
        Ok(verified)
    }

    fn verify_stage(
        &self,
        sequence: u64,
        created: Option<FileIdentity>,
    ) -> Result<VerifiedSettingsStage, RecoveryError> {
        let generation = verify_generation(&self.path, sequence, self.profile_id)?;
        let name = stage_name(sequence);
        let stage = PrivateDirectory::child(&self.directory, &self.path, &name)?;
        stage.inventory(&FILES)?;
        let mut receipt = stage.member(RECEIPT)?;
        if receipt.metadata()?.len() != RECORD_LEN as u64 {
            return Err(RecoveryError::InvalidManifest);
        }
        let mut bytes = [0; RECORD_LEN];
        receipt.read_exact(&mut bytes)?;
        if &bytes[..8] != STAGE_MAGIC {
            return Err(RecoveryError::InvalidManifest);
        }
        if bytes[8..GENERATION_END] != generation.encode() {
            return Err(RecoveryError::WrongGeneration);
        }
        let expected_id = bytes[ID_OFFSET..].try_into().expect("fixed identity field");
        if created.is_some_and(|id| id.to_bytes() != expected_id) {
            return Err(RecoveryError::InvalidFile);
        }
        let (mut yaml, _witness) = pair(&stage, expected_id)?;
        let id = yaml.identity();
        require_private(&yaml.metadata()?)?;
        let proposed = measure_bytes(&mut yaml, io::sink(), MAX_PROPOSED)?;
        if bytes != record(&generation, &proposed, id) {
            return Err(RecoveryError::ContentMismatch);
        }
        pair(&stage, expected_id)?;
        single_link(&receipt)?;
        let mut final_record = [0; RECORD_LEN];
        receipt.rewind()?;
        receipt.read_exact(&mut final_record)?;
        if final_record != bytes || receipt.metadata()?.len() != RECORD_LEN as u64 {
            return Err(RecoveryError::InvalidManifest);
        }
        stage.inventory(&FILES)?;
        if !stage
            .directory
            .same_directory(&self.directory.open_directory(OsStr::new(&name))?)?
        {
            return Err(RecoveryError::InvalidDirectory);
        }
        self.check_directory()?;
        Ok(VerifiedSettingsStage {
            generation,
            proposed,
        })
    }
}

/// Inspect a settings copy without opening the active profile. The caller
/// supplies its private, stable backup root, opaque profile ID and exact
/// post-drain sequence independently of the stage. The owner protects both
/// names and the receipt against coordinated replacement. Windows requires a
/// private inherited ACL. A successful process restart verification on Windows
/// does not establish directory-entry durability after power loss.
pub fn verify_settings_stage(
    private_backup_root: &Path,
    sequence: u64,
    profile_id: [u8; 32],
) -> Result<VerifiedSettingsStage, RecoveryError> {
    RecoveryDestination::open(private_backup_root, profile_id)?.verify_stage(sequence, None)
}
