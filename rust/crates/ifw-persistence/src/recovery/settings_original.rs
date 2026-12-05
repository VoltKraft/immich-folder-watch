//! Keep a recoverable name for the admitted configuration on a private NTFS profile.
use super::{
    AdmittedConfig, CONFIG, RecoveryDestination, RecoveryError, VerifiedGeneration, check_bytes,
    create_private_child, measure_bytes, require_private, single_link,
};
use crate::{
    config_file::{PrivateProfileWriter, SETTINGS_TRANSACTION_RESERVATION as GUARD},
    config_yaml::PreparedConfigSave,
    recovery::CheckpointError,
};
use safe_fs::FileIdentity;
use std::{
    ffi::OsStr,
    io::{self, Read, Seek, Write},
    path::Path,
};

const ROLLBACK: &str = "ifw-rollback.yaml";
const MAGIC: &[u8; 8] = b"IFWORG01";
// The canonical NTFS spelling check enumerates the controlled profile.
pub(super) const PROFILE_ENTRY_LIMIT: usize = 4096;
const RECORD_LEN: usize = 8 + super::MANIFEST_LEN + 32 + 7 * 24;

fn record_name(sequence: u64) -> String {
    format!("ifw-original-{sequence:016x}.manifest")
}

fn live_receipt_name(sequence: u64) -> String {
    format!("ifw-original-{sequence:016x}.receipt")
}

pub(super) fn read_receipt<const N: usize>(
    receipt: &mut safe_fs::VerifiedFile,
) -> Result<[u8; N], RecoveryError> {
    require_private(&receipt.metadata()?)?;
    if receipt.metadata()?.len() != N as u64 {
        return Err(RecoveryError::InvalidManifest);
    }
    receipt.rewind()?;
    let mut bytes = [0; N];
    receipt.read_exact(&mut bytes)?;
    Ok(bytes)
}

impl RecoveryDestination {
    fn original_record(
        &self,
        writer: &PrivateProfileWriter,
        stage: &super::VerifiedSettingsStage,
        proposed_id: [u8; 24],
        original: [u8; 24],
        receipt_id: [u8; 24],
        database: FileIdentity,
    ) -> Result<Vec<u8>, RecoveryError> {
        let mut record = Vec::with_capacity(RECORD_LEN);
        record.extend_from_slice(MAGIC);
        record.extend_from_slice(&stage.generation.encode());
        record.extend_from_slice(&stage.proposed.sha256);
        for id in [
            writer.directory().directory_identity()?.to_bytes(),
            self.directory.directory_identity()?.to_bytes(),
            writer.lock_identity(),
            database.to_bytes(),
            proposed_id,
            receipt_id,
            original,
        ] {
            record.extend_from_slice(&id);
        }
        Ok(record)
    }

