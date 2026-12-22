//! Preserve observed uploadNew work through a normal Stop without waiting for the network.
//! Digests select candidates from a fresh, filtered inventory. They never open a media path.
use super::{InventoryFile, InventoryLimit, ScanReport, Source, UploadWorker};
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
// A busy mapping lookup cannot establish that no previous upload exists.
// Resolve this companion before issuing the next request for the edit.
pub(super) const UNRESOLVED: Token = [0; 32];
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

// Keep the ordinary version token readable by older workers. A companion
// record follows the same scope through filter reordering. Its path digest
// starts from a NUL-prefixed input, which cannot name a media file.
fn prior_key(key: &Key) -> Key {
    let mut prior = *key;
    prior[56..].copy_from_slice(
        &Sha256::new()
            .chain_update(b"\0prior-upload")
            .chain_update(&key[56..])
            .finalize(),
    );
    prior
}

pub(super) fn transfer(row: &ifw_persistence::SyncEntry) -> Token {
    Sha256::new()
        .chain_update(row.rowid.to_le_bytes())
        .chain_update(row.last_synchronized_at_utc.ticks().to_le_bytes())
        .chain_update(row.last_write_time_utc.ticks().to_le_bytes())
        .chain_update(row.file_size.to_le_bytes())
        .chain_update(row.asset_id.as_deref().unwrap_or_default())
        .finalize()
        .into()
}

// Index the transfers superseded during this inventory, including edits
// still waiting for stability or retry. A second source can otherwise
// change just the album, advancing the timestamp of the old transfer.
// SQLite can retain a previous spelling of the name on Windows.
#[derive(Default)]
pub(super) struct Edits {
    transfers: HashSet<Token>,
    unresolved: HashSet<std::path::PathBuf>,
    unavailable: HashSet<[u8; 56]>,
}

impl Edits {
    // An incomplete inventory never reaches track() for every saved edit.
    // Match its journal companions by root identity and relative path digest,
    // independently of the overlapping source's policy. These keys can only
    // delay an operation. They cannot select or open a file.
    pub(super) fn protect_incomplete(&mut self, journal: &Journal, scope: &Token) {
        let mut low = [0; 88];
        low[..32].copy_from_slice(scope);
        let mut high = low;
        high[32..].fill(255);
        for (key, _) in journal.entries.range(low..=high) {
            if let Some(prior) = journal.superseded(key) {
                if prior == UNRESOLVED {
                    self.unavailable.insert(key[32..].try_into().unwrap());
                } else {
                    self.transfers.insert(prior);
                }
            }
        }
    }

    pub(super) fn unavailable(&self, source: &Source, relative: &Path) -> io::Result<bool> {
        if self.unavailable.is_empty() {
            return Ok(false);
        }
        let Some(root) = &source.root else {
            // A peer without a handle cannot contribute a shared row.
            return Ok(false);
        };
        let current = key(&source.resume_scope, root.directory_identity()?, relative);
        Ok(self.unavailable.contains(&current[32..]))
    }

    pub(super) fn track(&mut self, source: &Source, relative: &Path, prior: Token) {
        if prior == UNRESOLVED {
            self.unresolved.insert(source.destination_key(relative));
        } else {
            self.transfers.insert(prior);
        }
    }

    pub(super) fn is_empty(&self) -> bool {
        self.transfers.is_empty() && self.unresolved.is_empty() && self.unavailable.is_empty()
    }

    pub(super) fn unresolved(&self, source: &Source, relative: &Path) -> bool {
        !self.unresolved.is_empty() && self.unresolved.contains(&source.destination_key(relative))
    }

    pub(super) fn protects(&self, row: &ifw_persistence::SyncEntry) -> bool {
        !self.transfers.is_empty() && self.transfers.contains(&transfer(row))
    }
}

