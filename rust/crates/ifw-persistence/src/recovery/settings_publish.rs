//! Publish an approved configuration on a private Linux profile with an excluded legacy writer.
use super::{
    AdmittedConfig, CONFIG, CheckpointError, MANIFEST_LEN, PrivateDirectory, RecoveryDestination,
    RecoveryError, RecoveryFile, VerifiedGeneration, check_bytes, create_private, require_private,
    single_link, sync_directory, verify_generation,
};
use crate::{
    backup::reserve_directory,
    config_file::{PrivateProfileWriter, SETTINGS_TRANSACTION_RESERVATION as PENDING},
    config_yaml::PreparedConfigSave,
};
use safe_fs::{PublishError, VerifiedFile};
use sha2::{Digest, Sha256};
use std::{
    ffi::OsStr,
    io::{self, Read, Write},
    path::Path,
};

const INTENT: &str = "apply.manifest";
const EXCHANGE: &str = "exchange.yaml";
const MEMBERS: [&str; 2] = [INTENT, EXCHANGE];
const MAGIC: &[u8; 8] = b"IFWAPL01";
const RECORD_LEN: usize = 8 + MANIFEST_LEN + 8 + 32 + 6 * 24;

/// The rollback generation and the YAML installed by the completed exchange.
/// This records a publication. Starting a new worker requires normal account
/// selection and revocation of the previous worker's album authority.
#[derive(Debug, Eq, PartialEq)]
pub struct AppliedSettings {
    pub generation: VerifiedGeneration,
    pub config: RecoveryFile,
}

struct Intent {
    applied: AppliedSettings,
    profile: [u8; 24],
    backup_root: [u8; 24],
    database: [u8; 24],
    lock: [u8; 24],
    original: [u8; 24],
    proposed: [u8; 24],
}

impl Intent {
    fn encode(&self) -> Vec<u8> {
        let mut bytes = Vec::with_capacity(RECORD_LEN);
        bytes.extend_from_slice(MAGIC);
        bytes.extend_from_slice(&self.applied.generation.encode());
        bytes.extend_from_slice(&self.applied.config.bytes.to_be_bytes());
        bytes.extend_from_slice(&self.applied.config.sha256);
        bytes.extend_from_slice(&self.profile);
        bytes.extend_from_slice(&self.backup_root);
        bytes.extend_from_slice(&self.database);
        bytes.extend_from_slice(&self.lock);
        bytes.extend_from_slice(&self.original);
        bytes.extend_from_slice(&self.proposed);
        bytes
    }
}

fn preparing(sequence: u64) -> String {
    format!("ifw-preparing-{sequence:016x}")
}
fn withdrawn_name(sequence: u64) -> String {
    format!("ifw-withdrawn-{sequence:016x}")
}

fn history(sequence: u64) -> String {
    format!("ifw-applied-{sequence:016x}")
}

fn rename_error(error: PublishError) -> RecoveryError {
    match error {
        PublishError::BeforeRename(_) => RecoveryError::InvalidFile,
        PublishError::RenameOutcomeUnknown(_) | PublishError::AfterRename(_) => {
            RecoveryError::PublicationUncertain
        }
    }
}

fn save_new(path: &Path, data: &[u8]) -> Result<(), RecoveryError> {
    let mut file = create_private(path)?;
    file.write_all(data)?;
    file.sync_all()?;
    Ok(())
}

fn stored_intent(directory: &PrivateDirectory) -> Result<[u8; RECORD_LEN], RecoveryError> {
    let mut file = directory.member(INTENT)?;
    let mut bytes = [0; RECORD_LEN];
    if file.metadata()?.len() != RECORD_LEN as u64 {
        return Err(RecoveryError::InvalidManifest);
    }
    file.read_exact(&mut bytes)?;
    single_link(&file)?;
    Ok(bytes)
}

impl RecoveryDestination {
    pub(crate) fn is_last_drained_checkpoint(&self, generation: &VerifiedGeneration) -> bool {
        self.last_drained_checkpoint == Some(Sha256::digest(generation.encode()).into())
    }

    /// Sampling for a later publication must not change normal startup errors:
    /// the initializer separately qualifies the database and journal for SQLite.
    pub(crate) fn bind_publication_database(&mut self, directory: &safe_fs::Directory) {
        self.publication_database = directory
            .single_link_identity(OsStr::new("sync-state.db"))
            .ok();
    }

