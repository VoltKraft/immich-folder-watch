//! Evidence from upload-only sources before propagating a witnessed local unlink.
use super::*;
use ifw_persistence::SyncEntry;
use safe_fs::FileIdentity;
use std::{ffi::OsString, io::Read};

pub(super) struct Target<'a> {
    pub source: &'a Source,
    pub root: &'a Directory,
    pub row: &'a SyncEntry,
    pub removed_id: FileIdentity,
}

// All deletions in one reconciliation pass share each traversal allowance.
pub(super) struct Budgets {
    pub initial: usize,
    pub comparison: usize,
    pub final_check: usize,
    pub content: u64,
}

impl Default for Budgets {
    fn default() -> Self {
        Self {
            initial: SCAN_LIMIT,
            comparison: SCAN_LIMIT,
            final_check: SCAN_LIMIT,
            content: 1 << 30,
        }
    }
}

#[derive(Eq, PartialEq)]
struct ObjectStamp {
    identity: [u8; 24],
    change: [u8; 16],
}

#[derive(Default, Eq, PartialEq)]
pub(super) struct Inventory {
    directories: HashSet<[u8; 24]>,
    // Include the parent and leaf so a same-size rename or replacement during
    // remote inventory invalidates this attempt, even if its mtime is restored.
    files: HashMap<([u8; 24], OsString), ObjectStamp>,
    pub needs_original: bool,
    pub comparison_bytes: u64,
}

fn ambiguous() -> io::Error {
    io::Error::other("other sources or albums make deletion ambiguous; remote original retained")
}

impl reconcile::OtherSources<'_> {
    pub(super) fn upload_inventory(
        self,
        storage: &StorageHandle,
        target: &Target<'_>,
        mut compare: Option<(&str, &mut u64)>,
        remaining: &mut usize,
    ) -> io::Result<Inventory> {
        let mut inventory = Inventory::default();
        let mut peers = self
            .before
            .iter()
            .chain(self.after)
            .filter(|s| !s.sync)
            .peekable();
        if peers.peek().is_none() {
            return Ok(inventory);
        }
        let selected = target
            .source
            .path_key(&std::fs::canonicalize(&target.source.path)?);
        let mut walk = Walk {
            volume: target.root.directory_identity()?,
            directories: &mut inventory.directories,
            remaining,
        };
        walk.visit(target.source, target.root, Path::new(""), &mut |_, _, _| {
            Ok(())
        })?;
        let now = utc(SystemTime::now())?;
        for peer in peers {
            let held = peer.root.as_ref().ok_or_else(ambiguous)?;
            let other = peer.path_key(&std::fs::canonicalize(&peer.path)?);
            if !peer.baseline
                || !peer.unreadable.is_empty()
                || selected.starts_with(&other)
                || other.starts_with(&selected)
                || !peer.check_root(held)?
            {
                return Err(ambiguous());
            }
            let rows = committed(storage.try_get_source_entries(
                peer.mapping()?.clone(),
                MappingReadBudget {
                    max_rows: *walk.remaining,
                    ..reconcile::READ_SOURCE
                },
            ))?;
            *walk.remaining = walk
                .remaining
                .checked_sub(rows.len())
                .ok_or_else(ambiguous)?;
            for row in &rows {
                if row.asset_id.as_deref().is_none_or(|id| {
                    id.trim().is_empty() || Some(id) == target.row.asset_id.as_deref()
                }) {
                    let expired = row.status == EntryStatus::Tombstone
                        && row.tombstone_expires_at_utc.is_some_and(|t| t <= now);
                    if !expired || entry_present(held, Path::new(&row.relative_path))? {
                        return Err(ambiguous());
                    }
                }
            }
            let rows = peer.index_mappings(rows)?;
            walk.visit(peer, held, Path::new(""), &mut |dir, name, path| {
                let mut file = dir.open_file(name)?;
                let id = file.identity();
                let stamp = file.change_stamp()?;
                let fingerprint = Fingerprint::read(&file)?;
                let observed = peer.files.get(path).ok_or_else(ambiguous)?;
                let row = rows.get(&peer.path_key(path));
                let settled = match (&observed.state, row) {
                    (State::Initial, None) => {
                        let parent = dir.directory_identity()?;
                        peer.upload_new
                            && observed
                                .baseline_file
                                .as_ref()
                                .is_some_and(|baseline| baseline.unchanged(parent, id))
                    }
                    (State::Done, Some(row)) => {
                        row.status == EntryStatus::Synchronized
                            && row.file_size == fingerprint.size
                            && row.last_write_time_utc == fingerprint.modified
                    }
                    _ => false,
                };
                if !settled
                    || fingerprint != observed.fingerprint
                    || id == target.removed_id
                    || !id.same_volume(target.removed_id)
                    || !file.is_current_single_link()?
                {
                    return Err(ambiguous());
                }
                if fingerprint.size == target.row.file_size {
                    inventory.needs_original = true;
                    inventory.comparison_bytes = inventory
                        .comparison_bytes
                        .checked_add(fingerprint.size)
                        .ok_or_else(ambiguous)?;
                    if let Some((expected, budget)) = compare.as_mut() {
                        **budget = budget.checked_sub(fingerprint.size).ok_or_else(ambiguous)?;
                        let mut digest = repairs::MediaDigest::default();
                        let count = io::copy(&mut (&mut file).take(fingerprint.size), &mut digest)?;
                        if count != fingerprint.size || digest.finish() == *expected {
                            return Err(ambiguous());
                        }
                    }
                }
                if stamp != file.change_stamp()?
                    || fingerprint != Fingerprint::read(&file)?
                    || !file.is_current_single_link()?
                    || !peer.parent(path)?.same_directory(dir)?
                {
                    return Err(ambiguous());
                }
                inventory.files.insert(
                    (dir.directory_identity()?.to_bytes(), name.into()),
                    ObjectStamp {
                        identity: id.to_bytes(),
                        change: stamp,
                    },
                );
                Ok(())
            })?;
            if !peer.check_root(held)? {
                return Err(ambiguous());
            }
        }
        Ok(inventory)
    }
}

struct Walk<'a> {
    volume: FileIdentity,
    directories: &'a mut HashSet<[u8; 24]>,
    remaining: &'a mut usize,
}

impl Walk<'_> {
    fn visit(
        &mut self,
        source: &Source,
        dir: &Directory,
        relative: &Path,
        file: &mut impl FnMut(&Directory, &OsStr, &Path) -> io::Result<()>,
    ) -> io::Result<()> {
        *self.remaining = self.remaining.checked_sub(1).ok_or_else(ambiguous)?;
        let id = dir.directory_identity()?;
        if relative.components().count() > 128
            || !self.volume.same_volume(id)
            || !self.directories.insert(id.to_bytes())
        {
            return Err(ambiguous());
        }
        for entry in dir.entries_with_budget(self.remaining)? {
            let path = relative.join(&entry.name);
            if entry.name.to_str().is_none() {
                return Err(ambiguous());
            }
            match entry.kind {
                EntryKind::Directory
                    if source.recursive && source.filter.may_contain_files(&path) =>
                {
                    let child = dir.open_directory(&entry.name)?;
                    self.visit(source, &child, &path, file)?;
                    if !dir.open_directory(&entry.name)?.same_directory(&child)? {
                        return Err(ambiguous());
                    }
                }
                EntryKind::File if source.filter.file(&path) => file(dir, &entry.name, &path)?,
                EntryKind::Other => return Err(ambiguous()),
                _ => {}
            }
        }
        Ok(())
    }
}
