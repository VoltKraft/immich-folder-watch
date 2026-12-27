use super::{
    CONFIG, PrivateDirectory, RecoveryError, RecoveryFile, VerifiedGeneration, VerifiedSources,
    check_bytes, check_snapshot, create_private, open_verified, private_create_error, private_root,
    sync_directory, transfer,
};
use crate::backup::reserve_directory;
use safe_fs::{Directory, PublishError, VerifiedFile};
use std::{
    fs, io,
    path::{Path, PathBuf},
};

const DATABASE: &str = "sync-state.db";
const STAGED: &str = "sync-state.partial";

fn disjoint_roots(backup: &Path, restored: &Path, sequence: u64) -> Result<(), RecoveryError> {
    let source = fs::canonicalize(backup)?;
    let destination = fs::canonicalize(restored)?;
    if source.starts_with(&destination) || destination.starts_with(&source) {
        return Err(RecoveryError::InvalidDirectory);
    }
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        // A bind mount can expose the recovery set at a different absolute path.
        let identity = |path: &Path| -> io::Result<(u64, u64)> {
            let meta = fs::metadata(path)?;
            Ok((meta.dev(), meta.ino()))
        };
        let root = identity(&source)?;
        let generation = identity(&source.join(crate::backup::generation_name(sequence)))?;
        for parent in destination.ancestors() {
            let id = identity(parent)?;
            if id == root || id == generation {
                return Err(RecoveryError::InvalidDirectory);
            }
        }
    }
    #[cfg(windows)]
    let _ = sequence;
    Ok(())
}

#[derive(Clone, Copy)]
enum Publication {
    HardLink,
    PrivateRename,
}

fn copy_member(
    src: &mut VerifiedFile,
    expected: &RecoveryFile,
    target: &PrivateDirectory,
    name: &str,
    publication: Publication,
) -> Result<(), RecoveryError> {
    let mut out = match publication {
        Publication::HardLink => create_private(&target.path.join(name))?,
        Publication::PrivateRename => target
            .directory
            .create_private_file_noreplace(name.as_ref())
            .map_err(private_create_error)?,
    };
    if transfer(src, &mut out)? != *expected {
        return Err(RecoveryError::ContentMismatch);
    }
    out.sync_all()?;
    drop(out);
    check_bytes(&mut target.member(name)?, expected)
}

/// Restore one verified generation into a new, isolated copy of a shipping profile.
///
/// The caller supplies disjoint existing private roots and keeps them, their ancestors
/// and aliases stable and free of other writers throughout. Windows requires protected
/// inherited ACLs, and the destination volume must support hard links. A fresh sequence
/// reserves `ifw-restored-{sequence:016x}` under the restore root. Failures after reservation
/// leave that workspace for inspection. It must never be reused. The closed database is
/// published at its shipping name only after both files have been copied, flushed and
/// independently read back. Linux also flushes directory entries. On Windows, directory
/// persistence across power loss is unqualified.
///
/// A successful return identifies a donor for explicit ownership handover. The caller
/// decides whether the restored state can be used after any intervening sync activity.
pub fn restore_profile_copy(
    backup_root: &Path,
    sequence: u64,
    profile_id: [u8; 32],
    private_restore_root: &Path,
) -> Result<PathBuf, RecoveryError> {
    let sources = open_verified(backup_root, sequence, profile_id)?;
    let parent = private_root(private_restore_root)?;
    disjoint_roots(backup_root, private_restore_root, sequence)?;

    let name = format!("ifw-restored-{sequence:016x}");
    reserve_directory(&private_restore_root.join(&name)).map_err(|error| {
        if error.kind() == io::ErrorKind::AlreadyExists {
            RecoveryError::Collision
        } else {
            RecoveryError::Io
        }
    })?;
    sync_directory(private_restore_root)?;
    let target = PrivateDirectory::child(&parent, private_restore_root, &name)?;
    write_restored_pair(&target, sources, Publication::HardLink)?;
    Ok(target.path)
}

/// Verified, still-open inputs for a copy beside the marked profile's backups.
/// The caller holds the active writer and keeps the selected private parent and
/// its ancestors stable through selection and publication.
pub struct ProfileRestore<'a> {
    path: &'a Path,
    root: &'a Directory,
    backups: &'a Directory,
    sources: VerifiedSources,
}

fn check_roots(path: &Path, root: &Directory, backups: &Directory) -> Result<(), RecoveryError> {
    if !root.same_directory(&private_root(path)?)?
        || !backups.same_directory(&root.open_directory("backups".as_ref())?)?
        || !backups.same_directory(&private_root(&path.join("backups"))?)?
    {
        return Err(RecoveryError::InvalidDirectory);
    }
    Ok(())
}