    /// Only the original drained owner can turn a checked edit into a durable decision.
    /// A partial preparation stays private under its unique name and cannot authorize recovery.
    pub(crate) fn reserve_publication(
        &self,
        owner: &PrivateProfileWriter,
        admitted: &mut AdmittedConfig,
        generation: &VerifiedGeneration,
        save: &PreparedConfigSave,
    ) -> Result<(), RecoveryError> {
        let profile = owner.profile().logical_path();
        self.check_directory()?;
        self.require_separate_backup(owner.directory())?;
        if self.incomplete_stage {
            return Err(RecoveryError::IncompleteSet);
        }
        if let Some((&sequence, _)) = self.stages.first_key_value() {
            self.require_discarded(owner, admitted, sequence)?;
        }
        let database = owner
            .directory()
            .single_link_identity(OsStr::new("sync-state.db"))?;
        if self.publication_database != Some(database) {
            return Err(RecoveryError::InvalidFile);
        }
        let sealed = verify_generation(&self.path, generation.sequence, self.profile_id)?;
        if !self.is_last_drained_checkpoint(generation)
            || sealed != *generation
            || sealed.config != admitted.original
            || admitted.original.sha256 != save.original_sha256()
        {
            return Err(RecoveryError::WrongGeneration);
        }
        check_bytes(&mut admitted.file, &sealed.config)?;
        let prepare = preparing(generation.sequence);
        if owner
            .directory()
            .entry_present(OsStr::new(&history(generation.sequence)))?
            || owner
                .directory()
                .entry_present(OsStr::new(&withdrawn_name(generation.sequence)))?
        {
            return Err(RecoveryError::Collision);
        }
        reserve_directory(&profile.join(&prepare)).map_err(|e| match e.kind() {
            io::ErrorKind::AlreadyExists => RecoveryError::Collision,
            _ => e.into(),
        })?;
        let work = PrivateDirectory::child(owner.directory(), profile, &prepare)?;
        work.inventory(&[])?;
        save_new(&work.path.join(EXCHANGE), save.yaml())?;
        let mut candidate = work.member(EXCHANGE)?;
        let config = RecoveryFile {
            bytes: save.yaml().len() as u64,
            sha256: Sha256::digest(save.yaml()).into(),
        };
        check_bytes(&mut candidate, &config)?;
        let intent = Intent {
            applied: AppliedSettings {
                generation: sealed,
                config,
            },
            profile: owner.directory().directory_identity()?.to_bytes(),
            backup_root: self.directory.directory_identity()?.to_bytes(),
            database: database.to_bytes(),
            lock: owner.lock_identity(),
            original: admitted.file.identity().to_bytes(),
            proposed: candidate.identity().to_bytes(),
        };
        if intent.original == intent.proposed {
            return Err(RecoveryError::InvalidFile);
        }
        let bytes = intent.encode();
        save_new(&work.path.join(INTENT), &bytes)?;
        work.inventory(&MEMBERS)?;
        work.sync()?;
        sync_directory(profile)?;
        if stored_intent(&work)?[..] != bytes {
            return Err(RecoveryError::InvalidManifest);
        }
        owner
            .check_current()
            .map_err(|_| RecoveryError::InvalidDirectory)?;
        admitted.file.sync_contents()?;
        check_bytes(&mut admitted.file, &admitted.original)?;
        owner
            .directory()
            .rename_private_child(OsStr::new(&prepare), &work.directory, OsStr::new(PENDING))
            .map_err(rename_error)
    }

