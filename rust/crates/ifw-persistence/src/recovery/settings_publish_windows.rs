//! Recover an approved private NTFS settings change under the profile's persistent writer lock.
use super::{
    AdmittedConfig, AppliedSettings, CONFIG, CheckpointError, MANIFEST_LEN, RecoveryDestination,
    RecoveryError, RecoveryFile, VerifiedGeneration, VerifiedSettingsStage, check_bytes,
    create_private_child, measure_bytes, require_private,
    settings_original::{PROFILE_ENTRY_LIMIT, read_receipt},
    single_link,
};
use crate::{
    config_file::{PrivateProfileWriter, SETTINGS_TRANSACTION_RESERVATION as GUARD},
    config_yaml::PreparedConfigSave,
};
use safe_fs::{Directory, EntryKind, FileIdentity, PublishError, VerifiedFile};
use std::{
    ffi::{OsStr, OsString},
    io::{self, Write},
    path::Path,
};

const MAGIC: &[u8; 8] = b"IFWAPW01";
const RECORD_LEN: usize = 8 + MANIFEST_LEN + 8 + 32 + 8 * 24;

struct Names {
    manifest: OsString,
    receipt: OsString,
    candidate: OsString,
    rollback: OsString,
    applied: OsString,
    withdrawn: OsString,
}

impl Names {
    fn for_sequence(sequence: u64) -> Self {
        let name = |suffix: &str| OsString::from(format!("ifw-apply-{sequence:016x}.{suffix}"));
        Self {
            manifest: name("manifest"),
            receipt: name("receipt"),
            candidate: name("candidate.yaml"),
            rollback: name("rollback.yaml"),
            applied: name("applied"),
            withdrawn: name("withdrawn"),
        }
    }
}

struct Objects {
    receipt: [u8; 24],
    original: [u8; 24],
    candidate: [u8; 24],
}

struct Intent {
    stage: VerifiedSettingsStage,
    files: Objects,
    record: Vec<u8>,
}

#[derive(PartialEq, Eq)]
enum Decision {
    Pending,
    Applied,
    Withdrawing,
    Withdrawn,
}

#[derive(PartialEq, Eq)]
enum Configuration {
    Original,
    Witnessed,
    Replaced,
}

fn canonical_single(dir: &Directory, name: &OsStr) -> Result<VerifiedFile, RecoveryError> {
    if !dir
        .entries(PROFILE_ENTRY_LIMIT)?
        .iter()
        .any(|e| e.name == name && e.kind == EntryKind::File)
    {
        return Err(RecoveryError::InvalidFile);
    }
    Ok(dir.open_single_link_file(name)?)
}

fn checked_single(
    dir: &Directory,
    name: &OsStr,
    id: [u8; 24],
    content: &RecoveryFile,
) -> Result<VerifiedFile, RecoveryError> {
    let mut file = canonical_single(dir, name)?;
    if file.identity().to_bytes() != id {
        return Err(RecoveryError::InvalidFile);
    }
    require_private(&file.metadata()?)?;
    check_bytes(&mut file, content)?;
    Ok(file)
}

fn rename_error(error: PublishError) -> RecoveryError {
    if error.requires_reconciliation() {
        RecoveryError::PublicationUncertain
    } else {
        RecoveryError::InvalidFile
    }
}

impl Intent {
    fn build(
        root: &RecoveryDestination,
        writer: &PrivateProfileWriter,
        stage: VerifiedSettingsStage,
        stage_id: [u8; 24],
        database: FileIdentity,
        files: Objects,
    ) -> Result<Self, RecoveryError> {
        let identities = [
            writer.directory().directory_identity()?.to_bytes(),
            root.directory.directory_identity()?.to_bytes(),
            writer.lock_identity(),
            database.to_bytes(),
            stage_id,
            files.receipt,
            files.original,
            files.candidate,
        ];
        let mut record = Vec::with_capacity(RECORD_LEN);
        record.extend_from_slice(MAGIC);
        record.extend_from_slice(&stage.generation.encode());
        record.extend_from_slice(&stage.proposed.bytes.to_be_bytes());
        record.extend_from_slice(&stage.proposed.sha256);
        for (index, id) in identities.iter().enumerate() {
            if identities[..index].contains(id) {
                return Err(RecoveryError::InvalidManifest);
            }
            record.extend_from_slice(id);
        }
        Ok(Self {
            stage,
            files,
            record,
        })
    }

