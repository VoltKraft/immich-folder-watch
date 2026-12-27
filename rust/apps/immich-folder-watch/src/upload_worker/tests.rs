use super::*;
use crate::storage_session::StartupProfile;
use ifw_persistence::{
    config_yaml::{LegacyTextProfile, decode_with_profile},
    initialization::SourceJournal,
};
use std::{
    cell::{Cell, RefCell},
    fs,
    io::{Read, Write},
    process::Command,
    sync::atomic::{AtomicU64, Ordering},
};

#[cfg(target_os = "linux")]
const SCHEMA: &str = include_str!("../../../../tests/fixtures/legacy/linux/sqlite/sensitive.sql");
#[cfg(windows)]
const SCHEMA: &str =
    include_str!("../../../../tests/fixtures/legacy/windows/sqlite/insensitive.sql");
const TEXT: LegacyTextProfile = LegacyTextProfile::IcuUnicode15_1;

fn pending_sources(orders: &[&str]) -> ifw_persistence::config_yaml::DecodedConfig {
    let mut yaml = String::from(
        "immich: {serverApiUrl: 'https://synthetic.invalid/api', apiKey: test}\nwatch:\n  sources:\n",
    );
    for order in orders {
        yaml.push_str(&format!(
            "    - path: ../media\n      syncMode: uploadNew\n      extensions: [{order}]\n"
        ));
    }
    decode_with_profile(yaml.as_bytes(), TEXT).unwrap()
}

#[test]
fn merging_pending_filter_scopes_checks_stamps_and_replays_the_same_generation() {
    let fixture = Fixture::new();
    let profile = fixture.0.join("profile");
    let id = [79; 32];
    let original = || pending_sources(&["jpg, png", "png, jpg"]);
    let replacement = || pending_sources(&["png, jpg"]);
    let account = original().sync_account_scope().unwrap();
    let directory = Directory::open_root(&profile).unwrap();
    let open = || pending::Journal::open(directory.clone(), &profile, &id, &account).unwrap();
    let prepare = |approval| {
        prepare_saved_uploads(
            directory.clone(),
            &profile,
            &id,
            &profile,
            original(),
            replacement(),
            approval,
        )
    };
    let config = original()
        .into_editable()
        .unwrap()
        .runtime_settings(&profile)
        .unwrap();
    let mut keys = Vec::new();
    for source in &config.settings().watch.sources {
        use sha2::{Digest, Sha256};
        let mut key = [6; 88];
        key[..32].copy_from_slice(&Sha256::digest(serde_json::to_vec(source).unwrap()));
        keys.push(key);
    }
    let mut journal = open();
    journal.remember(keys[0], [1; 32]).unwrap();
    journal.remember(keys[1], [2; 32]).unwrap();
    journal.save().unwrap();
    assert!(prepare(PendingApproval::Prepare).is_err());
    assert_eq!(open().entries, journal.entries);

    journal.remember(keys[0], [2; 32]).unwrap();
    journal.save().unwrap();
    let edit = prepare(PendingApproval::Prepare).unwrap().unwrap();
    let approval = edit.transitions().to_vec();
    assert_eq!(open().entries.len(), 2);
    edit.commit().unwrap();
    let generations = || {
        let mut files: Vec<_> = fs::read_dir(&profile)
            .unwrap()
            .map(Result::unwrap)
            .filter(|entry| entry.path().extension() == Some(OsStr::new("pending")))
            .map(|entry| (entry.file_name(), fs::read(entry.path()).unwrap()))
            .collect();
        files.sort();
        files
    };
    let saved = generations();
    assert_eq!(
        open().entries.into_iter().collect::<Vec<_>>(),
        vec![(keys[1], [2; 32])]
    );
    prepare(PendingApproval::Published(&approval))
        .unwrap()
        .unwrap()
        .commit()
        .unwrap();
    assert_eq!(generations(), saved);
}

#[test]
fn pending_settings_receipt_rejects_an_unapproved_target_key_and_replacement_generation() {
    let fixture = Fixture::new();
    let profile = fixture.0.join("profile");
    let id = [79; 32];
    let account = pending_sources(&[]).sync_account_scope().unwrap();
    let directory = Directory::open_root(&profile).unwrap();
    let open = || pending::Journal::open(directory.clone(), &profile, &id, &account).unwrap();
    let prepare = |approval| {
        prepare_saved_uploads(
            directory.clone(),
            &profile,
            &id,
            &profile,
            pending_sources(&["jpg, png"]),
            pending_sources(&["png, jpg"]),
            approval,
        )
    };
    let absent = prepare(PendingApproval::Prepare)
        .unwrap()
        .unwrap()
        .transitions()
        .to_vec();
    assert_eq!(absent[0][1..], [[0; 32]; 2]);
    let key = |order| {
        use sha2::{Digest, Sha256};
        let runtime = pending_sources(&[order])
            .into_editable()
            .unwrap()
            .runtime_settings(&profile)
            .unwrap();
        let mut key = [6; 88];
        key[..32].copy_from_slice(&Sha256::digest(
            serde_json::to_vec(&runtime.settings().watch.sources[0]).unwrap(),
        ));
        key
    };
    let old = key("jpg, png");
    let target = key("png, jpg");
    let mut stale = target;
    stale[50] = 15;
    let mut j = open();
    j.remember(old, [1; 32]).unwrap();
    j.remember(stale, [2; 32]).unwrap();
    j.save().unwrap();
    assert!(prepare(PendingApproval::Published(&absent)).is_err());
    let edit = prepare(PendingApproval::Prepare).unwrap().unwrap();
    let approved = edit.transitions().to_vec();
    assert_ne!(approved[0][1], approved[0][2]);
    let mut wrong = approved.clone();
    wrong[0][2][0] ^= 1;
    assert!(prepare(PendingApproval::Published(&wrong)).is_err());
    assert!(prepare(PendingApproval::Published(&[])).is_err());
    prepare(PendingApproval::Published(&approved))
        .unwrap()
        .unwrap()
        .commit()
        .unwrap();
    assert_eq!(
        open().entries.into_iter().collect::<Vec<_>>(),
        vec![(target, [1; 32])]
    );
    assert!(edit.commit().is_err());
    let mut replacement = open();
    replacement.remember(target, [3; 32]).unwrap();
    replacement.save().unwrap();
    assert!(prepare(PendingApproval::Published(&approved)).is_err());
    assert_eq!(open().entries, replacement.entries);

    // A v1 receipt does not identify a journal generation. Even an exact
    // projection in consecutive slots could belong to an earlier folder edit.
    replacement.forget(&target);
    replacement.remember(old, [5; 32]).unwrap();
    replacement.save().unwrap();
    replacement.forget(&old);
    replacement.remember(target, [5; 32]).unwrap();
    replacement.save().unwrap();
    let legacy = prepare(PendingApproval::Legacy).unwrap().unwrap();
    let sealed = legacy.transitions().to_vec();
    assert_ne!(sealed[0][1], sealed[0][2]);
    legacy.commit().unwrap();
    assert!(open().entries.is_empty());
    prepare(PendingApproval::Published(&sealed))
        .unwrap()
        .unwrap()
        .commit()
        .unwrap();
    assert!(open().entries.is_empty());

    // Preserve each row still under the old active source, even when the
    // journal also contains a different file keyed only to the replacement.
    let mut mixed = open();
    mixed.remember(old, [7; 32]).unwrap();
    mixed.remember(stale, [8; 32]).unwrap();
    mixed.save().unwrap();
    prepare(PendingApproval::Legacy)
        .unwrap()
        .unwrap()
        .commit()
        .unwrap();
    assert_eq!(
        open().entries.into_iter().collect::<Vec<_>>(),
        vec![(target, [7; 32])]
    );
}

#[test]
fn pending_settings_receipt_resumes_only_the_approved_account_pair_after_a_partial_commit() {
    let fixture = Fixture::new();
    let profile = fixture.0.join("profile");
    let id = [84; 32];
    let directory = Directory::open_root(&profile).unwrap();
    let account = |key| {
        decode_with_profile(
            format!("immich: {{serverApiUrl: 'https://synthetic.invalid/api', apiKey: {key}}}")
                .as_bytes(),
            TEXT,
        )
        .unwrap()
    };
    let open = |key| {
        pending::Journal::open(
            directory.clone(),
            &profile,
            &id,
            &account(key).sync_account_scope().unwrap(),
        )
        .unwrap()
    };
    let plan = |approval| {
        prepare_saved_uploads(
            directory.clone(),
            &profile,
            &id,
            &profile,
            account("old"),
            account("new"),
            approval,
        )
    };
    for key in ["old", "new"] {
        let mut j = open(key);
        j.remember([8; 88], [12; 32]).unwrap();
        j.save().unwrap();
    }
    let proof = plan(PendingApproval::Prepare)
        .unwrap()
        .unwrap()
        .transitions()
        .to_vec();
    assert_eq!(proof.len(), 2);
    assert_ne!(proof[0][0], proof[1][0]);
    let mut switched = proof.clone();
    switched.swap(0, 1);
    assert!(plan(PendingApproval::Published(&switched)).is_err());

    let mut outgoing = open("old");
    outgoing.retain_sources(&HashSet::new());
    outgoing.save().unwrap();
    assert_eq!(open("new").entries.len(), 1);
    let remaining = plan(PendingApproval::Published(&proof)).unwrap().unwrap();
    assert_eq!(remaining.transitions(), proof);
    remaining.commit().unwrap();
    assert!(open("old").entries.is_empty() && open("new").entries.is_empty());
    assert_eq!(
        plan(PendingApproval::Published(&proof))
            .unwrap()
            .unwrap()
            .transitions(),
        proof
    );
}

pub(super) struct Fixture(PathBuf);

mod expiry;

// A concurrent Linux fork can keep a just-closed writer lock alive until
// exec. Run each immediate reopen in its own process, without other tests
// spawning Python fixtures. Require the exact test to run, even on success.
fn restart_ran_in_child() -> bool {
    #[cfg(target_os = "linux")]
    {
        const CHILD: &str = "IFW_TEST_UPLOAD_RESTART_CHILD";
        let thread = std::thread::current();
        let name = thread.name().expect("named test thread");
        if let Some(expected) = std::env::var_os(CHILD) {
            assert_eq!(expected, name);
            eprintln!("{CHILD}={name}");
            return false;
        }
        let run = Command::new(std::env::current_exe().unwrap())
            .args(["--exact", name, "--nocapture"])
            .env(CHILD, name)
            .output()
            .unwrap();
        let stderr = String::from_utf8_lossy(&run.stderr);
        let marker = format!("{CHILD}={name}");
        assert!(
            run.status.success() && stderr.lines().any(|line| line == marker),
            "isolated {name} failed: {stderr}"
        );
        true
    }
    #[cfg(not(target_os = "linux"))]
    false
}

