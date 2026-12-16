//! Album recovery across startup, path replacement and tombstone expiry.
use super::*;

const EXPIRY_CONFIG: &str = "immich: {serverApiUrl: 'https://synthetic.invalid/api', apiKey: test}
watch:
  sources:
    - path: ../media
      syncMode: sync
      albumName: Winter
      extensions: [.jpg]
      excludeFileNames: [ignored.jpg]
";

fn expired_album_mark(
    fixture: &Fixture,
) -> (
    RuntimeConfig,
    AlbumRemovalHistory,
    ifw_persistence::SyncEntry,
) {
    let decoded = decode_with_profile(EXPIRY_CONFIG.as_bytes(), TEXT).unwrap();
    let account = decoded.sync_account_scope().unwrap();
    let config = decoded
        .into_editable()
        .unwrap()
        .runtime_settings(&fixture.0.join("profile"))
        .unwrap();
    let profile = fixture.0.join("profile");
    let history = AlbumRemovalHistory::new(
        Directory::open_root(&profile).unwrap(),
        &profile,
        &fixture.0.join("backups"),
        [51; 32],
        None,
    );
    let now = SystemTime::now();
    let marked = utc(now - Duration::from_secs(135)).unwrap();
    let row = ifw_persistence::SyncEntry {
        rowid: 1,
        account_scope: account,
        source_path: fixture.media_source_label().to_str().unwrap().into(),
        source_key: String::new(),
        relative_path: "x.jpg".into(),
        relative_path_key: "x.jpg".into(),
        asset_id: Some("original".into()),
        album_name: "Winter".into(),
        file_size: 1,
        last_write_time_utc: marked,
        direction: TransferDirection::Download,
        status: EntryStatus::Tombstone,
        last_synchronized_at_utc: marked,
        tombstone_expires_at_utc: Some(utc(now - Duration::from_secs(15)).unwrap()),
    };
    (config, history, row)
}

#[test]
fn expired_album_mark_requires_the_validated_directory() {
    let fixture = Fixture::new();
    let (config, history, row) = expired_album_mark(&fixture);
    assert!(AlbumRemovalHistory::plausible(&row));
    let media = fixture.media_source_label();
    let roots = [(media.clone(), Directory::open_root(&media).unwrap())];
    let predicate = |roots: &[(PathBuf, Directory)]| {
        UploadWorker::retain_interrupted_removals(
            &config,
            row.account_scope.clone(),
            history.clone(),
            TEXT,
            roots,
        )
    };
    assert!(predicate(&[]).is_err());
    let (worker, storage) = fixture.start_config(EXPIRY_CONFIG, 1);
    let entry = worker.sources[0]
        .mapping()
        .unwrap()
        .validate_entry(repairs::raw(&row).unwrap())
        .unwrap();
    committed(storage.handle().try_upsert_mapping(entry)).unwrap();
    let before = fixture.mapping(&worker, "x.jpg").unwrap();
    let expire = |roots: &[(PathBuf, Directory)]| {
        committed(
            storage
                .handle()
                .try_expire_for_watcher(utc(SystemTime::now()).unwrap(), predicate(roots).unwrap()),
        )
        .unwrap()
    };

    // Simulate a remapped drive letter even on systems that prevent
    // renaming an open directory. The old worker used an exact two minutes.
    let original = fixture.0.join("original-drive");
    fs::create_dir(&original).unwrap();
    fs::write(original.join("x.jpg"), b"original").unwrap();
    let swapped = [(media.clone(), Directory::open_root(&original).unwrap())];
    for _ in 0..2 {
        assert_eq!(expire(&swapped), 0);
        assert_eq!(fixture.mapping(&worker, "x.jpg").as_ref(), Some(&before));
    }
    assert_eq!(fs::read(original.join("x.jpg")).unwrap(), b"original");
    let unrelated = [(original.clone(), Directory::open_root(&original).unwrap())];
    assert!(predicate(&unrelated).is_err());

    // Control with the same vacant directory on both sides of validation.
    assert_eq!(expire(&roots), 1);
    assert!(fixture.mapping(&worker, "x.jpg").is_none());
    storage.shutdown().unwrap();
}