fn corrupt() -> io::Error {
    io::Error::new(
        io::ErrorKind::InvalidData,
        "the private synchronization journal is damaged; original files were retained",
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

/// Profile/account scope, approved input digest and approved output digest.
/// An all-zero digest denotes an absent journal. Every existing digest includes its generation.
pub type JournalTransition = [Token; 3];

/// Authority for reading a queue during ordinary Save or interrupted Save recovery.
#[derive(Clone, Copy)]
pub enum PendingApproval<'a> {
    Prepare,
    Published(&'a [JournalTransition]),
    /// Settings v1 supplied no journal proof. Project only the old active raw sources.
    Legacy,
}

/// Journal transitions owned by the current profile writer.
pub struct PendingUploadEdit {
    journals: Vec<Journal>,
    transitions: Vec<JournalTransition>,
}

impl PendingUploadEdit {
    /// Include these exact transitions in the authenticated settings receipt.
    pub fn transitions(&self) -> &[JournalTransition] {
        &self.transitions
    }

    /// The caller has witnessed the active replacement. Flush even a generation
    /// already visible after an interrupted rename, before retiring its receipt.
    pub fn commit(self) -> io::Result<()> {
        for (mut journal, [_, _, after]) in self.journals.into_iter().zip(self.transitions) {
            journal.verify_slots()?;
            journal.save()?;
            #[cfg(unix)]
            journal.directory.sync_entries()?;
            #[cfg(windows)]
            journal.directory.sync_local_ntfs_at(&journal.path)?;
            journal.verify_slots()?;
            if journal.digest() != after {
                return Err(unapproved());
            }
        }
        Ok(())
    }
}

fn unapproved() -> io::Error {
    io::Error::other("pending upload journal does not match the confirmed settings change")
}

type Policies = HashMap<Token, Token>;
type Entries = BTreeMap<Key, Token>;

fn runtime_policies(doc: DecodedConfig, base: &Path) -> io::Result<Policies> {
    let runtime = doc
        .into_editable()
        .map_err(io::Error::other)?
        .runtime_settings(base)
        .map_err(io::Error::other)?;
    source_policies(&runtime)
}

/// Use only the previous account's active raw source identities as input to a
/// new transition. Once published, recovery admits either of the two sealed
/// generations for each account independently.
pub fn prepare_saved_uploads(
    directory: Directory,
    path: &Path,
    profile_id: &Token,
    config_base: &Path,
    old: DecodedConfig,
    new: DecodedConfig,
    approval: PendingApproval<'_>,
) -> io::Result<Option<PendingUploadEdit>> {
    let previous = old.sync_account_scope().ok();
    let next = new.sync_account_scope().ok();
    let changed_account = previous != next;
    let accounts = if changed_account {
        [previous, next]
    } else if old.settings().watch.sources != new.settings().watch.sources {
        [previous, None]
    } else {
        [None, None]
    };
    let accounts: Vec<_> = accounts.into_iter().flatten().collect();
    if let PendingApproval::Published(expected) = approval
        && expected.len() != accounts.len()
    {
        return Err(unapproved());
    }
    let mut journals = Vec::new();
    for account in accounts {
        journals.push(Journal::open(
            directory.clone(),
            path,
            profile_id,
            &account,
        )?);
    }
    if journals.is_empty() {
        return Ok(None);
    }
    // A verified, already published result does not need to resolve the old paths
    // again. With no captured rows, Save may also correct an invalid former path.
    let first = &journals[0];
    let published = matches!(approval, PendingApproval::Published(expected)
        if expected[0][0] == first.scope && expected[0][2] == first.digest());
    let policies = if !changed_account && !published && !first.entries.is_empty() {
        Some((
            runtime_policies(old, config_base)?,
            runtime_policies(new, config_base)?,
        ))
    } else {
        None
    };
    let mut transitions = Vec::new();
    for (index, journal) in journals.iter_mut().enumerate() {
        let before = journal.digest();
        let expected = match approval {
            PendingApproval::Published(expected) => {
                let [scope, input, output] = expected[index];
                if scope != journal.scope || (before != input && before != output) {
                    return Err(unapproved());
                }
                if before == output {
                    transitions.push(expected[index]);
                    continue;
                }
                Some(output)
            }
            _ => None,
        };
        if let Some((old, new)) = &policies {
            journal.reassign(old, new)?;
        } else if changed_account {
            journal.retain_sources(&HashSet::new());
        }
        let after = journal.projected_digest()?;
        if expected.is_some_and(|approved| approved != after) {
            return Err(unapproved());
        }
        transitions.push([journal.scope, before, after]);
    }
    Ok(Some(PendingUploadEdit {
        journals,
        transitions,
    }))
}

impl UploadWorker {
    /// Check the persisted queue for this active account and its admitted uploadNew sources.
    /// The caller holds the profile writer and has completed its final inventory.
    pub fn has_pending_uploads(&self) -> io::Result<bool> {
        let journal = self
            .pending_uploads
            .as_ref()
            .ok_or_else(|| io::Error::other("pending upload journal was not opened"))?;
        journal.verify_slots()?;
        Ok(!journal.entries.is_empty())
    }

    /// Observe uploadNew arrivals once more before releasing the profile writer.
    /// This operation cannot contact Immich or change media or database mappings.
    pub fn preserve_uploads_on_stop(&mut self) -> io::Result<()> {
        let Some(journal) = &mut self.pending_uploads else {
            return Err(io::Error::other("pending upload journal was not opened"));
        };
        let mut report = ScanReport::default();
        for source in self.sources.iter_mut().filter(|s| s.upload_new) {
            if let Err(error) = source.capture_stopping_uploads(&self.storage, journal, &mut report)
            {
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
    pub(super) fn observe_upload(
        &self,
        storage: &super::StorageHandle,
        journal: &mut Journal,
        relative: &Path,
        key: Key,
        current: Token,
        report: &mut ScanReport,
    ) -> io::Result<()> {
        // A live edit can also arrive between attempts, including after the
        // final refusal. An unchanged token might already have committed.
        if journal
            .entries
            .get(&key)
            .is_some_and(|saved| *saved != current)
        {
            self.record_edit(storage, journal, relative, key, current, report)
        } else {
            journal.remember(key, current)
        }
    }

    pub(super) fn record_edit(
        &self,
        storage: &super::StorageHandle,
        journal: &mut Journal,
        relative: &Path,
        key: Key,
        current: Token,
        report: &mut ScanReport,
    ) -> io::Result<()> {
        let name = relative
            .to_str()
            .ok_or_else(|| io::Error::other("invalid relative media path"))?;
        let file = self
            .mapping()?
            .clone()
            .file(name)
            .map_err(io::Error::other)?;
        let row = match super::committed(storage.try_get_mapping(file, super::READ_ONE)) {
            Ok(row) => row,
            Err(error) => {
                // Finish admitting the observed edit even if the lookup
                // failed. Its new stamp must not leave the old attempt
                // exhausted in memory while the watcher keeps running.
                journal.remember_edit(key, current, Some(UNRESOLVED))?;
                report.error(&self.path.join(relative), &error.to_string());
                return Ok(());
            }
        };
        journal.remember_edit(key, current, row.as_ref().map(transfer))
    }

    fn capture_stopping_uploads(
        &mut self,
        storage: &super::StorageHandle,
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
        if let Err(error) = self.inventory(
            &root,
            Path::new(""),
            0,
            // Stop is already requested. Finish looking for late arrivals before saving the journal.
            &InventoryLimit::FinalUploadNew,
            &mut |path, file| {
                inventory.insert(path, file);
            },
            report,
        ) {
            report.error(&self.path, &error.to_string());
        }
        let mut admissions = Vec::new();
        for (relative, file) in inventory {
            let key = key(&self.resume_scope, root_id, &relative);
            match self.stopping_stamp(&root, &relative, file, journal.entries.contains_key(&key)) {
                Ok(Some(stamp)) => admissions.push((relative, key, stamp)),
                Ok(None) => {}
                Err(error) => report.error(&self.path.join(relative), &error.to_string()),
            }
        }
        if !self.check_root(&root)? {
            return Err(io::Error::other(
                "configured watch root changed during final inventory",
            ));
        }
        for (relative, key, stamp) in admissions {
            if let Err(error) = self.observe_upload(storage, journal, &relative, key, stamp, report)
            {
                report.error(&self.path.join(relative), &error.to_string());
            }
        }
        Ok(())
    }

    fn stopping_stamp(
        &self,
        root: &Directory,
        relative: &Path,
        observed: io::Result<InventoryFile>,
        journaled: bool,
    ) -> io::Result<Option<Token>> {
        if self
            .unreadable
            .get(relative)
            .is_some_and(|wait| wait.baseline_only)
        {
            return observed.map(|_| None);
        }
        if let Some(previous) = self.files.get(relative)
            && !previous.pending_upload(journaled)
        {
            let observed = observed?;
            let rebound_edit = previous.baseline_file.as_ref().is_some_and(|mark| {
                mark.needs_rebind(observed.parent, observed.identity)
                    && self
                        .baseline_changes
                        .rebind(relative, observed.parent, observed.identity, mark)
                        .was_modified(observed.parent, observed.identity)
            });
            if !rebound_edit && !observed.differs_from(previous) {
                return Ok(None);
            }
            // Bind a change to the same still-named version whose metadata distinguishes
            // it from the baseline. A concurrent replacement must earn its own observation.
            let name = relative
                .file_name()
                .ok_or_else(|| io::Error::other("invalid upload filename"))?;
            let parent = self.parent(relative)?;
            let file = parent.open_file(name)?;
            let change = file.change_stamp()?;
            if InventoryFile::read(&file, parent.directory_identity()?)? != observed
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
        // A newly arrived or already pending file can be busy. Its non-mutating identity
        // observation is sufficient for the normal, independent check after restart.
        self.pending_stamp(root, relative).map(Some)
    }
}

pub(super) struct Journal {
    magic: &'static [u8; 8],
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
        Self::open_named(directory, path, profile, account, "upload-new", MAGIC)
    }

    pub(super) fn open_memberships(
        directory: Directory,
        path: &Path,
        profile: &[u8; 32],
        account: &str,
    ) -> io::Result<Self> {
        Self::open_named(
            directory,
            path,
            profile,
            account,
            "album-members",
            b"IFWMEM01",
        )
    }

    pub(super) fn open_removals(
        directory: Directory,
        path: &Path,
        profile: &Token,
        account: &str,
    ) -> io::Result<Self> {
        Self::open_named(
            directory,
            path,
            profile,
            account,
            "album-removals",
            b"IFWREM01",
        )
    }

    pub(super) fn recovery_generation(&self, key: &Key) -> Token {
        Sha256::new()
            .chain_update(self.scope)
            .chain_update(key)
            .finalize()
            .into()
    }

    pub(super) fn open_named(
        directory: Directory,
        path: &Path,
        profile: &[u8; 32],
        account: &str,
        prefix: &str,
        magic: &'static [u8; 8],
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
            magic,
            scope,
            names: [
                format!("{prefix}-{tag}-0.pending"),
                format!("{prefix}-{tag}-1.pending"),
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
                journal.entries = Self::decode_entries(&payload)?;
            }
        }
        Ok(journal)
    }

    fn decode_entries(payload: &[u8]) -> io::Result<Entries> {
        let mut entries = BTreeMap::new();
        for row in payload[HEADER..].as_chunks::<ROW>().0 {
            if entries
                .insert(row[..88].try_into().unwrap(), row[88..].try_into().unwrap())
                .is_some()
            {
                return Err(corrupt());
            }
        }
        Ok(entries)
    }

    fn digest(&self) -> Token {
        self.slots[(self.generation % 2) as usize].unwrap_or([0; 32])
    }

    fn verify_slots(&self) -> io::Result<()> {
        for (slot, expected) in self.slots.iter().enumerate() {
            let present = self
                .directory
                .entry_present(OsStr::new(&self.names[slot]))?;
            if present != expected.is_some() || (present && Some(self.read(slot)?.2) != *expected) {
                return Err(unapproved());
            }
        }
        Ok(())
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
        if payload.len() != len || &payload[..8] != self.magic || payload[8..40] != self.scope {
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

    pub(super) fn retain_memberships(&mut self, source: &Token, current: &HashSet<Key>) {
        let mut start = [0; 88];
        let mut end = [u8::MAX; 88];
        start[..32].copy_from_slice(source);
        end[..32].copy_from_slice(source);
        let obsolete: Vec<_> = self
            .entries
            .range(start..=end)
            .filter_map(|(key, _)| (!current.contains(key)).then_some(*key))
            .collect();
        for key in obsolete {
            self.forget(&key);
        }
    }

    fn reassign(&mut self, old: &Policies, new: &Policies) -> io::Result<()> {
        let mut by_policy = HashMap::<Token, Token>::new();
        for (&scope, &policy) in new {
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

        let projected = Self::project(&self.entries, &targets)?;
        self.dirty = projected != self.entries;
        self.entries = projected;
        Ok(())
    }

    fn project(entries: &Entries, targets: &HashMap<Token, Token>) -> io::Result<Entries> {
        let mut projected = Entries::new();
        for (key, &stamp) in entries {
            let scope: &Token = (&key[..32]).try_into().unwrap();
            let Some(target) = targets.get(scope) else {
                continue;
            };
            let mut next = *key;
            next[..32].copy_from_slice(target);
            if projected
                .insert(next, stamp)
                .is_some_and(|existing| existing != stamp)
            {
                return Err(io::Error::other(
                    "conflicting pending uploads for the same file after a settings change",
                ));
            }
        }
        Ok(projected)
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
            let current = key(scope, root, path);
            if unseen.remove(&current) {
                unseen.remove(&prior_key(&current));
            }
        }
        for removed in unseen {
            self.forget(&removed);
        }
    }

    pub(super) fn superseded(&self, key: &Key) -> Option<Token> {
        self.entries.get(&prior_key(key)).copied()
    }

    pub(super) fn forget_upload(&mut self, key: &Key) {
        self.forget(key);
        self.forget(&prior_key(key));
    }

    pub(super) fn remember_edit(
        &mut self,
        key: Key,
        current: Token,
        prior: Option<Token>,
    ) -> io::Result<()> {
        if let Some(previous) = prior {
            self.remember(prior_key(&key), previous)?;
        } else {
            self.forget(&prior_key(&key));
        }
        self.remember(key, current)
    }

    pub(super) fn remember(&mut self, key: Key, value: Token) -> io::Result<()> {
        if self.entries.len() >= LIMIT && !self.entries.contains_key(&key) {
            return Err(io::Error::other("private synchronization journal is full"));
        }
        self.dirty |= self.entries.insert(key, value) != Some(value);
        Ok(())
    }

    pub(super) fn forget(&mut self, key: &Key) {
        self.dirty |= self.entries.remove(key).is_some();
    }

    fn payload(&self, generation: u64) -> Vec<u8> {
        let mut payload = Vec::with_capacity(HEADER + self.entries.len() * ROW);
        payload.extend_from_slice(self.magic);
        payload.extend_from_slice(&self.scope);
        payload.extend_from_slice(&generation.to_be_bytes());
        for (key, value) in &self.entries {
            payload.extend_from_slice(key);
            payload.extend_from_slice(value);
        }
        payload
    }

    fn projected_digest(&self) -> io::Result<Token> {
        if !self.dirty {
            return Ok(self.digest());
        }
        let next = self.generation.checked_add(1).ok_or_else(corrupt)?;
        Ok(Sha256::digest(self.payload(next)).into())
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
        let payload = self.payload(next);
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
