//! A private, independently verifiable settings copy beside a sealed checkpoint.
use super::{
    AdmittedConfig, MANIFEST_LEN, PrivateDirectory, RecoveryDestination, RecoveryError,
    RecoveryFile, VerifiedGeneration, check_bytes, measure_bytes, require_private, single_link,
    sync_directory, verify_generation,
};
use crate::{backup::reserve_directory, config_yaml::PreparedConfigSave};
use safe_fs::{Directory, FileIdentity, VerifiedFile};
use sha2::{Digest, Sha256};
use std::{
    ffi::OsStr,
    io::{self, Read, Seek, Write},
    path::Path,
};

mod discard;
pub(crate) use discard::DiscardRequest;
pub use discard::SettingsDiscard;

const DISCARDING: &str = "discarding.yaml";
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
    candidate: &str,
    id: [u8; 24],
) -> Result<(VerifiedFile, VerifiedFile), RecoveryError> {
    stage
        .directory
        .open_linked_pair(OsStr::new(candidate), OsStr::new(WITNESS), FILES.len(), id)
        .map_err(|_| RecoveryError::InvalidFile)
}

pub(super) struct DrainStage {
    record: [u8; 32],
    discard_confirmed: std::cell::Cell<bool>,
}

impl RecoveryDestination {
    pub(super) fn require_separate_backup(
        &self,
        live_profile: &Directory,
    ) -> Result<(), RecoveryError> {
        // Include the root itself and use directory identities for case aliases.
        for ancestor in self.path.ancestors() {
            if live_profile.same_directory(&Directory::open_root(ancestor)?)? {
                return Err(RecoveryError::InvalidDirectory);
            }
        }
        Ok(())
    }

    pub(crate) fn confirm_drained_checkpoint(&mut self, generation: &VerifiedGeneration) {
        self.last_drained_checkpoint = Some(Sha256::digest(generation.encode()).into());
    }

    pub(crate) fn stage_settings(
        &mut self,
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
        self.require_separate_backup(live_profile)?;
        #[cfg(windows)]
        self.preflight_backup_namespace()?;
        let name = stage_name(generation.sequence);
        reserve_directory(&self.path.join(&name)).map_err(|error| {
            if error.kind() == io::ErrorKind::AlreadyExists {
                RecoveryError::Collision
            } else {
                error.into()
            }
        })?;
        // An ambiguous attempt needs inspection even if a later stage succeeds.
        let previously_incomplete = std::mem::replace(&mut self.incomplete_stage, true);
        // Once reserved, any partial operation remains in place. No path is
        // opened for overwrite or removed, including on a failed verification.
        sync_directory(&self.path)?;
        let stage = PrivateDirectory::child(&self.directory, &self.path, &name)?;
        stage.inventory(&[])?;
        let mut output = stage.create_member(PROPOSED)?;
        let id = FileIdentity::from_file(&output)?;
        output.write_all(save.yaml())?;
        output.sync_all()?;
        #[cfg(windows)]
        stage.directory.link_private_file_noreplace(
            &output,
            OsStr::new(PROPOSED),
            OsStr::new(WITNESS),
        )?;
        #[cfg(unix)]
        std::fs::hard_link(stage.path.join(PROPOSED), stage.path.join(WITNESS))?;
        let (_held, _witness) = pair(&stage, PROPOSED, id.to_bytes())?;
        stage.sync()?;
        let proposed = RecoveryFile {
            bytes: save.yaml().len() as u64,
            sha256: Sha256::digest(save.yaml()).into(),
        };
        let mut receipt = stage.create_member(RECEIPT)?;
        let bytes = record(generation, &proposed, id);
        receipt.write_all(&bytes)?;
        receipt.sync_all()?;
        stage.sync()?;
        #[cfg(windows)]
        if self
            .directory
            .is_local_ntfs()
            .map_err(|_| RecoveryError::PublicationUncertain)?
        {
            stage
                .directory
                .sync_local_ntfs_at(&stage.path)
                .and_then(|()| self.directory.sync_local_ntfs_at(&self.path))
                .map_err(|_| RecoveryError::PublicationUncertain)?;
        }
        let verified = self.verify_stage(generation.sequence, Some(id))?;
        if verified.generation != *generation || verified.proposed != proposed {
            return Err(RecoveryError::ContentMismatch);
        }
        check_bytes(&mut config.file, &config.original)?;
        self.stages.insert(
            generation.sequence,
            DrainStage {
                record: Sha256::digest(bytes).into(),
                discard_confirmed: std::cell::Cell::new(false),
            },
        );
        self.incomplete_stage = previously_incomplete;
        Ok(verified)
    }

    /// Recheck every proposal reserved during this drain before restarting its queue.
    pub(crate) fn require_discarded(
        &self,
        owner: &crate::config_file::PrivateProfileWriter,
        admitted: &mut AdmittedConfig,
        sequence: u64,
    ) -> Result<(), RecoveryError> {
        self.check_directory()?;
        self.require_separate_backup(owner.directory())?;
        if self.incomplete_stage {
            return Err(RecoveryError::IncompleteSet);
        }
        if !self.stages.contains_key(&sequence) {
            return Err(RecoveryError::WrongGeneration);
        }
        check_bytes(&mut admitted.file, &admitted.original)?;
        for (&seq, expected) in &self.stages {
            if !expected.discard_confirmed.get() {
                return Err(RecoveryError::IncompleteSet);
            }
            let (mut stage, candidate) = OpenStage::open(self, seq, true)?;
            if candidate != DISCARDING
                || stage.evidence.generation.config != admitted.original
                || <[u8; 32]>::from(Sha256::digest(stage.bytes)) != expected.record
                || stage.check(self, candidate)? != Payload::Empty
            {
                return Err(RecoveryError::IncompleteSet);
            }
        }
        check_bytes(&mut admitted.file, &admitted.original)
    }