    pub(crate) fn reserve_publication(
        &mut self,
        writer: &PrivateProfileWriter,
        admitted: &mut AdmittedConfig,
        generation: &VerifiedGeneration,
        save: &PreparedConfigSave,
    ) -> Result<(), RecoveryError> {
        writer.sync_ntfs_names()?;
        self.directory.sync_local_ntfs_at(&self.path)?;
        let (_, database) = self.check_publication_input(writer, admitted, generation, save)?;
        let name = record_name(generation.sequence);
        let profile = writer.directory();
        let anchor_name = live_receipt_name(generation.sequence);
        let anchor = OsStr::new(&anchor_name);
        if self.directory.entry_present(OsStr::new(&name))?
            || profile.entry_present(anchor)?
            || profile.entry_present(OsStr::new(ROLLBACK))?
        {
            return Err(RecoveryError::Collision);
        }
        profile.entries(PROFILE_ENTRY_LIMIT - 3)?;
        admitted.file.sync_private_ntfs()?;
        self.stage_settings(profile, admitted, generation, save)?;
        let (stage, proposed_id) = self.checked_stage_identity(generation.sequence)?;
        if stage.generation != *generation || stage.proposed.sha256 != save.proposed_sha256() {
            return Err(RecoveryError::WrongGeneration);
        }
        let original = admitted.file.identity().to_bytes();
        let mut file = create_private_child(profile, anchor)?;
        let receipt_id = FileIdentity::from_file(&file)?;
        let record = self.original_record(
            writer,
            &stage,
            proposed_id,
            original,
            receipt_id.to_bytes(),
            database,
        )?;
        file.write_all(&record)?;
        file.sync_all()?;
        let mut named = profile.open_single_link_file(anchor)?;
        if named.identity() != receipt_id || read_receipt::<RECORD_LEN>(&mut named)?[..] != record {
            return Err(RecoveryError::InvalidManifest);
        }
        let mut receipt = create_private_child(&self.directory, OsStr::new(&name))?;
        receipt.write_all(&record)?;
        receipt.sync_all()?;
        if self.read_original_record(generation.sequence)?[..] != record {
            return Err(RecoveryError::InvalidManifest);
        }
        writer
            .check_current()
            .map_err(|_| RecoveryError::InvalidDirectory)?;
        self.check_directory()?;
        check_bytes(&mut admitted.file, &generation.config)?;
        self.sync_ntfs_publication_inputs(generation.sequence)?;
        writer.sync_ntfs_names()?;
        // Bind normal startup to this unique receipt before adding the rollback
        // name. An earlier approval for the same original cannot own this guard.
        profile
            .link_verified_file_noreplace(&named, anchor, OsStr::new(GUARD), PROFILE_ENTRY_LIMIT)
            .map_err(|_| RecoveryError::PublicationUncertain)?;
        profile
            .link_verified_file_noreplace(
                &admitted.file,
                OsStr::new(CONFIG),
                OsStr::new(ROLLBACK),
                PROFILE_ENTRY_LIMIT,
            )
            .map_err(|_| RecoveryError::PublicationUncertain)?;
        writer
            .sync_ntfs_names()
            .map_err(|_| RecoveryError::PublicationUncertain)?;
        self.check_original(writer, generation.sequence, save.proposed_sha256(), false)?;
        Ok(())
    }

    fn read_original_record(&self, sequence: u64) -> Result<[u8; RECORD_LEN], RecoveryError> {
        let mut receipt = self
            .directory
            .open_single_link_file(OsStr::new(&record_name(sequence)))?;
        let bytes = read_receipt::<RECORD_LEN>(&mut receipt)?;
        single_link(&receipt)?;
        Ok(bytes)
    }