#[cfg(windows)]
#[test]
fn ordinary_and_canonical_windows_roots_compare_across_inventory_order() {
    for (ordinary, canonical) in [
        (r"C:\", r"\\?\C:\"),
        (r"C:\Kamera\Grün", r"\\?\C:\Kamera\Grün"),
        (r"\\server\photos", r"\\?\UNC\server\photos"),
        (r"\\server\photos\夏", r"\\?\UNC\server\photos\夏"),
    ] {
        let expected = Path::new(ordinary);
        assert_eq!(super::comparison_root(canonical.into()), expected);
        assert_eq!(super::comparison_root(ordinary.into()), expected);
    }
    let other = PathBuf::from(r"\\?\Volume{test}\photos");
    assert_eq!(super::comparison_root(other.clone()), other);
}

impl Fixture {
    pub(super) fn new() -> Self {
        static SEQUENCE: AtomicU64 = AtomicU64::new(0);
        #[cfg(unix)]
        let builder = {
            use std::os::unix::fs::DirBuilderExt;
            let mut builder = fs::DirBuilder::new();
            builder.mode(0o700);
            builder
        };
        #[cfg(not(unix))]
        let builder = fs::DirBuilder::new();
        let root = loop {
            let next = SEQUENCE.fetch_add(1, Ordering::Relaxed);
            let path =
                std::env::temp_dir().join(format!("ifw-worker-{}-{next}", std::process::id()));
            match builder.create(&path) {
                Ok(()) => break path,
                Err(e) if e.kind() == io::ErrorKind::AlreadyExists => continue,
                Err(e) => panic!("create private test fixture: {e}"),
            }
        };
        for path in [
            "profile",
            "media",
            "backups",
            "media/holidays",
            "media/holidays/cache",
        ] {
            builder.create(root.join(path)).unwrap();
        }
        let python = if cfg!(windows) { "python" } else { "python3" };
        assert!(
            Command::new(python)
                .args([
                    "-I",
                    "-c",
                    "import sqlite3, sys; sqlite3.connect(sys.argv[1]).executescript(sys.argv[2])"
                ])
                .arg(root.join("profile/sync-state.db"))
                .arg(SCHEMA)
                .status()
                .unwrap()
                .success()
        );
        Self(root)
    }

    pub(super) fn start(&self, mode: &str, sequence: u64) -> (UploadWorker, StorageSession) {
        let yaml = format!(
            "immich: {{serverApiUrl: 'https://synthetic.invalid/api', apiKey: synthetic-worker}}\nwatch:\n  sources:\n    - path: ../media\n      syncMode: {mode}\n      albumName: Test\n      includeSubdirectories: true\n      extensions: [jpg]\n      excludeFileNames: ['temp-?.jpg']\n      excludeDirectories: ['**/cache']\n"
        );
        self.start_config(&yaml, sequence)
    }

    pub(super) fn start_config(&self, yaml: &str, sequence: u64) -> (UploadWorker, StorageSession) {
        let profile = self.0.join("profile");
        fs::write(profile.join("config.yaml"), yaml).unwrap();
        let decoded = decode_with_profile(yaml.as_bytes(), TEXT).unwrap();
        let account = decoded.sync_account_scope().unwrap();
        let approved = decoded.original_sha256();
        let config = decoded
            .into_editable()
            .unwrap()
            .runtime_settings(&profile)
            .unwrap();
        let storage = StorageSession::start(
            StartupProfile {
                directory: &profile,
                backup_root: &self.0.join("backups"),
                journal: SourceJournal::Rollback,
                sequence,
                profile_id: [51; 32],
                approved_config_sha256: approved,
                text_profile: TEXT,
            },
            |_| {},
            || utc(SystemTime::now()).unwrap(),
        )
        .unwrap();
        let worker = UploadWorker::new(&config, &account, &storage).unwrap();
        (worker, storage)
    }

    fn write(&self, relative: &str, data: &[u8]) {
        fs::write(self.0.join("media").join(relative), data).unwrap();
    }

    fn media_source_label(&self) -> PathBuf {
        let media = self.0.join("media");
        // Windows TEMP may spell the user's directory with its 8.3 alias.
        // The worker writes the expanded configuration path to SQLite.
        #[cfg(windows)]
        let media = safe_fs::expand_legacy_config_path(&media, &media).unwrap();
        media
    }

    fn mapping(&self, worker: &UploadWorker, name: &str) -> Option<ifw_persistence::SyncEntry> {
        let media = self.media_source_label();
        let source = worker
            .sources
            .iter()
            .find(|source| source.path == media)
            .unwrap();
        let key = source.mapping().unwrap().clone().file(name).unwrap();
        committed(worker.storage.try_get_mapping(key, READ_ONE)).unwrap()
    }
}

impl Drop for Fixture {
    fn drop(&mut self) {
        fs::remove_dir_all(&self.0).unwrap();
    }
}

#[cfg(windows)]
#[test]
fn published_download_replaced_before_observation_cannot_rebind_on_retry() {
    let fixture = Fixture::new();
    let (mut worker, _storage) = fixture.start("sync", 1);
    let source = &mut worker.sources[0];
    let media = fixture.0.join("media");
    let root = Directory::open_root(&media).unwrap();
    let sync_time = utc(SystemTime::now()).unwrap();
    for i in 0..256 {
        let name = format!("{i}.jpg");
        fixture.write(&name, b"neighbor");
        let held = root.open_file(OsStr::new(&name)).unwrap();
        let fingerprint = Fingerprint::read(&held).unwrap();
        source.remember_local(
            Path::new(&name),
            &root,
            &name,
            fingerprint,
            sync_time,
            moves::LocalFile::Transferred(&held),
        );
    }
    assert_eq!(source.confirmed.len(), 256);
    let name = "last.jpg";
    let path = Path::new(name);
    fixture.write(name, b"same original");
    let ordinary = media.join(name);
    let pin = fs::File::open(&ordinary).unwrap();
    let original = pin.metadata().unwrap();
    let fingerprint = Fingerprint::from_metadata(&original).unwrap();
    let outside = fixture.0.join("moved.jpg");
    fs::rename(&ordinary, &outside).unwrap();
    fs::copy(&outside, &ordinary).unwrap();
    fs::File::options()
        .write(true)
        .open(&ordinary)
        .unwrap()
        .set_modified(original.modified().unwrap())
        .unwrap();
    let replacement = root.open_single_link_file(OsStr::new(name)).unwrap();
    assert_ne!(
        replacement.identity(),
        safe_fs::FileIdentity::from_file(&pin).unwrap()
    );
    assert_eq!(Fingerprint::read(&replacement).unwrap(), fingerprint);
    source.remember_local(
        path,
        &root,
        "asset",
        fingerprint,
        sync_time,
        moves::LocalFile::Published(pin),
    );
    source.remember_local(
        path,
        &root,
        "asset",
        fingerprint,
        sync_time,
        moves::LocalFile::Restored(replacement),
    );
    fs::remove_file(ordinary).unwrap();
    source.rename_index.release_unlinked();
    let row = ifw_persistence::SyncEntry {
        rowid: 257,
        account_scope: "account".into(),
        source_path: String::new(),
        source_key: String::new(),
        relative_path: name.into(),
        relative_path_key: name.into(),
        asset_id: Some("asset".into()),
        album_name: "Test".into(),
        file_size: fingerprint.size,
        last_write_time_utc: fingerprint.modified,
        direction: TransferDirection::Download,
        status: EntryStatus::Synchronized,
        last_synchronized_at_utc: sync_time,
        tombstone_expires_at_utc: None,
    };
    let key = source.path_key(path);
    assert!(source.rename_index.contains(&key));
    assert!(
        source
            .rename_index
            .removed_file(&key, &row, &root)
            .unwrap()
            .is_none()
    );
    assert_eq!(fs::read(outside).unwrap(), b"same original");
}

#[derive(Default)]
pub(super) struct Server {
    uploads: RefCell<Vec<Vec<u8>>>,
    placements: RefCell<Vec<String>>,
    fail_once: Cell<bool>,
    refuse_album: Cell<Option<&'static str>>,
    change_during_upload: RefCell<Option<PathBuf>>,
    missing_id: Cell<bool>,
    returned_id: Cell<Option<&'static str>>,
    on_upload: RefCell<Option<Box<dyn FnOnce()>>>,
    on_assign: RefCell<Option<Box<dyn FnOnce()>>>,
    original: RefCell<Option<Vec<u8>>>,
    original_requests: RefCell<Vec<String>>,
}

impl UploadRemote for Server {
    async fn upload(
        &self,
        held: Arc<Mutex<VerifiedFile>>,
        info: UploadInfo<'_>,
    ) -> Result<Option<String>, ifw_http::Error> {
        let mut bytes = Vec::new();
        held.lock().unwrap().read_to_end(&mut bytes).unwrap();
        assert_eq!(info.length, bytes.len() as u64);
        self.uploads.borrow_mut().push(bytes);
        if let Some(path) = self.change_during_upload.take() {
            fs::write(path, b"a changed synthetic image").unwrap();
        }
        if self.fail_once.replace(false) {
            return Err(ifw_http::Error::Status(503));
        }
        if let Some(action) = self.on_upload.take() {
            action();
        }
        Ok((!self.missing_id.get())
            .then(|| self.returned_id.get().unwrap_or("synthetic-asset").into()))
    }

    async fn assign(&self, name: &str, asset: &str) -> Result<String, ifw_http::Error> {
        assert_eq!(asset, self.returned_id.get().unwrap_or("synthetic-asset"));
        self.placements.borrow_mut().push(name.to_owned());
        if self.refuse_album.get() == Some(name) {
            return Err(ifw_http::Error::Status(503));
        }
        if let Some(action) = self.on_assign.take() {
            action();
        }
        Ok(format!("album-{name}"))
    }

    async fn active_original_digest(&self, asset: &str, expected: u64) -> Result<String, Failure> {
        self.original_requests.borrow_mut().push(asset.to_owned());
        let original = self.original.borrow();
        let bytes = original
            .as_ref()
            .ok_or_else(|| reconcile::problem("No original"))?;
        assert_eq!(expected, bytes.len() as u64);
        Ok(repairs::digest(&mut io::Cursor::new(bytes))?)
    }
}

// Advance only known debounce and retry deadlines, without racing file timestamps.
pub(super) fn advance(worker: &mut UploadWorker) {
    let now = Instant::now();
    worker.resume_batch_at = None;
    for source in &mut worker.sources {
        for observation in source.files.values_mut() {
            if let State::Waiting { due, .. } | State::CleanupPending { due, .. } =
                &mut observation.state
            {
                *due = now;
            }
        }
    }
}

fn write_upload_at(path: &Path, bytes: &[u8], seconds: u64) {
    let mut file = fs::File::create(path).unwrap();
    file.write_all(bytes).unwrap();
    file.set_modified(SystemTime::UNIX_EPOCH + Duration::from_secs(seconds))
        .unwrap();
}

#[tokio::test]
async fn cleanup_rechecks_a_replaced_parent_before_the_next_upload() {
    let fixture = Fixture::new();
    let media = fixture.0.join("media");
    let child = media.join("child");
    let old = fixture.0.join("previous");
    let replacement = media.join("child/second.jpg");
    fs::create_dir(&child).unwrap();
    write_upload_at(&media.join("first.jpg"), b"first", 1_600_000_000);
    write_upload_at(&replacement, b"prior", 1_600_000_001);
    let (mut worker, storage) = fixture.start("uploadAll", 1);
    worker.sources[0].delete_after = true;
    worker.oldest_first = true;
    worker.batch = 2;
    let server = Server::default();
    server.original.replace(Some(b"first".to_vec()));
    worker.scan_with(&server).await.unwrap();
    let moved = old.clone();
    server.on_upload.replace(Some(Box::new(move || {
        fs::rename(&child, moved).unwrap();
        fs::create_dir(&child).unwrap();
        write_upload_at(&child.join("second.jpg"), b"later", 1_600_000_001);
    })));
    advance(&mut worker);
    let first = worker.scan_with(&server).await.unwrap();
    assert_eq!((first.uploaded, first.pending, first.failed), (1, 1, 0));
    assert_eq!(fs::read(&replacement).unwrap(), b"later");
    assert_eq!(server.uploads.borrow().len(), 1);
    server.original.replace(Some(b"later".to_vec()));
    server.returned_id.set(Some("second-asset"));
    advance(&mut worker);
    let second = worker.scan_with(&server).await.unwrap();
    assert_eq!((second.uploaded, second.pending, second.failed), (1, 0, 0));
    assert_eq!(
        *server.uploads.borrow(),
        [b"first".to_vec(), b"later".to_vec()]
    );
    assert!(!replacement.exists());
    assert_eq!(fs::read(old.join("second.jpg")).unwrap(), b"prior");
    storage.shutdown().unwrap();
}

#[tokio::test]
async fn cleanup_history_counts_only_changed_bytes_toward_the_upload_batch() {
    for changed in [false, true] {
        let fixture = Fixture::new();
        let profile = fixture.0.join("profile");
        let media = fixture.0.join("media");
        let photo = media.join("retained.jpg");
        let modified = 1_600_000_000;
        write_upload_at(&photo, b"sent", modified);
        let (mut worker, storage) = fixture.start("uploadAll", 1);
        let resume = |worker: &mut UploadWorker| {
            worker
                .resume_uploads(Directory::open_root(&profile).unwrap(), &profile, &[51; 32])
                .unwrap();
        };
        resume(&mut worker);
        worker.sources[0].delete_after = true;
        let server = Server::default();
        server.original.replace(Some(b"sent".to_vec()));
        worker.scan_with(&server).await.unwrap();
        advance(&mut worker);
        let writer = fs::OpenOptions::new().write(true).open(&photo).unwrap();
        let first = worker.scan_with(&server).await.unwrap();
        assert_eq!((first.uploaded, first.failed), (1, 1));
        drop(writer);
        let row = fixture.mapping(&worker, "retained.jpg").unwrap();
        if changed {
            write_upload_at(&photo, b"edit", modified);
        }
        write_upload_at(&media.join("fresh.jpg"), b"new", modified);
        worker.sources[0].files.clear();
        worker.sources[0].delete_after = false;
        worker.batch = 2;
        worker.enable_upload_batching(Duration::from_secs(3600));
        resume(&mut worker);
        worker.scan_with(&server).await.unwrap();
        advance(&mut worker);
        let batch = worker.scan_with(&server).await.unwrap();
        assert_eq!(batch.failed, 0);
        if changed {
            assert_eq!((batch.uploaded, batch.waiting_for_upload_batch), (2, 0));
        } else {
            assert_eq!(
                (
                    batch.uploaded,
                    batch.unchanged,
                    batch.waiting_for_upload_batch
                ),
                (0, 1, 1)
            );
            let current = fixture.mapping(&worker, "retained.jpg").unwrap();
            assert_eq!(
                current.last_synchronized_at_utc,
                row.last_synchronized_at_utc
            );
        }
        assert!(photo.exists());
        storage.shutdown().unwrap();
    }
}

#[test]
fn album_rename_selection_keeps_only_matching_paths_in_the_exact_folder() {
    let fixture = Fixture::new();
    let (worker, storage) = fixture.start_config(
        "immich: {serverApiUrl: 'https://synthetic.invalid/api', apiKey: synthetic-worker}\nwatch:\n  sources:\n    - path: ../media\n      syncMode: sync\n      extensions: [jpg]\n      excludeFileNames: ['temp-?.jpg']\n      excludeDirectories: ['**/cache']\n",
        1,
    );
    let source = &worker.sources[0];
    let time = utc(SystemTime::UNIX_EPOCH).unwrap();
    let parent = Path::new("holidays");
    let keep = parent.join("one.jpg");
    for path in [
        keep.clone(),
        parent.join("old.png"),
        parent.join("temp-1.jpg"),
        parent.join("cache").join("ignored.jpg"),
        Path::new("holidays2").join("other.jpg"),
        PathBuf::from("first.jpg"),
    ] {
        let label = path.to_str().unwrap().to_owned();
        let entry = source
            .mapping()
            .unwrap()
            .validate_entry(RawEntry {
                account_scope: Some(worker.account.clone()),
                source_path: Some(fixture.media_source_label().to_str().unwrap().to_owned()),
                relative_path: Some(label.clone()),
                asset_id: Some(label),
                album_name: Some("Test".to_owned()),
                file_size: 4,
                last_write_time_utc: time,
                direction: TransferDirection::Download as i32,
                status: EntryStatus::Synchronized as i32,
                last_synchronized_at_utc: time,
                tombstone_expires_at_utc: None,
            })
            .unwrap();
        committed(storage.handle().try_upsert_mapping(entry)).unwrap();
    }
    let rows = source
        .selected_album_rows(&storage.handle(), parent)
        .unwrap();
    assert_eq!(rows.len(), 1);
    assert_eq!(
        Path::new(&rows[&source.path_key(&keep)].relative_path),
        keep
    );
    assert_eq!(
        source
            .history_subset(&storage.handle(), |_| Ok(true))
            .unwrap()
            .len(),
        6
    );
    storage.shutdown().unwrap();
}

#[test]
fn cleanup_history_bounds_abandoned_proposals_and_keeps_account_scope() {
    let fixture = Fixture::new();
    let profile = fixture.0.join("profile");
    let (worker, storage) = fixture.start("uploadAll", 1);
    let open = |account: &str| {
        cleanup::History::open(
            Directory::open_root(&profile).unwrap(),
            &profile,
            &[51; 32],
            account,
        )
        .unwrap()
    };
    let mut history = open(&worker.account);
    let mapping = worker.sources[0].mapping().unwrap();
    let time = utc(SystemTime::UNIX_EPOCH).unwrap();
    let row = |seconds| {
        mapping
            .validate_entry(RawEntry {
                account_scope: Some(worker.account.clone()),
                source_path: Some(fixture.media_source_label().to_str().unwrap().to_owned()),
                relative_path: Some("one.jpg".to_owned()),
                asset_id: Some("one".to_owned()),
                album_name: Some("Test".to_owned()),
                file_size: 4,
                last_write_time_utc: time,
                direction: TransferDirection::Upload as i32,
                status: EntryStatus::Synchronized as i32,
                last_synchronized_at_utc:
                    utc(SystemTime::UNIX_EPOCH + Duration::from_secs(seconds)).unwrap(),
                tombstone_expires_at_utc: None,
            })
            .unwrap()
    };
    let original = cleanup::prepare(&mut history, None, &row(1), [1; 32]).unwrap();
    for seconds in 2..12 {
        cleanup::prepare(
            &mut history,
            Some((original, [1; 32])),
            &row(seconds),
            [2; 32],
        )
        .unwrap();
        history = open(&worker.account);
        assert_eq!(history.observed_count(), 2);
    }
    assert_eq!(open("another-account").observed_count(), 0);
    history.forget(&original);
    history.save().unwrap();
    assert_eq!(open(&worker.account).observed_count(), 1);
    let mut history = open(&worker.account);
    history.forget_path(row(1).source_path(), "other.jpg");
    history.forget_path("other source", "one.jpg");
    assert_eq!(history.observed_count(), 1);
    storage.shutdown().unwrap();
}

#[tokio::test]
async fn moving_a_retained_upload_out_of_the_inbox_releases_its_digest() {
    let fixture = Fixture::new();
    let profile = fixture.0.join("profile");
    let photo = fixture.0.join("media/retained.jpg");
    let moved = fixture.0.join("kept.jpg");
    write_upload_at(&photo, b"sent", 1_600_000_000);
    let (mut worker, storage) = fixture.start("uploadAll", 1);
    worker
        .resume_uploads(Directory::open_root(&profile).unwrap(), &profile, &[51; 32])
        .unwrap();
    worker.sources[0].delete_after = true;
    let server = Server::default();
    server.original.replace(Some(b"sent".to_vec()));
    worker.scan_with(&server).await.unwrap();
    advance(&mut worker);
    let writer = fs::OpenOptions::new().write(true).open(&photo).unwrap();
    let first = worker.scan_with(&server).await.unwrap();
    assert_eq!((first.uploaded, first.failed), (1, 1));
    drop(writer);
    assert_eq!(worker.cleanup_history.as_ref().unwrap().observed_count(), 1);
    assert!(fixture.mapping(&worker, "retained.jpg").is_some());
    fs::rename(&photo, &moved).unwrap();
    let next = worker.scan_with(&server).await.unwrap();
    assert_eq!((next.uploaded, next.failed), (0, 0));
    assert!(fixture.mapping(&worker, "retained.jpg").is_none());
    worker
        .resume_uploads(Directory::open_root(&profile).unwrap(), &profile, &[51; 32])
        .unwrap();
    assert!(worker.cleanup_history.as_ref().unwrap().is_empty());
    assert_eq!(fs::read(moved).unwrap(), b"sent");
    storage.shutdown().unwrap();
}

#[tokio::test]
async fn drive_reassigned_during_startup_cannot_supply_the_first_upload() {
    let fixture = Fixture::new();
    fixture.write("replacement.jpg", b"replacement");
    let (mut worker, storage) = fixture.start("uploadAll", 1);
    let original = fixture.0.join("original");
    fs::create_dir(&original).unwrap();
    let path = worker.sources[0].path.clone();
    // The configured drive letter now points to the fixture's media folder.
    // Validation saw a different directory before the long initial backup.
    worker
        .remember_startup_roots(vec![(
            path.clone(),
            Directory::open_root(&original).unwrap(),
        )])
        .unwrap();
    worker
        .check_attached(
            |_| true,
            |paths| if paths.is_empty() { Ok(()) } else { Err(()) },
        )
        .unwrap();
    assert!(worker.sources[0].held_root().is_err());
    worker
        .check_attached(|_| false, |_| Ok::<_, ()>(()))
        .unwrap();
    let server = Server::default();
    for _ in 0..2 {
        let report = worker.scan_with(&server).await.unwrap();
        assert_eq!((report.uploaded, report.failed), (0, 1));
        assert!(report.errors[0].contains("configured watch root changed identity"));
        advance(&mut worker);
    }
    assert!(worker.sources[0].root.is_none());
    assert!(worker.sources[0].startup_root.is_some());
    assert!(
        worker
            .remember_startup_roots(vec![(path.clone(), Directory::open_root(&path).unwrap())])
            .is_err()
    );
    storage.shutdown().unwrap();
}

#[test]
fn drive_without_a_validated_root_cannot_be_deferred() {
    let fixture = Fixture::new();
    let (mut worker, storage) = fixture.start("uploadAll", 1);
    assert_eq!(
        worker.check_attached(
            |_| true,
            |paths| {
                assert_eq!(paths.len(), 1);
                Err("unavailable")
            }
        ),
        Err("unavailable")
    );
    assert!(worker.sources[0].held_root().is_err());
    storage.shutdown().unwrap();
}

#[tokio::test]
async fn disconnected_drive_waits_for_readmission_while_other_inbox_uploads() {
    let fixture = Fixture::new();
    let other = fixture.0.join("other");
    fs::create_dir(&other).unwrap();
    let yaml = SHARED_YAML.replace("../media/holidays", "../other");
    let (mut worker, storage) = fixture.start_config(&yaml, 1);
    let server = Server::default();
    assert_eq!(worker.scan_with(&server).await.unwrap().failed, 0);
    let first = worker.sources[0].path.clone();
    let second = worker.sources[1].path.clone();

    // Simulate the drive returning between admission and the inventory.
    // Even a readable file must wait until the entire source is checked.
    fixture.write("held.jpg", b"held");
    fs::write(other.join("ready.jpg"), b"ready").unwrap();
    for uploaded in [0, 1] {
        worker
            .check_attached(
                |path| path == first,
                |paths| {
                    if paths == [first.as_path(), second.as_path()] {
                        return Err(());
                    }
                    assert_eq!(paths, &[second.as_path()]);
                    Ok::<_, ()>(())
                },
            )
            .unwrap();
        advance(&mut worker);
        let report = worker.scan_with(&server).await.unwrap();
        assert_eq!((report.failed, report.uploaded), (1, uploaded));
    }
    assert_eq!(&*server.placements.borrow(), &["Child"]);
    assert_eq!(
        worker.check_attached(
            |_| false,
            |paths| {
                assert_eq!(paths, &[first.as_path(), second.as_path()]);
                Err("profile conflict")
            }
        ),
        Err("profile conflict")
    );
    assert!(worker.sources[0].held_root().is_err());
    worker
        .check_attached(
            |_| false,
            |paths| {
                assert_eq!(paths, &[first.as_path(), second.as_path()]);
                Ok::<_, ()>(())
            },
        )
        .unwrap();
    for uploaded in [0, 1, 0] {
        advance(&mut worker);
        let report = worker.scan_with(&server).await.unwrap();
        assert_eq!((report.failed, report.uploaded), (0, uploaded));
    }
    assert_eq!(&*server.placements.borrow(), &["Child", "Parent"]);
    storage.shutdown().unwrap();
}

#[tokio::test]
async fn watch_waits_for_real_uploads_and_keeps_the_deadline_for_a_partial_tail() {
    let fixture = Fixture::new();
    fixture.write("mapped.jpg", b"mapped");
    let (mut worker, storage) = fixture.start("uploadAll", 1);
    worker.batch = 2;
    let server = Server::default();
    worker.scan_with(&server).await.unwrap();
    advance(&mut worker);
    assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 1);

    // Reconcile the saved mapping and a fresh photo at startup. Both files
    // pass the debounce together, but only one belongs in the upload queue.
    worker.sources[0].files.clear();
    worker.enable_upload_batching(Duration::from_secs(3600));
    let media = fixture.0.join("media");
    let same_time = 1_600_000_000;
    write_upload_at(&media.join("fresh.jpg"), b"fresh", same_time);
    let startup = worker.scan_with(&server).await.unwrap();
    let deadline = startup.upload_batch_deadline.unwrap();
    advance(&mut worker);
    let short = worker.scan_with(&server).await.unwrap();
    assert_eq!(
        (
            short.uploaded,
            short.unchanged,
            short.waiting_for_upload_batch
        ),
        (0, 1, 1)
    );
    assert_eq!(short.upload_batch_deadline, Some(deadline));

    // A native wake can observe two new names before either is ready.
    write_upload_at(&media.join("second.jpg"), b"second", same_time);
    write_upload_at(&media.join("third.jpg"), b"third", same_time);
    let discovering = worker.scan_with(&server).await.unwrap();
    assert_eq!(
        (
            discovering.uploaded,
            discovering.pending,
            discovering.waiting_for_upload_batch
        ),
        (0, 3, 1)
    );
    advance(&mut worker);
    let full = worker.scan_with(&server).await.unwrap();
    assert_eq!((full.uploaded, full.pending), (2, 1));
    let tail = worker.scan_with(&server).await.unwrap();
    assert_eq!((tail.uploaded, tail.waiting_for_upload_batch), (0, 1));
    assert_eq!(tail.upload_batch_deadline, Some(deadline));
    assert_eq!(server.uploads.borrow()[1], b"fresh");

    worker.batch_window.as_mut().unwrap().deadline = Some(Instant::now());
    let last = worker.scan_with(&server).await.unwrap();
    assert_eq!((last.uploaded, last.pending), (1, 0));
    assert!(last.upload_batch_deadline.unwrap() > deadline);
    assert_eq!(server.uploads.borrow().len(), 4);
    storage.shutdown().unwrap();
}

