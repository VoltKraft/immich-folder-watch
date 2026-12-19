//! Synthetic queue receipts and the physical v1 rows on independent connections.
use super::*;
use ifw_persistence::{
    album_store::AlbumError,
    config_yaml::LegacyTextProfile,
    worker::{AlbumSession, MappingPathMode, MappingSource, Receipt, StorageHandle},
};

const ACCOUNT: &str = " current account ";
const ICU: LegacyTextProfile = LegacyTextProfile::IcuUnicode15_1;

fn receive<T>(request: Result<Receipt<T>, SubmitError>) -> Result<T, ReceiptError> {
    request.unwrap().wait()
}

fn source(account: &str, label: &str, profile: LegacyTextProfile) -> MappingSource {
    MappingSource::new(account, label, logical_cwd(), profile).unwrap()
}

fn begin(handle: &StorageHandle, profile: LegacyTextProfile) -> AlbumSession {
    receive(handle.try_begin_album_session(ACCOUNT.into(), profile)).unwrap()
}

fn binding(db: &Connection) -> (i64, String, String, String) {
    db.query_one(
        "SELECT rowid,source_key,directory_key,album_id FROM owned_albums
                  WHERE account_scope=?1",
        [ACCOUNT],
        |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?, r.get(3)?)),
    )
    .unwrap()
}

#[cfg(target_os = "linux")]
#[test]
fn native_album_session_distinguishes_linux_separators_and_keeps_reserved_names_closed() {
    let db = Database::new();
    let observer = db.open();
    let worker = StorageWorker::start(db.open()).unwrap();
    let handle = worker.handle();
    let portable = begin(&handle, ICU);
    let native = portable.clone().with_native_directories();
    let source = source(ACCOUNT, "here", ICU);
    let get = |session: &AlbumSession, directory: &str| {
        receive(handle.try_get_owned_album(session, source.clone(), directory.into()))
    };
    let literal = r"Family\2026";
    assert!(get(&portable, literal).is_err());
    for rejected in [
        r"Family\.ifw-internal-secret",
        "Family/2026",
        ".",
        "..",
        "Bad\0Name",
    ] {
        assert!(get(&native, rejected).is_err());
    }
    receive(handle.try_save_owned_album(&native, source.clone(), literal.into(), "album".into()))
        .unwrap();
    assert_eq!(binding(&observer).2, literal);
    assert_eq!(get(&native, literal).unwrap().as_deref(), Some("album"));
    assert_eq!(get(&native, "Family_2026").unwrap(), None);
    receive(handle.try_move_owned_album(
        &native,
        source.clone(),
        literal.into(),
        r"Family\2027".into(),
        "album".into(),
    ))
    .unwrap();
    assert_eq!(binding(&observer).2, r"Family\2027");
    worker.shutdown().unwrap();
}