    fn decision(&self, dir: &Directory, names: &Names) -> Result<Decision, RecoveryError> {
        let guard = OsStr::new(GUARD);
        let id = self.files.receipt;
        let paired = |a: &OsStr, b: &OsStr| {
            dir.open_linked_pair(a, b, PROFILE_ENTRY_LIMIT, id)
                .map(|pair| pair.0)
                .map_err(|_| RecoveryError::WrongGeneration)
        };
        let (decision, mut receipt) = match (
            dir.entry_present(&names.receipt)?,
            dir.entry_present(guard)?,
            dir.entry_present(&names.applied)?,
            dir.entry_present(&names.withdrawn)?,
        ) {
            (true, true, false, false) => (Decision::Pending, paired(&names.receipt, guard)?),
            (true, false, true, false) => {
                (Decision::Applied, paired(&names.receipt, &names.applied)?)
            }
            (false, true, false, true) => (Decision::Withdrawing, paired(&names.withdrawn, guard)?),
            (false, false, false, true) => (
                Decision::Withdrawn,
                canonical_single(dir, &names.withdrawn)?,
            ),
            _ => return Err(RecoveryError::IncompleteSet),
        };
        if receipt.identity().to_bytes() != id
            || read_receipt::<RECORD_LEN>(&mut receipt)?[..] != self.record
        {
            return Err(RecoveryError::InvalidManifest);
        }
        Ok(decision)
    }

    fn configuration(
        &self,
        dir: &Directory,
        names: &Names,
    ) -> Result<Configuration, RecoveryError> {
        let active = OsStr::new(CONFIG);
        if dir.entry_present(&names.candidate)? {
            checked_single(
                dir,
                &names.candidate,
                self.files.candidate,
                &self.stage.proposed,
            )?;
            if dir.entry_present(&names.rollback)? {
                let (_, mut old) = dir.open_linked_pair(
                    active,
                    &names.rollback,
                    PROFILE_ENTRY_LIMIT,
                    self.files.original,
                )?;
                let expected = &self.stage.generation.config;
                if measure_bytes(&mut old, io::sink(), expected.bytes)? != *expected {
                    return Err(RecoveryError::ContentMismatch);
                }
                dir.open_linked_pair(
                    active,
                    &names.rollback,
                    PROFILE_ENTRY_LIMIT,
                    self.files.original,
                )?;
                Ok(Configuration::Witnessed)
            } else {
                checked_single(
                    dir,
                    active,
                    self.files.original,
                    &self.stage.generation.config,
                )?;
                Ok(Configuration::Original)
            }
        } else {
            self.replaced_files(dir, names)?;
            Ok(Configuration::Replaced)
        }
    }

    fn replaced_files(
        &self,
        dir: &Directory,
        names: &Names,
    ) -> Result<(VerifiedFile, VerifiedFile), RecoveryError> {
        let active = checked_single(
            dir,
            OsStr::new(CONFIG),
            self.files.candidate,
            &self.stage.proposed,
        )?;
        let rollback = checked_single(
            dir,
            &names.rollback,
            self.files.original,
            &self.stage.generation.config,
        )?;
        Ok((active, rollback))
    }

    fn flush_replaced_files(
        &self,
        writer: &PrivateProfileWriter,
        names: &Names,
    ) -> Result<(), RecoveryError> {
        if writer.directory().entry_present(&names.candidate)? {
            return Err(RecoveryError::IncompleteSet);
        }
        let (active, rollback) = self.replaced_files(writer.directory(), names)?;
        active.sync_private_ntfs()?;
        rollback.sync_private_ntfs()?;
        writer.sync_ntfs_names()?;
        Ok(())
    }