#[tokio::test]
async fn batch_counts_one_upload_for_two_sources_sharing_the_same_mapping() {
    for expire in [false, true] {
        let fixture = Fixture::new();
        let (mut worker, storage) = fixture.start_config(
            "immich: {serverApiUrl: 'https://synthetic.invalid/api', apiKey: synthetic-worker}\nwatch:\n  sources:\n    - {path: ../media, syncMode: uploadNew, extensions: [jpg]}\n    - {path: ../media, syncMode: uploadNew, albumName: Other, extensions: [jpg]}\n",
            1,
        );
        worker.batch = 2;
        worker.enable_upload_batching(Duration::from_secs(60));
        let server = Server::default();
        let deadline = worker
            .scan_with(&server)
            .await
            .unwrap()
            .upload_batch_deadline;
        fixture.write("first.jpg", b"first");
        worker.scan_with(&server).await.unwrap();
        advance(&mut worker);
        let short = worker.scan_with(&server).await.unwrap();
        assert_eq!(short.uploaded, 0);
        assert_eq!((short.pending, short.waiting_for_upload_batch), (1, 1));
        assert_eq!(short.upload_batch_deadline, deadline);
        assert!(server.uploads.borrow().is_empty());
        assert!(server.placements.borrow().is_empty());
        if expire {
            worker.batch_window.as_mut().unwrap().deadline = Some(Instant::now());
        } else {
            fixture.write("second.jpg", b"second");
            assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 0);
            advance(&mut worker);
        }
        let expected = if expire { 1 } else { 2 };
        let full = worker.scan_with(&server).await.unwrap();
        assert_eq!((full.uploaded, full.failed), (expected, 0));
        assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 0);
        assert_eq!(server.uploads.borrow().len(), expected);
        assert_eq!(*server.placements.borrow(), vec!["Other"; expected]);
        storage.shutdown().unwrap();
    }
}

#[tokio::test]
async fn overlapping_new_uploads_share_one_path_and_respect_the_retaining_source() {
    for (nested, peer) in [
        (true, "uploadNew"),
        (true, "uploadAll"),
        (false, "uploadNew"),
        (false, "uploadAll"),
    ] {
        for reverse in [false, true] {
            let fixture = Fixture::new();
            let profile = fixture.0.join("profile");
            let name = Path::new("holidays").join("new.jpg");
            let path = fixture.0.join("media").join(&name);
            let owner = "    - {path: ../media, syncMode: uploadNew, includeSubdirectories: true, extensions: [jpg]}";
            let suffix = if nested { "/holidays" } else { "" };
            let second = format!(
                "    - {{path: ../media{suffix}, syncMode: {peer}, albumName: Child, includeSubdirectories: true, extensions: [jpg], deleteAfterUpload: true}}"
            );
            let mut sources = [owner, &second];
            if reverse {
                sources.reverse();
            }
            let yaml = format!(
                "immich: {{serverApiUrl: 'https://synthetic.invalid/api', apiKey: synthetic-worker}}\nwatch:\n  sources:\n{}\n{}\n",
                sources[0], sources[1]
            );
            let (mut worker, storage) = fixture.start_config(&yaml, 1);
            worker
                .resume_uploads(Directory::open_root(&profile).unwrap(), &profile, &[75; 32])
                .unwrap();
            worker.batch = 2;
            worker.enable_upload_batching(Duration::from_secs(60));
            let server = Server::default();
            server.original.replace(Some(b"prev".to_vec()));
            worker.scan_with(&server).await.unwrap();
            write_upload_at(&path, b"prev", 1_700_000_000);
            worker.scan_with(&server).await.unwrap();
            advance(&mut worker);
            let short = worker.scan_with(&server).await.unwrap();
            assert_eq!(
                (
                    short.pending,
                    short.waiting_for_upload_batch,
                    short.uploaded
                ),
                (1, 1, 0)
            );
            worker.batch_window.as_mut().unwrap().deadline = Some(Instant::now());
            let full = worker.scan_with(&server).await.unwrap();
            assert_eq!((full.uploaded, full.failed), (1, 0));
            assert_eq!(&*server.uploads.borrow(), &[b"prev"]);
            assert_eq!(&*server.placements.borrow(), &["Child"]);
            assert_eq!(fs::read(&path).unwrap(), b"prev");
            assert!(server.original_requests.borrow().is_empty());
            assert!(!worker.has_pending_uploads().unwrap());
            let root = fixture.mapping(&worker, name.to_str().unwrap());
            if nested {
                let child = worker.sources[usize::from(!reverse)]
                    .mapping()
                    .unwrap()
                    .clone()
                    .file("new.jpg")
                    .unwrap();
                let other = committed(worker.storage.try_get_mapping(child, READ_ONE)).unwrap();
                assert_ne!(root.is_some(), other.is_some());
            } else {
                assert!(root.is_some());
            }
            write_upload_at(&path, b"sent", 1_700_000_001);
            worker.scan_with(&server).await.unwrap();
            write_upload_at(&path, b"edit", 1_700_000_000);
            worker.preserve_uploads_on_stop().unwrap();
            drop(worker);
            storage.shutdown().unwrap();
            let (mut worker, storage) = fixture.start_config(&yaml, 2);
            worker
                .resume_uploads(Directory::open_root(&profile).unwrap(), &profile, &[75; 32])
                .unwrap();
            server.returned_id.set(Some("edited"));
            worker.scan_with(&server).await.unwrap();
            advance(&mut worker);
            for _ in 0..3 {
                assert_eq!(worker.scan_with(&server).await.unwrap().failed, 0);
                advance(&mut worker);
            }
            assert_eq!(
                &*server.uploads.borrow(),
                &[b"prev", b"edit"],
                "{nested} {peer} {reverse}"
            );
            assert_eq!(fs::read(&path).unwrap(), b"edit");
            assert!(!worker.has_pending_uploads().unwrap());
            storage.shutdown().unwrap();
        }
    }
}

#[tokio::test]
async fn overlapping_new_baseline_does_not_assign_the_other_sources_upload() {
    for remove in [false, true] {
        for reverse in [false, true] {
            let fixture = Fixture::new();
            let path = fixture.0.join("media/holidays/old.jpg");
            write_upload_at(&path, b"prev", 1_700_000_000);
            let parent = format!(
                "    - {{path: ../media, syncMode: uploadAll, albumName: Parent, includeSubdirectories: true, extensions: [jpg], deleteAfterUpload: {remove}}}"
            );
            let child = format!(
                "    - {{path: ../media/holidays, syncMode: uploadNew, albumName: Child, extensions: [jpg], deleteAfterUpload: {remove}}}"
            );
            let mut sources = [parent, child];
            if reverse {
                sources.reverse();
            }
            let yaml = format!(
                "immich: {{serverApiUrl: 'https://synthetic.invalid/api', apiKey: synthetic-worker}}\nwatch:\n  sources:\n{}\n{}\n",
                sources[0], sources[1]
            );
            let server = Server::default();
            server.original.replace(Some(b"prev".to_vec()));
            for step in 1..=2 {
                let (mut worker, storage) = fixture.start_config(&yaml, step);
                worker.scan_with(&server).await.unwrap();
                advance(&mut worker);
                assert_eq!(worker.scan_with(&server).await.unwrap().failed, 0);
                assert_eq!(&*server.uploads.borrow(), &[b"prev"]);
                assert_eq!(&*server.placements.borrow(), &["Parent"]);
                assert_eq!(path.exists(), !remove);
                storage.shutdown().unwrap();
            }
        }
    }
}

#[tokio::test]
async fn inbox_retries_when_a_second_inventory_can_rule_out_an_alias() {
    let fixture = Fixture::new();
    let (mut worker, storage) = fixture.start_config(
        "immich: {serverApiUrl: 'https://synthetic.invalid/api', apiKey: synthetic-worker}
watch:
  sources:
    - {path: ../media, syncMode: uploadAll, deleteAfterUpload: true, extensions: [jpg]}
    - {path: ../other, syncMode: uploadAll, extensions: [jpg]}",
        1,
    );
    let server = Server::default();
    server.original.replace(Some(b"file".to_vec()));
    fixture.write("new.jpg", b"file");
    let photo = fixture.0.join("media/new.jpg");
    worker.scan_with(&server).await.unwrap();
    advance(&mut worker);
    let blocked = worker.scan_with(&server).await.unwrap();
    assert!(blocked.failed > 0 && blocked.cleanup_deadline.is_some());
    assert!(server.uploads.borrow().is_empty());
    assert_eq!(fs::read(&photo).unwrap(), b"file");
    fs::create_dir(fixture.0.join("other")).unwrap();
    advance(&mut worker);
    let resumed = worker.scan_with(&server).await.unwrap();
    assert_eq!((resumed.uploaded, resumed.failed), (1, 0));
    assert!(!photo.exists());
    assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 0);
    storage.shutdown().unwrap();
}

#[tokio::test]
async fn overlapping_new_cleanup_cannot_consume_a_mirror_observation() {
    let fixture = Fixture::new();
    let (mut worker, storage) = fixture.start_config(
        "immich: {serverApiUrl: 'https://synthetic.invalid/api', apiKey: synthetic-worker}
watch:
  sources:
    - {path: ../media, syncMode: uploadNew, albumName: First, extensions: [jpg], deleteAfterUpload: true}
    - {path: ../media, syncMode: uploadNew, albumName: Second, extensions: [jpg], deleteAfterUpload: true}
    - {path: ../media, syncMode: sync, albumName: Mirror, extensions: [jpg]}", 1);
    worker.sources[2].sync_inventory_complete = true;
    worker.sources[2].sync_ready = true;
    let server = Server::default();
    server.original.replace(Some(b"file".to_vec()));
    worker.scan_with(&server).await.unwrap();
    fixture.write("new.jpg", b"file");
    worker.scan_with(&server).await.unwrap();
    advance(&mut worker);
    let result = worker.scan_with(&server).await.unwrap();
    assert_eq!((result.uploaded, result.failed), (1, 0));
    assert_eq!(&*server.placements.borrow(), &["First", "Second", "Mirror"]);
    assert!(server.original_requests.borrow().is_empty());
    assert_eq!(fs::read(fixture.0.join("media/new.jpg")).unwrap(), b"file");
    storage.shutdown().unwrap();
}

#[tokio::test]
async fn overlapping_new_cleanup_verifies_both_albums_before_one_removal() {
    for (nested, refuse, hold) in [
        (false, false, false),
        (true, false, false),
        (true, true, false),
        (true, false, true),
    ] {
        let fixture = Fixture::new();
        let profile = fixture.0.join("profile");
        let path = fixture.0.join("media/holidays/new.jpg");
        let suffix = if nested { "/holidays" } else { "" };
        let yaml = format!(
            "immich: {{serverApiUrl: 'https://synthetic.invalid/api', apiKey: synthetic-worker}}\nwatch:\n  sources:\n    - {{path: ../media, syncMode: uploadNew, albumName: Parent, includeSubdirectories: true, extensions: [jpg], deleteAfterUpload: true}}\n    - {{path: ../media{suffix}, syncMode: uploadNew, albumName: Child, includeSubdirectories: true, extensions: [jpg], deleteAfterUpload: true}}\n"
        );
        let (mut worker, storage) = fixture.start_config(&yaml, 1);
        worker
            .resume_uploads(Directory::open_root(&profile).unwrap(), &profile, &[75; 32])
            .unwrap();
        let server = Server::default();
        server.original.replace(Some(b"prev".to_vec()));
        worker.scan_with(&server).await.unwrap();
        write_upload_at(&path, b"prev", 1_700_000_000);
        worker.scan_with(&server).await.unwrap();
        advance(&mut worker);
        if refuse {
            server.refuse_album.set(Some("Child"));
            let denied = worker.scan_with(&server).await.unwrap();
            assert_eq!(denied.uploaded, 0);
            assert!(denied.failed > 0);
            assert_eq!(fs::read(&path).unwrap(), b"prev");
            assert!(worker.has_pending_uploads().unwrap());
            assert_eq!(server.uploads.take(), &[b"prev"]);
            assert_eq!(server.placements.take(), ["Parent", "Child"]);
            server.refuse_album.set(None);
            advance(&mut worker);
        }
        if hold {
            let outside = fixture.0.join("outside.jpg");
            let failed = worker
                .scan_uploads(
                    &server,
                    ScanReport::default(),
                    TransferObserver {
                        progress: &|_| {},
                        completed: &|_| fs::hard_link(&path, &outside).unwrap(),
                    },
                    &HashMap::new(),
                )
                .await
                .unwrap();
            assert_eq!((failed.uploaded, failed.failed), (1, 1));
            assert!(failed.cleanup_deadline.is_some());
            assert!(!worker.has_pending_uploads().unwrap());
            assert_eq!(fs::read(&path).unwrap(), b"prev");
            fs::remove_file(outside).unwrap();
            advance(&mut worker);
            server.uploads.take();
            server.placements.take();
        }
        let result = worker.scan_with(&server).await.unwrap();
        assert_eq!((result.uploaded, result.failed), (1, 0));
        assert_eq!(&*server.uploads.borrow(), &[b"prev"]);
        assert_eq!(&*server.placements.borrow(), &["Parent", "Child"]);
        assert!(!path.exists());
        assert_eq!(worker.scan_with(&server).await.unwrap().pending, 0);
        assert!(!worker.has_pending_uploads().unwrap());
        storage.shutdown().unwrap();
    }
}

#[tokio::test]
async fn batch_counts_only_eligible_files_during_incomplete_inventory() {
    let fixture = Fixture::new();
    let profile = fixture.0.join("profile");
    let (mut worker, storage) = fixture.start_config(
        "immich: {serverApiUrl: 'https://synthetic.invalid/api', apiKey: synthetic-worker}\nwatch:\n  sources:\n    - {path: ../media, syncMode: uploadNew, includeSubdirectories: true, extensions: [jpg]}\n    - {path: ../media, syncMode: uploadAll, includeSubdirectories: false, extensions: [jpg]}\n",
        1,
    );
    worker.batch = 2;
    worker.enable_upload_batching(Duration::from_secs(60));
    worker
        .resume_uploads(Directory::open_root(&profile).unwrap(), &profile, &[75; 32])
        .unwrap();
    let server = Server::default();
    worker.scan_with(&server).await.unwrap();
    fixture.write("blocked.jpg", b"blocked");
    fixture.write("free.jpg", b"free");
    let name = Path::new("blocked.jpg");
    let source = &worker.sources[0];
    let root = source.root.as_ref().unwrap();
    let key = pending::key(
        &source.resume_scope,
        root.directory_identity().unwrap(),
        name,
    );
    let stamp = source.pending_stamp(root, name).unwrap();
    let journal = worker.pending_uploads.as_mut().unwrap();
    journal
        .remember_edit(key, stamp, Some(pending::UNRESOLVED))
        .unwrap();
    journal.save().unwrap();
    let branch = fixture.0.join("media/deep");
    fs::create_dir_all(branch.join(std::iter::repeat_n("x", 129).collect::<PathBuf>())).unwrap();
    worker.scan_with(&server).await.unwrap();
    advance(&mut worker);
    let short = worker.scan_with(&server).await.unwrap();
    assert!(short.errors.iter().any(|e| e.contains("128 levels")));
    assert_eq!((short.uploaded, short.waiting_for_upload_batch), (0, 1));
    worker.batch_window.as_mut().unwrap().deadline = Some(Instant::now());
    assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 1);
    assert_eq!(&*server.uploads.borrow(), &[b"free"]);
    assert!(fixture.mapping(&worker, "blocked.jpg").is_none());
    storage.shutdown().unwrap();
}

#[tokio::test]
async fn watch_rechecks_a_previously_matching_mapping_after_an_upload() {
    let fixture = Fixture::new();
    let media = fixture.0.join("media");
    write_upload_at(&media.join("mapped.jpg"), b"mapped", 1_600_000_001);
    let (mut worker, storage) = fixture.start("uploadAll", 1);
    let server = Server::default();
    worker.scan_with(&server).await.unwrap();
    advance(&mut worker);
    assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 1);
    let saved = fixture.mapping(&worker, "mapped.jpg").unwrap();

    worker.sources[0].files.clear();
    worker.batch = 2;
    worker.oldest_first = true;
    worker.enable_upload_batching(Duration::from_secs(60));
    write_upload_at(&media.join("first.jpg"), b"first", 1_600_000_000);
    write_upload_at(&media.join("third.jpg"), b"third", 1_600_000_002);
    let database = fixture.0.join("profile/sync-state.db");
    server.on_upload.replace(Some(Box::new(move || {
        change_synthetic_row(
            &database,
            "DELETE FROM sync_entries WHERE rowid=?",
            saved.rowid,
        );
    })));
    worker.scan_with(&server).await.unwrap();
    advance(&mut worker);
    let full = worker.scan_with(&server).await.unwrap();
    assert_eq!((full.uploaded, full.pending), (2, 1));
    assert_eq!(
        &*server.uploads.borrow(),
        &[b"mapped".as_slice(), b"first", b"mapped"]
    );
    assert!(fixture.mapping(&worker, "mapped.jpg").is_some());
    assert!(fixture.mapping(&worker, "third.jpg").is_none());
    storage.shutdown().unwrap();
}

#[tokio::test]
async fn periodic_discovery_at_the_flush_deadline_allows_one_stability_check() {
    let fixture = Fixture::new();
    let (mut worker, storage) = fixture.start("uploadNew", 1);
    worker.batch = 3;
    let interval = Duration::from_secs(28);
    worker.enable_upload_batching(interval);
    let server = Server::default();
    worker.scan_with(&server).await.unwrap();

    fixture.write("periodic.jpg", b"periodic");
    worker.batch_window.as_mut().unwrap().deadline = Some(Instant::now());
    let discovered = worker.scan_with(&server).await.unwrap();
    assert_eq!((discovered.pending, discovered.uploaded), (1, 0));
    let grace = discovered.upload_batch_deadline.unwrap();
    assert!(grace <= Instant::now() + DEBOUNCE);

    // At the next poll only the original observation has settled. A second
    // file discovered during the grace must wait for the following interval.
    advance(&mut worker);
    worker.batch_window.as_mut().unwrap().deadline = Some(Instant::now());
    fixture.write("later.jpg", b"later");
    let first = worker.scan_with(&server).await.unwrap();
    assert_eq!((first.uploaded, first.pending), (1, 1));
    assert!(first.upload_batch_deadline.unwrap() >= grace + interval - DEBOUNCE);
    advance(&mut worker);
    let later = worker.scan_with(&server).await.unwrap();
    assert_eq!((later.uploaded, later.waiting_for_upload_batch), (0, 1));
    assert_eq!(&*server.uploads.borrow(), &[b"periodic"]);
    storage.shutdown().unwrap();
}

#[tokio::test]
async fn completing_a_due_upload_starts_a_new_interval_for_a_still_growing_file() {
    let fixture = Fixture::new();
    fixture.write("first.jpg", b"first");
    let (mut worker, storage) = fixture.start("uploadAll", 1);
    worker.batch = 3;
    let interval = Duration::from_secs(28);
    worker.enable_upload_batching(interval);
    let server = Server::default();
    worker.scan_with(&server).await.unwrap();
    advance(&mut worker);
    assert_eq!(
        worker
            .scan_with(&server)
            .await
            .unwrap()
            .waiting_for_upload_batch,
        1
    );

    fixture.write("new.jpg", b"new");
    let due = Instant::now();
    worker.batch_window.as_mut().unwrap().deadline = Some(due);
    let first = worker.scan_with(&server).await.unwrap();
    assert_eq!((first.uploaded, first.pending), (1, 1));
    assert!(first.upload_batch_deadline.unwrap() >= due + interval);
    advance(&mut worker);
    let next = worker.scan_with(&server).await.unwrap();
    assert_eq!((next.uploaded, next.waiting_for_upload_batch), (0, 1));
    assert_eq!(&*server.uploads.borrow(), &[b"first"]);
    storage.shutdown().unwrap();
}