#[test]
fn expired_album_mark_survives_restarts_on_a_different_directory() {
    // Other Linux tests start Python to seed their databases. Between fork
    // and exec a child can keep our just-closed writer lock alive. Exercise
    // immediate reacquisition in a process with no concurrent child launches.
    #[cfg(target_os = "linux")]
    {
        const CHILD: &str = "IFW_TEST_EXPIRY_RESTART_CHILD";
        const NAME: &str = "upload_worker::tests::expiry::expired_album_mark_survives_restarts_on_a_different_directory";
        if std::env::var_os(CHILD).is_none() {
            let run = Command::new(std::env::current_exe().unwrap())
                .args(["--exact", NAME, "--nocapture"])
                .env(CHILD, "1")
                .output()
                .unwrap();
            let stderr = String::from_utf8_lossy(&run.stderr);
            assert!(
                run.status.success() && stderr.lines().any(|line| line == CHILD),
                "isolated expiry restart failed: {stderr}"
            );
            return;
        }
        eprintln!("{CHILD}");
    }
    let fixture = Fixture::new();
    let (config, history, row) = expired_album_mark(&fixture);
    let media = fixture.media_source_label();
    let original = fixture.0.join("original-drive");
    fs::create_dir(&original).unwrap();
    fs::write(original.join("x.jpg"), b"original").unwrap();
    let parent = Directory::open_root(&original)
        .unwrap()
        .directory_identity()
        .unwrap();
    let profile = fixture.0.join("profile");
    let (worker, storage) = fixture.start_config(EXPIRY_CONFIG, 1);
    let mut membership = pending::Journal::open_memberships(
        Directory::open_root(&profile).unwrap(),
        &profile,
        &[51; 32],
        &worker.account,
    )
    .unwrap();
    let mut prior = row.clone();
    prior.status = EntryStatus::Synchronized;
    prior.tombstone_expires_at_utc = None;
    let key = membership::mapping_key(&worker.sources[0].resume_scope, parent, "winter-id", &prior);
    membership.remember(key, [71; 32]).unwrap();
    membership.save().unwrap();
    let entry = worker.sources[0]
        .mapping()
        .unwrap()
        .validate_entry(repairs::raw(&row).unwrap())
        .unwrap();
    committed(storage.handle().try_upsert_mapping(entry)).unwrap();
    let before = fixture.mapping(&worker, "x.jpg").unwrap();
    drop(worker);
    drop(membership);
    storage.shutdown().unwrap();

    let approved = decode_with_profile(EXPIRY_CONFIG.as_bytes(), TEXT)
        .unwrap()
        .original_sha256();
    for sequence in [2, 3, 4] {
        let root = Directory::open_root(&media).unwrap();
        let retain = UploadWorker::retain_interrupted_removals(
            &config,
            row.account_scope.clone(),
            history.clone(),
            TEXT,
            &[(media.clone(), root.clone())],
        )
        .unwrap();
        let storage = StorageSession::start_for_watcher(
            StartupProfile {
                directory: &profile,
                backup_root: &fixture.0.join("backups"),
                journal: SourceJournal::Rollback,
                sequence,
                profile_id: [51; 32],
                approved_config_sha256: approved,
                text_profile: TEXT,
            },
            ifw_persistence::config_file::PrivateProfileWriter::acquire(&profile).unwrap(),
            Some(retain),
            |_| {},
            || utc(SystemTime::now()).unwrap(),
        )
        .unwrap();
        if sequence == 4 {
            assert_eq!(storage.expired_tombstones(), 1);
            let worker = UploadWorker::new(&config, &row.account_scope, &storage).unwrap();
            assert!(fixture.mapping(&worker, "x.jpg").is_none());
            storage.shutdown().unwrap();
            continue;
        }
        assert_eq!(
            storage.expired_tombstones(),
            0,
            "a saved membership identifies a different directory"
        );
        let mut worker = UploadWorker::new(&config, &row.account_scope, &storage).unwrap();
        worker
            .resume_uploads(Directory::open_root(&profile).unwrap(), &profile, &[51; 32])
            .unwrap();
        let receipt = worker.membership.as_ref().unwrap();
        assert_eq!(receipt.entries.get(&key), Some(&[71; 32]));
        let mut found = fixture.mapping(&worker, "x.jpg").unwrap();
        assert_eq!(found, before);
        let mut inventory = removal::Inventory {
            root: &root,
            storage: &storage.handle(),
            removals: None,
            memberships: Some(receipt),
            history: Some(&history),
            album: Some("winter-id"),
            assets: &HashSet::new(),
            now: utc(SystemTime::now()).unwrap(),
        };
        let error = inventory
            .guard(&mut worker.sources[0], Path::new("x.jpg"), &mut found)
            .unwrap_err();
        assert!(
            error
                .to_string()
                .contains("configured watch root changed identity")
        );
        if sequence == 3 {
            // A confirmed local deletion of this exact row needs no recovery move.
            let mut completed = pending::Journal::open_removals(
                Directory::open_root(&profile).unwrap(),
                &profile,
                &[51; 32],
                &worker.account,
            )
            .unwrap();
            removal::record_local_trash(&mut completed, &before).unwrap();
            inventory.removals = Some(&mut completed);
            assert!(
                !inventory
                    .guard(&mut worker.sources[0], Path::new("x.jpg"), &mut found)
                    .unwrap()
            );
        }
        assert_eq!(fs::read(original.join("x.jpg")).unwrap(), b"original");
        assert!(!media.join("x.jpg").exists());
        storage.shutdown().unwrap();
    }
}