    // Confirm only an existing replacement. Validate and flush both surviving
    // local files before retiring its guard, including on a legacy recovery.
    fn confirm_replacement(
        &self,
        writer: &PrivateProfileWriter,
        names: &Names,
    ) -> Result<(), RecoveryError> {
        let dir = writer.directory();
        match self.decision(dir, names)? {
            Decision::Pending => {
                self.flush_replaced_files(writer, names)
                    .map_err(|_| RecoveryError::PublicationUncertain)?;
                dir.rename_link_noreplace(
                    OsStr::new(GUARD),
                    &names.receipt,
                    &names.applied,
                    PROFILE_ENTRY_LIMIT,
                    self.files.receipt,
                )
                .map_err(|_| RecoveryError::PublicationUncertain)?;
            }
            Decision::Applied => {}
            _ => return Err(RecoveryError::WrongGeneration),
        }
        writer
            .check_current()
            .map_err(|_| RecoveryError::PublicationUncertain)?;
        if self.decision(dir, names).ok() != Some(Decision::Applied) {
            return Err(RecoveryError::PublicationUncertain);
        }
        self.flush_replaced_files(writer, names)
            .map_err(|_| RecoveryError::PublicationUncertain)
    }

    fn applied(self) -> AppliedSettings {
        AppliedSettings {
            generation: self.stage.generation,
            config: self.stage.proposed,
        }
    }

    // Once a transition has occurred, a failed readback leaves the caller
    // responsible for reconciling the recorded operation under its writer lock.
    fn confirm_transition(
        &self,
        dir: &Directory,
        names: &Names,
        decision: Decision,
        configuration: Configuration,
    ) -> Result<(), RecoveryError> {
        if self.decision(dir, names).ok() == Some(decision)
            && self.configuration(dir, names).ok() == Some(configuration)
        {
            Ok(())
        } else {
            Err(RecoveryError::PublicationUncertain)
        }
    }
}

impl RecoveryDestination {
    pub(crate) fn prepare_ntfs_application(
        &mut self,
        writer: &PrivateProfileWriter,
        admitted: &mut AdmittedConfig,
        generation: &VerifiedGeneration,
        save: &PreparedConfigSave,
    ) -> Result<(), RecoveryError> {
        writer.sync_ntfs_names()?;
        self.directory.sync_local_ntfs_at(&self.path)?;
        let (_, database) = self.check_publication_input(writer, admitted, generation, save)?;
        let dir = writer.directory();
        let names = Names::for_sequence(generation.sequence);
        for name in [
            &names.receipt,
            &names.applied,
            &names.withdrawn,
            &names.candidate,
            &names.rollback,
        ] {
            if dir.entry_present(name)? {
                return Err(RecoveryError::Collision);
            }
        }
        if self.directory.entry_present(&names.manifest)? {
            return Err(RecoveryError::Collision);
        }
        // Candidate, receipt, guard and rollback can coexist before replacement.
        dir.entries(PROFILE_ENTRY_LIMIT - 4)?;
        // A freshly written, correctly readable original can still be dirty.
        // Its rollback link must retain these exact bytes after the old name is gone.
        admitted.file.sync_private_ntfs()?;
        self.stage_settings(dir, admitted, generation, save)?;
        let (stage, stage_id) = self.checked_stage_identity(generation.sequence)?;
        if stage.generation != *generation || stage.proposed.sha256 != save.proposed_sha256() {
            return Err(RecoveryError::WrongGeneration);
        }

        // The checked proposal can reside on another volume. Install a distinct
        // candidate beside the active YAML and bind its own NTFS ID to the intent.
        let mut candidate = create_private_child(dir, &names.candidate)?;
        let candidate_id = FileIdentity::from_file(&candidate)?.to_bytes();
        candidate.write_all(save.yaml())?;
        candidate.sync_all()?;
        drop(candidate);
        checked_single(dir, &names.candidate, candidate_id, &stage.proposed)?;

        let mut output = create_private_child(dir, &names.receipt)?;
        let receipt_id = FileIdentity::from_file(&output)?;
        let intent = Intent::build(
            self,
            writer,
            stage,
            stage_id,
            database,
            Objects {
                receipt: receipt_id.to_bytes(),
                original: admitted.file.identity().to_bytes(),
                candidate: candidate_id,
            },
        )?;
        output.write_all(&intent.record)?;
        output.sync_all()?;
        drop(output);
        let mut receipt = dir.open_single_link_file(&names.receipt)?;
        if receipt.identity() != receipt_id
            || read_receipt::<RECORD_LEN>(&mut receipt)?[..] != intent.record
        {
            return Err(RecoveryError::InvalidManifest);
        }
        let mut backup = create_private_child(&self.directory, &names.manifest)?;
        backup.write_all(&intent.record)?;
        backup.sync_all()?;
        drop(backup);
        if self.read_ntfs_manifest(&names)?[..] != intent.record {
            return Err(RecoveryError::InvalidManifest);
        }
        writer
            .check_current()
            .map_err(|_| RecoveryError::InvalidDirectory)?;
        self.check_directory()?;
        check_bytes(&mut admitted.file, &generation.config)?;
        self.sync_ntfs_publication_inputs(generation.sequence)?;
        writer.sync_ntfs_names()?;
        let guard = OsStr::new(GUARD);
        dir.link_verified_file_noreplace(&receipt, &names.receipt, guard, PROFILE_ENTRY_LIMIT)
            .map_err(|_| RecoveryError::PublicationUncertain)?;
        dir.link_verified_file_noreplace(
            &admitted.file,
            OsStr::new(CONFIG),
            &names.rollback,
            PROFILE_ENTRY_LIMIT,
        )
        .map_err(|_| RecoveryError::PublicationUncertain)?;
        writer
            .sync_ntfs_names()
            .map_err(|_| RecoveryError::PublicationUncertain)?;
        if intent.decision(dir, &names)? != Decision::Pending
            || intent.configuration(dir, &names)? != Configuration::Witnessed
        {
            return Err(RecoveryError::PublicationUncertain);
        }
        Ok(())
    }