#[tokio::test]
async fn edit_before_a_selected_slot_waits_once_then_yields_to_stable_files() {
    for still_growing in [false, true] {
        let fixture = Fixture::new();
        let (mut worker, storage) = fixture.start("uploadAll", 1);
        worker.batch = 3;
        worker.oldest_first = true;
        let media = fixture.0.join("media");
        let selected = media.join("second.jpg");
        write_upload_at(&media.join("first.jpg"), b"first", 1_600_000_000);
        write_upload_at(&selected, b"initial second", 1_600_000_001);
        write_upload_at(&media.join("third.jpg"), b"third", 1_600_000_002);
        let server = Server::default();
        let before_selected_slot = selected.clone();
        *server.on_upload.borrow_mut() = Some(Box::new(move || {
            write_upload_at(&before_selected_slot, b"edited second", 1_600_000_003);
        }));
        worker.scan_with(&server).await.unwrap();
        advance(&mut worker);
        let first = worker.scan_with(&server).await.unwrap();
        assert_eq!((first.uploaded, first.pending), (1, 2));
        assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 0);
        if still_growing {
            write_upload_at(&selected, b"final second", 1_600_000_004);
        }
        advance(&mut worker);
        let next = worker.scan_with(&server).await.unwrap();
        if still_growing {
            assert_eq!(next.uploaded, 1);
            advance(&mut worker);
            assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 1);
            assert_eq!(
                &*server.uploads.borrow(),
                &[b"first".as_slice(), b"third", b"final second"]
            );
        } else {
            assert_eq!(next.uploaded, 2);
            assert_eq!(
                &*server.uploads.borrow(),
                &[b"first".as_slice(), b"edited second", b"third"]
            );
        }
        storage.shutdown().unwrap();
    }
}

#[test]
fn mirror_discovery_bounds_matching_files_but_deletion_evidence_counts_every_name() {
    let fixture = Fixture::new();
    fixture.write("readme.txt", b"excluded extension");
    fixture.write("temp-1.jpg", b"excluded name");
    fixture.write("one.jpg", b"first photo");
    let (worker, storage) = fixture.start("sync", 1);
    let source = &worker.sources[0];
    let root = Directory::open_root(&source.path).unwrap();
    let scan = |limit| {
        let mut files = Vec::new();
        source.inventory(
            &root,
            Path::new(""),
            &mut |_, _| {},
            &limit,
            &mut |name, file| {
                files.push((name, file.unwrap().fingerprint.size));
            },
            &mut ScanReport::default(),
        )?;
        Ok::<_, io::Error>(files)
    };
    let mirror = || InventoryLimit::Mirror {
        stop: &source.stop_requested,
        remaining_files: Cell::new(1),
    };
    assert_eq!(scan(mirror()).unwrap(), [(PathBuf::from("one.jpg"), 11)]);
    assert!(scan(InventoryLimit::Bounded(Cell::new(1))).is_err());
    fixture.write("two.jpg", b"second photo");
    assert!(scan(mirror()).is_err());
    worker.stop_signal().store(true, Ordering::Release);
    assert_eq!(
        scan(mirror()).unwrap_err().kind(),
        io::ErrorKind::Interrupted
    );
    storage.shutdown().unwrap();
}

#[tokio::test]
async fn tied_startup_uploads_follow_the_native_inventory_across_batches() {
    let fixture = Fixture::new();
    let media = fixture.0.join("media");
    for name in ["z.jpg", "a.jpg", "m.jpg"] {
        write_upload_at(&media.join(name), name.as_bytes(), 1_600_000_000);
    }
    let expected: Vec<_> = Directory::open_root(&media)
        .unwrap()
        .entries(SCAN_LIMIT)
        .unwrap()
        .into_iter()
        .filter(|entry| entry.kind == EntryKind::File)
        .map(|entry| entry.name.to_str().unwrap().as_bytes().to_vec())
        .collect();
    let (mut worker, storage) = fixture.start("uploadAll", 1);
    worker.batch = 1;
    let server = Server::default();
    worker.scan_with(&server).await.unwrap();
    advance(&mut worker);
    for _ in &expected {
        assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 1);
    }
    assert_eq!(*server.uploads.borrow(), expected);
    storage.shutdown().unwrap();
}

#[tokio::test]
async fn refused_membership_receipt_keeps_the_committed_upload_and_does_not_retry_it() {
    use sha2::{Digest, Sha256};
    let fixture = Fixture::new();
    fixture.write("photo.jpg", b"test photo");
    let (mut worker, storage) = fixture.start("sync", 1);
    worker.sources[0].sync_ready = true;
    worker.sources[0].sync_inventory_complete = true;
    let profile = fixture.0.join("profile");
    let id = [42; 32];
    worker
        .resume_uploads(Directory::open_root(&profile).unwrap(), &profile, &id)
        .unwrap();
    let tag = Sha256::new()
        .chain_update(id)
        .chain_update(&worker.account)
        .finalize();
    let tag = tag.iter().map(|b| format!("{b:02x}")).collect::<String>();
    let occupied = profile.join(format!("album-members-{tag}-1.pending"));
    fs::write(&occupied, b"preserve existing contents").unwrap();
    let server = Server::default();
    worker.scan_with(&server).await.unwrap();
    advance(&mut worker);
    let completed = worker.scan_with(&server).await.unwrap();
    assert_eq!(completed.uploaded, 1);
    assert!(
        completed
            .errors
            .iter()
            .any(|message| message.contains("Album membership history"))
    );
    assert_eq!(server.uploads.borrow().len(), 1);
    advance(&mut worker);
    assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 0);
    assert_eq!(server.uploads.borrow().len(), 1);
    assert_eq!(fs::read(occupied).unwrap(), b"preserve existing contents");
    storage.shutdown().unwrap();
}

#[tokio::test]
async fn admitted_upload_keeps_its_timestamp_and_place_until_dequeued() {
    for mode in ["uploadAll", "uploadNew", "sync"] {
        for order in ["oldestFirst", "newestFirst"] {
            let fixture = Fixture::new();
            let second_source = fixture.0.join("other");
            fs::create_dir(&second_source).unwrap();
            let yaml = format!(
                "immich: {{serverApiUrl: 'https://synthetic.invalid/api', apiKey: synthetic-worker}}\nwatch:\n  maxBatchSize: 1\n  transferOrder: {order}\n  sources:\n    - {{path: ../media, syncMode: {mode}, albumName: First, extensions: [jpg]}}\n    - {{path: ../other, syncMode: {mode}, albumName: Second, extensions: [jpg]}}\n"
            );
            let (mut worker, storage) = fixture.start_config(&yaml, 1);
            for source in &mut worker.sources {
                source.sync_ready = true;
                source.sync_inventory_complete = true;
            }
            let server = Server::default();
            worker.scan_with(&server).await.unwrap();
            let media = fixture.0.join("media");
            let z = if mode == "uploadAll" {
                media.join("z.jpg")
            } else {
                second_source.join("z.jpg")
            };
            let write = |path: &Path, bytes: &[u8], priority: i64| {
                let offset = if order == "oldestFirst" {
                    -priority
                } else {
                    priority
                };
                write_upload_at(path, bytes, (1_600_000_000 + offset) as u64);
            };
            write(&media.join("retry.jpg"), b"retry", 4);
            write(&media.join("gate1.jpg"), b"gate1", 3);
            write(&media.join("gate2.jpg"), b"gate2", 2);
            write(&media.join("gate3.jpg"), b"gate3", 1);
            write(&z, b"z", 0);
            worker.scan_with(&server).await.unwrap();
            server.fail_once.set(true);
            advance(&mut worker);
            assert_eq!(worker.scan_with(&server).await.unwrap().failed, 1);
            write(&media.join("a.jpg"), b"a", 0);
            assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 1);
            advance(&mut worker);
            assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 1);
            // Both ties are already queued. Editing the first changes its bytes
            // and gives it the least favorable timestamp in this direction.
            write(&z, b"edited z", -5);
            assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 1);
            advance(&mut worker);
            for _ in 0..3 {
                assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 1);
            }
            assert_eq!(
                &*server.uploads.borrow(),
                &[
                    b"retry".as_slice(),
                    b"gate1",
                    b"gate2",
                    b"gate3",
                    b"edited z",
                    b"a",
                    b"retry"
                ],
                "{mode} {order}"
            );
            storage.shutdown().unwrap();
        }
    }
}

#[tokio::test]
async fn an_admitted_file_must_settle_again_after_each_edit() {
    let fixture = Fixture::new();
    write_upload_at(&fixture.0.join("media/gate.jpg"), b"gate", 1_600_000_000);
    fixture.write("still-growing.jpg", b"original");
    let (mut worker, storage) = fixture.start("uploadAll", 1);
    worker.batch = 1;
    worker.oldest_first = true;
    let server = Server::default();
    worker.scan_with(&server).await.unwrap();
    advance(&mut worker);
    assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 1);
    fixture.write("still-growing.jpg", b"first revision");
    assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 0);
    advance(&mut worker);
    fixture.write("still-growing.jpg", b"complete revision");
    assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 0);
    advance(&mut worker);
    assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 1);
    assert_eq!(
        &*server.uploads.borrow(),
        &[b"gate".as_slice(), b"complete revision"]
    );
    storage.shutdown().unwrap();
}

#[tokio::test]
async fn edit_after_an_attempt_gets_a_new_timestamp_and_first_attempt() {
    let fixture = Fixture::new();
    let (mut worker, storage) = fixture.start("uploadAll", 1);
    worker.oldest_first = true;
    worker.batch = 1;
    let write = |name: &str, data: &[u8], seconds| {
        write_upload_at(&fixture.0.join("media").join(name), data, seconds);
    };
    write("gate.jpg", b"gate", 1_600_000_000);
    write("retry.jpg", b"original", 1_600_000_030);
    let server = Server::default();
    worker.scan_with(&server).await.unwrap();
    advance(&mut worker);
    assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 1);
    server.fail_once.set(true);
    assert_eq!(worker.scan_with(&server).await.unwrap().failed, 1);
    write("retry.jpg", b"changed", 1_600_000_010);
    write("new.jpg", b"new", 1_600_000_020);
    assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 0);
    advance(&mut worker);
    assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 1);
    assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 1);
    assert_eq!(
        &*server.uploads.borrow(),
        &[b"gate".as_slice(), b"original", b"changed", b"new"]
    );
    storage.shutdown().unwrap();
}

#[tokio::test]
async fn editing_an_already_queued_retry_keeps_it_behind_new_uploads() {
    let fixture = Fixture::new();
    let (mut worker, storage) = fixture.start("uploadAll", 1);
    worker.batch = 1;
    worker.oldest_first = true;
    worker.base_delay = Duration::from_secs(30);
    let server = Server::default();
    let write_retry = |bytes| {
        write_upload_at(&fixture.0.join("media/retry.jpg"), bytes, 1_600_000_000);
    };
    write_retry(b"original");
    worker.scan_with(&server).await.unwrap();
    server.fail_once.set(true);
    advance(&mut worker);
    assert_eq!(worker.scan_with(&server).await.unwrap().failed, 1);
    fixture.write("gate.jpg", b"gate");
    assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 0);
    advance(&mut worker);
    assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 1);
    write_retry(b"edited original");
    fixture.write("new.jpg", b"new");
    assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 0);
    advance(&mut worker);
    assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 1);
    assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 1);
    assert_eq!(
        &*server.uploads.borrow(),
        &[b"original".as_slice(), b"gate", b"new", b"edited original"]
    );
    storage.shutdown().unwrap();
}

#[tokio::test]
async fn stop_during_upload_publishes_the_late_arrival_without_an_empty_generation() {
    if restart_ran_in_child() {
        return;
    }
    let fixture = Fixture::new();
    fixture.write("existing.jpg", b"baseline");
    let profile = fixture.0.join("profile");
    let resume = |worker: &mut UploadWorker| {
        worker
            .resume_uploads(Directory::open_root(&profile).unwrap(), &profile, &[52; 32])
            .unwrap();
    };
    let (mut worker, storage) = fixture.start("uploadNew", 1);
    resume(&mut worker);
    let server = Server::default();
    worker.scan_with(&server).await.unwrap();
    fixture.write("held.jpg", b"first");
    worker.scan_with(&server).await.unwrap();
    advance(&mut worker);
    let account = worker.account.clone();
    let published = || {
        pending::Journal::open(
            Directory::open_root(&profile).unwrap(),
            &profile,
            &[52; 32],
            &account,
        )
        .unwrap()
        .entries
    };
    let before = published();
    assert_eq!(before.len(), 1);
    let late = fixture.0.join("media/late.jpg");
    let stop = worker.stop_signal();
    server.on_upload.replace(Some(Box::new(move || {
        fs::write(late, b"second").unwrap();
        stop.store(true, Ordering::Release);
    })));
    let report = worker.scan_with(&server).await.unwrap();
    assert_eq!((report.uploaded, report.failed), (1, 0));
    assert!(fixture.mapping(&worker, "held.jpg").is_some());
    assert_eq!(published(), before);
    worker.preserve_uploads_on_stop().unwrap();
    let after = published();
    assert_eq!(after.len(), 1);
    assert_ne!(after, before);
    drop(worker);
    storage.shutdown().unwrap();

    let (mut worker, storage) = fixture.start("uploadNew", 2);
    resume(&mut worker);
    worker.scan_with(&server).await.unwrap();
    advance(&mut worker);
    assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 1);
    assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 0);
    assert_eq!(
        *server.uploads.borrow(),
        [b"first".to_vec(), b"second".to_vec()]
    );
    storage.shutdown().unwrap();
}

#[tokio::test]
async fn resumed_upload_distinguishes_a_rejected_edit_from_its_earlier_mapping() {
    if restart_ran_in_child() {
        return;
    }
    for stop in [false, true] {
        let fixture = Fixture::new();
        let profile = fixture.0.join("profile");
        let start = |sequence| {
            let (mut worker, storage) = fixture.start("uploadNew", sequence);
            worker
                .resume_uploads(Directory::open_root(&profile).unwrap(), &profile, &[75; 32])
                .unwrap();
            worker.retries = 1;
            (worker, storage)
        };
        let server = Server::default();
        let path = fixture.0.join("media/photo.jpg");
        let (mut worker, mut storage) = start(1);
        worker.scan_with(&server).await.unwrap();
        write_upload_at(&path, b"prev", 1_700_000_000);
        worker.scan_with(&server).await.unwrap();
        advance(&mut worker);
        assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 1);
        let original = fixture.mapping(&worker, "photo.jpg").unwrap();
        write_upload_at(&path, b"sent", 1_700_000_001);
        worker.scan_with(&server).await.unwrap();
        advance(&mut worker);
        server.fail_once.set(true);
        assert_eq!(worker.scan_with(&server).await.unwrap().failed, 1);
        write_upload_at(&path, b"edit", 1_700_000_000);
        if stop {
            worker.stop_signal().store(true, Ordering::Release);
            worker.preserve_uploads_on_stop().unwrap();
            drop(worker);
            storage.shutdown().unwrap();
            (worker, storage) = start(2);
        }
        assert_eq!(worker.scan_with(&server).await.unwrap().pending, 1);
        assert_eq!(fixture.mapping(&worker, "photo.jpg"), Some(original));
        server.returned_id.set(Some("edited"));
        advance(&mut worker);
        assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 1);
        assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 0);
        assert!(!worker.has_pending_uploads().unwrap());
        assert_eq!(
            fixture
                .mapping(&worker, "photo.jpg")
                .unwrap()
                .asset_id
                .as_deref(),
            Some("edited")
        );
        assert_eq!(&*server.uploads.borrow(), &[b"prev", b"sent", b"edit"]);
        storage.shutdown().unwrap();
    }
}

#[tokio::test]
async fn resumed_upload_precedes_an_overlapping_album_assignment() {
    if restart_ran_in_child() {
        return;
    }
    for (mode, batching) in [
        ("uploadNew", false),
        ("uploadAll", false),
        ("uploadAll", true),
    ] {
        let fixture = Fixture::new();
        let profile = fixture.0.join("profile");
        let start = |sequence| {
            let mut yaml = String::from(
                "immich: {serverApiUrl: 'https://synthetic.invalid/api', apiKey: synthetic-worker}\nwatch:\n  sources:\n",
            );
            if sequence > 1 {
                yaml.push_str(&format!("    - {{path: ../media, syncMode: {mode}, albumName: Other, extensions: [jpg]}}\n"));
            }
            yaml.push_str("    - {path: ../media, syncMode: uploadNew, extensions: [jpg]}\n");
            if sequence == 1 && batching {
                yaml.push_str("    - {path: ../media, syncMode: uploadAll, albumName: Other, extensions: [jpg]}\n");
            }
            let (mut worker, storage) = fixture.start_config(&yaml, sequence);
            worker
                .resume_uploads(Directory::open_root(&profile).unwrap(), &profile, &[75; 32])
                .unwrap();
            (worker, storage)
        };
        let server = Server::default();
        let path = fixture.0.join("media/photo.jpg");
        let (mut worker, storage) = start(1);
        if !batching {
            worker.scan_with(&server).await.unwrap();
        }
        write_upload_at(&path, b"prev", 1_700_000_000);
        worker.scan_with(&server).await.unwrap();
        advance(&mut worker);
        assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 1);
        if batching {
            assert_eq!(server.placements.take(), ["Other"]);
        }
        write_upload_at(&path, b"sent", 1_700_000_001);
        worker.scan_with(&server).await.unwrap();
        write_upload_at(&path, b"edit", 1_700_000_000);
        worker.preserve_uploads_on_stop().unwrap();
        drop(worker);
        storage.shutdown().unwrap();
        let (mut worker, storage) = start(2);
        server.returned_id.set(Some("edited"));
        if batching {
            worker.batch = 2;
            worker.enable_upload_batching(Duration::from_secs(60));
        }
        worker.scan_with(&server).await.unwrap();
        advance(&mut worker);
        if batching {
            let waiting = worker.scan_with(&server).await.unwrap();
            assert_eq!(
                (
                    waiting.uploaded,
                    waiting.pending,
                    waiting.waiting_for_upload_batch
                ),
                (0, 2, 1)
            );
            worker.batch_window.as_mut().unwrap().deadline = Some(Instant::now());
        }
        let first = worker.scan_with(&server).await.unwrap();
        assert_eq!(first.uploaded, 1);
        // A queued upload has priority at the batch deadline. Its peer
        // then sees the new mapping in the very same pass.
        assert_eq!(first.pending, usize::from(!batching));
        assert_eq!(server.placements.borrow().len(), usize::from(batching));
        let second = worker.scan_with(&server).await.unwrap();
        assert_eq!((second.uploaded, second.pending, second.failed), (0, 0, 0));
        let counts = second.operation.unwrap();
        assert_eq!((counts.processed, counts.total), (2, 2));
        assert_eq!(&*server.placements.borrow(), &["Other"]);
        assert_eq!(&*server.uploads.borrow(), &[b"prev", b"edit"]);
        assert!(!worker.has_pending_uploads().unwrap());
        storage.shutdown().unwrap();
    }
}