    pub(crate) fn finish_drain(&mut self) {
        self.stages.clear();
        self.last_drained_checkpoint = None;
    }

    #[cfg(windows)]
    pub(super) fn sync_ntfs_publication_inputs(&self, sequence: u64) -> Result<(), RecoveryError> {
        // Recovery can be continuing a process that stopped after creating the
        // files, or that used an earlier version of the writer. Flush both selected
        // child namespaces and the manifest and child names in their own volume.
        for name in [
            crate::backup::generation_name(sequence),
            stage_name(sequence),
        ] {
            self.directory
                .open_directory(OsStr::new(&name))?
                .sync_local_ntfs_at(&self.path.join(name))?;
        }
        self.directory.sync_local_ntfs_at(&self.path)?;
        Ok(())
    }

    #[cfg(windows)]
    pub(super) fn checked_stage_identity(
        &self,
        sequence: u64,
    ) -> Result<(VerifiedSettingsStage, [u8; 24]), RecoveryError> {
        let (mut stage, _) = OpenStage::open(self, sequence, false)?;
        stage.check(self, PROPOSED)?;
        Ok((stage.evidence, stage.id))
    }

    fn verify_stage(
        &self,
        sequence: u64,
        created: Option<FileIdentity>,
    ) -> Result<VerifiedSettingsStage, RecoveryError> {
        let (mut stage, _) = OpenStage::open(self, sequence, false)?;
        if created.is_some_and(|id| id.to_bytes() != stage.id) {
            return Err(RecoveryError::InvalidFile);
        }
        stage.check(self, PROPOSED)?;
        Ok(stage.evidence)
    }
}

#[derive(Clone, Copy, Eq, PartialEq)]
enum Payload {
    Original,
    Empty,
}

struct OpenStage {
    directory: PrivateDirectory,
    receipt: VerifiedFile,
    bytes: [u8; RECORD_LEN],
    evidence: VerifiedSettingsStage,
    id: [u8; 24],
}

impl OpenStage {
    fn open(
        root: &RecoveryDestination,
        sequence: u64,
        allow_discard: bool,
    ) -> Result<(Self, &'static str), RecoveryError> {
        let generation = verify_generation(&root.path, sequence, root.profile_id)?;
        let name = stage_name(sequence);
        let directory = PrivateDirectory::child(&root.directory, &root.path, &name)?;
        let candidate =
            if allow_discard && directory.directory.entry_present(OsStr::new(DISCARDING))? {
                DISCARDING
            } else {
                PROPOSED
            };
        directory.inventory(&[candidate, WITNESS, RECEIPT])?;
        let mut receipt = directory.member(RECEIPT)?;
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
        let proposed = RecoveryFile {
            bytes: u64::from_be_bytes(
                bytes[GENERATION_END..GENERATION_END + 8]
                    .try_into()
                    .expect("fixed length field"),
            ),
            sha256: bytes[GENERATION_END + 8..ID_OFFSET]
                .try_into()
                .expect("fixed digest field"),
        };
        if !(1..=MAX_PROPOSED).contains(&proposed.bytes) {
            return Err(RecoveryError::InvalidManifest);
        }
        let id = bytes[ID_OFFSET..].try_into().expect("fixed identity field");
        Ok((
            Self {
                directory,
                receipt,
                bytes,
                id,
                evidence: VerifiedSettingsStage {
                    generation,
                    proposed,
                },
            },
            candidate,
        ))
    }

    fn check_payload(&self, file: &mut VerifiedFile, name: &str) -> Result<Payload, RecoveryError> {
        let metadata = file.metadata()?;
        require_private(&metadata)?;
        if name == DISCARDING && metadata.len() == 0 {
            return Ok(Payload::Empty);
        }
        if metadata.len() != self.evidence.proposed.bytes
            || measure_bytes(file, io::sink(), MAX_PROPOSED)? != self.evidence.proposed
        {
            return Err(RecoveryError::ContentMismatch);
        }
        Ok(Payload::Original)
    }

    fn check(
        &mut self,
        root: &RecoveryDestination,
        candidate: &str,
    ) -> Result<Payload, RecoveryError> {
        self.directory.inventory(&[candidate, WITNESS, RECEIPT])?;
        let (mut yaml, _witness) = pair(&self.directory, candidate, self.id)?;
        let payload = self.check_payload(&mut yaml, candidate)?;
        pair(&self.directory, candidate, self.id)?;
        single_link(&self.receipt)?;
        let mut final_record = [0; RECORD_LEN];
        self.receipt.rewind()?;
        self.receipt.read_exact(&mut final_record)?;
        if final_record != self.bytes || self.receipt.metadata()?.len() != RECORD_LEN as u64 {
            return Err(RecoveryError::InvalidManifest);
        }
        self.directory.inventory(&[candidate, WITNESS, RECEIPT])?;
        let name = stage_name(self.evidence.generation.sequence);
        if !self
            .directory
            .directory
            .same_directory(&root.directory.open_directory(OsStr::new(&name))?)?
        {
            return Err(RecoveryError::InvalidDirectory);
        }
        root.check_directory()?;
        Ok(payload)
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
