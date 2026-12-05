//! Recover the first setup under the private writer lease. The setup file is
//! created in an empty root, bound by rename to the actual empty members, and
//! finally renamed to the same v1 marker used by existing profiles.
use super::{MARKER, Result, SIGNATURE, sync_directory};
use crate::editor::hex;
use ifw_persistence::{
    config_file::{ConfigDirectory, PrivateProfileWriter},
    pre_migration::fresh_database_image,
};
use safe_fs::{Directory, FileIdentity, VerifiedFile};
use sha2::{Digest, Sha256};
use std::{
    ffi::OsStr,
    io::{self, Read, Seek},
};
#[cfg(test)]
mod tests;

const LOCK: &str = "writer.lock";
const DATABASE: &str = "sync-state.db";
const YAML: &str = "config.yaml";
const SEALED: &str = "ifw-first-start-sealed-";
const OCCUPIED: &str = "Choose an empty private directory for a new prototype profile.";
const CHANGED: &str = "The interrupted prototype setup changed. Preserve this directory and choose an empty private directory.";
const NO_GENERATION: &str = "This filesystem cannot identify the original interrupted setup. Preserve this directory and choose an empty private directory.";

type Member = (FileIdentity, Option<[u8; 32]>);

fn bound_name(prefix: &str, members: &[Member]) -> Option<String> {
    let mut hash = Sha256::new();
    for (member, generation) in members {
        hash.update(member.to_bytes());
        hash.update((*generation)?);
    }
    Some(format!("{prefix}{}", hex(hash.finalize().into())))
}

fn directory_member(dir: &Directory) -> Result<Member> {
    Ok((dir.directory_identity()?, dir.recorded_generation()?))
}

fn file_member(file: &VerifiedFile) -> Result<Member> {
    Ok((file.identity(), file.recorded_generation()?))
}

fn lock_member(dir: &Directory) -> Result<Member> {
    let lock = dir.observe_child_file(OsStr::new(LOCK))?;
    Ok((lock.identity(), lock.recorded_generation()?))
}

// Check every name, including any reserved staging names omitted by a media
// inventory. Enumerate the held directory, including before taking its lease.
fn names(directory: &Directory, limit: usize) -> Result<Vec<String>> {
    let mut names = Vec::new();
    let mut remaining = limit;
    directory.visit_entries(
        || {
            remaining = remaining
                .checked_sub(1)
                .ok_or_else(|| io::Error::other(OCCUPIED))?;
            Ok(())
        },
        |entry| {
            names.push(
                entry
                    .name
                    .into_string()
                    .map_err(|_| io::Error::other(OCCUPIED))?,
            );
            Ok(())
        },
    )?;
    if names.len() != limit - remaining {
        return Err(OCCUPIED.into());
    }
    Ok(names)
}

fn empty_file(directory: &Directory, name: &str) -> Result<VerifiedFile> {
    let name = OsStr::new(name);
    if !directory.entry_present(name)? {
        directory.create_private_file_noreplace(name)?.sync_all()?;
    }
    let file = directory.open_private_file(name)?;
    if file.metadata()?.len() != 0 {
        return Err(CHANGED.into());
    }
    Ok(file)
}

fn prefix_length(file: &VerifiedFile, expected: &[u8]) -> Result<usize> {
    let mut bytes = Vec::new();
    let mut reader = file.reader();
    reader.rewind()?;
    reader
        .take(expected.len() as u64 + 1)
        .read_to_end(&mut bytes)?;
    if !expected.starts_with(&bytes) || !file.is_current_single_link()? {
        return Err(CHANGED.into());
    }
    Ok(bytes.len())
}

// A preparing receipt admits only the empty files created so far. Inspect both
// directories before filling any gaps so an unrelated occupant stays untouched.
fn check_children(
    active: Option<&Directory>,
    backups: Option<&Directory>,
    preparing: bool,
) -> Result<()> {
    if let Some(backups) = backups {
        names(backups, 0)?;
    }
    let Some(active) = active else {
        return if preparing && backups.is_none() {
            Ok(())
        } else {
            Err(CHANGED.into())
        };
    };
    let present = names(active, 3)?;
    let ordered = [LOCK, DATABASE, YAML];
    if present
        .iter()
        .any(|name| !ordered[..present.len()].contains(&name.as_str()))
        || (backups.is_none() && !present.is_empty())
        || (!preparing && (backups.is_none() || present.len() != ordered.len()))
    {
        return Err(CHANGED.into());
    }
    if preparing {
        for name in present {
            if active
                .open_private_file(OsStr::new(&name))?
                .metadata()?
                .len()
                != 0
            {
                return Err(CHANGED.into());
            }
        }
    }
    Ok(())
}