#[tokio::test]
async fn incomplete_upload_owner_protects_its_edit_from_album_reassignment() {
    if restart_ran_in_child() {
        return;
    }
    for (unresolved, nested, download) in [
        (false, false, false),
        (true, false, false),
        (false, true, false),
        (true, true, false),
        (false, false, true),
    ] {
        let fixture = Fixture::new();
        let profile = fixture.0.join("profile");
        let start = |sequence| {
            let mut yaml = String::from(
                "immich: {serverApiUrl: 'https://synthetic.invalid/api', apiKey: synthetic-worker}\nwatch:\n  sources:\n    - {path: ../media, syncMode: uploadNew, includeSubdirectories: true, extensions: [jpg]}\n",
            );
            if sequence > 1 {
                if nested {
                    yaml.push_str("    - {path: ../media/sub, syncMode: uploadAll, albumName: Other, extensions: [jpg]}\n");
                    yaml.push_str("    - {path: ../media, syncMode: uploadAll, includeSubdirectories: false, extensions: [jpg]}\n");
                } else {
                    let cleanup = download && sequence == 2;
                    yaml.push_str(&format!("    - {{path: ../media, syncMode: uploadAll, albumName: Other, includeSubdirectories: false, deleteAfterUpload: {cleanup}, extensions: [jpg]}}\n"));
                }
            }
            let (mut worker, storage) = fixture.start_config(&yaml, sequence);
            worker
                .resume_uploads(Directory::open_root(&profile).unwrap(), &profile, &[75; 32])
                .unwrap();
            (worker, storage)
        };
        let server = Server::default();
        let name = if nested {
            Path::new("sub").join("photo.jpg")
        } else {
            PathBuf::from("photo.jpg")
        };
        let relative = name.to_str().unwrap();
        let path = fixture.0.join("media").join(relative);
        fs::create_dir_all(path.parent().unwrap()).unwrap();
        let (mut worker, storage) = start(1);
        worker.scan_with(&server).await.unwrap();
        write_upload_at(&path, b"prev", 1_700_000_000);
        worker.scan_with(&server).await.unwrap();
        advance(&mut worker);
        assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 1);
        if download {
            let mut row = fixture.mapping(&worker, relative).unwrap();
            row.direction = TransferDirection::Download;
            let stored = worker.sources[0]
                .mapping()
                .unwrap()
                .validate_stored(&row)
                .unwrap();
            committed(storage.handle().try_upsert_mapping(stored)).unwrap();
        }
        let original = fixture.mapping(&worker, relative).unwrap();
        write_upload_at(&path, b"sent", 1_700_000_001);
        worker.scan_with(&server).await.unwrap();
        write_upload_at(&path, b"edit", 1_700_000_000);
        worker.preserve_uploads_on_stop().unwrap();
        if unresolved {
            let source = &worker.sources[0];
            let root = source.root.as_ref().unwrap();
            let key = pending::key(
                &source.resume_scope,
                root.directory_identity().unwrap(),
                &name,
            );
            let stamp = source.pending_stamp(root, &name).unwrap();
            let journal = worker.pending_uploads.as_mut().unwrap();
            assert_eq!(journal.superseded(&key), Some(pending::transfer(&original)));
            journal
                .remember_edit(key, stamp, Some(pending::UNRESOLVED))
                .unwrap();
            journal.save().unwrap();
        }
        drop(worker);
        storage.shutdown().unwrap();

        let branch = fixture.0.join("media/deep");
        fs::create_dir_all(branch.join(std::iter::repeat_n("x", 129).collect::<PathBuf>()))
            .unwrap();
        let (mut worker, mut storage) = start(2);
        for _ in 0..2 {
            let report = worker.scan_with(&server).await.unwrap();
            assert!(report.errors.iter().any(|e| e.contains("128 levels")));
            advance(&mut worker);
        }
        assert!(
            server.placements.borrow().is_empty(),
            "nested={nested} unresolved={unresolved} download={download}"
        );
        assert_eq!(fixture.mapping(&worker, relative), Some(original));
        if download {
            // Disable removal for recovery so a later verified cleanup upload
            // cannot hide a missed edit by the original owner.
            drop(worker);
            storage.shutdown().unwrap();
            (worker, storage) = start(3);
        }
        fs::remove_dir_all(branch).unwrap();
        server.returned_id.set(Some("edited"));
        for _ in 0..3 {
            worker.scan_with(&server).await.unwrap();
            advance(&mut worker);
        }
        assert_eq!(&*server.uploads.borrow(), &[b"prev", b"edit"]);
        assert_eq!(&*server.placements.borrow(), &["Other"]);
        assert!(!worker.has_pending_uploads().unwrap());
        storage.shutdown().unwrap();
    }
}

#[tokio::test]
async fn unresolved_edits_share_the_mapping_before_the_first_commit() {
    if restart_ran_in_child() {
        return;
    }
    let fixture = Fixture::new();
    let profile = fixture.0.join("profile");
    let start = |sequence| {
        let (mut worker, storage) = fixture.start_config(
            "immich: {serverApiUrl: 'https://synthetic.invalid/api', apiKey: synthetic-worker}\nwatch:\n  sources:\n    - {path: ../media, syncMode: uploadNew, extensions: [jpg]}\n    - {path: ../media, syncMode: uploadNew, albumName: Other, extensions: [jpg]}\n",
            sequence,
        );
        worker
            .resume_uploads(Directory::open_root(&profile).unwrap(), &profile, &[75; 32])
            .unwrap();
        (worker, storage)
    };
    let server = Server::default();
    let name = Path::new("photo.jpg");
    let path = fixture.0.join("media").join(name);
    let (mut worker, storage) = start(1);
    worker.scan_with(&server).await.unwrap();
    write_upload_at(&path, b"prev", 1_700_000_000);
    worker.scan_with(&server).await.unwrap();
    advance(&mut worker);
    assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 1);
    assert_eq!(server.placements.take(), ["Other"]);
    write_upload_at(&path, b"edit", 1_700_000_000);
    // Both lookups failed before Stop. Persist the exact inventory tokens
    // without holding the test process inside an SQLite timeout.
    let journal = worker.pending_uploads.as_mut().unwrap();
    for source in &worker.sources {
        let root = source.root.as_ref().unwrap();
        let key = pending::key(
            &source.resume_scope,
            root.directory_identity().unwrap(),
            name,
        );
        let stamp = source.pending_stamp(root, name).unwrap();
        journal
            .remember_edit(key, stamp, Some(pending::UNRESOLVED))
            .unwrap();
    }
    journal.save().unwrap();
    drop(worker);
    storage.shutdown().unwrap();
    let (mut worker, storage) = start(2);
    server.returned_id.set(Some("edited"));
    worker.scan_with(&server).await.unwrap();
    advance(&mut worker);
    let report = worker.scan_with(&server).await.unwrap();
    assert_eq!((report.uploaded, report.pending, report.failed), (1, 0, 0));
    assert_eq!(&*server.placements.borrow(), &["Other"]);
    assert_eq!(&*server.uploads.borrow(), &[b"prev", b"edit"]);
    assert!(!worker.has_pending_uploads().unwrap());
    storage.shutdown().unwrap();
}

#[tokio::test]
async fn resumed_upload_accepts_a_live_replacement_after_the_first_inventory() {
    if restart_ran_in_child() {
        return;
    }
    resumed_upload_replacement(ReplacementTime::AfterResume).await;
}

#[tokio::test]
async fn resumed_upload_preserves_a_live_replacement_on_a_second_stop() {
    if restart_ran_in_child() {
        return;
    }
    resumed_upload_replacement(ReplacementTime::BeforeStop).await;
}

#[tokio::test]
async fn resumed_upload_rechecks_a_replacement_while_another_upload_is_active() {
    if restart_ran_in_child() {
        return;
    }
    resumed_upload_replacement(ReplacementTime::BeforeTransfer {
        baseline_first: true,
    })
    .await;
}

#[tokio::test]
async fn resumed_upload_defers_the_later_baseline_check_without_queuing_it_for_upload() {
    if restart_ran_in_child() {
        return;
    }
    resumed_upload_replacement(ReplacementTime::BeforeTransfer {
        baseline_first: false,
    })
    .await;
}

#[cfg(target_os = "linux")]
#[tokio::test]
async fn resumed_upload_keeps_the_other_source_when_a_reply_loses_its_root() {
    let fixture = Fixture::new();
    let profile = fixture.0.join("profile");
    let media = fixture.0.join("media");
    let moved = fixture.0.join("moved");
    let other = fixture.0.join("other");
    fs::create_dir(&other).unwrap();
    let (mut worker, storage) = fixture.start_config(
        "immich: {serverApiUrl: 'https://synthetic.invalid/api', apiKey: synthetic-worker}
watch:
  sources:
    - {path: ../media, syncMode: uploadNew, extensions: [jpg]}
    - {path: ../other, syncMode: uploadNew, extensions: [jpg]}
",
        1,
    );
    worker
        .resume_uploads(Directory::open_root(&profile).unwrap(), &profile, &[51; 32])
        .unwrap();
    worker.oldest_first = true;
    worker.batch = 2;
    let server = Server::default();
    worker.scan_with(&server).await.unwrap();
    write_upload_at(&media.join("held.jpg"), b"sent", 1_600_000_000);
    write_upload_at(&other.join("other.jpg"), b"other", 1_600_000_001);
    worker.scan_with(&server).await.unwrap();
    let original = worker.pending_uploads.as_ref().unwrap().entries.clone();
    assert_eq!(original.len(), 2);
    server.on_upload.replace(Some(Box::new(move || {
        write_upload_at(&media.join("held.jpg"), b"edit", 1_600_000_000);
        fs::rename(media, moved).unwrap();
    })));
    advance(&mut worker);
    let report = worker.scan_with(&server).await.unwrap();
    assert_eq!((report.uploaded, report.failed), (1, 1));
    assert!(report.errors[0].contains("held.jpg"));
    assert_eq!(
        *server.uploads.borrow(),
        [b"sent".to_vec(), b"other".to_vec()]
    );
    assert!(fixture.mapping(&worker, "held.jpg").is_none());
    let saved = pending::Journal::open(
        Directory::open_root(&profile).unwrap(),
        &profile,
        &[51; 32],
        &worker.account,
    )
    .unwrap()
    .entries;
    assert_eq!(saved.len(), 1);
    let (key, stamp) = saved.first_key_value().unwrap();
    assert_eq!(original.get(key), Some(stamp));
    storage.shutdown().unwrap();
}

#[cfg(target_os = "linux")]
#[tokio::test]
async fn resumed_upload_detects_an_in_place_edit_while_waiting_for_the_reply() {
    if restart_ran_in_child() {
        return;
    }
    for next in [
        AfterReply::Scan,
        AfterReply::Stop {
            baseline_first: false,
        },
        AfterReply::Stop {
            baseline_first: true,
        },
        AfterReply::Reopen,
        AfterReply::ReopenAfterRename,
        AfterReply::ReopenAfterResize,
        AfterReply::ReopenAfterRefusal,
    ] {
        resumed_upload_replacement(ReplacementTime::DuringTransfer(next)).await;
    }
}

#[cfg(target_os = "linux")]
#[derive(Clone, Copy)]
enum AfterReply {
    Scan,
    Stop { baseline_first: bool },
    Reopen,
    ReopenAfterRename,
    ReopenAfterResize,
    ReopenAfterRefusal,
}

#[tokio::test]
async fn resumed_upload_detects_a_live_replacement_after_the_last_retry() {
    if restart_ran_in_child() {
        return;
    }
    for stop in [false, true] {
        resumed_upload_replacement(ReplacementTime::AfterFailure { stop }).await;
    }
}

enum ReplacementTime {
    AfterResume,
    BeforeStop,
    BeforeTransfer {
        baseline_first: bool,
    },
    #[cfg(target_os = "linux")]
    DuringTransfer(AfterReply),
    AfterFailure {
        stop: bool,
    },
}

async fn resumed_upload_replacement(when: ReplacementTime) {
    let fixture = Fixture::new();
    let profile = fixture.0.join("profile");
    let start = |sequence| {
        let (mut worker, storage) = fixture.start("uploadNew", sequence);
        worker
            .resume_uploads(Directory::open_root(&profile).unwrap(), &profile, &[51; 32])
            .unwrap();
        (worker, storage)
    };
    let server = Server::default();
    let live = fixture.0.join("media/live.jpg");
    let offline = fixture.0.join("media/offline.jpg");
    let modified = 1_720_000_000;
    // A changed transfer pauses the rest of the batch, including any unchecked
    // baseline. Order the two candidates explicitly instead of relying on readdir.
    let offline_time = match when {
        #[cfg(target_os = "linux")]
        ReplacementTime::DuringTransfer(AfterReply::Stop { baseline_first }) => {
            if baseline_first {
                modified - 1
            } else {
                modified + 1
            }
        }
        ReplacementTime::BeforeTransfer {
            baseline_first: true,
        } => modified - 1,
        ReplacementTime::BeforeTransfer {
            baseline_first: false,
        } => modified + 1,
        _ => modified,
    };
    let staged = fixture.0.join("replacement.jpg");
    let replace = move |path: &Path, bytes: &[u8], timestamp| {
        write_upload_at(&staged, bytes, timestamp);
        fs::rename(&staged, path).unwrap();
    };
    let (mut worker, storage) = start(1);
    worker.scan_with(&server).await.unwrap();
    write_upload_at(&live, b"AAAA", modified);
    write_upload_at(&offline, b"BBBB", offline_time);
    let gate = matches!(when, ReplacementTime::BeforeTransfer { .. });
    if gate {
        write_upload_at(&fixture.0.join("media/gate.jpg"), b"gate", modified - 2);
    }
    worker.stop_signal().store(true, Ordering::Release);
    worker.preserve_uploads_on_stop().unwrap();
    assert_eq!(
        worker.pending_uploads.as_ref().unwrap().entries.len(),
        2 + usize::from(gate)
    );
    drop(worker);
    storage.shutdown().unwrap();

    // Both replacements preserve size and mtime. Only one was made while watching.
    replace(&offline, b"CCCC", offline_time);
    let (mut worker, mut storage) = start(2);
    worker.scan_with(&server).await.unwrap();
    assert_eq!(
        worker.pending_uploads.as_ref().unwrap().entries.len(),
        1 + usize::from(gate)
    );
    assert!(server.uploads.borrow().is_empty());
    let expected = match when {
        #[cfg(target_os = "linux")]
        ReplacementTime::DuringTransfer(AfterReply::ReopenAfterResize) => b"resized".as_slice(),
        _ => b"DDDD".as_slice(),
    };
    match when {
        ReplacementTime::AfterResume => {
            // Even when the original has settled, the replacement has not.
            advance(&mut worker);
            replace(&live, b"DDDD", modified);
            let report = worker.scan_with(&server).await.unwrap();
            assert_eq!((report.uploaded, report.pending), (0, 1));
            assert!(server.uploads.borrow().is_empty());
            assert!(fixture.mapping(&worker, "live.jpg").is_none());
        }
        ReplacementTime::BeforeStop => {
            replace(&live, b"DDDD", modified);
            worker.stop_signal().store(true, Ordering::Release);
            worker.preserve_uploads_on_stop().unwrap();
            drop(worker);
            storage.shutdown().unwrap();
            (worker, storage) = start(3);
            worker.scan_with(&server).await.unwrap();
        }
        #[cfg(target_os = "linux")]
        ReplacementTime::DuringTransfer(next) => {
            let signal = worker.stop_signal();
            let stop = matches!(next, AfterReply::Stop { .. });
            if stop {
                worker.oldest_first = true;
            }
            let refused = matches!(next, AfterReply::ReopenAfterRefusal);
            if refused {
                server.refuse_album.set(Some("Test"));
            }
            server.on_upload.replace(Some(Box::new(move || {
                if matches!(next, AfterReply::ReopenAfterRename) {
                    replace(&live, expected, modified);
                } else {
                    write_upload_at(&live, expected, modified);
                }
                if stop {
                    signal.store(true, Ordering::Release);
                }
            })));
            advance(&mut worker);
            let report = worker.scan_with(&server).await.unwrap();
            assert_eq!(server.uploads.take(), [b"AAAA".to_vec()]);
            // Stop leaves a later baseline check pending alongside the live edit.
            let deferred = if let AfterReply::Stop { baseline_first } = next {
                assert_eq!(report.unchanged, usize::from(baseline_first));
                !baseline_first
            } else {
                false
            };
            assert_eq!(
                (report.uploaded, report.failed, report.pending),
                (0, usize::from(refused), 1 + usize::from(deferred))
            );
            server.refuse_album.set(None);
            assert!(fixture.mapping(&worker, "live.jpg").is_none());
            if !matches!(next, AfterReply::Scan) {
                if stop {
                    worker.preserve_uploads_on_stop().unwrap();
                }
                // Reopen also checks the durable journal without a final inventory.
                drop(worker);
                storage.shutdown().unwrap();
                (worker, storage) = start(3);
                worker.scan_with(&server).await.unwrap();
            }
        }
        ReplacementTime::AfterFailure { stop } => {
            worker.retries = 1;
            server.fail_once.set(true);
            advance(&mut worker);
            assert_eq!(worker.scan_with(&server).await.unwrap().failed, 1);
            advance(&mut worker);
            assert_eq!(worker.scan_with(&server).await.unwrap().failed, 1);
            assert_eq!(server.uploads.take(), [b"AAAA".to_vec()]);
            replace(&live, b"DDDD", modified);
            if stop {
                worker.stop_signal().store(true, Ordering::Release);
                worker.preserve_uploads_on_stop().unwrap();
                drop(worker);
                storage.shutdown().unwrap();
                (worker, storage) = start(3);
            }
            let report = worker.scan_with(&server).await.unwrap();
            // A restart also schedules the offline file for a baseline check.
            assert_eq!(
                (report.uploaded, report.failed, report.pending),
                (0, 0, 1 + usize::from(stop))
            );
            assert!(server.uploads.borrow().is_empty());
        }
        ReplacementTime::BeforeTransfer { baseline_first } => {
            worker.oldest_first = true;
            worker.batch = 2;
            server
                .on_upload
                .replace(Some(Box::new(move || replace(&live, b"DDDD", modified))));
            advance(&mut worker);
            let report = worker.scan_with(&server).await.unwrap();
            assert_eq!((report.uploaded, report.failed), (1, 0));
            assert_eq!(report.pending, if baseline_first { 1 } else { 2 });
            assert_eq!(report.unchanged, usize::from(baseline_first));
            assert_eq!(worker.pending_uploads.as_ref().unwrap().entries.len(), 1);
            assert_eq!(server.uploads.take(), [b"gate".to_vec()]);
            assert!(fixture.mapping(&worker, "live.jpg").is_none());
        }
    }
    advance(&mut worker);
    let report = worker.scan_with(&server).await.unwrap();
    assert_eq!((report.uploaded, report.failed, report.pending), (1, 0, 0));
    assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 0);
    assert_eq!(*server.uploads.borrow(), [expected.to_vec()]);
    assert!(fixture.mapping(&worker, "live.jpg").is_some());
    assert!(fixture.mapping(&worker, "offline.jpg").is_none());
    assert!(!worker.has_pending_uploads().unwrap());
    storage.shutdown().unwrap();
}