    fn read_intent(
        &self,
        owner: &PrivateProfileWriter,
        work: &PrivateDirectory,
        generation: VerifiedGeneration,
        approved: [u8; 32],
    ) -> Result<(Intent, [u8; RECORD_LEN]), RecoveryError> {
        let bytes = stored_intent(work)?;
        // Parse only the bounded size and native IDs. Regenerate all remaining
        // fields from the separately approved commit and its original backup.
        const SIZE: usize = 8 + MANIFEST_LEN;
        const DIGEST: usize = SIZE + 8;
        const ORIGINAL: usize = RECORD_LEN - 48;
        let length = u64::from_be_bytes(bytes[SIZE..DIGEST].try_into().expect("fixed byte count"));
        if length == 0 || length > yaml_codec::codec::MAX_TEXT_BYTES as u64 {
            return Err(RecoveryError::InvalidManifest);
        }
        if bytes[DIGEST..DIGEST + 32] != approved {
            return Err(RecoveryError::ConfigApprovalMismatch);
        }
        let original = bytes[ORIGINAL..ORIGINAL + 24]
            .try_into()
            .expect("fixed original identity");
        let proposed = bytes[ORIGINAL + 24..]
            .try_into()
            .expect("fixed proposed identity");
        let intent = Intent {
            applied: AppliedSettings {
                generation,
                config: RecoveryFile {
                    bytes: length,
                    sha256: approved,
                },
            },
            profile: owner.directory().directory_identity()?.to_bytes(),
            backup_root: self.directory.directory_identity()?.to_bytes(),
            database: owner
                .directory()
                .single_link_identity(OsStr::new("sync-state.db"))?
                .to_bytes(),
            lock: owner.lock_identity(),
            original,
            proposed,
        };
        if original == proposed || bytes[..] != intent.encode() {
            return Err(RecoveryError::InvalidManifest);
        }
        Ok((intent, bytes))
    }

    fn finish_publication(
        &self,
        owner: &PrivateProfileWriter,
        sequence: u64,
        approved: [u8; 32],
        allow_pending: bool,
    ) -> Result<AppliedSettings, RecoveryError> {
        self.check_directory()?;
        self.require_separate_backup(owner.directory())?;
        let generation = verify_generation(&self.path, sequence, self.profile_id)?;
        let profile = owner.profile().logical_path();
        let archive = history(sequence);
        if owner
            .directory()
            .entry_present(OsStr::new(&withdrawn_name(sequence)))?
        {
            return Err(RecoveryError::WrongGeneration);
        }
        let pending = owner.directory().entry_present(OsStr::new(PENDING))?;
        let archived = owner.directory().entry_present(OsStr::new(&archive))?;
        let directory = match (pending, archived) {
            (true, false) if allow_pending => PENDING,
            (true, false) => return Err(RecoveryError::IncompleteSet),
            (false, true) => archive.as_str(),
            (true, true) => return Err(RecoveryError::Collision),
            (false, false) => return Err(RecoveryError::IncompleteSet),
        };
        let work = PrivateDirectory::child(owner.directory(), profile, directory)?;
        work.inventory(&MEMBERS)?;
        let (intent, bytes) = self.read_intent(owner, &work, generation, approved)?;
        let (active, exchange, published) = inspect_pair(owner, &work, &intent)?;
        owner
            .check_directory(profile)
            .map_err(|_| RecoveryError::InvalidDirectory)?;
        if archived {
            // Only confirm the still-current result after a lost history rename
            // acknowledgement. An archived file can never authorize a new exchange.
            if !published {
                return Err(RecoveryError::WrongGeneration);
            }
            work.sync()?;
            sync_directory(profile)?;
            owner
                .check_current()
                .map_err(|_| RecoveryError::InvalidDirectory)?;
            return Ok(intent.applied);
        }
        if !published {
            // A crashed reserver may have published the directory name before its
            // parent fsync. Make that decision durable before exchanging YAML.
            work.sync()?;
            sync_directory(profile)?;
            active
                .exchange_private_entry(&exchange)
                .map_err(rename_error)?;
        }
        // Also flush on recovery when a previous process died just after renameat2.
        work.sync()?;
        sync_directory(profile)?;
        if !inspect_pair(owner, &work, &intent)?.2 || stored_intent(&work)? != bytes {
            return Err(RecoveryError::PublicationUncertain);
        }
        work.inventory(&MEMBERS)?;
        owner
            .check_directory(profile)
            .map_err(|_| RecoveryError::InvalidDirectory)?;
        owner
            .directory()
            .rename_private_child(OsStr::new(PENDING), &work.directory, OsStr::new(&archive))
            .map_err(rename_error)?;
        Ok(intent.applied)
    }

