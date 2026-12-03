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

/// Profile/account scope, approved input digest and approved output digest.
/// An all-zero digest denotes an absent journal. Every existing digest includes its generation.
pub type JournalTransition = [Token; 3];

/// Authority for reading a queue during ordinary Save or interrupted Save recovery.
#[derive(Clone, Copy)]
pub enum PendingApproval<'a> {
    Prepare,
    Published(&'a [JournalTransition]),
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
            journal.reassign(old, new, matches!(approval, PendingApproval::Legacy))?;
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

    fn reassign(&mut self, old: &Policies, new: &Policies, legacy: bool) -> io::Result<()> {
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

        // Older Save receipts did not record the journal generation. A previous
        // worker may already have published the rekey. Check the immediately
        // preceding slot and every resulting row, including its exact file stamp.
        if legacy && self.generation > 1 {
            let target_only: HashSet<_> =
                targets.values().filter(|s| !old.contains_key(*s)).collect();
            let is_target_only =
                |key: &Key| target_only.contains(<&Token>::try_from(&key[..32]).unwrap());
            let prior_slot = ((self.generation - 1) % 2) as usize;
            if self.entries.keys().any(is_target_only)
                && let Some(digest) = self.slots[prior_slot]
            {
                let (_, payload, actual) = self.read(prior_slot)?;
                if actual != digest {
                    return Err(unapproved());
                }
                let generation = u64::from_be_bytes(payload[40..48].try_into().unwrap());
                if generation == self.generation - 1 {
                    let before = Self::decode_entries(&payload)?;
                    let proven = Self::project(&before, &targets)?;
                    if proven == self.entries {
                        return Ok(());
                    }
                    if proven.iter().any(|(key, stamp)| {
                        is_target_only(key) && self.entries.get(key) == Some(stamp)
                    }) {
                        return Err(io::Error::other(
                            "ambiguous legacy pending upload history; both generations were retained",
                        ));
                    }
                }
            }
        }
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

    fn payload(&self, generation: u64) -> Vec<u8> {
        let mut payload = Vec::with_capacity(HEADER + self.entries.len() * ROW);
        payload.extend_from_slice(MAGIC);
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