#[test]
fn expired_album_mark_needs_its_own_account_and_source_before_cleanup() {
    let fixture = Fixture::new();
    let (config, history, mut row) = expired_album_mark(&fixture);
    let account = row.account_scope.clone();
    let media = fixture.media_source_label();
    let roots = [(media.clone(), Directory::open_root(&media).unwrap())];
    let mut retain =
        UploadWorker::retain_interrupted_removals(&config, account.clone(), history, TEXT, &roots)
            .unwrap();
    row.account_scope = "other".into();
    row.album_name = "Summer".into();
    row.tombstone_expires_at_utc =
        Some(UtcTicks::from_ticks(row.tombstone_expires_at_utc.unwrap().ticks() + 1).unwrap());
    assert!(!AlbumRemovalHistory::plausible(&row));
    assert!(retain(&row));
    row.account_scope = account;
    assert!(!retain(&row), "the selected root has a vacant name");
    fixture.write("x.jpg", b"edited");
    assert!(retain(&row));
    #[cfg(target_os = "linux")]
    {
        // The configured path is reused between validation and expiry.
        let root = fixture.media_source_label();
        let original = fixture.0.join("original");
        fs::rename(&root, &original).unwrap();
        fs::create_dir(&root).unwrap();
        assert!(retain(&row), "the replacement cannot prove absence");
        fs::remove_dir(&root).unwrap();
        fs::rename(&original, &root).unwrap();
    }
    row.album_name = "Winter".into();
    assert!(!retain(&row), "same album can receive a new photo");
    row.relative_path = "ignored.jpg".into();
    assert!(!retain(&row), "a vacant excluded name can expire");
    fixture.write("ignored.jpg", b"edited");
    assert!(retain(&row), "the current filter excludes this name");
    row.relative_path = "x.jpg".into();
    row.source_path.push_str("-unconfigured");
    assert!(retain(&row));
}