    fn withdraw(
        &self,
        owner: &PrivateProfileWriter,
        sequence: u64,
        approved: [u8; 32],
    ) -> Result<VerifiedGeneration, RecoveryError> {
        self.check_directory()?;
        self.require_separate_backup(owner.directory())?;
        let generation = verify_generation(&self.path, sequence, self.profile_id)?;
        let profile = owner.profile().logical_path();
        if owner
            .directory()
            .entry_present(OsStr::new(&history(sequence)))?
        {
            return Err(RecoveryError::WrongGeneration);
        }
        let withdrawn = withdrawn_name(sequence);
        let pending = owner.directory().entry_present(OsStr::new(PENDING))?;
        let retired = owner.directory().entry_present(OsStr::new(&withdrawn))?;
        let name = match (pending, retired) {
            (true, false) => PENDING,
            (false, true) => withdrawn.as_str(),
            _ => return Err(RecoveryError::IncompleteSet),
        };
        let work = PrivateDirectory::child(owner.directory(), profile, name)?;
        work.inventory(&MEMBERS)?;
        let (intent, _) = self.read_intent(owner, &work, generation, approved)?;
        if inspect_pair(owner, &work, &intent)?.2 {
            return Err(RecoveryError::WrongGeneration);
        }
        owner
            .check_directory(profile)
            .map_err(|_| RecoveryError::InvalidDirectory)?;
        work.sync()?;
        sync_directory(profile)?;
        if pending {
            owner
                .directory()
                .rename_private_child(OsStr::new(PENDING), &work.directory, OsStr::new(&withdrawn))
                .map_err(rename_error)?;
        }
        Ok(intent.applied.generation)
    }

    pub(crate) fn confirm_published(
        &self,
        owner: &PrivateProfileWriter,
        sequence: u64,
        approved: [u8; 32],
    ) -> Result<AppliedSettings, RecoveryError> {
        self.finish_publication(owner, sequence, approved, false)
    }

    pub(crate) fn complete_publication(
        &self,
        owner: &PrivateProfileWriter,
        sequence: u64,
        approved: [u8; 32],
    ) -> Result<AppliedSettings, CheckpointError> {
        self.finish_publication(owner, sequence, approved, true)
            .map_err(CheckpointError::Recovery)
    }
}

fn inspect_pair(
    owner: &PrivateProfileWriter,
    work: &PrivateDirectory,
    intent: &Intent,
) -> Result<(VerifiedFile, VerifiedFile, bool), RecoveryError> {
    let mut active = owner
        .directory()
        .open_single_link_file(OsStr::new(CONFIG))?;
    let mut exchange = work.directory.open_single_link_file(OsStr::new(EXCHANGE))?;
    let ids = (active.identity().to_bytes(), exchange.identity().to_bytes());
    let published = ids == (intent.proposed, intent.original);
    let (old, new) = if published {
        (&mut exchange, &mut active)
    } else if ids == (intent.original, intent.proposed) {
        (&mut active, &mut exchange)
    } else {
        return Err(RecoveryError::InvalidFile);
    };
    require_private(&new.metadata()?)?;
    check_bytes(old, &intent.applied.generation.config)?;
    check_bytes(new, &intent.applied.config)?;
    Ok((active, exchange, published))
}

/// Finish a previously approved private Linux publication before starting either
/// application. The host independently supplies both protected roots, profile ID,
/// rollback sequence and approved new YAML digest. It keeps their namespaces
/// stable and excludes legacy writers throughout. An absent or foreign pending
/// directory never starts a new decision. Recovery reacquires the existing lock.
pub fn resume_settings_publication(
    profile: &Path,
    backup_root: &Path,
    sequence: u64,
    profile_id: [u8; 32],
    approved: [u8; 32],
) -> Result<AppliedSettings, CheckpointError> {
    let owner =
        PrivateProfileWriter::claim_publication(profile).map_err(CheckpointError::Profile)?;
    RecoveryDestination::open(backup_root, profile_id)
        .map_err(CheckpointError::Recovery)?
        .complete_publication(&owner, sequence, approved)
}

/// Withdraw a private Linux publication whose original configuration is still active.
/// This lets an owner reopen its original profile if the filesystem refuses the
/// file exchange. The checked proposal and its manifest stay under a separate
/// private history name for inspection. An already published edit cannot be
/// withdrawn. Use the same independent approvals and exclusion as for resume.
pub fn withdraw_settings_publication(
    profile: &Path,
    backup_root: &Path,
    sequence: u64,
    profile_id: [u8; 32],
    approved: [u8; 32],
) -> Result<VerifiedGeneration, CheckpointError> {
    let owner =
        PrivateProfileWriter::claim_publication(profile).map_err(CheckpointError::Profile)?;
    RecoveryDestination::open(backup_root, profile_id)
        .map_err(CheckpointError::Recovery)?
        .withdraw(&owner, sequence, approved)
        .map_err(CheckpointError::Recovery)
}