#[tokio::test]
async fn final_inventory_preserves_filtered_arrivals_and_live_edits_only() {
    if restart_ran_in_child() {
        return;
    }
    let fixture = Fixture::new();
    fixture.write("unchanged.jpg", b"already there");
    fixture.write("changed.jpg", b"old version");
    let replaced_baseline = fixture.0.join("media/atomic.jpg");
    write_upload_at(&replaced_baseline, b"AAAA", 1_720_000_000);
    let server = Server::default();
    let profile = fixture.0.join("profile");
    let open = |worker: &mut UploadWorker| {
        worker
            .resume_uploads(Directory::open_root(&profile).unwrap(), &profile, &[51; 32])
            .unwrap();
    };
    let (mut worker, storage) = fixture.start("uploadNew", 1);
    open(&mut worker);
    worker.scan_with(&server).await.unwrap();
    let staged = fixture.0.join("replacement.jpg");
    write_upload_at(&staged, b"BBBB", 1_720_000_000);
    fs::rename(staged, replaced_baseline).unwrap();
    fixture.write("holidays/late.jpg", b"late arrival");
    fixture.write("changed.jpg", b"new version before stop");
    fixture.write("replaced.jpg", b"original");
    fixture.write("temp-1.jpg", b"excluded filename");
    fixture.write("holidays/cache/excluded.jpg", b"excluded directory");
    worker.stop_requested.store(true, Ordering::Release);
    worker.scan_with(&server).await.unwrap();
    assert!(worker.pending_uploads.as_ref().unwrap().entries.is_empty());
    assert!(
        !worker.sources[0]
            .files
            .contains_key(Path::new("holidays/late.jpg"))
    );
    assert!(server.uploads.borrow().is_empty());
    worker.preserve_uploads_on_stop().unwrap();
    assert_eq!(worker.pending_uploads.as_ref().unwrap().entries.len(), 4);
    assert!(fixture.mapping(&worker, "holidays/late.jpg").is_none());
    drop(worker);
    storage.shutdown().unwrap();

    fs::rename(
        fixture.0.join("media/replaced.jpg"),
        fixture.0.join("media/replaced.bak"),
    )
    .unwrap();
    fixture.write("replaced.jpg", b"replaced");
    fixture.write("offline.jpg", b"arrived after stop");
    let (mut worker, storage) = fixture.start("uploadNew", 2);
    open(&mut worker);
    worker.scan_with(&server).await.unwrap();
    advance(&mut worker);
    let report = worker.scan_with(&server).await.unwrap();
    assert_eq!((report.uploaded, report.failed), (3, 0));
    let mut bytes = server.uploads.take();
    bytes.sort();
    assert_eq!(
        bytes,
        [
            b"BBBB".to_vec(),
            b"late arrival".to_vec(),
            b"new version before stop".to_vec()
        ]
    );
    storage.shutdown().unwrap();
}

#[tokio::test]
async fn final_inventory_refuses_an_unavailable_source_or_missing_baseline() {
    let fixture = Fixture::new();
    let (mut worker, storage) = fixture.start("uploadNew", 1);
    let profile = fixture.0.join("profile");
    worker
        .resume_uploads(Directory::open_root(&profile).unwrap(), &profile, &[51; 32])
        .unwrap();
    assert!(
        worker
            .preserve_uploads_on_stop()
            .unwrap_err()
            .to_string()
            .contains("no completed local inventory")
    );
    worker.scan_with(&Server::default()).await.unwrap();
    worker.sources[0].path = fixture.0.join("unavailable");
    let message = worker.preserve_uploads_on_stop().unwrap_err().to_string();
    assert!(message.contains("unavailable"), "{message}");
    storage.shutdown().unwrap();
}

#[test]
fn upload_queue_recovers_latest_complete_generation_and_checks_its_contents() {
    let fixture = Fixture::new();
    let home = fixture.0.join("profile");
    let directory = Directory::open_root(&home).unwrap();
    let profile = [37; 32];
    let first_scope = [1; 32];
    let other_scope = [2; 32];
    let media = Directory::open_root(&fixture.0.join("media"))
        .unwrap()
        .directory_identity()
        .unwrap();
    let absent_media = directory.directory_identity().unwrap();
    let key = |s, r, p| pending::key(s, r, Path::new(p));
    let current = key(&first_scope, media, "first.jpg");
    let removed = key(&first_scope, media, "removed.jpg");
    let elsewhere = key(&first_scope, absent_media, "first.jpg");
    let ignored = key(&other_scope, media, "other.jpg");
    let open = || pending::Journal::open(directory.clone(), &home, &profile, "first-account");
    let mut queue = open().unwrap();
    for k in [current, removed, elsewhere, ignored] {
        queue.remember(k, [11; 32]).unwrap();
    }
    queue.save().unwrap();
    assert!(
        pending::Journal::open(directory.clone(), &home, &profile, "different-account")
            .unwrap()
            .entries
            .is_empty()
    );
    assert!(
        pending::Journal::open(directory.clone(), &home, &[55; 32], "first-account")
            .unwrap()
            .entries
            .is_empty()
    );
    let mut queue = open().unwrap();
    queue.retain_sources(&HashSet::from([first_scope]));
    queue.retain_inventory(&first_scope, media, [Path::new("first.jpg")].into_iter());
    queue.save().unwrap();
    assert_eq!(
        open()
            .unwrap()
            .entries
            .keys()
            .copied()
            .collect::<HashSet<_>>(),
        HashSet::from([current, elsewhere])
    );
    queue.forget(&current);
    queue.save().unwrap();
    assert_eq!(
        open().unwrap().entries.keys().copied().collect::<Vec<_>>(),
        vec![elsewhere]
    );
    let newest = fs::read_dir(&home)
        .unwrap()
        .map(|e| e.unwrap().path())
        .find(|p| {
            p.file_name()
                .unwrap()
                .to_string_lossy()
                .ends_with("-1.pending")
        })
        .unwrap();
    let mut corrupt = fs::read(&newest).unwrap();
    corrupt[48] ^= 1;
    fs::write(&newest, &corrupt).unwrap();
    assert!(matches!(open(), Err(e) if e.kind() == io::ErrorKind::InvalidData));
    assert_eq!(fs::read(newest).unwrap(), corrupt);
}

#[tokio::test]
async fn cleanup_deferral_and_an_independent_upload_keep_the_failed_album_pull_visible() {
    let fixture = Fixture::new();
    for folder in ["cleanup", "mirror"] {
        fs::create_dir(fixture.0.join(folder)).unwrap();
    }
    let config = "immich: {serverApiUrl: 'https://synthetic.invalid/api', apiKey: synthetic-worker}
watch:
  sources:
    - {path: ../mirror, syncMode: sync, albumName: Camera, extensions: [jpg]}
    - {path: ../cleanup, syncMode: uploadAll, deleteAfterUpload: true, extensions: [jpg]}
    - {path: ../media, syncMode: uploadAll, extensions: [jpg]}";
    let (mut worker, _storage) = fixture.start_config(config, 1);
    fixture.write("inbox.jpg", b"new inbox photo");
    let server = Server::default();
    let first = worker.scan_with(&server).await.unwrap();
    assert!(first.sync_error.unwrap().contains("local removal deferred"));
    advance(&mut worker);

    // The full scan has just inventoried an independent sync source.
    let error = "The configured Immich album 'Camera' does not exist.";
    worker.last_error = Some((TransferDirection::Download, error.to_owned()));
    let report = worker.scan_with(&server).await.unwrap();
    assert_eq!(report.uploaded, 1);
    assert_eq!(report.sync_error.as_deref(), Some(error));
    assert_eq!(report.failed, 1);
    assert!(report.errors[0].contains("local removal deferred"));
    assert_eq!(&*server.uploads.borrow(), &[b"new inbox photo".to_vec()]);
}

#[tokio::test]
async fn committed_cleanup_retries_in_watch_and_verifies_the_current_file_again() {
    for watch in [false, true] {
        let fixture = Fixture::new();
        let (mut worker, storage) = fixture.start("uploadAll", 1);
        worker.sources[0].delete_after = true;
        worker.retries = 1;
        if !watch {
            worker.disable_cleanup_sweeps();
        }
        let name = "photo.jpg";
        let photo = fixture.0.join("media").join(name);
        let outside = fixture.0.join("original.jpg");
        fixture.write(name, b"sent");
        let server = Server::default();
        server.original.replace(Some(b"sent".to_vec()));
        worker.scan_with(&server).await.unwrap();
        advance(&mut worker);
        let start = Instant::now();
        let report = worker
            .scan_uploads(
                &server,
                ScanReport::default(),
                TransferObserver {
                    progress: &|_| {},
                    completed: &|transfer| {
                        let CompletedTransfer::Uploaded { path, asset_id, .. } = transfer else {
                            panic!("expected an upload");
                        };
                        assert_eq!(asset_id, Some("synthetic-asset"));
                        // This new link disqualifies the selected file after the mapping commit.
                        fs::hard_link(path, &outside).unwrap();
                    },
                },
                &HashMap::new(),
            )
            .await
            .unwrap();
        assert_eq!((report.uploaded, report.failed, report.pending), (1, 1, 0));
        assert!(report.sync_error.unwrap().contains("upload was recorded"));
        let row = fixture.mapping(&worker, name).unwrap();
        assert_eq!(row.asset_id.as_deref(), Some("synthetic-asset"));
        let account = worker.account.clone();
        let clock = || {
            committed(
                storage
                    .handle()
                    .try_get_last_successful_sync(account.clone()),
            )
            .unwrap()
        };
        assert_eq!(clock(), Some(row.last_synchronized_at_utc));
        fs::remove_file(&outside).unwrap();
        let waiting = worker.scan_with(&server).await.unwrap();
        assert_eq!(
            (waiting.uploaded, waiting.failed, waiting.pending),
            (0, 1, 0)
        );
        assert_eq!(server.uploads.borrow().len(), 1);
        if !watch {
            assert!(report.cleanup_deadline.is_none() && waiting.cleanup_deadline.is_none());
            advance(&mut worker);
            assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 0);
            assert_eq!(fs::read(&photo).unwrap(), b"sent");
            storage.shutdown().unwrap();
            continue;
        }
        assert!(report.cleanup_deadline.unwrap() >= start + CLEANUP_RETRY_INTERVAL);
        assert_eq!(waiting.cleanup_deadline, report.cleanup_deadline);
        server.fail_once.set(true);
        advance(&mut worker);
        let unavailable = worker.scan_with(&server).await.unwrap();
        assert_eq!((unavailable.uploaded, unavailable.failed), (0, 1));
        assert!(unavailable.cleanup_deadline.is_some());
        assert_eq!(clock(), Some(row.last_synchronized_at_utc));

        let modified = fs::metadata(&photo).unwrap().modified().unwrap();
        fs::rename(&photo, &outside).unwrap();
        fixture.write(name, b"next");
        fs::File::options()
            .write(true)
            .open(&photo)
            .unwrap()
            .set_modified(modified)
            .unwrap();
        server.returned_id.set(Some("replacement-id"));
        advance(&mut worker);
        let mismatch = worker.scan_with(&server).await.unwrap();
        assert_eq!((mismatch.uploaded, mismatch.failed), (0, 1));
        assert_eq!(fs::read(&photo).unwrap(), b"next");
        assert_eq!(fixture.mapping(&worker, name).unwrap(), row);
        assert_eq!(clock(), Some(row.last_synchronized_at_utc));

        server.original.replace(Some(b"next".to_vec()));
        advance(&mut worker);
        let recovered = worker.scan_with(&server).await.unwrap();
        assert_eq!(
            (recovered.uploaded, recovered.failed, recovered.pending),
            (1, 0, 0)
        );
        assert!(clock().unwrap() >= row.last_synchronized_at_utc);
        assert!(!photo.exists() && fixture.mapping(&worker, name).is_none());
        assert_eq!(fs::read(&outside).unwrap(), b"sent");
        assert_eq!(
            &*server.original_requests.borrow(),
            &["synthetic-asset", "replacement-id", "replacement-id"]
        );
        assert!(recovered.cleanup_deadline.is_none());
        assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 0);
        assert_eq!(
            &*server.uploads.borrow(),
            &[b"sent", b"sent", b"next", b"next"]
        );
        storage.shutdown().unwrap();
    }
}

#[tokio::test]
async fn an_older_cleanup_deadline_gets_the_next_single_file_batch() {
    let fixture = Fixture::new();
    let (mut worker, storage) = fixture.start("uploadAll", 1);
    worker.sources[0].delete_after = true;
    let server = Server::default();
    server.original.replace(Some(b"sent".to_vec()));
    let modified = SystemTime::now();
    for name in ["a.jpg", "b.jpg"] {
        fixture.write(name, b"sent");
        fs::File::options()
            .write(true)
            .open(fixture.0.join("media").join(name))
            .unwrap()
            .set_modified(modified)
            .unwrap();
    }
    worker.scan_with(&server).await.unwrap();
    advance(&mut worker);
    let report = worker
        .scan_uploads(
            &server,
            ScanReport::default(),
            TransferObserver {
                progress: &|_| {},
                completed: &|transfer| {
                    if let CompletedTransfer::Uploaded { path, .. } = transfer {
                        fs::hard_link(path, fixture.0.join(path.file_name().unwrap())).unwrap();
                    }
                },
            },
            &HashMap::new(),
        )
        .await
        .unwrap();
    assert_eq!((report.uploaded, report.failed), (2, 2));
    fs::remove_file(fixture.0.join("b.jpg")).unwrap();
    worker.batch = 1;
    // Both are overdue. The first filename has already had a more recent turn.
    let now = Instant::now();
    for (name, age) in [("a.jpg", 1), ("b.jpg", 2)] {
        let observed = worker.sources[0].files.get_mut(Path::new(name)).unwrap();
        let State::CleanupPending { due, .. } = &mut observed.state else {
            panic!("expected a committed upload awaiting cleanup");
        };
        *due = now - Duration::from_secs(age);
    }
    let next = worker.scan_with(&server).await.unwrap();
    assert_eq!((next.uploaded, next.failed, next.pending), (1, 0, 1));
    assert!(fixture.mapping(&worker, "b.jpg").is_none());
    assert!(!fixture.0.join("media/b.jpg").exists());
    assert!(fixture.mapping(&worker, "a.jpg").is_some());
    assert_eq!(fs::read(fixture.0.join("media/a.jpg")).unwrap(), b"sent");
    storage.shutdown().unwrap();
}

#[tokio::test]
async fn cleanup_requires_a_fresh_id_and_matching_original_after_each_restart() {
    if restart_ran_in_child() {
        return;
    }
    let fixture = Fixture::new();
    let photo = fixture.0.join("media/photo.jpg");
    fixture.write("photo.jpg", b"sent");
    let server = Server::default();
    for sequence in 1..=3 {
        let (mut worker, storage) = fixture.start("uploadAll", sequence);
        worker.sources[0].delete_after = true;
        worker.sources[0].album.clear();
        server.missing_id.set(sequence == 1);
        server.original.replace(Some(if sequence == 2 {
            b"else".to_vec()
        } else {
            b"sent".to_vec()
        }));
        worker.scan_with(&server).await.unwrap();
        advance(&mut worker);
        let report = worker.scan_with(&server).await.unwrap();
        if sequence < 3 {
            assert_eq!((report.failed, report.uploaded, report.pending), (1, 0, 0));
            assert_eq!(fs::read(&photo).unwrap(), b"sent");
            assert!(fixture.mapping(&worker, "photo.jpg").is_none());
            assert!(
                committed(
                    storage
                        .handle()
                        .try_get_last_successful_sync(worker.account.clone())
                )
                .unwrap()
                .is_none()
            );
            advance(&mut worker);
            worker.scan_with(&server).await.unwrap();
            assert_eq!(server.uploads.borrow().len(), sequence as usize);
        } else {
            assert_eq!((report.failed, report.uploaded), (0, 1));
            assert!(!photo.exists());
        }
        storage.shutdown().unwrap();
    }
    assert_eq!(
        &*server.original_requests.borrow(),
        &["synthetic-asset", "synthetic-asset"]
    );
}

#[tokio::test]
async fn album_upload_retries_an_incomplete_receipt_before_mapping_or_cleanup() {
    for cleanup in [false, true] {
        let fixture = Fixture::new();
        let (mut worker, storage) = fixture.start("uploadAll", 1);
        worker.sources[0].delete_after = cleanup;
        worker.retries = 2;
        let server = Server::default();
        server.missing_id.set(true);
        server.original.replace(Some(b"sent".to_vec()));
        fixture.write("photo.jpg", b"sent");
        let photo = fixture.0.join("media/photo.jpg");
        worker.scan_with(&server).await.unwrap();
        advance(&mut worker);
        let first = worker.scan_with(&server).await.unwrap();
        assert_eq!((first.uploaded, first.failed, first.pending), (0, 1, 1));
        assert!(server.placements.borrow().is_empty());
        assert!(server.original_requests.borrow().is_empty());
        assert_eq!(fs::read(&photo).unwrap(), b"sent");
        assert!(fixture.mapping(&worker, "photo.jpg").is_none());
        assert!(
            committed(
                storage
                    .handle()
                    .try_get_last_successful_sync(worker.account.clone())
            )
            .unwrap()
            .is_none()
        );

        server.missing_id.set(false);
        advance(&mut worker);
        let retry = worker.scan_with(&server).await.unwrap();
        assert_eq!((retry.uploaded, retry.failed, retry.pending), (1, 0, 0));
        assert_eq!(
            &*server.uploads.borrow(),
            &[b"sent".to_vec(), b"sent".to_vec()]
        );
        assert_eq!(&*server.placements.borrow(), &["Test"]);
        if cleanup {
            assert_eq!(&*server.original_requests.borrow(), &["synthetic-asset"]);
            assert!(!photo.exists() && fixture.mapping(&worker, "photo.jpg").is_none());
        } else {
            assert!(server.original_requests.borrow().is_empty());
            assert_eq!(fs::read(&photo).unwrap(), b"sent");
            let row = fixture.mapping(&worker, "photo.jpg").unwrap();
            assert_eq!(row.asset_id.as_deref(), Some("synthetic-asset"));
            assert_eq!(row.album_name, "Test");
        }
        assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 0);
        storage.shutdown().unwrap();
    }
}

#[tokio::test]
async fn upload_without_cleanup_accepts_an_acknowledgement_without_an_asset_id() {
    let fixture = Fixture::new();
    let (mut worker, storage) = fixture.start("uploadAll", 1);
    worker.sources[0].album.clear();
    let server = Server::default();
    server.missing_id.set(true);
    fixture.write("photo.jpg", b"keep");
    worker.scan_with(&server).await.unwrap();
    advance(&mut worker);
    let report = worker.scan_with(&server).await.unwrap();
    assert_eq!((report.failed, report.uploaded), (0, 1));
    assert!(server.original_requests.borrow().is_empty());
    assert_eq!(
        fs::read(fixture.0.join("media/photo.jpg")).unwrap(),
        b"keep"
    );
    storage.shutdown().unwrap();
}