#[test]
fn current_case_table_selects_both_physical_keys_after_revoke() {
    use LegacyTextProfile::*;
    for (mode, profile, expected) in [
        (MappingPathMode::Sensitive, IcuUnicode17_0, "qƛꟓ"),
        (MappingPathMode::Insensitive, IcuUnicode15_1, "Qƛꟓ"),
        (MappingPathMode::Insensitive, ManagedInvariant10_0_12, "QꟜꟓ"),
        (MappingPathMode::Insensitive, IcuUnicode17_0, "QꟜ꟒"),
    ] {
        let db = Database::new();
        let observer = db.open();
        let controls = state_rows(&observer, "owned_albums");
        // A v1 spelling does not disclose the original writer's directory
        // label, including whether it was an alias under an older table.
        observer
            .execute(
                "INSERT INTO owned_albums VALUES(?1,'old-source','QꟜ꟒','old-id')",
                [ACCOUNT],
            )
            .unwrap();
        let worker = StorageWorker::start_with_path_mode(db.open(), mode).unwrap();
        let handle = worker.handle();
        let session = begin(&handle, profile);
        assert_eq!(session.revoked(), 1);
        assert_eq!(state_rows(&observer, "owned_albums"), controls);
        let selected = source(ACCOUNT, "relative/../qƛꟓ", profile);
        let id = " ID\0a/ß ";
        assert_eq!(
            receive(handle.try_get_owned_album(&session, selected.clone(), "qƛꟓ".into())),
            Ok(None)
        );
        receive(handle.try_save_owned_album(&session, selected.clone(), "qƛꟓ".into(), id.into()))
            .unwrap();
        let (rowid, source_key, directory, stored_id) = binding(&observer);
        assert!(std::path::Path::new(&source_key).ends_with(expected));
        assert_eq!((directory.as_str(), stored_id.as_str()), (expected, id));
        assert_eq!(
            receive(handle.try_get_owned_album(&session, selected.clone(), "qƛꟓ".into())),
            Ok(Some(id.into()))
        );
        for (directory, album) in [("qƛꟓ", id), ("qƛꟓ", "new"), ("elsewhere", id)] {
            assert_eq!(
                receive(handle.try_save_owned_album(
                    &session,
                    selected.clone(),
                    directory.into(),
                    album.into()
                )),
                Err(ReceiptError::History(HistoryError::Album(
                    AlbumError::Conflict
                )))
            );
        }
        // Accept same-key moves, including a spelling alias on the insensitive profile.
        let same_key = if mode == MappingPathMode::Insensitive {
            expected
        } else {
            "qƛꟓ"
        };
        receive(handle.try_move_owned_album(
            &session,
            selected.clone(),
            "qƛꟓ".into(),
            same_key.into(),
            id.into(),
        ))
        .unwrap();
        receive(handle.try_move_owned_album(
            &session,
            selected.clone(),
            "qƛꟓ".into(),
            "new".into(),
            id.into(),
        ))
        .unwrap();
        assert_eq!(binding(&observer).0, rowid);
        assert_eq!(
            receive(handle.try_move_owned_album(
                &session,
                selected.clone(),
                "qƛꟓ".into(),
                "new".into(),
                id.into()
            )),
            Err(ReceiptError::History(HistoryError::Album(
                AlbumError::OwnershipChanged
            )))
        );
        assert_eq!(
            receive(handle.try_remove_owned_album(
                &session,
                selected.clone(),
                "new".into(),
                " id\0a/ß ".into()
            )),
            Ok(false)
        );
        assert_eq!(
            receive(handle.try_remove_owned_album(
                &session,
                selected.clone(),
                "new".into(),
                id.into()
            )),
            Ok(true)
        );
        assert_eq!(
            receive(handle.try_remove_owned_album(&session, selected, "new".into(), id.into())),
            Ok(false)
        );
        assert_eq!(state_rows(&observer, "owned_albums"), controls);
        assert_eq!(worker.shutdown().unwrap().failed_writes, 4);
    }
}

#[test]
fn external_commit_invalidates_only_explicitly_established_ownership() {
    for journal in ["DELETE", "WAL"] {
        let db = Database::new();
        let observer = db.open();
        observer
            .pragma_update(None, "journal_mode", journal)
            .unwrap();
        let worker =
            StorageWorker::start_with_path_mode(db.open(), MappingPathMode::Sensitive).unwrap();
        let handle = worker.handle();
        let session = begin(&handle, ICU);
        let selected = source(ACCOUNT, "here", ICU);
        let get = |token: &AlbumSession, s: MappingSource| {
            receive(handle.try_get_owned_album(token, s, "dir".into()))
        };
        receive(handle.try_save_owned_album(
            &session,
            selected.clone(),
            "dir".into(),
            "opaque".into(),
        ))
        .unwrap();
        receive(handle.try_record_successful_sync(ACCOUNT.into(), tick(123))).unwrap();
        // Delete a real mapping on this connection while ownership stays live.
        let (owner, path, relative): (String, String, String) = observer
            .query_one(
                "SELECT account_scope,source_path,relative_path FROM sync_entries
             WHERE relative_path='other-account.jpg'",
                [],
                |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?)),
            )
            .unwrap();
        let mapped = source(&owner, &path, ICU).file(&relative).unwrap();
        assert_eq!(receive(handle.try_delete_mapping(mapped)), Ok(true));
        for wrong_source in [
            source("Current account", "here", ICU),
            source(ACCOUNT, "here", LegacyTextProfile::IcuUnicode17_0),
        ] {
            assert_eq!(
                get(&session, wrong_source),
                Err(ReceiptError::History(HistoryError::AlbumSession))
            );
        }
        assert_eq!(get(&session, selected.clone()), Ok(Some("opaque".into())));
        assert_eq!(get(&session, source(ACCOUNT, "elsewhere", ICU)), Ok(None));
        // Another connection's rollback has no committed effect.
        observer
            .execute_batch("BEGIN; DELETE FROM owned_albums; ROLLBACK")
            .unwrap();
        assert_eq!(get(&session, selected.clone()), Ok(Some("opaque".into())));
        observer
            .execute(
                "UPDATE owned_albums SET album_id='external' WHERE account_scope=?1",
                [ACCOUNT],
            )
            .unwrap();
        assert_eq!(
            get(&session, selected.clone()),
            Err(ReceiptError::History(HistoryError::AlbumSession))
        );
        assert_eq!(
            receive(handle.try_remove_owned_album(
                &session,
                selected.clone(),
                "dir".into(),
                "external".into()
            )),
            Err(ReceiptError::History(HistoryError::AlbumSession))
        );
        assert_eq!(binding(&observer).3, "external");

        let next = begin(&handle, ICU);
        assert_eq!(next.revoked(), 1);
        assert_eq!(
            get(&session, selected.clone()),
            Err(ReceiptError::History(HistoryError::AlbumSession))
        );
        assert_eq!(get(&next, selected.clone()), Ok(None));
        let foreign = Database::new();
        let other = StorageWorker::start(foreign.open()).unwrap();
        let foreign_session = begin(&other.handle(), ICU);
        assert_eq!(
            get(&foreign_session, selected.clone()),
            Err(ReceiptError::History(HistoryError::AlbumSession))
        );
        assert_eq!(other.shutdown().unwrap().failed_writes, 0);
        receive(handle.try_revoke_album_ownership(ACCOUNT.into())).unwrap();
        assert_eq!(
            get(&next, selected),
            Err(ReceiptError::History(HistoryError::AlbumSession))
        );
        assert_eq!(worker.shutdown().unwrap().failed_writes, 1);
    }
}