    pub(super) fn check_original(
        &self,
        writer: &PrivateProfileWriter,
        sequence: u64,
        approved: [u8; 32],
        withdraw: bool,
    ) -> Result<VerifiedGeneration, RecoveryError> {
        writer.directory().require_local_ntfs()?;
        self.check_directory()?;
        self.require_separate_backup(writer.directory())?;
        let (stage, proposed_id) = self.checked_stage_identity(sequence)?;
        if stage.proposed.sha256 != approved {
            return Err(RecoveryError::ConfigApprovalMismatch);
        }
        let record = self.read_original_record(sequence)?;
        let original = record[RECORD_LEN - 24..]
            .try_into()
            .expect("fixed file identity");
        let receipt_id = record[RECORD_LEN - 48..RECORD_LEN - 24]
            .try_into()
            .expect("fixed receipt identity");
        let profile = writer.directory();
        let database = profile.single_link_identity(OsStr::new("sync-state.db"))?;
        if self.original_record(writer, &stage, proposed_id, original, receipt_id, database)?[..]
            != record
            || proposed_id == original
        {
            return Err(RecoveryError::InvalidManifest);
        }
        let config = OsStr::new(CONFIG);
        let witness = OsStr::new(ROLLBACK);
        let guard = OsStr::new(GUARD);
        let anchor_name = live_receipt_name(sequence);
        let anchor = OsStr::new(&anchor_name);
        let guarded = profile.entry_present(guard)?;
        let pinned = profile.entry_present(witness)?;
        let mut receipt = if guarded {
            profile
                .open_linked_pair(anchor, guard, PROFILE_ENTRY_LIMIT, receipt_id)
                .map_err(|_| RecoveryError::WrongGeneration)?
                .0
        } else {
            if pinned || !withdraw {
                return Err(RecoveryError::IncompleteSet);
            }
            profile.open_single_link_file(anchor)?
        };
        if receipt.identity().to_bytes() != receipt_id
            || read_receipt::<RECORD_LEN>(&mut receipt)? != record
        {
            return Err(RecoveryError::InvalidManifest);
        }
        if pinned {
            let (_live, mut rollback) = profile
                .open_linked_pair(config, witness, PROFILE_ENTRY_LIMIT, original)
                .map_err(|_| RecoveryError::InvalidFile)?;
            let expected = &stage.generation.config;
            if measure_bytes(&mut rollback, io::sink(), expected.bytes)? != *expected {
                return Err(RecoveryError::ContentMismatch);
            }
            profile.open_linked_pair(config, witness, PROFILE_ENTRY_LIMIT, original)?;
        } else if !withdraw {
            return Err(RecoveryError::IncompleteSet);
        }
        writer
            .check_directory(writer.profile().logical_path())
            .map_err(|_| RecoveryError::InvalidDirectory)?;
        self.check_directory()?;
        if withdraw {
            if pinned {
                profile
                    .withdraw_linked_witness(config, witness, PROFILE_ENTRY_LIMIT, original)
                    .map_err(|_| RecoveryError::PublicationUncertain)?;
            }
            // Also reconcile a lost removal acknowledgement using the recorded
            // identity. An absent guard alone never certifies an original file.
            let mut live = profile.open_single_link_file(config)?;
            if live.identity().to_bytes() != original {
                return Err(RecoveryError::InvalidFile);
            }
            check_bytes(&mut live, &stage.generation.config)?;
            live.sync_private_ntfs()
                .and_then(|()| writer.sync_ntfs_names())
                .map_err(|_| RecoveryError::PublicationUncertain)?;
            if guarded {
                profile
                    .withdraw_linked_witness(anchor, guard, PROFILE_ENTRY_LIMIT, receipt_id)
                    .map_err(|_| RecoveryError::PublicationUncertain)?;
            }
            writer
                .sync_ntfs_names()
                .map_err(|_| RecoveryError::PublicationUncertain)?;
            writer
                .check_current()
                .map_err(|_| RecoveryError::InvalidDirectory)?;
        }
        Ok(stage.generation)
    }
}

fn recover_original(
    profile: &Path,
    backup_root: &Path,
    sequence: u64,
    profile_id: [u8; 32],
    approved: [u8; 32],
    withdraw: bool,
) -> Result<VerifiedGeneration, CheckpointError> {
    let owner =
        PrivateProfileWriter::claim_publication(profile).map_err(CheckpointError::Profile)?;
    RecoveryDestination::open(backup_root, profile_id)
        .and_then(|root| root.check_original(&owner, sequence, approved, withdraw))
        .map_err(CheckpointError::Recovery)
}

/// Inspect the original private NTFS configuration after its readers have exited.
/// The host supplies the approved profile, separate backup root, sequence, profile
/// ID and proposal digest independently. It keeps both namespaces stable and
/// excludes legacy writers. Ordinary startup remains blocked by the receipt guard.
pub fn inspect_settings_original(
    profile: &Path,
    backup_root: &Path,
    sequence: u64,
    profile_id: [u8; 32],
    approved: [u8; 32],
) -> Result<VerifiedGeneration, CheckpointError> {
    recover_original(profile, backup_root, sequence, profile_id, approved, false)
}