#[tokio::test]
async fn upload_new_observes_baseline_changes_and_preserves_restart_history() {
    if restart_ran_in_child() {
        return;
    }
    let fixture = Fixture::new();
    fixture.write("old.jpg", b"baseline");
    let (mut worker, storage) = fixture.start("uploadNew", 1);
    let server = Server::default();
    assert_eq!(worker.scan_with(&server).await.unwrap().pending, 1);
    advance(&mut worker);
    assert_eq!(worker.scan_with(&server).await.unwrap().unchanged, 1);
    assert!(server.uploads.borrow().is_empty());

    fixture.write("holidays/photo.JPG", b"new");
    fixture.write("holidays/temp-1.jpg", b"excluded");
    fixture.write("holidays/cache/private.jpg", b"excluded");
    fixture.write("ignored.gif", b"excluded");
    assert_eq!(worker.scan_with(&server).await.unwrap().pending, 1);
    fixture.write("holidays/photo.JPG", b"still writing");
    advance(&mut worker);
    assert_eq!(worker.scan_with(&server).await.unwrap().pending, 1);
    advance(&mut worker);
    assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 1);
    assert_eq!(&*server.uploads.borrow(), &[b"still writing".to_vec()]);
    assert_eq!(&*server.placements.borrow(), &["Test"]);
    let remote = fixture.mapping(&worker, "holidays/photo.JPG").unwrap();
    assert_eq!(remote.asset_id.as_deref(), Some("synthetic-asset"));
    assert_eq!(remote.file_size, 13);
    let clock = committed(
        storage
            .handle()
            .try_get_last_successful_sync(worker.account.clone()),
    )
    .unwrap();
    assert_eq!(clock, Some(remote.last_synchronized_at_utc));
    drop(worker);
    storage.shutdown().unwrap();

    let (mut worker, storage) = fixture.start("uploadAll", 2);
    worker.scan_with(&server).await.unwrap();
    advance(&mut worker);
    let report = worker.scan_with(&server).await.unwrap();
    assert_eq!(report.errors, Vec::<String>::new());
    assert_eq!((report.uploaded, report.unchanged), (1, 1));
    assert_eq!(
        &*server.uploads.borrow(),
        &[b"still writing".to_vec(), b"baseline".to_vec()]
    );
    fs::remove_file(fixture.0.join("media/holidays/photo.JPG")).unwrap();
    worker.scan_with(&server).await.unwrap();
    assert!(fixture.mapping(&worker, "holidays/photo.JPG").is_none());
    assert!(fixture.mapping(&worker, "old.jpg").is_some());
    storage.shutdown().unwrap();
}

#[tokio::test]
async fn transient_error_retries_and_preserves_local_file_and_mapping_boundary() {
    let fixture = Fixture::new();
    fixture.write("test.jpg", b"synthetic bytes");
    let (mut worker, storage) = fixture.start("uploadAll", 1);
    let server = Server::default();
    server.fail_once.set(true);
    worker.scan_with(&server).await.unwrap();
    advance(&mut worker);
    let failed = worker.scan_with(&server).await.unwrap();
    assert_eq!((failed.failed, failed.uploaded, failed.pending), (1, 0, 1));
    assert!(fixture.mapping(&worker, "test.jpg").is_none());
    assert_eq!(worker.scan_with(&server).await.unwrap().pending, 1);
    advance(&mut worker);
    assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 1);
    assert!(fixture.mapping(&worker, "test.jpg").is_some());
    assert_eq!(
        fs::read(fixture.0.join("media/test.jpg")).unwrap(),
        b"synthetic bytes"
    );
    storage.shutdown().unwrap();
}

#[tokio::test]
async fn overlapping_upload_retries_only_the_owner_and_keeps_its_mapping_after_reordering() {
    if restart_ran_in_child() {
        return;
    }
    let fixture = Fixture::new();
    let file = "holidays/shared.jpg";
    fixture.write(file, b"before");
    let parent = "    - {path: ../media, syncMode: uploadAll, albumName: Parent, includeSubdirectories: true, extensions: [jpg]}";
    let child = "    - {path: ../media/holidays, syncMode: uploadAll, albumName: Child, deleteAfterUpload: true, extensions: [jpg]}";
    let config = |first, second| {
        format!(
            "immich: {{serverApiUrl: 'https://synthetic.invalid/api', apiKey: synthetic-worker}}\nwatch:\n  maxBatchSize: 1\n  sources:\n{first}\n{second}\n"
        )
    };
    let server = Server::default();
    let (mut worker, storage) = fixture.start_config(&config(parent, child), 1);
    server.fail_once.set(true);
    worker.scan_with(&server).await.unwrap();
    advance(&mut worker);
    let failed = worker.scan_with(&server).await.unwrap();
    assert_eq!((failed.failed, failed.uploaded, failed.pending), (1, 0, 1));
    let waiting = worker.scan_with(&server).await.unwrap();
    assert_eq!(waiting.pending, 1);
    assert_eq!(server.uploads.borrow().len(), 1);
    advance(&mut worker);
    let done = worker.scan_with(&server).await.unwrap();
    assert_eq!((done.failed, done.uploaded), (0, 1));
    assert_eq!(server.uploads.borrow().len(), 2);
    assert_eq!(&*server.placements.borrow(), &["Parent"]);
    let old = fixture.mapping(&worker, file).unwrap();
    storage.shutdown().unwrap();

    let (mut worker, storage) = fixture.start_config(&config(child, parent), 2);
    worker.scan_with(&server).await.unwrap();
    advance(&mut worker);
    assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 0);
    assert_eq!(&*server.placements.borrow(), &["Parent", "Child", "Parent"]);
    assert_eq!(fixture.mapping(&worker, file).unwrap().rowid, old.rowid);
    fixture.write(file, b"a later ordinary edit");
    worker.scan_with(&server).await.unwrap();
    advance(&mut worker);
    assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 1);
    assert_eq!(
        &*server.uploads.borrow(),
        &[
            b"before".to_vec(),
            b"before".to_vec(),
            b"a later ordinary edit".to_vec()
        ]
    );
    let latest = fixture.mapping(&worker, file).unwrap();
    assert_eq!(latest.rowid, old.rowid);
    assert_eq!(latest.album_name, "Child");
    let secondary = worker.sources[0]
        .mapping()
        .unwrap()
        .clone()
        .file("shared.jpg")
        .unwrap();
    assert!(
        committed(storage.handle().try_get_mapping(secondary, READ_ONE))
            .unwrap()
            .is_none()
    );
    assert_eq!(
        fs::read(fixture.0.join("media").join(file)).unwrap(),
        b"a later ordinary edit"
    );
    assert!(server.original_requests.borrow().is_empty());
    storage.shutdown().unwrap();
}

const SHARED_YAML: &str = "immich: {serverApiUrl: 'https://synthetic.invalid/api', apiKey: synthetic-worker}
watch:
  sources:
    - {path: ../media, syncMode: uploadAll, albumName: Parent, includeSubdirectories: true, extensions: [jpg]}
    - {path: ../media/holidays, syncMode: uploadAll, albumName: Child, extensions: [jpg]}";

// Reopen a mapping written under the parent folder by itself, optionally
// reproducing an earlier prototype that also wrote a second source label.
async fn old_shared_fixture(duplicate: bool) -> (Fixture, Server, i64) {
    let fixture = Fixture::new();
    let file = "holidays/old.jpg";
    fixture.write(file, b"old");
    let (mut original, storage) = fixture.start("uploadAll", 1);
    let server = Server::default();
    original.scan_with(&server).await.unwrap();
    advance(&mut original);
    assert_eq!(original.scan_with(&server).await.unwrap().uploaded, 1);
    let mut existing = fixture.mapping(&original, file).unwrap();
    let original_rowid = existing.rowid;
    drop(original);
    storage.shutdown().unwrap();
    if duplicate {
        // The old duplicate belongs to the second configured root. Use that
        // root's native evidence when seeding the historical database row.
        let (shared, storage) = fixture.start_config(SHARED_YAML, 2);
        let child = &shared.sources[1];
        existing.source_path = child.path.to_str().unwrap().into();
        existing.relative_path = "old.jpg".into();
        existing.album_name = "Child".into();
        let duplicate = child.mapping().unwrap().validate_stored(&existing).unwrap();
        committed(storage.handle().try_upsert_mapping(duplicate)).unwrap();
        storage.shutdown().unwrap();
    }
    (fixture, server, original_rowid)
}

fn change_synthetic_row(database: &Path, sql: &str, rowid: i64) {
    let python = if cfg!(windows) { "python" } else { "python3" };
    let success = Command::new(python)
        .args(["-I", "-c", "import sqlite3,sys; db=sqlite3.connect(sys.argv[1]); assert db.execute(sys.argv[2], (int(sys.argv[3]),)).rowcount == 1; db.commit()"])
        .arg(database).arg(sql).arg(rowid.to_string()).status().unwrap();
    assert!(success.success());
}

#[tokio::test]
async fn shared_cleanup_reconciles_old_mappings_with_the_newly_verified_asset() {
    if restart_ran_in_child() {
        return;
    }
    let (fixture, server, _) = old_shared_fixture(false).await;
    let yaml = SHARED_YAML.replace(
        "syncMode: uploadAll,",
        "syncMode: uploadAll, deleteAfterUpload: true,",
    );
    let (mut worker, storage) = fixture.start_config(&yaml, 2);
    worker.retries = 1;
    let relative = "holidays/old.jpg";
    let photo = fixture.0.join("media").join(relative);
    let first = fixture.mapping(&worker, relative).unwrap();
    assert_eq!(first.asset_id.as_deref(), Some("synthetic-asset"));
    let modified = fs::metadata(&photo).unwrap().modified().unwrap();
    let outside = fixture.0.join("moved.jpg");
    fs::rename(&photo, &outside).unwrap();
    fixture.write(relative, b"new");
    fs::File::options()
        .write(true)
        .open(&photo)
        .unwrap()
        .set_modified(modified)
        .unwrap();
    server.returned_id.set(Some("replacement-id"));
    server.original.replace(Some(b"old".to_vec()));
    server.placements.borrow_mut().clear();
    worker.scan_with(&server).await.unwrap();
    advance(&mut worker);
    let different = worker.scan_with(&server).await.unwrap();
    assert_eq!((different.failed, different.uploaded), (1, 0));
    assert!(server.placements.borrow().is_empty());
    assert_eq!(fixture.mapping(&worker, relative).as_ref(), Some(&first));

    server.original.replace(Some(b"new".to_vec()));
    server.refuse_album.set(Some("Child"));
    advance(&mut worker);
    let refused = worker.scan_with(&server).await.unwrap();
    assert_eq!((refused.failed, refused.uploaded), (1, 0));
    assert_eq!(&*server.placements.borrow(), &["Parent", "Child"]);
    assert_eq!(fs::read(&photo).unwrap(), b"new");
    assert_eq!(fixture.mapping(&worker, relative).as_ref(), Some(&first));
    assert_eq!(
        committed(
            storage
                .handle()
                .try_get_last_successful_sync(worker.account.clone())
        )
        .unwrap(),
        Some(first.last_synchronized_at_utc)
    );

    server.refuse_album.set(None);
    advance(&mut worker);
    let complete = worker.scan_with(&server).await.unwrap();
    assert_eq!((complete.failed, complete.uploaded), (0, 1));
    assert_eq!(
        &*server.placements.borrow(),
        &["Parent", "Child", "Parent", "Child"]
    );
    assert_eq!(&*server.original_requests.borrow(), &["replacement-id"; 3]);
    assert_eq!(&*server.uploads.borrow(), &[b"old", b"new", b"new", b"new"]);
    assert!(fixture.mapping(&worker, relative).is_none());
    assert!(!photo.exists());
    assert_eq!(fs::read(&outside).unwrap(), b"old");
    fixture.write("holidays/first.jpg", b"first");
    server.original.replace(Some(b"first".to_vec()));
    server.returned_id.set(Some("first-id"));
    server.placements.borrow_mut().clear();
    worker.scan_with(&server).await.unwrap();
    advance(&mut worker);
    assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 1);
    assert_eq!(&*server.placements.borrow(), &["Parent"]);
    assert!(!fixture.0.join("media/holidays/first.jpg").exists());
    storage.shutdown().unwrap();
}

#[tokio::test]
async fn cleanup_after_an_album_edit_assigns_the_replacement_to_its_new_album() {
    if restart_ran_in_child() {
        return;
    }
    for pending_edit in [false, true] {
        check_cleanup_after_album_edit(pending_edit).await;
    }
}

async fn check_cleanup_after_album_edit(pending_edit: bool) {
    let fixture = Fixture::new();
    let yaml = "immich: {serverApiUrl: 'https://synthetic.invalid/api', apiKey: synthetic-worker}
watch:
  sources:
    - {path: ../media, syncMode: uploadAll, deleteAfterUpload: true, albumName: Before, extensions: [jpg]}";
    let (mut original, storage) = fixture.start_config(yaml, 1);
    let server = Server::default();
    server.original.replace(Some(b"old".to_vec()));
    let name = "photo.jpg";
    let photo = fixture.0.join("media").join(name);
    let outside = fixture.0.join("original.jpg");
    fixture.write(name, b"old");
    original.scan_with(&server).await.unwrap();
    advance(&mut original);
    let incomplete = original
        .scan_uploads(
            &server,
            ScanReport::default(),
            TransferObserver {
                progress: &|_| {},
                completed: &|transfer| {
                    if let CompletedTransfer::Uploaded { path, .. } = transfer {
                        fs::hard_link(path, &outside).unwrap();
                    }
                },
            },
            &HashMap::new(),
        )
        .await
        .unwrap();
    assert_eq!((incomplete.uploaded, incomplete.failed), (1, 1));
    let old = fixture.mapping(&original, name).unwrap();
    storage.shutdown().unwrap();

    let modified = fs::metadata(&photo).unwrap().modified().unwrap();
    fs::remove_file(&photo).unwrap();
    fixture.write(name, b"new");
    fs::File::options()
        .write(true)
        .open(&photo)
        .unwrap()
        .set_modified(modified)
        .unwrap();
    let updated = yaml.replace("Before", "After");
    let (mut worker, storage) = if pending_edit {
        fixture.start_config(&updated.replace("uploadAll", "uploadNew"), 2)
    } else {
        fixture.start_config(&updated, 2)
    };
    if pending_edit {
        let profile = fixture.0.join("profile");
        worker
            .resume_uploads(Directory::open_root(&profile).unwrap(), &profile, &[51; 32])
            .unwrap();
        let source = &mut worker.sources[0];
        let root = source.held_root().unwrap();
        let key = pending::key(
            &source.resume_scope,
            root.directory_identity().unwrap(),
            Path::new(name),
        );
        let stamp = source.pending_stamp(&root, Path::new(name)).unwrap();
        let journal = worker.pending_uploads.as_mut().unwrap();
        journal.remember(key, stamp).unwrap();
        journal
            .remember_edit(key, stamp, Some(pending::transfer(&old)))
            .unwrap();
        journal.save().unwrap();
    }
    server.returned_id.set(Some("new-asset"));
    worker.scan_with(&server).await.unwrap();
    advance(&mut worker);
    let unverified = worker.scan_with(&server).await.unwrap();
    assert_eq!((unverified.uploaded, unverified.failed), (0, 1));
    assert_eq!(&*server.placements.borrow(), &["Before"]);
    assert_eq!(fixture.mapping(&worker, name).as_ref(), Some(&old));
    assert_eq!(fs::read(&photo).unwrap(), b"new");
    server.original.replace(Some(b"new".to_vec()));
    advance(&mut worker);
    let recovered = worker.scan_with(&server).await.unwrap();
    assert_eq!((recovered.uploaded, recovered.failed), (1, 0));
    assert_eq!(&*server.placements.borrow(), &["Before", "After"]);
    assert_eq!(
        &*server.original_requests.borrow(),
        &["synthetic-asset", "new-asset", "new-asset"]
    );
    assert!(fixture.mapping(&worker, name).is_none());
    assert!(!photo.exists());
    assert_eq!(fs::read(&outside).unwrap(), b"old");
    storage.shutdown().unwrap();
}

#[tokio::test]
async fn shared_cleanup_assigns_identical_album_titles_once() {
    if restart_ran_in_child() {
        return;
    }
    let (fixture, server, _) = old_shared_fixture(false).await;
    let yaml = SHARED_YAML.replace("Child", "Parent").replace(
        "syncMode: uploadAll,",
        "syncMode: uploadAll, deleteAfterUpload: true,",
    );
    let (mut worker, storage) = fixture.start_config(&yaml, 2);
    server.original.replace(Some(b"old".to_vec()));
    server.placements.borrow_mut().clear();
    worker.scan_with(&server).await.unwrap();
    advance(&mut worker);
    assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 1);
    assert_eq!(&*server.placements.borrow(), &["Parent"]);
    assert!(!fixture.0.join("media/holidays/old.jpg").exists());
    storage.shutdown().unwrap();
}