    fn read_ntfs_manifest(&self, names: &Names) -> Result<[u8; RECORD_LEN], RecoveryError> {
        let mut receipt = self.directory.open_single_link_file(&names.manifest)?;
        let bytes = read_receipt(&mut receipt)?;
        single_link(&receipt)?;
        Ok(bytes)
    }

    fn ntfs_intent(
        &self,
        writer: &PrivateProfileWriter,
        names: &Names,
        sequence: u64,
        approved: [u8; 32],
    ) -> Result<Intent, RecoveryError> {
        writer.directory().require_local_ntfs()?;
        self.check_directory()?;
        writer
            .check_directory(writer.profile().logical_path())
            .map_err(|_| RecoveryError::InvalidDirectory)?;
        self.require_separate_backup(writer.directory())?;
        let (stage, stage_id) = self.checked_stage_identity(sequence)?;
        if stage.proposed.sha256 != approved {
            return Err(RecoveryError::ConfigApprovalMismatch);
        }
        let bytes = self.read_ntfs_manifest(names)?;
        // Rebuild the record from the separately selected sealed inputs. Only
        // these three IDs are read from the intent and matched against live names.
        let tail = &bytes[RECORD_LEN - 3 * 24..];
        let files = Objects {
            receipt: tail[..24].try_into().expect("fixed receipt ID"),
            original: tail[24..48].try_into().expect("fixed original ID"),
            candidate: tail[48..].try_into().expect("fixed candidate ID"),
        };
        let database = writer
            .directory()
            .single_link_identity(OsStr::new("sync-state.db"))?;
        let intent = Intent::build(self, writer, stage, stage_id, database, files)?;
        if bytes[..] != intent.record {
            return Err(RecoveryError::InvalidManifest);
        }
        Ok(intent)
    }

