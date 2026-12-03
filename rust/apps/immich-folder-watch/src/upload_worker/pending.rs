//! Preserve observed uploadNew work through a normal Stop without waiting for the network.
//! Digests select candidates from a fresh, filtered inventory. They never open a media path.
use super::{Fingerprint, SCAN_LIMIT, ScanReport, Source, State, UploadWorker};
use ifw_persistence::config_yaml::{DecodedConfig, RuntimeConfig};
use safe_fs::{Directory, FileIdentity, VerifiedFile};
use sha2::{Digest, Sha256};
use std::{
    collections::{BTreeMap, HashMap, HashSet},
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

// Keep the journal's original source digest, including its serialization order, so
// older workers can read it. Compare a second digest only while applying a saved edit.
fn source_policies(config: &RuntimeConfig) -> io::Result<HashMap<Token, Token>> {
    let mut policies = HashMap::new();
    for source in &config.settings().watch.sources {
        if source.sync_mode() != "uploadNew" {
            continue;
        }
        let scope = Sha256::digest(serde_json::to_vec(source)?).into();
        let mut policy = serde_json::to_value(source)?;
        for (field, values) in [
            ("extensions", source.extensions()),
            ("excludeDirectories", source.exclude_directories()),
            ("excludeFileNames", source.exclude_file_names()),
        ] {
            let mut sorted = values.to_vec();
            sorted.sort_unstable();
            policy[field] = sorted.into();
        }
        policies.insert(scope, Sha256::digest(serde_json::to_vec(&policy)?).into());
    }
    Ok(policies)
}

/// A checked change to an existing profile's upload queue, held under its writer.
pub struct PendingUploadEdit(Journal);

impl PendingUploadEdit {
    /// Publish after the settings replacement. A recovery retry might already see
    /// the new generation after an interrupted flush of the profile directory.
    pub fn commit(mut self) -> io::Result<()> {
        self.0.save()?;
        #[cfg(unix)]
        self.0.directory.sync_entries()?;
        #[cfg(windows)]
        self.0.directory.sync_local_ntfs_at(&self.0.path)?;
        Ok(())
    }
}

/// Check both verified settings generations under the profile writer. Only receipts
/// from the same account, root and upload policy can follow a reordered filter list.
pub fn prepare_saved_uploads(
    directory: Directory,
    path: &Path,
    profile_id: &Token,
    config_base: &Path,
    old: DecodedConfig,
    new: DecodedConfig,
) -> io::Result<Option<PendingUploadEdit>> {
    let Ok(account) = old.sync_account_scope() else {
        return Ok(None);
    };
    let same_account = new.sync_account_scope().as_ref() == Ok(&account);
    if same_account && old.settings().watch.sources == new.settings().watch.sources {
        return Ok(None);
    }
    let mut journal = Journal::open(directory, path, profile_id, &account)?;
    if journal.generation == 0 {
        return Ok(None);
    }
    if same_account && !journal.entries.is_empty() {
        let runtime = |doc: DecodedConfig| {
            doc.into_editable()
                .map_err(io::Error::other)?
                .runtime_settings(config_base)
                .map_err(io::Error::other)
        };
        journal.reassign(
            &source_policies(&runtime(old)?)?,
            &source_policies(&runtime(new)?)?,
        )?;
    } else {
        journal.retain_sources(&HashSet::new());
    }
    Ok(Some(PendingUploadEdit(journal)))
}

impl UploadWorker {
    /// Observe uploadNew arrivals once more before releasing the profile writer.
    /// This operation cannot contact Immich or change media or database mappings.
    pub fn preserve_uploads_on_stop(&mut self) -> io::Result<()> {
        let Some(journal) = &mut self.pending_uploads else {
            return Err(io::Error::other("pending upload journal was not opened"));
        };
        let mut report = ScanReport::default();
        for source in self.sources.iter_mut().filter(|s| s.upload_new) {
            if let Err(error) = source.capture_stopping_uploads(journal, &mut report) {
                report.error(&source.path, &error.to_string());
            }
        }
        journal.save()?;
        if let Some(first) = report.errors.first() {
            return Err(io::Error::other(format!(
                "Could not preserve all pending uploads before stopping ({} errors): {first}",
                report.failed
            )));
        }
        Ok(())
    }
}

impl Source {
    fn capture_stopping_uploads(
        &mut self,
        journal: &mut Journal,
        report: &mut ScanReport,
    ) -> io::Result<()> {
        let root = self.held_root()?;
        if !self.baseline {
            return Err(io::Error::other(
                "no completed local inventory to distinguish new files",
            ));
        }
        let root_id = root.directory_identity()?;
        let mut inventory = HashMap::new();
        let mut remaining = SCAN_LIMIT;
        if let Err(error) = self.inventory(
            &root,
            Path::new(""),
            0,
            &mut remaining,
            &mut inventory,
            report,
        ) {
            report.error(&self.path, &error.to_string());
        }
        let mut admissions = Vec::new();
        for (relative, fingerprint) in inventory {
            match self.stopping_stamp(&root, &relative, fingerprint) {
                Ok(Some(stamp)) => {
                    admissions.push((key(&self.resume_scope, root_id, &relative), stamp))
                }
                Ok(None) => {}
                Err(error) => report.error(&self.path.join(relative), &error.to_string()),
            }
        }
        if !self.check_root(&root)? {
            return Err(io::Error::other(
                "configured watch root changed during final inventory",
            ));
        }
        for (key, stamp) in admissions {
            journal.remember(key, stamp)?;
        }
        Ok(())
    }

    fn stopping_stamp(
        &self,
        root: &Directory,
        relative: &Path,
        fingerprint: io::Result<Fingerprint>,
    ) -> io::Result<Option<Token>> {
        if self
            .unreadable
            .get(relative)
            .is_some_and(|wait| wait.baseline_only)
        {
            return fingerprint.map(|_| None);
        }
        if let Some(previous) = self.files.get(relative) {
            let waiting = !previous.from_previous_session
                && matches!(
                    previous.state,
                    State::Waiting {
                        baseline_only: false,
                        ..
                    }
                );
            if !waiting {
                let fingerprint = fingerprint?;
                if previous.fingerprint == fingerprint {
                    return Ok(None);
                }
                // Bind a change to the same still-named version whose metadata distinguishes
                // it from the baseline. A concurrent replacement must earn its own observation.
                let name = relative
                    .file_name()
                    .ok_or_else(|| io::Error::other("invalid upload filename"))?;
                let file = self.parent(relative)?.open_file(name)?;
                let change = file.change_stamp()?;
                if Fingerprint::read(&file)? != fingerprint
                    || file.change_stamp()? != change
                    || !file.is_current_entry()?
                {
                    return Err(io::Error::other("file changed during final inventory"));
                }
                return Ok(Some(stamp(
                    root.directory_identity()?,
                    file.identity(),
                    change,
                )));
            }
        }
        // A newly arrived or already pending file can be busy. Its non-mutating identity
        // observation is sufficient for the normal, independent check after restart.
        self.pending_stamp(root, relative).map(Some)
    }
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

    fn reassign(
        &mut self,
        old: &HashMap<Token, Token>,
        new: &HashMap<Token, Token>,
    ) -> io::Result<()> {
        let mut by_policy = HashMap::<Token, Token>::new();
        for (&scope, &policy) in new {
            // Equivalent duplicate sources can share one receipt. Prefer an
            // exact surviving scope below, otherwise pick a stable destination.
            let best = by_policy.entry(policy).or_insert(scope);
            *best = (*best).min(scope);
        }
        let targets: HashMap<_, _> = old
            .iter()
            .filter_map(|(&scope, policy)| {
                let target = if new.contains_key(&scope) {
                    scope
                } else {
                    *by_policy.get(policy)?
                };
                Some((scope, target))
            })
            .collect();
        let retained: HashSet<_> = targets.values().copied().collect();
        let mut moved = Vec::new();
        let size = self.entries.len();
        self.entries.retain(|key, stamp| {
            let scope: &Token = (&key[..32]).try_into().unwrap();
            if let Some(target) = targets.get(scope)
                && target != scope
            {
                let mut next = *key;
                next[..32].copy_from_slice(target);
                moved.push((next, *stamp));
                return false;
            }
            // Includes receipts already moved before a settings-recovery retry.
            retained.contains(scope)
        });
        self.dirty |= size != self.entries.len();
        for (key, stamp) in moved {
            if self
                .entries
                .get(&key)
                .is_some_and(|existing| *existing != stamp)
            {
                return Err(io::Error::other(
                    "conflicting pending uploads for the same file after a settings change",
                ));
            }
            self.remember(key, stamp)?;
        }
        Ok(())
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
