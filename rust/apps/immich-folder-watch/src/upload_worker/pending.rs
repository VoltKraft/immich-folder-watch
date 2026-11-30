//! Preserve observed uploadNew work through a normal Stop without waiting for the network.
//! Digests select candidates from a fresh, filtered inventory. They never open a media path.
use safe_fs::{Directory, FileIdentity, VerifiedFile};
use sha2::{Digest, Sha256};
use std::{
    collections::{BTreeMap, HashSet},
    ffi::OsStr,
    io::{self, Read, Write},
    path::Path,
};

pub(super) type Token = [u8; 32];
pub(super) type Key = [u8; 88];
const ROW: usize = 88 + 32;
const MAGIC: &[u8; 8] = b"IFWNEW01";
const HEADER: usize = 8 + 32 + 8;
const LIMIT: usize = 1 << 20;

pub(super) fn key(scope: &Token, root: FileIdentity, relative: &Path) -> Key {
    let mut result = [0; 88];
    result[..32].copy_from_slice(scope);
    result[32..56].copy_from_slice(&root.to_bytes());
    result[56..].copy_from_slice(&Sha256::digest(relative.as_os_str().as_encoded_bytes()));
    result
}

pub(super) fn stamp(root: FileIdentity, file: FileIdentity, changed: [u8; 16]) -> Token {
    Sha256::new()
        .chain_update(root.to_bytes())
        .chain_update(file.to_bytes())
        .chain_update(changed)
        .finalize()
        .into()
}

fn corrupt() -> io::Error {
    io::Error::new(
        io::ErrorKind::InvalidData,
        "the pending upload journal is damaged; original files were retained",
    )
}

pub(super) struct Journal {
    scope: Token,
    names: [String; 2],
    directory: Directory,
    #[cfg(windows)]
    path: std::path::PathBuf,
    generation: u64,
    slots: [Option<Token>; 2],
    pub(super) entries: BTreeMap<Key, Token>,
    dirty: bool,
}

impl Journal {
    pub(super) fn open(
        directory: Directory,
        path: &Path,
        profile: &[u8; 32],
        account: &str,
    ) -> io::Result<Self> {
        #[cfg(unix)]
        let _ = path;
        let scope: Token = Sha256::new()
            .chain_update(profile)
            .chain_update(account)
            .finalize()
            .into();
        let tag: String = scope.iter().map(|b| format!("{b:02x}")).collect();
        let mut journal = Self {
            scope,
            names: [
                format!("upload-new-{tag}-0.pending"),
                format!("upload-new-{tag}-1.pending"),
            ],
            directory,
            #[cfg(windows)]
            path: path.to_owned(),
            generation: 0,
            slots: [None; 2],
            entries: BTreeMap::new(),
            dirty: false,
        };
        for slot in 0..2 {
            let name = OsStr::new(&journal.names[slot]);
            if !journal.directory.entry_present(name)? {
                continue;
            }
            let (file, payload, digest) = journal.read(slot)?;
            drop(file);
            let generation = u64::from_be_bytes(payload[40..48].try_into().unwrap());
            if generation == 0 || (generation % 2) as usize != slot {
                return Err(corrupt());
            }
            journal.slots[slot] = Some(digest);
            if generation > journal.generation {
                journal.generation = generation;
                journal.entries.clear();
                for row in payload[HEADER..].as_chunks::<ROW>().0 {
                    if journal
                        .entries
                        .insert(row[..88].try_into().unwrap(), row[88..].try_into().unwrap())
                        .is_some()
                    {
                        return Err(corrupt());
                    }
                }
            }
        }
        Ok(journal)
    }

    fn read(&self, slot: usize) -> io::Result<(VerifiedFile, Vec<u8>, Token)> {
        let mut file = self
            .directory
            .open_single_link_file(OsStr::new(&self.names[slot]))?;
        let len = usize::try_from(file.metadata()?.len()).map_err(|_| corrupt())?;
        if !(HEADER + 32..=HEADER + 32 + LIMIT * ROW).contains(&len)
            || !(len - HEADER - 32).is_multiple_of(ROW)
        {
            return Err(corrupt());
        }
        let mut payload = Vec::with_capacity(len);
        (&mut file).take(len as u64 + 1).read_to_end(&mut payload)?;
        if payload.len() != len || &payload[..8] != MAGIC || payload[8..40] != self.scope {
            return Err(corrupt());
        }
        let checksum = payload.split_off(len - 32);
        let digest: Token = Sha256::digest(&payload).into();
        if checksum.as_slice() != digest || !file.is_current_single_link()? {
            return Err(corrupt());
        }
        Ok((file, payload, digest))
    }

    pub(super) fn retain_sources(&mut self, sources: &HashSet<Token>) {
        let size = self.entries.len();
        self.entries
            .retain(|key, _| sources.contains(<&Token>::try_from(&key[..32]).unwrap()));
        self.dirty |= self.entries.len() != size;
    }

    pub(super) fn retain_inventory<'a>(
        &mut self,
        scope: &Token,
        root: FileIdentity,
        paths: impl Iterator<Item = &'a Path>,
    ) {
        let mut low = [0; 88];
        low[..32].copy_from_slice(scope);
        low[32..56].copy_from_slice(&root.to_bytes());
        let mut high = low;
        high[56..].fill(255);
        let mut unseen: HashSet<Key> = self
            .entries
            .range(low..=high)
            .map(|(key, _)| *key)
            .collect();
        if unseen.is_empty() {
            return;
        }
        for path in paths {
            unseen.remove(&key(scope, root, path));
        }
        for removed in unseen {
            self.forget(&removed);
        }
    }

    pub(super) fn remember(&mut self, key: Key, value: Token) -> io::Result<()> {
        if self.entries.len() >= LIMIT && !self.entries.contains_key(&key) {
            return Err(io::Error::other("pending upload journal is full"));
        }
        self.dirty |= self.entries.insert(key, value) != Some(value);
        Ok(())
    }

    pub(super) fn forget(&mut self, key: &Key) {
        self.dirty |= self.entries.remove(key).is_some();
    }

    pub(super) fn save(&mut self) -> io::Result<()> {
        if !self.dirty {
            return Ok(());
        }
        let next = self.generation.checked_add(1).ok_or_else(corrupt)?;
        let slot = (next % 2) as usize;
        let name = OsStr::new(&self.names[slot]);
        // Only retire the previously verified older slot; the last complete generation
        // stays in place throughout staging, publication and directory synchronization.
        if let Some(older) = self.slots[slot] {
            let (file, _, digest) = self.read(slot)?;
            if digest != older {
                return Err(corrupt());
            }
            file.delete_current()?;
            self.slots[slot] = None;
        }
        let mut payload = Vec::with_capacity(HEADER + self.entries.len() * ROW);
        payload.extend_from_slice(MAGIC);
        payload.extend_from_slice(&self.scope);
        payload.extend_from_slice(&next.to_be_bytes());
        for (key, value) in &self.entries {
            payload.extend_from_slice(key);
            payload.extend_from_slice(value);
        }
        let digest: Token = Sha256::digest(&payload).into();
        let mut output = self.directory.begin_download(name)?;
        output.write_all(&payload)?;
        output.write_all(&digest)?;
        output.publish().map_err(io::Error::other)?;
        #[cfg(windows)]
        self.directory.sync_local_ntfs_at(&self.path)?;
        if self.read(slot)?.2 != digest {
            return Err(corrupt());
        }
        self.slots[slot] = Some(digest);
        self.generation = next;
        self.dirty = false;
        Ok(())
    }
}