#[test]
fn busy_album_commit_rolls_back_and_exact_retry_preserves_rowid() {
    let db = Database::new();
    let observer = db.open();
    let writer = db.open();
    writer.busy_timeout(Duration::ZERO).unwrap();
    let worker = StorageWorker::start(writer).unwrap();
    let handle = worker.handle();
    let session = begin(&handle, ICU);
    let selected = source(ACCOUNT, "source", ICU);
    receive(handle.try_save_owned_album(&session, selected.clone(), "first".into(), "id".into()))
        .unwrap();
    let before = state_rows(&observer, "owned_albums");
    let id = binding(&observer).0;
    let rename = || {
        receive(handle.try_move_owned_album(
            &session,
            selected.clone(),
            "first".into(),
            "second".into(),
            "id".into(),
        ))
    };
    observer.execute_batch("BEGIN").unwrap();
    assert_eq!(state_rows(&observer, "owned_albums"), before);
    assert_eq!(rename(), Err(ReceiptError::History(HistoryError::Busy)));
    observer.execute_batch("COMMIT").unwrap();
    assert_eq!(state_rows(&observer, "owned_albums"), before);
    rename().unwrap();
    assert_eq!(binding(&observer).0, id);

    observer.execute_batch("BEGIN").unwrap();
    let retained = state_rows(&observer, "owned_albums");
    let failed = receive(handle.try_begin_album_session(ACCOUNT.into(), ICU));
    assert!(matches!(
        failed,
        Err(ReceiptError::History(HistoryError::Busy))
    ));
    observer.execute_batch("COMMIT").unwrap();
    assert_eq!(state_rows(&observer, "owned_albums"), retained);
    assert_eq!(
        receive(handle.try_get_owned_album(&session, selected, "second".into())),
        Err(ReceiptError::History(HistoryError::AlbumSession))
    );
    assert_eq!(worker.shutdown().unwrap().failed_writes, 2);
}

#[cfg(windows)]
#[test]
fn validate_the_supplied_directory_before_its_physical_key_looks_drive_relative() {
    let db = Database::new();
    let observer = db.open();
    let worker = StorageWorker::start(db.open()).unwrap();
    let handle = worker.handle();
    let session = begin(&handle, ICU);
    let selected = source(ACCOUNT, "here", ICU);
    let save = |dir: &str| {
        receive(handle.try_save_owned_album(&session, selected.clone(), dir.into(), "ID".into()))
    };
    assert_eq!(
        save("S:part"),
        Err(ReceiptError::History(HistoryError::Album(
            AlbumError::InvalidValue("directory key")
        )))
    );
    save("ſ:part").unwrap();
    assert_eq!(binding(&observer).2, "S:PART");
    assert_eq!(
        receive(handle.try_get_owned_album(&session, selected.clone(), "ſ:part".into())),
        Ok(Some("ID".into()))
    );
    receive(handle.try_move_owned_album(
        &session,
        selected.clone(),
        "ſ:part".into(),
        "ſ:moved".into(),
        "ID".into(),
    ))
    .unwrap();
    assert_eq!(binding(&observer).2, "S:MOVED");
    assert!(
        receive(handle.try_remove_owned_album(&session, selected, "ſ:moved".into(), "ID".into()))
            .unwrap()
    );
    assert_eq!(worker.shutdown().unwrap().failed_writes, 1);
}