pub(super) fn finish(root: &ConfigDirectory) -> Result<()> {
    let path = root.logical_path();
    let dir = root.directory();
    let root_member = directory_member(dir)?;
    let durable_initial = bound_name("ifw-first-start-", &[root_member]);
    let initial = durable_initial
        .as_deref()
        .unwrap_or("ifw-first-start-session-only");
    let mut created_receipt = None;
    // An unrecognized occupied root must not receive a lock or any other file.
    if !dir.entry_present(OsStr::new(LOCK))? {
        let before = names(dir, 1)?;
        if before.is_empty() {
            let created = dir.create_private_receipt(OsStr::new(initial))?;
            created.sync_all()?;
            created_receipt = Some(created);
        } else if before != [initial] {
            return Err(OCCUPIED.into());
        } else if durable_initial.is_none() {
            return Err(NO_GENERATION.into());
        }
        let receipt = dir.open_private_file(OsStr::new(initial))?;
        if receipt.metadata()?.len() != 0 {
            return Err(CHANGED.into());
        }
        sync_directory(path, dir)?;
        dir.create_private_file_noreplace(OsStr::new(LOCK))?;
    }
    let lease = PrivateProfileWriter::acquire_selected(root)?;
    lease.check_directory(path)?;
    if dir.entry_present(OsStr::new(MARKER))? {
        return Ok(());
    }

    let list = names(dir, 4)?;
    let preparing = list.iter().any(|entry| entry == initial);
    let receipt_name = if preparing {
        initial
    } else {
        list.iter()
            .find(|name| name.starts_with(SEALED))
            .map(String::as_str)
            .ok_or(OCCUPIED)?
    };
    if list
        .iter()
        .any(|name| ![LOCK, "active", "backups", receipt_name].contains(&name.as_str()))
    {
        return Err(CHANGED.into());
    }
    let mut receipt = dir.open_private_file(OsStr::new(receipt_name))?;
    // A filesystem without a suitable generation can finish the first call
    // with its handles still pinned, but cannot authorize a later recovery.
    if let Some(created) = &created_receipt {
        if FileIdentity::from_file(created)? != receipt.identity() {
            return Err(CHANGED.into());
        }
    } else if durable_initial.is_none() {
        return Err(NO_GENERATION.into());
    }
    if preparing && receipt.metadata()?.len() != 0 {
        return Err(CHANGED.into());
    }
    // A previous process may have stopped before its directory barrier.
    sync_directory(path, dir)?;

    let existing_child = |name: &str| -> Result<Option<Directory>> {
        Ok(if list.iter().any(|entry| entry == name) {
            Some(dir.open_private_directory(OsStr::new(name))?)
        } else {
            None
        })
    };
    let active = existing_child("active")?;
    let backups = existing_child("backups")?;
    check_children(active.as_ref(), backups.as_ref(), preparing)?;
    let active = match active {
        Some(dir) => dir,
        None => dir.create_private_directory_new(OsStr::new("active"))?,
    };
    let backups = match backups {
        Some(dir) => dir,
        None => dir.create_private_directory_new(OsStr::new("backups"))?,
    };
    let live = path.join("active");
    let backup_path = path.join("backups");
    let selected = ConfigDirectory::open(&live)?;
    if !selected.directory().same_directory(&active)? {
        return Err(CHANGED.into());
    }
    if preparing && !active.entry_present(OsStr::new(LOCK))? {
        active.create_private_file_noreplace(OsStr::new(LOCK))?;
    }
    let writer = PrivateProfileWriter::acquire_selected(&selected)?;
    let member = |name: &str| -> Result<VerifiedFile> {
        if preparing {
            empty_file(&active, name)
        } else {
            Ok(active.open_private_file(OsStr::new(name))?)
        }
    };
    let db = member(DATABASE)?;
    let config = member(YAML)?;
    let durable_sealed = bound_name(
        SEALED,
        &[
            root_member,
            lock_member(dir)?,
            file_member(&receipt)?,
            directory_member(&active)?,
            directory_member(&backups)?,
            lock_member(&active)?,
            file_member(&db)?,
            file_member(&config)?,
        ],
    );
    if durable_sealed.is_none() && created_receipt.is_none() {
        return Err(NO_GENERATION.into());
    }
    let sealed = durable_sealed
        .as_deref()
        .unwrap_or("ifw-first-start-sealed-session-only");
    if preparing {
        sync_directory(&live, &active)?;
        sync_directory(&backup_path, &backups)?;
        sync_directory(path, dir)?;
        let receipt_id = receipt.identity();
        receipt.rename_private_noreplace(OsStr::new(sealed))?;
        receipt = dir.open_private_file(OsStr::new(sealed))?;
        if receipt.identity() != receipt_id {
            return Err(CHANGED.into());
        }
    } else if receipt_name != sealed {
        return Err(CHANGED.into());
    }
    sync_directory(path, dir)?;

    let image = fresh_database_image()?;
    let yaml: &[u8] = if cfg!(windows) {
        b"logging: {target: eventLog}\n"
    } else {
        b"logging: {target: journald}\n"
    };
    // Validate the entire interrupted generation before extending any of it.
    let db_offset = prefix_length(&db, &image)?;
    let yaml_offset = prefix_length(&config, yaml)?;
    let signature_offset = prefix_length(&receipt, SIGNATURE)?;
    if (yaml_offset > 0 && db_offset != image.len())
        || (signature_offset > 0 && yaml_offset != yaml.len())
    {
        return Err(CHANGED.into());
    }
    writer.check_directory(&live)?;
    lease.check_directory(path)?;
    db.append_private_record(&image[db_offset..])?;
    config.append_private_record(&yaml[yaml_offset..])?;
    sync_directory(&live, &active)?;
    receipt.append_private_record(&SIGNATURE[signature_offset..])?;
    if !dir
        .open_directory(OsStr::new("backups"))?
        .same_directory(&backups)?
        || !dir
            .open_directory(OsStr::new("active"))?
            .same_directory(&active)?
        || prefix_length(&db, &image)? != image.len()
        || prefix_length(&config, yaml)? != yaml.len()
        || prefix_length(&receipt, SIGNATURE)? != SIGNATURE.len()
    {
        return Err(CHANGED.into());
    }
    check_children(Some(&active), Some(&backups), false)?;
    let members = names(dir, 4)?;
    if members.len() != 4 || !members.iter().any(|name| name == sealed) {
        return Err(CHANGED.into());
    }
    writer.check_directory(&live)?;
    lease.check_directory(path)?;
    receipt.rename_private_noreplace(OsStr::new(MARKER))?;
    sync_directory(path, dir)
}