impl<'a> ProfileRestore<'a> {
    /// Verify both files and the independently selected profile and sequence
    /// before the host interprets any source paths from the historical YAML.
    pub fn select(
        path: &'a Path,
        root: &'a Directory,
        backups: &'a Directory,
        sequence: u64,
        profile_id: [u8; 32],
    ) -> Result<Self, RecoveryError> {
        check_roots(path, root, backups)?;
        let sources = open_verified(&path.join("backups"), sequence, profile_id)?;
        Ok(Self {
            path,
            root,
            backups,
            sources,
        })
    }

    pub fn config_sha256(&self) -> [u8; 32] {
        self.sources.record.config.sha256
    }

    /// Create a fresh private directory under the held parent, preserving any
    /// occupied name. An unsuccessful export after reservation leaves the new
    /// directory for inspection. The live configuration and database stay in place.
    pub fn export(
        self,
        reviewed_config: [u8; 32],
    ) -> Result<(PathBuf, VerifiedGeneration), RecoveryError> {
        if self.config_sha256() != reviewed_config {
            return Err(RecoveryError::ConfigApprovalMismatch);
        }
        let Self {
            path,
            root,
            backups,
            sources,
        } = self;
        check_roots(path, root, backups)?;
        let name = format!("ifw-restored-{:016x}", sources.record.sequence);
        let directory = root
            .create_private_directory_new(name.as_ref())
            .map_err(|e| {
                if e.kind() == io::ErrorKind::AlreadyExists {
                    RecoveryError::Collision
                } else {
                    e.into()
                }
            })?;
        let target = PrivateDirectory {
            path: path.join(&name),
            directory,
        };
        let check_target = || -> Result<(), RecoveryError> {
            check_roots(path, root, backups)?;
            if !target
                .directory
                .same_directory(&root.open_directory(name.as_ref())?)?
                || !target
                    .directory
                    .same_directory(&private_root(&target.path)?)?
            {
                return Err(RecoveryError::InvalidDirectory);
            }
            Ok(())
        };
        check_target()?;
        #[cfg(target_os = "linux")]
        root.sync_entries()?;
        #[cfg(windows)]
        root.sync_local_ntfs_at(path)?;
        let generation = write_restored_pair(&target, sources, Publication::PrivateRename)?;
        #[cfg(windows)]
        target
            .directory
            .sync_local_ntfs_at(&target.path)
            .map_err(|_| RecoveryError::PublicationUncertain)?;
        check_target()?;
        Ok((target.path, generation))
    }
}

fn write_restored_pair(
    target: &PrivateDirectory,
    mut sources: VerifiedSources,
    publication: Publication,
) -> Result<VerifiedGeneration, RecoveryError> {
    target.inventory(&[])?;
    copy_member(
        &mut sources.config,
        &sources.record.config,
        target,
        CONFIG,
        publication,
    )?;
    copy_member(
        &mut sources.snapshot,
        &sources.record.snapshot,
        target,
        STAGED,
        publication,
    )?;
    target.sync()?;
    target.inventory(&[CONFIG, STAGED])?;
    let staged = target.path.join(STAGED);
    check_snapshot(&staged, sources.record.layout)?;

    let published = target.path.join(DATABASE);
    match publication {
        Publication::HardLink => {
            fs::hard_link(&staged, &published).map_err(|e| {
                if e.kind() == io::ErrorKind::AlreadyExists {
                    RecoveryError::Collision
                } else {
                    RecoveryError::PublicationUncertain
                }
            })?;
            fs::remove_file(staged).map_err(|_| RecoveryError::PublicationUncertain)?;
        }
        Publication::PrivateRename => {
            let mut stage = target.member(STAGED)?;
            check_bytes(&mut stage, &sources.record.snapshot)?;
            stage
                .rename_private_noreplace(DATABASE.as_ref())
                .map_err(|err| match err {
                    PublishError::BeforeRename(e) if e.kind() == io::ErrorKind::AlreadyExists => {
                        RecoveryError::Collision
                    }
                    PublishError::BeforeRename(e) => e.into(),
                    _ => RecoveryError::PublicationUncertain,
                })?;
        }
    }
    // Keep an unverified publication for inspection if flushing or readback fails.
    let finish = || -> Result<(), RecoveryError> {
        target.sync()?;
        target.inventory(&[CONFIG, DATABASE])?;
        check_bytes(&mut target.member(CONFIG)?, &sources.record.config)?;
        check_bytes(&mut target.member(DATABASE)?, &sources.record.snapshot)?;
        check_snapshot(&published, sources.record.layout).map(drop)
    };
    finish().map_err(|_| RecoveryError::PublicationUncertain)?;
    Ok(sources.record)
}