    fn finish_ntfs_publication(
        &self,
        writer: &PrivateProfileWriter,
        sequence: u64,
        approved: [u8; 32],
        allow_pending: bool,
    ) -> Result<AppliedSettings, RecoveryError> {
        let names = Names::for_sequence(sequence);
        let intent = self.ntfs_intent(writer, &names, sequence, approved)?;
        let dir = writer.directory();
        let decision = intent.decision(dir, &names)?;
        let current = intent.configuration(dir, &names)?;
        if !self.directory.is_local_ntfs()? {
            return Err(RecoveryError::LegacyBackupRecoveryRequired);
        }
        let admissible = match decision {
            Decision::Pending => allow_pending,
            Decision::Applied => current == Configuration::Replaced,
            _ => false,
        };
        if !admissible {
            return Err(RecoveryError::WrongGeneration);
        }
        self.sync_ntfs_publication_inputs(sequence)
            .map_err(|_| RecoveryError::PublicationUncertain)?;
        if decision == Decision::Pending {
            if current == Configuration::Original {
                // The guard was installed before the process could link the original.
                let original = dir.open_single_link_file(OsStr::new(CONFIG))?;
                if original.identity().to_bytes() != intent.files.original {
                    return Err(RecoveryError::InvalidFile);
                }
                dir.link_verified_file_noreplace(
                    &original,
                    OsStr::new(CONFIG),
                    &names.rollback,
                    PROFILE_ENTRY_LIMIT,
                )
                .map_err(|_| RecoveryError::PublicationUncertain)?;
            }
            if current != Configuration::Replaced {
                // The earlier process may have stopped just after linking the
                // original. Keep the verified rollback and guard through replacement.
                let (_active, rollback) = dir.open_linked_pair(
                    OsStr::new(CONFIG),
                    &names.rollback,
                    PROFILE_ENTRY_LIMIT,
                    intent.files.original,
                )?;
                rollback
                    .sync_private_ntfs()
                    .and_then(|()| writer.sync_ntfs_names())
                    .map_err(|_| RecoveryError::PublicationUncertain)?;
                dir.replace_witnessed_original(
                    &names.candidate,
                    OsStr::new(CONFIG),
                    &names.rollback,
                    PROFILE_ENTRY_LIMIT,
                    intent.files.candidate,
                    intent.files.original,
                )
                .map_err(rename_error)?;
            }
        }
        intent.confirm_replacement(writer, &names)?;
        Ok(intent.applied())
    }

    pub(crate) fn confirm_published(
        &self,
        writer: &PrivateProfileWriter,
        sequence: u64,
        approved: [u8; 32],
    ) -> Result<AppliedSettings, RecoveryError> {
        self.finish_ntfs_publication(writer, sequence, approved, false)
    }

    pub(crate) fn complete_publication(
        &self,
        writer: &PrivateProfileWriter,
        sequence: u64,
        approved: [u8; 32],
    ) -> Result<AppliedSettings, CheckpointError> {
        self.finish_ntfs_publication(writer, sequence, approved, true)
            .map_err(CheckpointError::Recovery)
    }

    fn withdraw_ntfs_application(
        &self,
        writer: &PrivateProfileWriter,
        names: &Names,
        sequence: u64,
        approved: [u8; 32],
    ) -> Result<VerifiedGeneration, RecoveryError> {
        let intent = self.ntfs_intent(writer, names, sequence, approved)?;
        let dir = writer.directory();
        let decision = intent.decision(dir, names)?;
        let current = intent.configuration(dir, names)?;
        if decision == Decision::Applied || current == Configuration::Replaced {
            return Err(RecoveryError::WrongGeneration);
        }
        if decision != Decision::Withdrawn {
            let guard = OsStr::new(GUARD);
            if decision == Decision::Pending {
                // Move the receipt's own name first. Startup remains guarded and
                // resume can no longer publish, even after a process interruption.
                dir.rename_link_noreplace(
                    &names.receipt,
                    guard,
                    &names.withdrawn,
                    PROFILE_ENTRY_LIMIT,
                    intent.files.receipt,
                )
                .map_err(rename_error)?;
            }
            // The choice to withdraw must survive before removing its rollback link.
            writer
                .sync_ntfs_names()
                .map_err(|_| RecoveryError::PublicationUncertain)?;
            if current == Configuration::Witnessed {
                dir.withdraw_linked_witness(
                    OsStr::new(CONFIG),
                    &names.rollback,
                    PROFILE_ENTRY_LIMIT,
                    intent.files.original,
                )
                .map_err(|_| RecoveryError::PublicationUncertain)?;
            }
            intent.confirm_transition(
                dir,
                names,
                Decision::Withdrawing,
                Configuration::Original,
            )?;
            checked_single(
                dir,
                OsStr::new(CONFIG),
                intent.files.original,
                &intent.stage.generation.config,
            )?
            .sync_private_ntfs()
            .and_then(|()| writer.sync_ntfs_names())
            .map_err(|_| RecoveryError::PublicationUncertain)?;
            dir.withdraw_linked_witness(
                &names.withdrawn,
                guard,
                PROFILE_ENTRY_LIMIT,
                intent.files.receipt,
            )
            .map_err(|_| RecoveryError::PublicationUncertain)?;
        }
        writer
            .check_current()
            .map_err(|_| RecoveryError::PublicationUncertain)?;
        intent.confirm_transition(dir, names, Decision::Withdrawn, Configuration::Original)?;
        writer
            .sync_ntfs_names()
            .map_err(|_| RecoveryError::PublicationUncertain)?;
        Ok(intent.stage.generation)
    }
}