#[tokio::test]
async fn existing_agreeing_shared_rows_follow_an_edit_together_and_refuse_a_stale_write() {
    if restart_ran_in_child() {
        return;
    }
    let (fixture, server, original_rowid) = old_shared_fixture(true).await;
    let file = "holidays/old.jpg";
    let child = fixture.media_source_label().join("holidays");
    let (mut worker, storage) = fixture.start_config(SHARED_YAML, 3);
    let secondary = || {
        committed(
            storage.handle().try_get_mapping(
                worker.sources[1]
                    .mapping()
                    .unwrap()
                    .clone()
                    .file("old.jpg")
                    .unwrap(),
                READ_ONE,
            ),
        )
        .unwrap()
        .unwrap()
    };
    let previous_other = secondary();
    let previous_owner = fixture.mapping(&worker, file).unwrap();
    let account = worker.account.clone();
    let clock = || {
        committed(
            storage
                .handle()
                .try_get_last_successful_sync(account.clone()),
        )
        .unwrap()
        .unwrap()
    };
    let previous_clock = clock();
    let other_rowid = previous_other.rowid;
    let handle = storage.handle();
    let owner_key = worker.sources[0]
        .mapping()
        .unwrap()
        .clone()
        .file(file)
        .unwrap();
    let completed = AtomicU64::new(0);
    let observer = TransferObserver {
        progress: &|_| {},
        completed: &|transfer| {
            let CompletedTransfer::Uploaded {
                path,
                album,
                asset_id,
            } = transfer
            else {
                panic!("unexpected download")
            };
            let saved = committed(handle.try_get_mapping(owner_key.clone(), READ_ONE))
                .unwrap()
                .unwrap();
            assert_eq!(saved.asset_id.as_deref(), asset_id);
            assert_eq!(asset_id, Some("replacement-asset"));
            assert_eq!(album, saved.album_name);
            assert_eq!(
                fs::canonicalize(path).unwrap(),
                fs::canonicalize(child.join("old.jpg")).unwrap()
            );
            completed.fetch_add(1, Ordering::Relaxed);
        },
    };
    worker.scan_with(&server).await.unwrap();
    advance(&mut worker);
    let unchanged = worker
        .scan_uploads(&server, ScanReport::default(), observer, &HashMap::new())
        .await
        .unwrap();
    assert_eq!((unchanged.uploaded, unchanged.failed), (0, 0));
    #[cfg(windows)]
    fs::rename(child.join("old.jpg"), child.join("OLD.jpg")).unwrap();
    fixture.write(file, b"replacement bytes");
    server.returned_id.set(Some("replacement-asset"));
    let database = fixture.0.join("profile/sync-state.db");
    *server.on_upload.borrow_mut() = Some(Box::new(move || {
        change_synthetic_row(
            &database,
            "UPDATE sync_entries SET album_name='concurrent metadata' WHERE rowid=?",
            other_rowid,
        );
    }));
    worker.scan_with(&server).await.unwrap();
    advance(&mut worker);
    let failed = worker
        .scan_uploads(&server, ScanReport::default(), observer, &HashMap::new())
        .await
        .unwrap();
    assert_eq!(completed.load(Ordering::Relaxed), 0);
    assert_eq!((failed.failed, failed.uploaded), (1, 0));
    assert_eq!(clock(), previous_clock);
    assert_eq!(
        fixture.mapping(&worker, file).unwrap().asset_id.as_deref(),
        Some("synthetic-asset")
    );
    // The failed CAS left the independently edited secondary and both original
    // asset IDs intact. A new attempt selects the current pair.
    let key = worker.sources[1].mapping().unwrap().clone();
    let read_secondary = || {
        committed(
            storage
                .handle()
                .try_get_mapping(key.clone().file("old.jpg").unwrap(), READ_ONE),
        )
        .unwrap()
        .unwrap()
    };
    let other = read_secondary();
    assert_eq!(other.album_name, "concurrent metadata");
    assert_eq!(other.asset_id.as_deref(), Some("synthetic-asset"));
    advance(&mut worker);
    let retried = worker
        .scan_uploads(&server, ScanReport::default(), observer, &HashMap::new())
        .await
        .unwrap();
    assert_eq!(completed.load(Ordering::Relaxed), 1);
    assert_eq!((retried.failed, retried.uploaded), (0, 1));
    let main = fixture.mapping(&worker, file).unwrap();
    let other = read_secondary();
    assert_eq!(clock(), main.last_synchronized_at_utc);
    assert_eq!(clock(), other.last_synchronized_at_utc);
    assert_eq!(
        (main.source_path.as_str(), main.relative_path.as_str()),
        (
            previous_owner.source_path.as_str(),
            previous_owner.relative_path.as_str()
        )
    );
    assert_eq!(
        (other.source_path.as_str(), other.relative_path.as_str()),
        (
            previous_other.source_path.as_str(),
            previous_other.relative_path.as_str()
        )
    );
    assert_eq!((main.rowid, other.rowid), (original_rowid, other_rowid));
    assert_eq!(
        (main.asset_id.as_deref(), other.asset_id.as_deref()),
        (Some("replacement-asset"), Some("replacement-asset"))
    );
    assert_eq!(main.file_size, b"replacement bytes".len() as u64);
    assert_eq!(main.file_size, other.file_size);
    assert_eq!(other.album_name, "concurrent metadata");
    assert_eq!(
        fs::read(fixture.0.join("media").join(file)).unwrap(),
        b"replacement bytes"
    );
    storage.shutdown().unwrap();
}

#[tokio::test]
async fn album_reassignment_does_not_restore_a_concurrently_removed_mapping() {
    if restart_ran_in_child() {
        return;
    }
    let (fixture, server, owner) = old_shared_fixture(true).await;
    let (mut worker, storage) = fixture.start_config(SHARED_YAML, 3);
    let child = worker.sources[1].mapping().unwrap().clone();
    let existing_child = committed(
        storage
            .handle()
            .try_get_mapping(child.clone().file("old.jpg").unwrap(), READ_ONE),
    )
    .unwrap()
    .unwrap();
    let database = fixture.0.join("profile/sync-state.db");
    *server.on_assign.borrow_mut() = Some(Box::new(move || {
        change_synthetic_row(&database, "DELETE FROM sync_entries WHERE rowid=?", owner);
    }));
    server.uploads.borrow_mut().clear();
    worker.scan_with(&server).await.unwrap();
    advance(&mut worker);
    let result = worker.scan_with(&server).await.unwrap();
    assert_eq!((result.uploaded, result.failed), (0, 1));
    assert!(server.uploads.borrow().is_empty());
    assert!(fixture.mapping(&worker, "holidays/old.jpg").is_none());
    assert_eq!(
        committed(
            storage
                .handle()
                .try_get_mapping(child.file("old.jpg").unwrap(), READ_ONE)
        )
        .unwrap(),
        Some(existing_child)
    );
    storage.shutdown().unwrap();
}

#[tokio::test]
async fn incomplete_upload_inventory_keeps_the_missing_files_mapping_until_a_complete_pass() {
    let fixture = Fixture::new();
    fixture.write("before.jpg", b"mapped original");
    let (mut worker, storage) = fixture.start("uploadAll", 1);
    let server = Server::default();
    worker.scan_with(&server).await.unwrap();
    advance(&mut worker);
    assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 1);
    let original = fixture.mapping(&worker, "before.jpg").unwrap();
    fs::remove_file(fixture.0.join("media/before.jpg")).unwrap();
    fixture.write("later.jpg", b"new arrival");
    worker.stop_requested.store(true, Ordering::Release);
    worker.scan_with(&server).await.unwrap();
    assert_eq!(
        fixture.mapping(&worker, "before.jpg"),
        Some(original.clone())
    );
    assert!(!worker.sources[0].files.contains_key(Path::new("later.jpg")));

    worker.stop_requested.store(false, Ordering::Release);
    let branch = fixture.0.join("media/unreadable-inventory");
    let deep: PathBuf = std::iter::repeat_n("x", 129).collect();
    fs::create_dir_all(branch.join(deep)).unwrap();
    assert_eq!(worker.scan_with(&server).await.unwrap().failed, 1);
    assert_eq!(fixture.mapping(&worker, "before.jpg"), Some(original));
    assert_eq!(server.uploads.borrow().len(), 1);
    fs::remove_dir_all(branch).unwrap();
    worker.scan_with(&server).await.unwrap();
    assert!(fixture.mapping(&worker, "before.jpg").is_none());
    advance(&mut worker);
    assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 1);
    storage.shutdown().unwrap();
}

#[tokio::test]
async fn independent_child_uploads_when_an_unrelated_tree_breaks_the_parent_inventory() {
    let fixture = Fixture::new();
    fixture.write("holidays/child.jpg", b"retained original");
    let yaml = SHARED_YAML.replace(
        "albumName: Child,",
        "albumName: Child, deleteAfterUpload: true,",
    );
    let (mut worker, storage) = fixture.start_config(&yaml, 1);
    let server = Server::default();
    server.fail_once.set(true);
    worker.scan_with(&server).await.unwrap();
    advance(&mut worker);
    assert_eq!(worker.scan_with(&server).await.unwrap().failed, 1);
    let mut unrelated = fixture.0.join("media/unrelated");
    for _ in 0..129 {
        unrelated.push("x");
    }
    fs::create_dir_all(unrelated).unwrap();
    advance(&mut worker);
    let recovered = worker.scan_with(&server).await.unwrap();
    assert_eq!(recovered.uploaded, 1);
    assert!(recovered.errors.iter().any(|e| e.contains("128 levels")));
    assert_eq!(&*server.placements.borrow(), &["Child"]);
    assert_eq!(server.uploads.borrow().len(), 2);
    assert!(server.original_requests.borrow().is_empty());
    assert_eq!(
        fs::read(fixture.0.join("media/holidays/child.jpg")).unwrap(),
        b"retained original"
    );
    assert!(fixture.mapping(&worker, "holidays/child.jpg").is_none());
    let mine = worker.sources[1]
        .mapping()
        .unwrap()
        .clone()
        .file("child.jpg")
        .unwrap();
    assert_eq!(
        committed(storage.handle().try_get_mapping(mine, READ_ONE))
            .unwrap()
            .unwrap()
            .album_name,
        "Child"
    );
    storage.shutdown().unwrap();
}

#[tokio::test]
async fn removal_retains_the_original_if_an_absent_mapping_or_repair_appears_during_upload() {
    if restart_ran_in_child() {
        return;
    }
    use ifw_persistence::repair_json::RawRepair;

    for (late_child, late_repair) in [(true, false), (false, false), (false, true)] {
        let (fixture, server, _) = old_shared_fixture(false).await;
        let yaml = SHARED_YAML.replace(
            "syncMode: uploadAll,",
            "syncMode: uploadAll, deleteAfterUpload: true,",
        );
        let (mut worker, storage) = fixture.start_config(&yaml, 2);
        let file = "holidays/old.jpg";
        let parent = &worker.sources[0];
        let child = &worker.sources[1];
        let mut late = fixture.mapping(&worker, file).unwrap();
        committed(
            storage
                .handle()
                .try_delete_mapping(parent.mapping().unwrap().clone().file(file).unwrap()),
        )
        .unwrap();
        let source = if late_child { child } else { parent };
        let mapping = source.mapping().unwrap().clone();
        let key = mapping
            .clone()
            .file(if late_child { "old.jpg" } else { file })
            .unwrap();
        late.asset_id = Some("independent-transfer".into());
        if late_child {
            late.source_path = source.path.to_str().unwrap().into();
            late.relative_path = "old.jpg".into();
        }
        let held = storage.handle();
        let late_mapping = mapping.clone();
        *server.on_upload.borrow_mut() = Some(Box::new(move || {
            if late_repair {
                let repair = late_mapping
                    .validate_repair(RawRepair {
                        original_entry: Some(repairs::raw(&late).unwrap()),
                        creation_time_utc: late.last_write_time_utc,
                        last_write_time_utc: late.last_write_time_utc,
                        content_sha256: Some(
                            repairs::digest(&mut io::Cursor::new(b"old")).unwrap(),
                        ),
                    })
                    .unwrap();
                committed(held.try_save_timestamp_repair(late_mapping, repair, None, |_| None))
                    .unwrap();
            } else {
                committed(held.try_upsert_mapping(late_mapping.validate_stored(&late).unwrap()))
                    .unwrap();
            }
        }));
        *server.original.borrow_mut() = Some(b"old".to_vec());
        server.uploads.borrow_mut().clear();
        worker.scan_with(&server).await.unwrap();
        advance(&mut worker);
        let attempted = worker.scan_with(&server).await.unwrap();
        assert_eq!((attempted.uploaded, attempted.failed), (0, 1));
        assert_eq!(&*server.uploads.borrow(), &[b"old".to_vec()]);
        assert_eq!(&*server.original_requests.borrow(), &["synthetic-asset"]);
        assert_eq!(
            fs::read(fixture.0.join("media").join(file)).unwrap(),
            b"old"
        );
        let independently_written =
            committed(storage.handle().try_get_mapping(key, READ_ONE)).unwrap();
        if late_repair {
            assert!(independently_written.is_none());
            let repairs = committed(storage.handle().try_get_timestamp_repairs(
                mapping,
                READ_ONE,
                None,
                |_| None,
            ))
            .unwrap();
            assert_eq!(repairs.len(), 1);
            assert_eq!(
                repairs[0].original_entry().asset_id(),
                Some("independent-transfer")
            );
        } else {
            assert_eq!(
                independently_written.unwrap().asset_id.as_deref(),
                Some("independent-transfer")
            );
        }
        if late_child || late_repair {
            assert!(fixture.mapping(&worker, file).is_none());
        }
        storage.shutdown().unwrap();
    }
}

#[tokio::test]
async fn child_preserves_an_ineligible_parents_tombstone_download_or_pending_repair() {
    if restart_ran_in_child() {
        return;
    }
    let cases = [
        "UPDATE sync_entries SET status=1, tombstone_expires_at_utc='2099-01-01T00:00:00.0000000+00:00' WHERE rowid=?",
        "UPDATE sync_entries SET direction=1 WHERE rowid=?",
        "INSERT INTO sync_timestamp_repairs SELECT account_scope,source_key,relative_path_key,'{}' FROM sync_entries WHERE rowid=?",
    ];
    for sql in cases {
        let (fixture, server, owner) = old_shared_fixture(false).await;
        let yaml = SHARED_YAML.replace(
            "includeSubdirectories: true",
            "includeSubdirectories: false",
        );
        let (mut worker, storage) = fixture.start_config(&yaml, 2);
        change_synthetic_row(&fixture.0.join("profile/sync-state.db"), sql, owner);
        let before = fixture.mapping(&worker, "holidays/old.jpg").unwrap();
        assert_eq!(before.rowid, owner);
        fixture.write("holidays/old.jpg", b"new contents at old name");
        server.uploads.borrow_mut().clear();
        server.placements.borrow_mut().clear();
        worker.scan_with(&server).await.unwrap();
        advance(&mut worker);
        let result = worker.scan_with(&server).await.unwrap();
        assert_eq!((result.uploaded, result.failed), (0, 1));
        assert!(server.uploads.borrow().is_empty());
        assert!(server.placements.borrow().is_empty());
        assert_eq!(fixture.mapping(&worker, "holidays/old.jpg"), Some(before));
        let child = worker.sources[1]
            .mapping()
            .unwrap()
            .clone()
            .file("old.jpg")
            .unwrap();
        assert!(
            committed(storage.handle().try_get_mapping(child, READ_ONE))
                .unwrap()
                .is_none()
        );
        storage.shutdown().unwrap();
    }
}

#[cfg(target_os = "linux")]
#[tokio::test]
async fn never_commits_an_upload_as_the_new_file_after_it_changes_in_flight() {
    let fixture = Fixture::new();
    let media = fixture.0.join("media");
    write_upload_at(&media.join("test.jpg"), b"original", 1_600_000_000);
    write_upload_at(&media.join("second.jpg"), b"second", 1_600_000_001);
    let (mut worker, storage) = fixture.start("uploadAll", 1);
    worker.batch = 1;
    worker.oldest_first = true;
    worker.enable_upload_batching(Duration::from_secs(30));
    let server = Server::default();
    server
        .change_during_upload
        .replace(Some(fixture.0.join("media/test.jpg")));
    worker.scan_with(&server).await.unwrap();
    advance(&mut worker);
    let changed = worker.scan_with(&server).await.unwrap();
    assert_eq!((changed.uploaded, changed.pending), (0, 2));
    assert_eq!(&*server.uploads.borrow(), &[b"original"]);
    assert!(fixture.mapping(&worker, "test.jpg").is_none());
    assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 1);
    advance(&mut worker);
    assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 1);
    assert_eq!(fixture.mapping(&worker, "test.jpg").unwrap().file_size, 25);
    storage.shutdown().unwrap();
}

#[test]
fn stored_sync_paths_follow_every_selected_directory_and_the_current_album() {
    let fixture = Fixture::new();
    let (mut worker, storage) = fixture.start("sync", 1);
    let source = &mut worker.sources[0];
    let nested = Path::new("Family/cache/2026/photo.jpg");
    let selected = Path::new("Family/summer/2026/photo.jpg");
    assert!(!source.selects_sync_mapping(selected, "Test"));
    assert!(source.selects_sync_mapping(Path::new("photo.jpg"), "Test"));
    source.recursive = true;
    source.album.clear();
    source
        .album_names
        .insert(source.path_key(Path::new("Family")), Some("Family".into()));
    assert!(!source.selects_sync_mapping(nested, "Family"));
    assert!(source.selects_sync_mapping(selected, "Family"));
    assert!(!source.selects_sync_mapping(selected, "Previous album"));
    assert!(!source.selects_sync_mapping(Path::new("Family/../photo.jpg"), "Family"));
    source.album_names.clear();
    assert!(!source.selects_sync_mapping(selected, "Family"));
    storage.shutdown().unwrap();
}

#[test]
fn windows_sync_path_keys_follow_the_shipping_ordinal_comparer() {
    let rules = TEXT.rules();
    let key = |s: &str| reconcile::ordinal_units(s.encode_utf16(), rules);
    assert_ne!(key("Straße.jpg"), key("Strasse.jpg"));
    assert_ne!(key("ışık.jpg"), key("IŞIK.jpg"));
    assert_eq!(key("München/Äpfel.jpg"), key("MÜNCHEN/äpfel.JPG"));
    assert_eq!(key("𐐨.jpg"), key("𐐀.jpg"));
    let invalid = reconcile::ordinal_units([0xd800, 0x61].into_iter(), rules);
    assert_eq!(invalid, [0xd800, 0x41]);
    assert_ne!(invalid, key("�a"));
}

#[cfg(windows)]
#[tokio::test]
async fn unavailable_literal_tilde_source_recovers_without_blocking_its_neighbor() {
    let fixture = Fixture::new();
    let plain = "immich: {serverApiUrl: 'https://synthetic.invalid/api', apiKey: synthetic-worker}
watch:
  sources:
    - {path: ../media, syncMode: uploadAll, extensions: [jpg]}";
    let both = format!(
        "{plain}\n    - {{path: '../Camera originals~edited', syncMode: uploadAll, extensions: [jpg]}}"
    );
    let server = Server::default();
    let literal = fixture.0.join("Camera originals~edited");
    fixture.write("neighbor.jpg", b"first");
    let (mut worker, storage) = fixture.start_config(&both, 1);
    assert!(worker.sources[1].mapping().is_err());
    worker.scan_with(&server).await.unwrap();
    advance(&mut worker);
    assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 1);
    fs::create_dir(&literal).unwrap();
    fs::write(literal.join("camera.jpg"), b"second").unwrap();
    worker.scan_with(&server).await.unwrap();
    advance(&mut worker);
    assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 1);
    let read = |worker: &UploadWorker, storage: &StorageSession| {
        let source = worker.sources[1].mapping().unwrap();
        committed(
            storage
                .handle()
                .try_get_mapping(source.clone().file("camera.jpg").unwrap(), READ_ONE),
        )
        .unwrap()
        .unwrap()
    };
    let before = read(&worker, &storage);
    let expected = safe_fs::existing_legacy_long_path(&literal).unwrap();
    assert_eq!(before.source_path, expected.to_str().unwrap());
    assert!(before.source_key.ends_with(r"\CAMERA ORIGINALS~EDITED"));
    assert!(ValidatedEntry::from_stored(&before, &literal).is_err());
    drop(worker);
    storage.shutdown().unwrap();

    let (mut worker, storage) = fixture.start_config(&both, 2);
    assert_eq!(read(&worker, &storage), before);
    worker.scan_with(&server).await.unwrap();
    advance(&mut worker);
    assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 0);
    drop(worker);
    storage.shutdown().unwrap();

    // A disconnected or retired directory still has a legitimate row in SQLite.
    // The remaining folder must keep uploading without probing the historical path.
    fs::rename(&literal, literal.with_file_name("offline")).unwrap();
    let (mut worker, storage) = fixture.start_config(plain, 3);
    fixture.write("next.jpg", b"third");
    worker.scan_with(&server).await.unwrap();
    advance(&mut worker);
    assert_eq!(worker.scan_with(&server).await.unwrap().uploaded, 1);
    assert_eq!(
        &*server.uploads.borrow(),
        &[b"first".to_vec(), b"second".to_vec(), b"third".to_vec()]
    );
    storage.shutdown().unwrap();
}