#[test]
fn an_invalid_album_write_does_not_wait_for_a_competing_writer() {
    let db = Database::new();
    let peer = db.open();
    let connection = db.open();
    connection.busy_timeout(Duration::ZERO).unwrap();
    let worker = StorageWorker::start(connection).unwrap();
    let handle = worker.handle();
    let session = begin(&handle, ICU);
    let selected = source(ACCOUNT, "Album-Scope", ICU);
    let save = |directory: &str, id: &str| {
        receive(handle.try_save_owned_album(
            &session,
            selected.clone(),
            directory.into(),
            id.into(),
        ))
    };
    peer.execute_batch("BEGIN IMMEDIATE").unwrap();
    for (directory, id, field) in [
        ("Trip", " ", "ID"),
        ("..", " ", "ID"),
        ("..", "A", "directory key"),
    ] {
        assert_eq!(
            save(directory, id),
            Err(ReceiptError::History(HistoryError::Album(
                AlbumError::InvalidValue(field)
            )))
        );
    }
    assert_eq!(
        save("Trip", "A"),
        Err(ReceiptError::History(HistoryError::Busy))
    );
    peer.execute_batch("ROLLBACK").unwrap();
    save("Trip", "A").unwrap();
    assert_eq!(binding(&peer).3, "A");
    assert_eq!(worker.shutdown().unwrap().failed_writes, 4);
}

#[test]
fn refuses_non_components_and_unbounded_neighbor_indexes() {
    let db = Database::new();
    let observer = db.open();
    let worker = StorageWorker::start(db.open()).unwrap();
    let handle = worker.handle();
    let session = begin(&handle, ICU);
    let selected = source(ACCOUNT, "here", ICU);
    let before = state_rows(&observer, "owned_albums");
    for directory in ["", " ", ".", "..", "first/child", "first\\child"] {
        assert_eq!(
            receive(handle.try_save_owned_album(
                &session,
                selected.clone(),
                directory.into(),
                "id".into()
            )),
            Err(ReceiptError::History(HistoryError::Album(
                AlbumError::InvalidValue("directory key")
            )))
        );
    }
    assert_eq!(state_rows(&observer, "owned_albums"), before);
    observer.execute("INSERT INTO owned_albums VALUES('neighbor','other','wide',CAST(zeroblob(140000) AS TEXT))",[]).unwrap();
    let control_with_wide_id = state_rows(&observer, "owned_albums");
    let next = begin(&handle, ICU);
    assert_eq!(next.revoked(), 0);
    assert_eq!(
        receive(handle.try_get_owned_album(&next, selected.clone(), "dir".into())),
        Ok(None)
    );
    assert_eq!(
        receive(handle.try_remove_owned_album(&next, selected.clone(), "dir".into(), "id".into())),
        Ok(false)
    );
    assert_eq!(
        receive(handle.try_move_owned_album(
            &next,
            selected.clone(),
            "dir".into(),
            "new".into(),
            "id".into()
        )),
        Err(ReceiptError::History(HistoryError::Album(
            AlbumError::OwnershipChanged
        )))
    );
    assert_eq!(
        receive(handle.try_save_owned_album(&next, selected, "dir".into(), "id".into())),
        Err(ReceiptError::History(HistoryError::MappingReadLimit))
    );
    assert_eq!(
        observer
            .query_one(
                "SELECT count(*) FROM owned_albums WHERE account_scope=?1",
                [ACCOUNT],
                |r| r.get::<_, i64>(0)
            )
            .unwrap(),
        0
    );
    assert_eq!(state_rows(&observer, "owned_albums"), control_with_wide_id);
    let oversized_account = "a".repeat(140000);
    assert!(matches!(
        receive(handle.try_begin_album_session(oversized_account, ICU)),
        Err(ReceiptError::History(HistoryError::MappingReadLimit))
    ));
    observer
        .execute(
            "INSERT INTO owned_albums VALUES(?1,'previous','dir','original')",
            [ACCOUNT],
        )
        .unwrap();
    let historic = state_rows(&observer, "owned_albums");
    assert!(matches!(
        receive(handle.try_begin_album_session(ACCOUNT.into(), ICU)),
        Err(ReceiptError::History(HistoryError::MappingReadLimit))
    ));
    assert_eq!(state_rows(&observer, "owned_albums"), historic);
    assert_eq!(worker.shutdown().unwrap().failed_writes, 10);
}