/// Reconcile an approved private NTFS configuration replacement. The host supplies
/// both private directories, profile ID, sequence and approved new digest. It
/// excludes legacy writers and keeps both namespaces stable. This reclaims the
/// original writer lock and retains the original YAML on the profile volume.
pub fn resume_settings_publication(
    profile: &Path,
    backup_root: &Path,
    sequence: u64,
    profile_id: [u8; 32],
    approved: [u8; 32],
) -> Result<AppliedSettings, CheckpointError> {
    let writer =
        PrivateProfileWriter::claim_publication(profile).map_err(CheckpointError::Profile)?;
    RecoveryDestination::open(backup_root, profile_id)
        .map_err(CheckpointError::Recovery)?
        .complete_publication(&writer, sequence, approved)
}

/// A V1 replacement verified on the local profile with an existing backup
/// outside local NTFS. The backup describes the bytes inspected in this call.
#[derive(Debug, Eq, PartialEq)]
pub struct ReconciledLegacySettings {
    pub observed_backup: VerifiedGeneration,
    pub active: RecoveryFile,
}

/// Finish or recheck a V1 transaction whose approved replacement is already
/// active on local NTFS and whose sealed backup is outside local NTFS. The host
/// must supply its independently approved digest, exclude other writers and
/// keep both private roots stable. This reads the selected backup and stage,
/// flushes both local YAML files and archives the matching local guard.
/// The returned observation makes no durability claim for the backup host.
/// If the original is still active, use [`withdraw_settings_publication`].
pub fn reconcile_legacy_settings_replacement(
    profile: &Path,
    backup_root: &Path,
    sequence: u64,
    profile_id: [u8; 32],
    approved: [u8; 32],
) -> Result<ReconciledLegacySettings, CheckpointError> {
    let writer =
        PrivateProfileWriter::claim_publication(profile).map_err(CheckpointError::Profile)?;
    let names = Names::for_sequence(sequence);
    RecoveryDestination::open(backup_root, profile_id)
        .and_then(|root| {
            if root.directory.is_local_ntfs()? {
                return Err(RecoveryError::WrongGeneration);
            }
            let intent = root.ntfs_intent(&writer, &names, sequence, approved)?;
            if intent.configuration(writer.directory(), &names)? != Configuration::Replaced {
                return Err(RecoveryError::WrongGeneration);
            }
            intent.confirm_replacement(&writer, &names)?;
            Ok(ReconciledLegacySettings {
                observed_backup: intent.stage.generation,
                active: intent.stage.proposed,
            })
        })
        .map_err(CheckpointError::Recovery)
}

/// Withdraw an approved private NTFS edit while its original is active. Both
/// the original-only IFWORG01 reservation and the replacement intent retain
/// their private evidence. An incomplete replacement intent never grants
/// authority through the original-only format.
pub fn withdraw_settings_publication(
    profile: &Path,
    backup_root: &Path,
    sequence: u64,
    profile_id: [u8; 32],
    approved: [u8; 32],
) -> Result<VerifiedGeneration, CheckpointError> {
    let writer =
        PrivateProfileWriter::claim_publication(profile).map_err(CheckpointError::Profile)?;
    let names = Names::for_sequence(sequence);
    RecoveryDestination::open(backup_root, profile_id)
        .and_then(|root| {
            if root.directory.entry_present(&names.manifest)? {
                root.withdraw_ntfs_application(&writer, &names, sequence, approved)
            } else {
                root.check_original(&writer, sequence, approved, true)
            }
        })
        .map_err(CheckpointError::Recovery)
}
