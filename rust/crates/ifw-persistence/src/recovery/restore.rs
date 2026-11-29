use super::{
    CONFIG, PrivateDirectory, RecoveryError, RecoveryFile, check_bytes, check_snapshot,
    create_private, open_verified, private_root, sync_directory, transfer,
};
use crate::backup::reserve_directory;
use safe_fs::VerifiedFile;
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

fn copy_member(
    src: &mut VerifiedFile,
    expected: &RecoveryFile,
    target: &PrivateDirectory,
    name: &str,
) -> Result<(), RecoveryError> {
    let mut out = create_private(&target.path.join(name))?;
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
    let mut sources = open_verified(backup_root, sequence, profile_id)?;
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
    target.inventory(&[])?;
    copy_member(&mut sources.config, &sources.record.config, &target, CONFIG)?;
    copy_member(
        &mut sources.snapshot,
        &sources.record.snapshot,
        &target,
        STAGED,
    )?;
    target.sync()?;
    target.inventory(&[CONFIG, STAGED])?;
    let staged = target.path.join(STAGED);
    check_snapshot(&staged, sources.record.layout)?;

    let published = target.path.join(DATABASE);
    fs::hard_link(&staged, &published).map_err(|error| {
        if error.kind() == io::ErrorKind::AlreadyExists {
            RecoveryError::Collision
        } else {
            RecoveryError::PublicationUncertain
        }
    })?;
    // The final database name now exists. A later error must not silently leave a
    // supposedly disposable stage or authorize handover of an unverified result.
    let finish = || -> Result<(), RecoveryError> {
        fs::remove_file(staged)?;
        target.sync()?;
        target.inventory(&[CONFIG, DATABASE])?;
        check_bytes(&mut target.member(CONFIG)?, &sources.record.config)?;
        check_bytes(&mut target.member(DATABASE)?, &sources.record.snapshot)?;
        check_snapshot(&published, sources.record.layout)
    };
    finish().map_err(|_| RecoveryError::PublicationUncertain)?;
    Ok(target.path)
}
