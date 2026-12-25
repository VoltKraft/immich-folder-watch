use safe_fs::{Directory, EntryKind, FileIdentity, PublishError, RecoveryArea};
use std::ffi::OsStr;
use std::fs::{self, File};
use std::io::{Read, Write};
use std::path::Path;
use std::time::{Duration, SystemTime};

mod support;
use support::Synthetic;

#[test]
fn recorded_album_move_preserves_the_original_and_a_replacement_at_its_old_name() {
    let fixture = Synthetic::new();
    let root = fixture.root();
    let leaf = OsStr::new("photo.jpg");
    let source = fixture.0.join(leaf);
    let area = RecoveryArea::new(".ifw-internal-album-removals").unwrap();
    let generation = [0xab; 32];
    fs::write(&source, b"photo").unwrap();
    let original = root.open_single_link_file(leaf).unwrap();
    let id = original.identity();
    original.move_to_recovery(area, &generation).unwrap();
    drop(original);
    drop(root);
    let recovered = fixture
        .0
        .join(".ifw-internal-album-removals")
        .join("ab".repeat(32))
        .join(leaf);
    assert_eq!(fs::read(&recovered).unwrap(), b"photo");
    let root = fixture.root();
    assert_eq!(
        root.confirm_recovery(area, &generation, leaf)
            .unwrap()
            .identity(),
        id
    );
    fs::write(&source, b"photo").unwrap();
    let replacement = root.open_single_link_file(leaf).unwrap();
    assert_ne!(replacement.identity(), id);
    assert!(matches!(
        replacement.move_to_recovery(area, &generation),
        Err(PublishError::BeforeRename(error)) if error.kind() == std::io::ErrorKind::AlreadyExists
    ));
    assert_eq!(
        root.observe_recovery(area, &generation, leaf)
            .unwrap()
            .identity(),
        id
    );
    assert_eq!(
        root.single_link_identity(leaf).unwrap(),
        replacement.identity()
    );
    assert!(root.observe_recovery(area, &[0x74; 32], leaf).is_err());
}

#[test]
fn recovery_areas_keep_same_named_generations_separate_across_reopen() {
    let fixture = Synthetic::new();
    let leaf = OsStr::new("note.txt");
    let generation = [0xab; 32];
    let first = RecoveryArea::new(".ifw-internal-notes").unwrap();
    let second = RecoveryArea::new(".ifw-internal-drafts-v2").unwrap();
    let retain = |area, contents: &[u8]| {
        fs::write(fixture.0.join(leaf), contents).unwrap();
        let held = fixture.root().open_single_link_file(leaf).unwrap();
        held.move_to_recovery(area, &generation).unwrap();
        held.identity()
    };
    let original = retain(first, b"original");
    assert!(
        fixture
            .root()
            .observe_recovery(second, &generation, leaf)
            .is_err()
    );
    let replacement = retain(second, b"replacement");
    assert_ne!(original, replacement);
    let root = fixture.root();
    for (area, expected) in [(first, original), (second, replacement)] {
        assert_eq!(
            root.observe_recovery(area, &generation, leaf)
                .unwrap()
                .identity(),
            expected
        );
        assert_eq!(
            root.confirm_recovery(area, &generation, leaf)
                .unwrap()
                .identity(),
            expected
        );
        assert!(
            root.confirm_recovery(area, &generation, OsStr::new("../note.txt"))
                .is_err()
        );
    }
    assert!(root.entries(2).unwrap().is_empty());
}

#[test]
fn recovery_rejects_public_names_aliases_and_transaction_components() {
    for name in [
        "",
        "notes",
        ".ifw-internal-",
        ".IFW-internal-notes",
        ".ifw-internal-Notes",
        ".ifw-internal-..",
        ".ifw-internal-a/b",
        r".ifw-internal-a\b",
        ".ifw-internal-a:stream",
        ".ifw-internal-a.",
        ".ifw-internal-a ",
        ".ifw-internal-a\0b",
        ".ifw-internal-1234567890abcdef1234567890abcdef",
    ] {
        assert_eq!(
            RecoveryArea::new(name).unwrap_err().kind(),
            std::io::ErrorKind::InvalidInput,
            "{name:?}"
        );
    }
}

#[cfg(target_os = "linux")]
#[test]
fn generation_token_survives_rename_and_distinguishes_an_identical_copy() {
    let fixture = Synthetic::new();
    fs::create_dir(fixture.0.join("album")).unwrap();
    let root = fixture.root();
    let album = root.open_directory("album".as_ref()).unwrap();
    let directory_token = album.rename_token().unwrap();
    fs::write(fixture.0.join("album/photo.jpg"), b"same photo").unwrap();
    let read_token = |name: &str| {
        album
            .open_single_link_file(name.as_ref())
            .unwrap()
            .rename_token()
            .unwrap()
    };
    let original = read_token("photo.jpg");
    fs::rename(
        fixture.0.join("album/photo.jpg"),
        fixture.0.join("album/moved.jpg"),
    )
    .unwrap();
    fs::copy(
        fixture.0.join("album/moved.jpg"),
        fixture.0.join("album/photo.jpg"),
    )
    .unwrap();
    if let Some(original) = original {
        assert_eq!(read_token("moved.jpg").as_ref(), Some(&original));
        assert_ne!(read_token("photo.jpg").as_ref(), Some(&original));
    }
    fs::rename(fixture.0.join("album"), fixture.0.join("moved-album")).unwrap();
    fs::create_dir(fixture.0.join("album")).unwrap();
    if let Some(directory_token) = directory_token {
        assert_eq!(
            root.open_directory("moved-album".as_ref())
                .unwrap()
                .rename_token()
                .unwrap(),
            Some(directory_token.clone())
        );
        assert_ne!(
            root.open_directory("album".as_ref())
                .unwrap()
                .rename_token()
                .unwrap(),
            Some(directory_token)
        );
    }
}

#[cfg(windows)]
#[test]
fn private_file_creation_uses_the_held_parent_and_never_replaces_an_occupied_name() {
    let fixture = Synthetic::new();
    fs::create_dir(fixture.0.join("backup")).unwrap();
    let root = fixture.root();
    let backup = root.open_directory(OsStr::new("backup")).unwrap();
    let name = OsStr::new("ifw-apply-0001.candidate.yaml");
    let mut output = backup.create_private_file_noreplace(name).unwrap();
    let id = FileIdentity::from_file(&output).unwrap();
    output.write_all(b"approved").unwrap();
    output.sync_all().unwrap();
    assert!(!root.entry_present(name).unwrap());
    for occupied in [name, OsStr::new("IFW-APPLY-0001.CANDIDATE.YAML")] {
        assert_eq!(
            backup
                .create_private_file_noreplace(occupied)
                .unwrap_err()
                .kind(),
            std::io::ErrorKind::AlreadyExists
        );
    }
    assert!(
        backup
            .create_private_file_noreplace(OsStr::new(r"..\elsewhere"))
            .is_err()
    );
    assert!(
        backup
            .create_private_file_noreplace(OsStr::new("bad:stream"))
            .is_err()
    );
    drop(output);
    let original = backup.open_single_link_file(name).unwrap();
    assert_eq!(original.identity(), id);
    assert_eq!(std::io::read_to_string(original).unwrap(), "approved");
}

#[cfg(target_os = "linux")]
#[test]
fn unlocked_read_requires_a_generated_single_link_child() {
    let fixture = Synthetic::new();
    let root = fixture.root();
    use std::io::ErrorKind::{InvalidInput, PermissionDenied};
    for (name, expected) in [
        ("..", InvalidInput),
        ("a/b", InvalidInput),
        (r"a\b", PermissionDenied),
        ("a:stream", PermissionDenied),
        (".IFW-internal-other", InvalidInput),
    ] {
        let error = root
            .open_unlocked_single_link_file(OsStr::new(name))
            .unwrap_err();
        assert_eq!(error.kind(), expected, "{name:?}");
    }
    let path = fixture.0.join("prefs.ini");
    fs::write(&path, b"settings").unwrap();
    fs::hard_link(&path, fixture.0.join("alias.ini")).unwrap();
    assert!(
        root.open_unlocked_single_link_file(OsStr::new("prefs.ini"))
            .is_err()
    );
}

#[cfg(target_os = "linux")]
#[test]
fn legacy_config_excludes_shared_readers_only_for_the_held_inode() {
    let fixture = Synthetic::new();
    let root = fixture.root();
    let name = OsStr::new("preferences.ini");
    let other = fixture.0.join("config.yaml");
    fs::write(&other, b"independent").unwrap();
    let path = fixture.0.join(name);
    fs::write(&path, b"retained").unwrap();
    let held = root.open_unlocked_single_link_file(name).unwrap();
    let original = File::open(&path).unwrap();
    let stamp = held.change_stamp().unwrap();
    original.try_lock_shared().unwrap();
    assert_eq!(
        held.try_lock_exclusive().unwrap_err().kind(),
        std::io::ErrorKind::WouldBlock
    );
    original.unlock().unwrap();
    held.try_lock_exclusive().unwrap();
    File::open(&other).unwrap().try_lock_shared().unwrap();
    assert!(matches!(
        original.try_lock_shared(),
        Err(std::fs::TryLockError::WouldBlock)
    ));
    assert_eq!(held.change_stamp().unwrap(), stamp);
    assert_eq!(
        root.open_single_link_file(name).unwrap_err().kind(),
        std::io::ErrorKind::WouldBlock
    );
    assert_eq!(
        root.open_unlocked_single_link_file(name)
            .unwrap()
            .identity(),
        held.identity()
    );
    assert_eq!(fs::read(&path).unwrap(), b"retained");
    fs::rename(&path, fixture.0.join("old")).unwrap();
    fs::write(&path, b"retained").unwrap();
    assert!(!held.is_current_single_link().unwrap());
    File::open(&path).unwrap().try_lock_shared().unwrap();
    drop(held);
    // A concurrent test can fork with the descriptor open until exec.
    // Allow only the release observation to wait for that short window.
    let deadline = std::time::Instant::now() + std::time::Duration::from_secs(2);
    loop {
        match original.try_lock_shared() {
            Err(std::fs::TryLockError::WouldBlock) if std::time::Instant::now() < deadline => {
                std::thread::sleep(std::time::Duration::from_millis(5));
            }
            result => break result.unwrap(),
        }
    }
}

#[cfg(windows)]
#[test]
fn installed_profile_guard_excludes_shipping_opens_until_the_last_handle_closes() {
    use std::os::windows::fs::OpenOptionsExt;
    let fixture = Synthetic::new();
    if support::smb_fixture_name().is_some() {
        assert!(Directory::open_machine_directory(&fixture.0).is_err());
        return;
    }
    let root = Directory::open_machine_directory(&fixture.0).unwrap();
    let name = OsStr::new("config.yaml");
    let path = fixture.0.join(name);
    fs::write(&path, b"retained").unwrap();
    let shipping = |write: bool| {
        File::options()
            .read(!write)
            .write(write)
            .share_mode(1)
            .open(&path)
    };
    let earlier = shipping(false).unwrap();
    assert_eq!(
        root.hold_legacy_config(name).unwrap_err().raw_os_error(),
        Some(32)
    );
    drop(earlier);
    let stamp = root
        .open_single_link_file(name)
        .unwrap()
        .change_stamp()
        .unwrap();
    let first = root.hold_legacy_config(name).unwrap();
    let second = root.hold_legacy_config(name).unwrap();
    assert_eq!(first.identity(), second.identity());
    assert_eq!(shipping(false).unwrap_err().raw_os_error(), Some(32));
    assert_eq!(shipping(true).unwrap_err().raw_os_error(), Some(32));
    assert_eq!(fs::read(&path).unwrap(), b"retained");
    drop(first);
    assert_eq!(shipping(false).unwrap_err().raw_os_error(), Some(32));
    drop(second);
    drop(shipping(false).unwrap());
    assert_eq!(
        root.open_single_link_file(name)
            .unwrap()
            .change_stamp()
            .unwrap(),
        stamp
    );
}

#[cfg(windows)]
#[test]
fn installed_image_guard_distinguishes_the_loaded_image_from_a_byte_identical_copy() {
    let fixture = Synthetic::new();
    if support::smb_fixture_name().is_some() {
        return;
    }
    let executable = std::env::current_exe().unwrap();
    let parent = Directory::open_machine_directory(executable.parent().unwrap()).unwrap();
    let name = executable.file_name().unwrap();
    let running = parent.hold_running_image(name).unwrap();
    fs::copy(&executable, fixture.0.join(name)).unwrap();
    assert!(fixture.root().hold_running_image(name).is_err());
    assert!(running.is_current_single_link().unwrap());
}

#[cfg(windows)]
#[test]
fn private_ntfs_flush_uses_the_held_file_and_directory_and_honors_write_sharing() {
    use std::os::windows::fs::OpenOptionsExt;
    let fixture = Synthetic::new();
    let root = fixture.root();
    let name = OsStr::new("config.yaml");
    let path = fixture.0.join(name);
    fs::write(&path, b"original").unwrap();
    let original = root.open_single_link_file(name).unwrap();
    if support::smb_fixture_name().is_some() {
        assert!(root.sync_local_ntfs_at(&fixture.0).is_err());
        assert!(original.sync_private_ntfs().is_err());
        return;
    }
    let deny_write = File::options()
        .read(true)
        .share_mode(5)
        .open(&path)
        .unwrap();
    assert_eq!(
        original.sync_private_ntfs().unwrap_err().raw_os_error(),
        Some(32)
    );
    drop(deny_write);
    original.sync_private_ntfs().unwrap();
    let other = fixture.0.join("other");
    fs::create_dir(&other).unwrap();
    assert!(root.sync_local_ntfs_at(&other).is_err());
    assert!(
        root.sync_local_ntfs_at(fixture.0.ancestors().last().unwrap())
            .is_err()
    );
    root.sync_local_ntfs_at(&fixture.0).unwrap();
    fs::rename(&path, fixture.0.join("prior")).unwrap();
    fs::write(&path, b"replacement").unwrap();
    assert!(original.sync_private_ntfs().is_err());
    assert_eq!(fs::read(path).unwrap(), b"replacement");
}

#[cfg(windows)]
#[test]
fn private_ntfs_mapping_flush_requires_write_sharing_and_never_extends_the_file() {
    use std::os::windows::fs::OpenOptionsExt;
    let fixture = Synthetic::new();
    let root = fixture.root();
    let name = OsStr::new("sync-state.db-shm");
    let path = fixture.0.join(name);
    let bytes = vec![0x5a; 32_768];
    fs::write(&path, &bytes).unwrap();
    let held = root.open_single_link_file(name).unwrap();
    if support::smb_fixture_name().is_some() {
        assert!(held.sync_private_ntfs_mapping(96).is_err());
        return;
    }

    let deny_write = File::options()
        .read(true)
        .share_mode(5)
        .open(&path)
        .unwrap();
    assert_eq!(
        held.sync_private_ntfs_mapping(96)
            .unwrap_err()
            .raw_os_error(),
        Some(32)
    );
    drop(deny_write);
    for length in [1, 96, bytes.len()] {
        held.sync_private_ntfs_mapping(length).unwrap();
    }
    for length in [0, bytes.len() + 1, usize::MAX] {
        assert!(held.sync_private_ntfs_mapping(length).is_err());
        assert_eq!(fs::read(&path).unwrap(), bytes);
    }

    // A leaked mapped view would prevent truncation on NTFS. Reuse the
    // original handle to check the current length after the file shrinks.
    let writer = File::options().write(true).open(&path).unwrap();
    writer.set_len(95).unwrap();
    assert!(held.sync_private_ntfs_mapping(96).is_err());
    assert_eq!(writer.metadata().unwrap().len(), 95);
    writer.set_len(0).unwrap();
    assert!(held.sync_private_ntfs_mapping(1).is_err());
    assert_eq!(writer.metadata().unwrap().len(), 0);
}

#[cfg(windows)]
#[test]
fn private_ntfs_mapping_flush_refuses_an_alias_and_a_byte_identical_replacement() {
    let fixture = Synthetic::new();
    if support::smb_fixture_name().is_some() {
        return;
    }
    let root = fixture.root();
    let name = OsStr::new("sync-state.db-shm");
    let path = fixture.0.join(name);
    let other = fixture.0.join("other");
    fs::write(&path, [0x5a; 96]).unwrap();
    let held = root.open_single_link_file(name).unwrap();
    held.sync_private_ntfs_mapping(96).unwrap();

    fs::rename(&path, &other).unwrap();
    fs::copy(&other, &path).unwrap();
    let replacement = root.open_single_link_file(name).unwrap();
    assert_ne!(replacement.identity(), held.identity());
    assert!(held.sync_private_ntfs_mapping(96).is_err());
    replacement.sync_private_ntfs_mapping(96).unwrap();
    fs::hard_link(&path, fixture.0.join("alias")).unwrap();
    assert!(replacement.sync_private_ntfs_mapping(96).is_err());
    assert_eq!(fs::read(path).unwrap(), fs::read(other).unwrap());
}

#[cfg(windows)]
mod witnessed_replacement {
    use super::*;
    use std::os::windows::fs::OpenOptionsExt;

    const CANDIDATE: &str = "ifw-candidate.yaml";
    const ACTIVE: &str = "config.yaml";
    const ROLLBACK: &str = "ifw-rollback.yaml";

    fn prepare(fixture: &Synthetic) -> (FileIdentity, FileIdentity) {
        let root = fixture.root();
        fs::write(fixture.0.join(CANDIDATE), b"approved").unwrap();
        fs::write(fixture.0.join(ACTIVE), b"original").unwrap();
        let candidate = root.single_link_identity(CANDIDATE.as_ref()).unwrap();
        let original = root.single_link_identity(ACTIVE.as_ref()).unwrap();
        // This generic operation also creates a real two-link control on SMB.
        let file = File::open(fixture.0.join(ACTIVE)).unwrap();
        root.link_private_file_noreplace(&file, ACTIVE.as_ref(), ROLLBACK.as_ref())
            .unwrap();
        (candidate, original)
    }

    fn assert_pending(fixture: &Synthetic, candidate: FileIdentity, original: FileIdentity) {
        let root = fixture.root();
        let proposal = root.open_single_link_file(CANDIDATE.as_ref()).unwrap();
        assert_eq!(proposal.identity(), candidate);
        assert_eq!(std::io::read_to_string(proposal).unwrap(), "approved");
        let (active, rollback) = root
            .open_linked_pair(ACTIVE.as_ref(), ROLLBACK.as_ref(), 3, original.to_bytes())
            .unwrap();
        assert_eq!(std::io::read_to_string(active).unwrap(), "original");
        assert_eq!(std::io::read_to_string(rollback).unwrap(), "original");
    }

    #[test]
    fn replacement_preserves_the_witness_after_the_active_reader_exits() {
        let fixture = Synthetic::new();
        let (candidate, original) = prepare(&fixture);
        {
            let root = fixture.root();
            let replace = || {
                root.replace_witnessed_original(
                    CANDIDATE.as_ref(),
                    ACTIVE.as_ref(),
                    ROLLBACK.as_ref(),
                    3,
                    candidate.to_bytes(),
                    original.to_bytes(),
                )
            };
            if support::smb_fixture_name().is_some() {
                assert!(matches!(replace(), Err(PublishError::BeforeRename(_))));
                assert_pending(&fixture, candidate, original);
                println!("smb_original_replacement_refused=true");
                return;
            }

            let deny_delete = |name| {
                File::options()
                    .read(true)
                    .share_mode(3)
                    .open(fixture.0.join(name))
                    .unwrap()
            };
            let incompatible = deny_delete(ACTIVE);
            let Err(PublishError::RenameOutcomeUnknown(error)) = replace() else {
                panic!("expected a sharing violation on the submitted rename");
            };
            assert_eq!(error.raw_os_error(), Some(32));
            assert_pending(&fixture, candidate, original);
            drop(incompatible);

            let reader = root.open_file(ACTIVE.as_ref()).unwrap();
            let rollback = deny_delete(ROLLBACK);
            replace().unwrap();
            assert_eq!(std::io::read_to_string(reader).unwrap(), "original");
            assert_eq!(std::io::read_to_string(rollback).unwrap(), "original");
        }
        let reopened = fixture.root();
        assert!(!reopened.entry_present(CANDIDATE.as_ref()).unwrap());
        let active = reopened.open_single_link_file(ACTIVE.as_ref()).unwrap();
        let rollback = reopened.open_single_link_file(ROLLBACK.as_ref()).unwrap();
        assert_eq!(active.identity(), candidate);
        assert_eq!(rollback.identity(), original);
        assert_eq!(std::io::read_to_string(active).unwrap(), "approved");
        assert_eq!(std::io::read_to_string(rollback).unwrap(), "original");
    }

    #[test]
    fn replacement_requires_the_canonical_names_approved_ids_and_complete_inventory() {
        let fixture = Synthetic::new();
        let (candidate, original) = prepare(&fixture);
        let root = fixture.root();
        let replace = |name: &str, limit, pending, old| {
            root.replace_witnessed_original(
                name.as_ref(),
                ACTIVE.as_ref(),
                ROLLBACK.as_ref(),
                limit,
                pending,
                old,
            )
        };
        let c = candidate.to_bytes();
        let o = original.to_bytes();
        for (name, limit, pending, old) in [
            (CANDIDATE, 2, c, o),
            ("IFW-CANDIDATE.YAML", 3, c, o),
            (CANDIDATE, 3, [0; 24], o),
            (CANDIDATE, 3, c, [0; 24]),
            (CANDIDATE, 3, o, o),
        ] {
            assert!(matches!(
                replace(name, limit, pending, old),
                Err(PublishError::BeforeRename(_))
            ));
            assert_pending(&fixture, candidate, original);
        }
        let pin = File::open(fixture.0.join(CANDIDATE)).unwrap();
        let alias = OsStr::new("another-candidate");
        root.link_private_file_noreplace(&pin, CANDIDATE.as_ref(), alias)
            .unwrap();
        assert!(matches!(
            replace(CANDIDATE, 4, c, o),
            Err(PublishError::BeforeRename(_))
        ));
        root.open_linked_pair(CANDIDATE.as_ref(), alias, 4, c)
            .unwrap();
        root.open_linked_pair(ACTIVE.as_ref(), ROLLBACK.as_ref(), 4, o)
            .unwrap();
    }
}

#[cfg(windows)]
#[test]
fn a_retained_original_survives_reopening_and_withdrawing_its_witness() {
    let fixture = Synthetic::new();
    let name = OsStr::new("config.yaml");
    let witness = OsStr::new("settings-transactions");
    let bytes = b"language: de\n";
    fs::write(fixture.0.join(name), bytes).unwrap();
    let (directory_id, file_id) = {
        let root = fixture.root();
        let original = root.open_single_link_file(name).unwrap();
        let id = original.identity();
        assert_eq!(root.single_link_identity(name).unwrap(), id);
        let result = root.link_verified_file_noreplace(&original, name, witness, 2);
        if support::smb_fixture_name().is_some() {
            // A private profile cannot be reserved on a share, even when its
            // backing volume is NTFS. The original must remain the sole name.
            assert!(result.is_err());
            assert!(!root.entry_present(witness).unwrap());
            assert_eq!(root.single_link_identity(name).unwrap(), id);
            assert_eq!(std::io::read_to_string(original).unwrap().as_bytes(), bytes);
            println!("smb_original_reservation_refused=true");
            return;
        }
        result.unwrap();
        assert!(!original.is_current_single_link().unwrap());
        assert!(root.single_link_identity(name).is_err());
        assert_eq!(std::io::read_to_string(original).unwrap().as_bytes(), bytes);
        (root.directory_identity().unwrap(), id)
    };
    {
        let root = fixture.root();
        assert_eq!(root.directory_identity().unwrap(), directory_id);
        let (original, retained_witness) = root
            .open_linked_pair(name, witness, 2, file_id.to_bytes())
            .unwrap();
        root.withdraw_linked_witness(name, witness, 2, file_id.to_bytes())
            .unwrap();
        assert!(original.is_current_single_link().unwrap());
        assert!(!root.entry_present(witness).unwrap());
        assert_eq!(
            std::io::read_to_string(retained_witness)
                .unwrap()
                .as_bytes(),
            bytes
        );
    }
    let root = fixture.root();
    assert!(!root.entry_present(witness).unwrap());
    assert_eq!(root.single_link_identity(name).unwrap(), file_id);
    let original = root.open_single_link_file(name).unwrap();
    assert_eq!(std::io::read_to_string(original).unwrap().as_bytes(), bytes);
}

#[cfg(windows)]
#[test]
fn withdrawing_a_verified_witness_respects_delete_sharing_on_its_selected_name() {
    use std::os::windows::fs::OpenOptionsExt;
    let fixture = Synthetic::new();
    let root = fixture.root();
    let name = OsStr::new("config.yaml");
    let witness = OsStr::new("ifw-rollback.yaml");
    let path = fixture.0.join(name);
    fs::write(&path, b"original").unwrap();
    let original = root.open_single_link_file(name).unwrap();
    let id = original.identity().to_bytes();
    assert!(
        root.link_verified_file_noreplace(&original, name, witness, 1)
            .is_err()
    );
    assert!(!root.entry_present(witness).unwrap());
    if support::smb_fixture_name().is_some() {
        // Establish a real two-link pair using the existing generic staging
        // operation. Local-profile withdrawal must leave both UNC names intact.
        let source = File::open(&path).unwrap();
        root.link_private_file_noreplace(&source, name, witness)
            .unwrap();
        root.open_linked_pair(name, witness, 3, id).unwrap();
        assert!(root.withdraw_linked_witness(name, witness, 3, id).is_err());
        let (first, second) = root.open_linked_pair(name, witness, 3, id).unwrap();
        assert_eq!(std::io::read_to_string(first).unwrap(), "original");
        assert_eq!(std::io::read_to_string(second).unwrap(), "original");
        println!("smb_original_withdrawal_refused=true");
        return;
    }
    root.link_verified_file_noreplace(&original, name, witness, 3)
        .unwrap();
    assert!(
        root.withdraw_linked_witness(name, witness, 3, [0; 24])
            .is_err()
    );
    let third = fixture.0.join("extra-link");
    fs::hard_link(&path, &third).unwrap();
    assert!(root.withdraw_linked_witness(name, witness, 3, id).is_err());
    fs::remove_file(third).unwrap();
    {
        let reader = File::options()
            .read(true)
            .share_mode(3)
            .open(fixture.0.join(witness))
            .unwrap();
        let error = root
            .withdraw_linked_witness(name, witness, 3, id)
            .unwrap_err();
        assert_eq!(error.raw_os_error(), Some(32)); // ERROR_SHARING_VIOLATION
        let (first, second) = root.open_linked_pair(name, witness, 3, id).unwrap();
        assert_eq!(std::io::read_to_string(first).unwrap(), "original");
        assert_eq!(std::io::read_to_string(second).unwrap(), "original");
        assert_eq!(FileIdentity::from_file(&reader).unwrap().to_bytes(), id);
        assert_eq!(std::io::read_to_string(reader).unwrap(), "original");
    }
    let reader = File::options()
        .read(true)
        .share_mode(3)
        .open(&path)
        .unwrap();
    root.withdraw_linked_witness(name, witness, 3, id).unwrap();
    assert!(!root.entry_present(witness).unwrap());
    assert_eq!(root.single_link_identity(name).unwrap().to_bytes(), id);
    assert_eq!(fs::read(&path).unwrap(), b"original");
    assert_eq!(FileIdentity::from_file(&reader).unwrap().to_bytes(), id);
    assert_eq!(std::io::read_to_string(reader).unwrap(), "original");
}

#[cfg(windows)]
#[test]
fn a_held_private_output_gains_a_witness_in_its_own_directory() {
    let fixture = Synthetic::new();
    let stage = fixture.root();
    let source = OsStr::new("proposed.yaml");
    let witness = OsStr::new("proposed.witness");
    let mut output = File::options()
        .write(true)
        .create_new(true)
        .open(fixture.0.join(source))
        .unwrap();
    output.write_all(b"checked settings").unwrap();
    output.sync_all().unwrap();
    let id = FileIdentity::from_file(&output).unwrap().to_bytes();
    stage
        .link_private_file_noreplace(&output, source, witness)
        .unwrap();
    let (proposal, pin) = stage.open_linked_pair(source, witness, 2, id).unwrap();
    assert_eq!(
        std::io::read_to_string(proposal).unwrap(),
        "checked settings"
    );
    assert_eq!(std::io::read_to_string(pin).unwrap(), "checked settings");
}

#[cfg(windows)]
#[test]
fn a_private_witness_preserves_an_occupied_name_and_rejects_a_rebound_source() {
    let fixture = Synthetic::new();
    let stage = fixture.root();
    let source = OsStr::new("proposed.yaml");
    let witness = OsStr::new("proposed.witness");
    let path = fixture.0.join(source);
    let witness_path = fixture.0.join(witness);
    let mut held = File::options()
        .write(true)
        .create_new(true)
        .open(&path)
        .unwrap();
    held.write_all(b"checked").unwrap();
    held.sync_all().unwrap();
    fs::write(&witness_path, b"preserve").unwrap();
    let occupied = stage.open_single_link_file(witness).unwrap();
    assert_eq!(
        stage
            .link_private_file_noreplace(&held, source, witness)
            .unwrap_err()
            .kind(),
        std::io::ErrorKind::AlreadyExists
    );
    assert!(occupied.is_current_single_link().unwrap());
    assert_eq!(fs::read(&witness_path).unwrap(), b"preserve");
    assert!(stage.open_single_link_file(source).is_ok());
    drop(occupied);
    fs::rename(&witness_path, fixture.0.join("occupied")).unwrap();
    fs::rename(&path, fixture.0.join("original")).unwrap();
    fs::write(&path, b"checked").unwrap();
    assert!(
        stage
            .link_private_file_noreplace(&held, source, witness)
            .is_err()
    );
    assert!(!stage.entry_present(witness).unwrap());
    assert!(stage.open_single_link_file(source).is_ok());
    assert!(stage.open_single_link_file(OsStr::new("original")).is_ok());
}

#[cfg(target_os = "linux")]
#[test]
fn private_child_rename_preserves_occupied_destinations_and_requires_the_original_directory() {
    use std::os::unix::fs::DirBuilderExt;
    let fixture = Synthetic::new();
    let root = fixture.root();
    let pending = OsStr::new("pending");
    let ledger = OsStr::new("ledger");
    let other = OsStr::new("other");
    let history = OsStr::new("history");
    for name in [pending, other] {
        fs::DirBuilder::new()
            .mode(0o700)
            .create(fixture.0.join(name))
            .unwrap();
    }
    let child = root.open_directory(pending).unwrap();
    let foreign = root.open_directory(other).unwrap();
    let refuse = |source, target| {
        assert!(matches!(
            root.rename_private_child(source, &child, target),
            Err(PublishError::BeforeRename(_))
        ));
    };
    refuse(pending, pending);
    refuse(pending, other);
    refuse(other, ledger);
    refuse(pending, OsStr::new("a/b"));
    assert!(
        child
            .same_directory(&root.open_directory(pending).unwrap())
            .unwrap()
    );
    assert!(
        foreign
            .same_directory(&root.open_directory(other).unwrap())
            .unwrap()
    );
    assert!(!root.entry_present(ledger).unwrap());
    fs::write(fixture.0.join(pending).join("receipt"), b"prepared").unwrap();

    root.rename_private_child(pending, &child, ledger).unwrap();
    assert!(!root.entry_present(pending).unwrap());
    assert!(
        child
            .same_directory(&root.open_directory(ledger).unwrap())
            .unwrap()
    );
    root.rename_private_child(ledger, &child, history).unwrap();
    assert!(!root.entry_present(ledger).unwrap());
    assert!(
        child
            .same_directory(&root.open_directory(history).unwrap())
            .unwrap()
    );
    assert_eq!(
        fs::read(fixture.0.join(history).join("receipt")).unwrap(),
        b"prepared"
    );
}

#[cfg(target_os = "linux")]
#[test]
fn import_publishes_only_the_held_private_stage_under_a_protected_parent() {
    use std::os::unix::fs::PermissionsExt;
    let fixture = Synthetic::new();
    let parent = fixture.root();
    let stage = OsStr::new("import-stage");
    let target = OsStr::new("portable");
    let other = OsStr::new("other");
    let held = parent.create_private_directory_new(stage).unwrap();
    let occupied = parent.create_private_directory_new(other).unwrap();
    let mode = |path, bits| fs::set_permissions(path, fs::Permissions::from_mode(bits)).unwrap();
    mode(fixture.0.clone(), 0o777);
    assert!(matches!(
        parent.publish_staged_directory(stage, &held, target),
        Err(PublishError::BeforeRename(_))
    ));
    mode(fixture.0.clone(), 0o755);
    mode(fixture.0.join(stage), 0o755);
    assert!(
        parent
            .publish_staged_directory(stage, &held, target)
            .is_err()
    );
    mode(fixture.0.join(stage), 0o700);
    assert!(
        parent
            .publish_staged_directory(stage, &occupied, target)
            .is_err()
    );
    assert!(
        parent
            .publish_staged_directory(stage, &held, other)
            .is_err()
    );
    assert!(
        parent
            .open_directory(other)
            .unwrap()
            .same_directory(&occupied)
            .unwrap()
    );
    parent
        .publish_staged_directory(stage, &held, target)
        .unwrap();
    mode(fixture.0.clone(), 0o1777);
    parent
        .publish_staged_directory(target, &held, stage)
        .unwrap();
    assert!(
        parent
            .open_directory(stage)
            .unwrap()
            .same_directory(&held)
            .unwrap()
    );
    assert!(!parent.entry_present(target).unwrap());
}

#[cfg(target_os = "linux")]
#[test]
fn private_exchange_swaps_single_link_identities_in_the_held_directories() {
    use std::os::unix::fs::DirBuilderExt;
    for separate_parent in [false, true] {
        let fixture = Synthetic::new();
        let profile = fixture.root();
        let ledger = fixture.0.join("ledger");
        fs::DirBuilder::new().mode(0o700).create(&ledger).unwrap();
        let stage = if separate_parent {
            profile.open_directory(OsStr::new("ledger")).unwrap()
        } else {
            profile.clone()
        };
        let source = OsStr::new("config.yaml");
        let candidate = OsStr::new("candidate.yaml");
        fs::write(fixture.0.join(source), b"old").unwrap();
        let path = if separate_parent { &ledger } else { &fixture.0 };
        fs::write(path.join(candidate), b"new").unwrap();
        let mut original = profile.open_single_link_file(source).unwrap();
        let mut replacement = stage.open_single_link_file(candidate).unwrap();

        if separate_parent {
            fs::rename(&ledger, fixture.0.join("held-ledger")).unwrap();
            fs::create_dir(&ledger).unwrap();
            fs::write(ledger.join(candidate), b"unrelated").unwrap();
        }
        original.exchange_private_entry(&replacement).unwrap();
        assert!(!original.is_current_entry().unwrap());
        assert!(!replacement.is_current_entry().unwrap());
        let active = profile.open_single_link_file(source).unwrap();
        let retired = stage.open_single_link_file(candidate).unwrap();
        assert_eq!(active.identity(), replacement.identity());
        assert_eq!(retired.identity(), original.identity());
        assert_eq!(std::io::read_to_string(&mut original).unwrap(), "old");
        assert_eq!(std::io::read_to_string(&mut replacement).unwrap(), "new");
        assert!(matches!(
            original.exchange_private_entry(&replacement),
            Err(PublishError::BeforeRename(_))
        ));
        assert_eq!(fs::read(fixture.0.join(source)).unwrap(), b"new");
        if separate_parent {
            assert_eq!(fs::read(ledger.join(candidate)).unwrap(), b"unrelated");
        }
    }
}

#[cfg(target_os = "linux")]
#[test]
fn private_exchange_refuses_a_shared_parent_alias_or_rebound_name_before_submission() {
    use std::os::unix::fs::PermissionsExt;
    let fixture = Synthetic::new();
    let root = fixture.root();
    let active = fixture.0.join("active");
    let candidate = fixture.0.join("candidate");
    let alias = fixture.0.join("alias");
    fs::write(&active, b"original").unwrap();
    fs::write(&candidate, b"proposed").unwrap();
    let original = root.open_single_link_file(OsStr::new("active")).unwrap();
    let proposal = root.open_single_link_file(OsStr::new("candidate")).unwrap();
    let refuse = |a: &safe_fs::VerifiedFile, b: &safe_fs::VerifiedFile| {
        assert!(matches!(
            a.exchange_private_entry(b),
            Err(PublishError::BeforeRename(_))
        ));
        assert_eq!(fs::read(&active).unwrap(), b"original");
        assert_eq!(fs::read(&candidate).unwrap(), b"proposed");
    };
    refuse(&original, &original);
    fs::set_permissions(&fixture.0, fs::Permissions::from_mode(0o755)).unwrap();
    refuse(&original, &proposal);
    fs::set_permissions(&fixture.0, fs::Permissions::from_mode(0o700)).unwrap();
    fs::hard_link(&candidate, &alias).unwrap();
    refuse(&original, &proposal);
    assert_eq!(
        FileIdentity::from_file(&File::open(&alias).unwrap()).unwrap(),
        proposal.identity()
    );
    fs::remove_file(alias).unwrap();
    fs::rename(&active, fixture.0.join("moved")).unwrap();
    fs::write(&active, b"original").unwrap();
    let foreign = root.open_single_link_file(OsStr::new("active")).unwrap();
    assert_ne!(foreign.identity(), original.identity());
    refuse(&original, &proposal);
    refuse(&proposal, &original);
    assert!(foreign.is_current_single_link().unwrap());
    assert!(proposal.is_current_single_link().unwrap());
}

#[test]
fn a_private_pair_requires_two_canonical_names_and_exactly_two_links() {
    let fixture = Synthetic::new();
    let root = fixture.root();
    let name = OsStr::new("proposed.yaml");
    let witness = OsStr::new("proposed.witness");
    let path = fixture.0.join(name);
    let other = fixture.0.join(witness);
    fs::write(&path, b"checked").unwrap();
    let original = File::open(&path).unwrap();
    fs::hard_link(&path, &other).unwrap();
    let expected = FileIdentity::from_file(&original).unwrap().to_bytes();
    assert!(root.open_linked_pair(name, witness, 2, [0; 24]).is_err());
    let (mut proposal, mut pin) = root.open_linked_pair(name, witness, 2, expected).unwrap();
    for file in [&mut proposal, &mut pin] {
        assert_eq!(file.identity().to_bytes(), expected);
        let mut contents = Vec::new();
        file.read_to_end(&mut contents).unwrap();
        assert_eq!(contents, b"checked");
    }
    drop((proposal, pin));
    assert!(root.open_linked_pair(name, name, 2, expected).is_err());
    assert!(
        root.open_linked_pair(name, OsStr::new("PROPOSED.YAML"), 2, expected)
            .is_err()
    );
    assert!(root.open_linked_pair(name, witness, 1, expected).is_err());
    fs::hard_link(&path, fixture.0.join("another")).unwrap();
    assert!(root.open_linked_pair(name, witness, 3, expected).is_err());
    fs::remove_file(fixture.0.join("another")).unwrap();
    fs::remove_file(&other).unwrap();
    fs::write(&other, b"checked").unwrap();
    assert!(root.open_linked_pair(name, witness, 2, expected).is_err());
}

#[test]
fn a_discard_renames_one_link_and_clears_the_object_observed_by_an_existing_reader() {
    let fixture = Synthetic::new();
    let root = fixture.root();
    let source = OsStr::new("proposed.yaml");
    let witness = OsStr::new("proposed.witness");
    let discard = OsStr::new("discarding.yaml");
    let old = fixture.0.join(source);
    let kept = fixture.0.join(witness);
    let next = fixture.0.join(discard);
    fs::write(&old, b"private draft").unwrap();
    fs::hard_link(&old, &kept).unwrap();
    let mut original = File::open(&old).unwrap();
    let id = FileIdentity::from_file(&original).unwrap().to_bytes();

    fs::write(&next, b"occupied").unwrap();
    assert!(
        root.rename_link_noreplace(source, witness, discard, 3, id)
            .is_err()
    );
    assert_eq!(fs::read(&next).unwrap(), b"occupied");
    fs::remove_file(&next).unwrap();
    root.rename_link_noreplace(source, witness, discard, 3, id)
        .unwrap();
    assert!(!old.try_exists().unwrap());
    assert_eq!(fs::read(&kept).unwrap(), b"private draft");
    assert!(
        root.clear_linked_file(discard, witness, 3, id, |_| Err(std::io::Error::other(
            "draft changed"
        )))
        .is_err()
    );
    assert_eq!(fs::read(&next).unwrap(), b"private draft");
    root.clear_linked_file(discard, witness, 3, id, |observed| {
        let mut contents = Vec::new();
        observed.read_to_end(&mut contents)?;
        assert_eq!(contents, b"private draft");
        Ok(())
    })
    .unwrap();
    assert_eq!(original.read(&mut [0]).unwrap(), 0);
    assert!(fs::read(&next).unwrap().is_empty());
    assert!(fs::read(&kept).unwrap().is_empty());
    assert_eq!(FileIdentity::from_file(&original).unwrap().to_bytes(), id);
    root.clear_linked_file(discard, witness, 3, id, |observed| {
        assert_eq!(observed.metadata()?.len(), 0);
        Ok(())
    })
    .unwrap();
}

#[cfg(target_os = "linux")]
#[test]
fn directory_attribute_follows_the_held_directory_after_an_ordinary_rename() {
    use std::ffi::{c_char, c_int, c_void};
    use std::os::fd::AsRawFd;
    unsafe extern "C" {
        fn fsetxattr(
            fd: c_int,
            name: *const c_char,
            value: *const c_void,
            size: usize,
            flags: c_int,
        ) -> c_int;
    }

    let profile = Synthetic::new();
    let album = profile.0.join("album");
    fs::create_dir(&album).unwrap();
    let file = File::open(&album).unwrap();
    let name = c"user.ifw-test-label";
    let original = b"original label";
    // SAFETY: the directory descriptor, name and complete value are live through the call.
    let result = unsafe {
        fsetxattr(
            file.as_raw_fd(),
            name.as_ptr(),
            original.as_ptr().cast(),
            original.len(),
            0,
        )
    };
    assert_eq!(result, 0, "{}", std::io::Error::last_os_error());
    let directory = profile.root().open_directory(OsStr::new("album")).unwrap();
    fs::rename(&album, profile.0.join("moved")).unwrap();
    fs::create_dir(&album).unwrap();
    let mut bytes = [0; 32];
    let count = directory.read_user_attribute(name, &mut bytes).unwrap();
    assert_eq!(&bytes[..count], original);
    assert!(
        directory
            .read_user_attribute(name, &mut bytes[..1])
            .is_err()
    );
    assert!(directory.read_user_attribute(name, &mut []).is_err());
    assert!(
        directory
            .read_user_attribute(c"system.ifw-test", &mut bytes)
            .is_err()
    );
    assert!(
        Directory::open_root(&album)
            .unwrap()
            .read_user_attribute(name, &mut bytes)
            .is_err()
    );
}

fn sample_time(seconds: u64) -> SystemTime {
    SystemTime::UNIX_EPOCH + Duration::from_secs(seconds)
}

fn write_timed(path: &Path, contents: &[u8], time: SystemTime) {
    fs::write(path, contents).unwrap();
    fs::OpenOptions::new()
        .write(true)
        .open(path)
        .unwrap()
        .set_modified(time)
        .unwrap();
}

#[test]
fn contents_metadata_and_repair_keep_one_identity_when_a_leaf_name_changes() {
    let profile = Synthetic::new();
    let root = profile.root();
    let path = profile.0.join("image");
    let moved = profile.0.join("moved");
    let stamp = sample_time(1_600_000_000);
    write_timed(&path, b"original", stamp);
    let mut repair = root.open_for_time_repair(OsStr::new("image")).unwrap();
    let identity = repair.media().identity();
    assert!(repair.media().is_current_entry().unwrap());
    fs::rename(&path, &moved).unwrap();
    assert!(!repair.media().is_current_entry().unwrap());
    write_timed(&path, b"external", stamp);
    let replacement = root.open_file(OsStr::new("image")).unwrap();
    assert_ne!(identity, replacement.identity());
    assert_eq!(
        repair.media().metadata().unwrap().len(),
        replacement.metadata().unwrap().len()
    );
    assert_eq!(
        repair.media().metadata().unwrap().modified().unwrap(),
        replacement.metadata().unwrap().modified().unwrap()
    );
    let mut contents = String::new();
    repair.media().read_to_string(&mut contents).unwrap();
    assert_eq!(contents, "original");
    assert!(!repair.media().is_current_entry().unwrap());
    assert!(repair.set_times(stamp, sample_time(1_700_000_000)).is_err());
    assert_eq!(fs::read(&path).unwrap(), b"external");
    assert_eq!(fs::metadata(&path).unwrap().modified().unwrap(), stamp);
    assert_eq!(fs::metadata(&moved).unwrap().modified().unwrap(), stamp);
}

#[test]
fn repair_updates_a_single_link_and_refuses_an_observed_hardlink() {
    let profile = Synthetic::new();
    let root = profile.root();
    let media = profile.0.join("image");
    fs::write(&media, b"synthetic").unwrap();
    let lease = root.open_for_time_repair(OsStr::new("image")).unwrap();
    let stamp = sample_time(1_650_000_000);
    lease.set_times(stamp, stamp).unwrap();
    assert_eq!(fs::metadata(&media).unwrap().modified().unwrap(), stamp);
    #[cfg(windows)]
    assert_eq!(fs::metadata(&media).unwrap().created().unwrap(), stamp);
    let alias = profile.0.join("alias");
    fs::hard_link(&media, &alias).unwrap();
    assert!(lease.set_times(stamp, sample_time(1_700_000_000)).is_err());
    assert_eq!(fs::metadata(&alias).unwrap().modified().unwrap(), stamp);
    assert_eq!(fs::read(alias).unwrap(), b"synthetic");
}

#[test]
fn root_and_child_leases_keep_original_directory_during_ordinary_replacement() {
    let profile = Synthetic::new();
    let original = profile.0.join("watch");
    let inside = original.join("album");
    let external = profile.0.join("other");
    let external_album = external.join("album");
    fs::create_dir_all(&inside).unwrap();
    fs::create_dir_all(&external_album).unwrap();
    fs::write(inside.join("sample"), b"inside").unwrap();
    let stamp = sample_time(1_600_000_000);
    write_timed(&external_album.join("sample"), b"outside", stamp);
    let root = Directory::open_root(&original).unwrap();
    let album = root.open_directory(OsStr::new("album")).unwrap();
    drop(root); // the operation retains the root and intermediate directory.
    let moved = profile.0.join("moved");
    let rename = fs::rename(&original, &moved);
    #[cfg(windows)]
    {
        let error = rename.unwrap_err();
        assert!(matches!(error.raw_os_error(), Some(5 | 32)), "{error}");
    }
    #[cfg(unix)]
    {
        rename.unwrap();
        fs::rename(&external, &original).unwrap();
    }
    let entries = album.entries(4).unwrap();
    assert_eq!(entries.len(), 1);
    assert_eq!(entries[0].name, "sample");
    assert_eq!(entries[0].kind, EntryKind::File);
    let mut bytes = Vec::new();
    album
        .open_file(OsStr::new("sample"))
        .unwrap()
        .read_to_end(&mut bytes)
        .unwrap();
    assert_eq!(bytes, b"inside");
    #[cfg(windows)]
    let sentinel = external_album.join("sample");
    #[cfg(unix)]
    let sentinel = original.join("album/sample");
    assert_eq!(fs::read(&sentinel).unwrap(), b"outside");
    assert_eq!(fs::metadata(sentinel).unwrap().modified().unwrap(), stamp);
}

#[test]
fn linked_directory_and_disguised_root_fail_closed_during_enumeration() {
    let profile = Synthetic::new();
    fs::create_dir(profile.0.join("real")).unwrap();
    fs::write(profile.0.join("real/sentinel"), b"preserved").unwrap();
    #[cfg(unix)]
    std::os::unix::fs::symlink("real", profile.0.join("link")).unwrap();
    #[cfg(windows)]
    {
        // cmd.exe cannot use a UNC current directory. Only create the junction
        // on the dedicated backing volume. All tested lease calls use the UNC.
        let directory = match support::smb_fixture_name() {
            Some(name) => std::path::PathBuf::from(
                std::env::var_os("RUNNER_TEMP").expect("disposable SMB backing directory"),
            )
            .join(name)
            .join(profile.0.file_name().unwrap()),
            None => profile.0.clone(),
        };
        let result = std::process::Command::new("cmd.exe")
            .args(["/d", "/c", "mklink", "/j", "link", "real"])
            .current_dir(directory)
            .output()
            .unwrap();
        assert!(
            result.status.success(),
            "{}",
            String::from_utf8_lossy(&result.stderr)
        );
    }
    let root = profile.root();
    let link = profile.0.join("link");
    assert!(root.entry_present(OsStr::new("link")).unwrap());
    assert!(!root.entry_present(OsStr::new("absent")).unwrap());
    assert!(Directory::open_root(&link).is_err());
    assert!(Directory::open_root(&link.join(".")).is_err());
    assert!(root.open_directory(OsStr::new("link")).is_err());
    assert!(root.entries(10).is_err());
    assert_eq!(
        fs::read(profile.0.join("real/sentinel")).unwrap(),
        b"preserved"
    );
}

#[test]
fn reserved_names_and_invalid_components_never_authorize_media() {
    let profile = Synthetic::new();
    let root = profile.root();
    fs::create_dir(profile.0.join(".IFW-internal-private")).unwrap();
    fs::write(profile.0.join("Grüße-雪"), b"content").unwrap();
    for invalid in [
        "",
        ".",
        "..",
        "a/b",
        ".iFw-Internal-private",
        "a/../b",
        "a\0b",
    ] {
        assert!(root.entry_present(OsStr::new(invalid)).is_err());
        assert!(root.open_file(OsStr::new(invalid)).is_err());
        assert!(root.open_directory(OsStr::new(invalid)).is_err());
    }
    #[cfg(windows)]
    for invalid in [r"a\b", "Grüße-雪:stream", "name.", "name "] {
        assert!(root.entry_present(OsStr::new(invalid)).is_err());
        assert!(root.open_file(OsStr::new(invalid)).is_err());
    }
    assert!(root.entries(1).is_err());
    let entries = root.entries(2).unwrap();
    assert_eq!(entries.len(), 1);
    assert_eq!(entries[0].name, "Grüße-雪");
}

#[test]
fn independent_scans_read_all_directory_batches() {
    let profile = Synthetic::new();
    let root = profile.root();
    for n in 0..400 {
        File::create(profile.0.join(format!("{n:04}-{}", "a".repeat(100)))).unwrap();
    }
    std::thread::scope(|scope| {
        let scan = || {
            let mut entries: Vec<_> = root
                .entries(400)
                .unwrap()
                .into_iter()
                .map(|e| e.name)
                .collect();
            entries.sort();
            entries.dedup();
            assert_eq!(entries.len(), 400);
            entries
        };
        let other = scope.spawn(scan);
        assert_eq!(scan(), other.join().unwrap());
    });
}

#[cfg(target_os = "linux")]
#[test]
fn locked_and_special_files_are_refused_without_reading_their_data() {
    let profile = Synthetic::new();
    let root = profile.root();
    let locked = File::create(profile.0.join("writing")).unwrap();
    locked.try_lock().unwrap();
    assert!(root.open_file(OsStr::new("writing")).is_err());
    assert!(
        std::process::Command::new("mkfifo")
            .arg(profile.0.join("pipe"))
            .status()
            .unwrap()
            .success()
    );
    assert!(root.open_file(OsStr::new("pipe")).is_err());
    std::os::unix::fs::symlink("writing", profile.0.join("link")).unwrap();
    assert!(root.open_file(OsStr::new("link")).is_err());
}

#[test]
fn competing_stages_publish_one_complete_payload_without_overwriting() {
    let profile = Synthetic::new();
    let root = profile.root();
    let dest = OsStr::new("new-image");
    let mut first = root.begin_download(dest).unwrap();
    let mut second = root.begin_download(dest).unwrap();
    first.write_all(b"winner").unwrap();
    second.write_all(b"other content").unwrap();
    assert!(root.entries(10).unwrap().is_empty());
    first.publish().unwrap();
    let error = second.publish().unwrap_err();
    assert!(!error.requires_reconciliation());
    assert!(matches!(error, PublishError::BeforeRename(e)
        if e.kind() == std::io::ErrorKind::AlreadyExists));
    assert_eq!(fs::read(profile.0.join(dest)).unwrap(), b"winner");
    assert_eq!(root.entries(10).unwrap().len(), 1);
    assert!(profile.transaction_directories().is_empty());
}

#[test]
fn acknowledged_publication_with_cleanup_failure_keeps_both_destination_and_unrelated_entry() {
    let profile = Synthetic::new();
    let root = profile.root();
    let mut download = root.begin_download(OsStr::new("image")).unwrap();
    download.write_all(b"published").unwrap();
    let directories = profile.transaction_directories();
    assert_eq!(directories.len(), 1);
    let extra = directories[0].join("extra");
    fs::write(&extra, b"preserve unrelated contents").unwrap();
    let error = download.publish().unwrap_err();
    assert!(matches!(error, PublishError::AfterRename(_)));
    assert!(error.requires_reconciliation());
    assert_eq!(fs::read(profile.0.join("image")).unwrap(), b"published");
    assert_eq!(fs::read(extra).unwrap(), b"preserve unrelated contents");
}

#[test]
fn cancelled_or_dropped_stage_leaves_no_media_or_payload() {
    let profile = Synthetic::new();
    let root = profile.root();
    for cancel in [false, true] {
        let mut stage = root.begin_download(OsStr::new("new-image")).unwrap();
        stage.write_all(b"incomplete").unwrap();
        if cancel {
            stage.cancel().unwrap();
        }
    }
    assert!(root.entries(10).unwrap().is_empty());
    #[cfg(unix)]
    {
        let outer: Vec<_> = fs::read_dir(&profile.0)
            .unwrap()
            .map(|e| e.unwrap().path())
            .collect();
        assert_eq!(outer.len(), 1);
        assert_eq!(fs::read_dir(&outer[0]).unwrap().count(), 0);
        use std::os::unix::fs::PermissionsExt;
        assert_eq!(
            fs::metadata(&outer[0]).unwrap().permissions().mode() & 0o777,
            0o700
        );
    }
    #[cfg(windows)]
    assert_eq!(fs::read_dir(&profile.0).unwrap().count(), 0);
}

#[test]
fn pending_publication_uses_the_original_parent_after_a_directory_move() {
    let profile = Synthetic::new();
    let path = profile.0.join("album");
    fs::create_dir(&path).unwrap();
    let moved = profile.0.join("moved");
    let root = profile.root();
    let album = root.open_directory(OsStr::new("album")).unwrap();
    let mut stage = album.begin_download(OsStr::new("image")).unwrap();
    stage.write_all(b"authorized").unwrap();
    drop(album);
    let rename = fs::rename(&path, &moved);
    #[cfg(windows)]
    {
        let error = rename.unwrap_err();
        assert!(matches!(error.raw_os_error(), Some(5 | 32)), "{error}");
        stage.publish().unwrap();
        assert_eq!(fs::read(path.join("image")).unwrap(), b"authorized");
    }
    #[cfg(unix)]
    {
        rename.unwrap();
        fs::create_dir(&path).unwrap();
        let sentinel = path.join("image");
        let stamp = sample_time(1_630_000_000);
        write_timed(&sentinel, b"outside", stamp);
        stage.publish().unwrap();
        assert_eq!(fs::read(moved.join("image")).unwrap(), b"authorized");
        assert_eq!(fs::read(&sentinel).unwrap(), b"outside");
        assert_eq!(fs::metadata(sentinel).unwrap().modified().unwrap(), stamp);
    }
}

#[cfg(target_os = "linux")]
#[test]
fn replacing_outer_name_cannot_redirect_cancellation_or_publication() {
    let profile = Synthetic::new();
    let root = profile.root();
    let stage = root.begin_download(OsStr::new("cancelled")).unwrap();
    let outer = fs::read_dir(&profile.0)
        .unwrap()
        .next()
        .unwrap()
        .unwrap()
        .path();
    let moved = profile.0.join(".ifw-internal-moved");
    fs::rename(&outer, &moved).unwrap();
    fs::create_dir(&outer).unwrap();
    let sentinel = outer.join("payload");
    let stamp = sample_time(1_655_000_000);
    write_timed(&sentinel, b"outside", stamp);
    stage.cancel().unwrap();
    let mut next = root.begin_download(OsStr::new("image")).unwrap();
    next.write_all(b"inside").unwrap();
    next.publish().unwrap();
    assert_eq!(fs::read(profile.0.join("image")).unwrap(), b"inside");
    assert_eq!(fs::read_dir(moved).unwrap().count(), 0);
    assert_eq!(fs::read(&sentinel).unwrap(), b"outside");
    assert_eq!(fs::metadata(sentinel).unwrap().modified().unwrap(), stamp);
}

#[cfg(target_os = "linux")]
#[test]
fn active_stage_survives_container_eviction_and_revisit_creates_a_fresh_container() {
    let profile = Synthetic::new();
    let root = profile.root();
    let album_path = profile.0.join("album");
    fs::create_dir(&album_path).unwrap();
    let album = root.open_directory(OsStr::new("album")).unwrap();
    let mut held = album.begin_download(OsStr::new("image")).unwrap();
    held.write_all(b"still-live").unwrap();
    for n in 0..64 {
        let name = format!("other-{n}");
        fs::create_dir(profile.0.join(&name)).unwrap();
        root.open_directory(OsStr::new(&name))
            .unwrap()
            .begin_download(OsStr::new("probe"))
            .unwrap()
            .cancel()
            .unwrap();
    }
    album
        .begin_download(OsStr::new("second"))
        .unwrap()
        .cancel()
        .unwrap();
    assert_eq!(fs::read_dir(&album_path).unwrap().count(), 2);
    held.publish().unwrap();
    assert_eq!(fs::read(album_path.join("image")).unwrap(), b"still-live");
}

#[cfg(target_os = "linux")]
#[test]
fn changed_container_protection_stops_new_stages() {
    use std::os::unix::fs::PermissionsExt;
    let profile = Synthetic::new();
    let root = profile.root();
    root.begin_download(OsStr::new("initial"))
        .unwrap()
        .cancel()
        .unwrap();
    let container = fs::read_dir(&profile.0)
        .unwrap()
        .next()
        .unwrap()
        .unwrap()
        .path();
    fs::set_permissions(&container, fs::Permissions::from_mode(0o755)).unwrap();
    assert!(root.begin_download(OsStr::new("image")).is_err());
    assert_eq!(fs::read_dir(container).unwrap().count(), 0);
}

#[cfg(windows)]
#[test]
fn reported_windows_short_name_cannot_authorize_a_reserved_directory() {
    use std::os::windows::ffi::{OsStrExt, OsStringExt};
    use std::path::PathBuf;
    #[link(name = "kernel32")]
    unsafe extern "system" {
        fn GetShortPathNameW(path: *const u16, short: *mut u16, capacity: u32) -> u32;
    }
    let profile = Synthetic::new();
    let internal = profile.0.join(".ifw-internal-existing");
    fs::create_dir(&internal).unwrap();
    fs::write(internal.join("marker"), b"reserved alias target").unwrap();
    let input: Vec<_> = internal.as_os_str().encode_wide().chain([0]).collect();
    let mut units = vec![0u16; 32768];
    // SAFETY: input terminates in NUL and the output array has the indicated capacity.
    let result =
        unsafe { GetShortPathNameW(input.as_ptr(), units.as_mut_ptr(), units.len() as u32) }
            as usize;
    assert!(result != 0 && result < units.len());
    let short = PathBuf::from(std::ffi::OsString::from_wide(&units[..result]));
    let alias = short.file_name().unwrap();
    let long = internal.file_name().unwrap();
    let distinct = !alias
        .as_encoded_bytes()
        .eq_ignore_ascii_case(long.as_encoded_bytes());
    println!("distinct_short_name={distinct}");
    let setting = std::env::var_os("IFW_RUST_REQUIRE_WINDOWS_SHORT_NAME");
    let required = match setting.as_deref().map(OsStr::as_encoded_bytes) {
        None | Some(b"0") => false,
        Some(b"1") => true,
        _ => panic!("IFW_RUST_REQUIRE_WINDOWS_SHORT_NAME must be 0 or 1"),
    };
    if !distinct {
        // Volumes with 8.3 generation disabled return the original spelling.
        println!("short_name_denial_verified=false");
        println!("short_config_spelling_verified=false");
        assert!(
            !required,
            "the provisioned NTFS fixture must produce a distinct 8.3 alias"
        );
        return;
    }
    assert_eq!(
        fs::read(profile.0.join(alias).join("marker")).unwrap(),
        b"reserved alias target"
    );
    let error = profile.root().open_directory(alias).unwrap_err();
    assert_eq!(error.kind(), std::io::ErrorKind::PermissionDenied);
    println!("short_name_denial_verified=true");

    // Reuse the actual volume-assigned alias, including on the provisioned SMB share.
    assert!(alias.as_encoded_bytes().contains(&b'~'));
    let aliased = profile.0.join(alias);
    let expanded = safe_fs::expand_legacy_config_path(&aliased, &aliased).unwrap();
    assert_eq!(expanded.file_name(), Some(long));
    assert_eq!(
        fs::canonicalize(&expanded).unwrap(),
        fs::canonicalize(&internal).unwrap()
    );
    // A slash-spelled device prefix can become the extended prefix only after
    // lexical resolution. The original spelling allows lookup in this case.
    let verbatim = |path: &Path| {
        let s = path.to_str().unwrap();
        let s = if let Some(unc) = s.strip_prefix(r"\\") {
            format!(r"\\?\UNC\{unc}")
        } else {
            format!(r"\\?\{s}")
        };
        PathBuf::from(s)
    };
    let normal_device = verbatim(&aliased);
    let slash_device = normal_device.to_str().unwrap().replace('\\', "/");
    assert_eq!(
        safe_fs::expand_legacy_config_path(Path::new(&slash_device), &normal_device)
            .unwrap()
            .as_os_str(),
        verbatim(&expanded).as_os_str()
    );
    let mut existing_with_slash = aliased.clone();
    existing_with_slash.as_mut_os_string().push(r"\");
    let mut expected_with_slash = expanded.clone();
    expected_with_slash.as_mut_os_string().push(r"\");
    assert_eq!(
        safe_fs::expand_legacy_config_path(&existing_with_slash, &existing_with_slash)
            .unwrap()
            .as_os_str(),
        expected_with_slash.as_os_str()
    );

    for suffix in [
        r"absent",
        r"absent\second~name\leaf",
        r"absent\second~name\leaf\",
    ] {
        let missing = aliased.join(suffix);
        let expected = expanded.join(suffix);
        assert!(!expected.exists());
        assert_eq!(
            safe_fs::expand_legacy_config_path(&missing, &missing)
                .unwrap()
                .as_os_str(),
            expected.as_os_str()
        );
        assert!(!expected.exists());
    }
    let too_deep = aliased.join(r"missing\".repeat(80)).join("leaf");
    assert_eq!(
        safe_fs::expand_legacy_config_path(&too_deep, &too_deep)
            .unwrap_err()
            .kind(),
        std::io::ErrorKind::InvalidInput
    );
    println!("short_config_spelling_verified=true");
}

#[cfg(windows)]
#[test]
fn resolved_config_spelling_preserves_lexical_and_canonical_extended_names() {
    use safe_fs::expand_legacy_config_path;

    for spelling in [
        "",
        r"C:\folder\",
        r"\\?\C:\SHORT~1\.\",
        r"\??\C:\SHORT~1\..\",
        r"\\?\UNC\synthetic\share\SHORT~1\",
    ] {
        assert_eq!(
            expand_legacy_config_path(Path::new(spelling), Path::new(spelling))
                .unwrap()
                .as_os_str(),
            OsStr::new(spelling)
        );
    }
    // The OS may re-root the NT spelling; the original extended form wins.
    let nt = Path::new(r"\??\C:\SHORT~1\.\");
    assert_eq!(
        expand_legacy_config_path(nt, Path::new(r"C:\??\C:\SHORT~1"))
            .unwrap()
            .as_os_str(),
        nt.as_os_str()
    );
    for invalid in ["relative~path", "C:\\path\0part"] {
        assert_eq!(
            expand_legacy_config_path(Path::new(invalid), Path::new(invalid))
                .unwrap_err()
                .kind(),
            std::io::ErrorKind::InvalidInput
        );
    }
    let oversized = format!(r"C:\~{}", "x".repeat(32_768));
    assert_eq!(
        expand_legacy_config_path(Path::new(&oversized), Path::new(&oversized))
            .unwrap_err()
            .kind(),
        std::io::ErrorKind::InvalidInput
    );
}

#[test]
fn download_identity_capacity_and_timestamps_follow_the_staged_file() {
    let fixture = Synthetic::new();
    let parent = fixture
        .root()
        .ensure_directory(OsStr::new("album"))
        .unwrap();
    assert!(
        parent
            .same_directory(
                &fixture
                    .root()
                    .ensure_directory(OsStr::new("album"))
                    .unwrap()
            )
            .unwrap()
    );
    assert!(parent.available_space().unwrap() > 0);
    let mut staged = parent.begin_download(OsStr::new("photo.jpg")).unwrap();
    assert!(staged.available_space().unwrap() > 0);
    let time = SystemTime::UNIX_EPOCH + Duration::from_secs(1_700_000_000);
    staged.write_all(b"photo").unwrap();
    staged.set_times(time, time).unwrap();
    assert_eq!(staged.metadata().unwrap().modified().unwrap(), time);
    let held = staged.hold_identity().unwrap();
    let original = staged.identity().unwrap();
    staged.publish().unwrap();
    assert_eq!(FileIdentity::from_file(&held).unwrap(), original);
    assert_eq!(
        parent
            .single_link_identity(OsStr::new("photo.jpg"))
            .unwrap(),
        original
    );
    drop(held);
    assert_eq!(
        fs::read(fixture.0.join("album/photo.jpg")).unwrap(),
        b"photo"
    );
}

#[test]
fn upload_deletion_excludes_a_writer_until_it_releases_the_original() {
    let fixture = Synthetic::new();
    let root = fixture.root();
    let path = fixture.0.join("photo.jpg");
    fs::write(&path, b"old").unwrap();
    let mut held = root.open_file(OsStr::new("photo.jpg")).unwrap();
    let mut options = fs::OpenOptions::new();
    options.write(true);
    #[cfg(windows)]
    std::os::windows::fs::OpenOptionsExt::share_mode(&mut options, 7);
    let mut writer = options.open(&path).unwrap();
    assert!(held.check_upload_cleanup().is_err());
    let mut verified = false;
    let attempt: std::io::Result<()> = held.delete_after_upload(|_| {
        verified = true;
        Ok(())
    });
    assert!(attempt.is_err());
    assert!(!verified);
    writer.write_all(b"new").unwrap();
    drop(writer);
    held.check_upload_cleanup().unwrap();
    assert_eq!(fs::read(&path).unwrap(), b"new");
    let changed = held.delete_after_upload(|_| Err(std::io::Error::other("mismatch")));
    assert!(changed.is_err());
    assert_eq!(fs::read(&path).unwrap(), b"new");
    held.delete_after_upload(|file| -> std::io::Result<()> {
        let mut bytes = Vec::new();
        file.read_to_end(&mut bytes)?;
        assert_eq!(bytes, b"new");
        Ok(())
    })
    .unwrap();
    drop(held);
    assert!(!path.exists());
}

#[test]
fn upload_deletion_protects_the_final_comparison_from_a_new_writer() {
    let fixture = Synthetic::new();
    let path = fixture.0.join("photo.jpg");
    fs::write(&path, b"original").unwrap();
    let mut held = fixture.root().open_file(OsStr::new("photo.jpg")).unwrap();
    let mut checked = false;
    let result: std::io::Result<()> = held.delete_after_upload(|_| {
        let mut options = fs::OpenOptions::new();
        options.write(true);
        #[cfg(target_os = "linux")]
        std::os::unix::fs::OpenOptionsExt::custom_flags(&mut options, 0x800); // O_NONBLOCK
        #[cfg(windows)]
        std::os::windows::fs::OpenOptionsExt::share_mode(&mut options, 7);
        let error = options.open(&path).unwrap_err();
        #[cfg(target_os = "linux")]
        assert_eq!(error.kind(), std::io::ErrorKind::WouldBlock);
        #[cfg(windows)]
        assert_eq!(error.raw_os_error(), Some(32));
        checked = true;
        Ok(())
    });
    assert!(checked);
    drop(held);
    // Linux announces a pending lease break. Windows refused the competing
    // open outright, so the verified original remains eligible for deletion.
    #[cfg(target_os = "linux")]
    {
        assert!(result.is_err());
        assert_eq!(fs::read(&path).unwrap(), b"original");
        assert!(fs::OpenOptions::new().write(true).open(&path).is_ok());
    }
    #[cfg(windows)]
    {
        result.unwrap();
        assert!(!path.exists());
    }
}

#[test]
fn delete_current_refuses_a_replacement_and_a_second_link() {
    let fixture = Synthetic::new();
    let root = fixture.root();
    let path = fixture.0.join("photo.jpg");
    fs::write(&path, b"original").unwrap();
    let held = root.open_file(OsStr::new("photo.jpg")).unwrap();
    let prior = fixture.0.join("prior.jpg");
    fs::rename(&path, &prior).unwrap();
    fs::write(&path, b"replacement").unwrap();
    assert!(held.delete_current().is_err());
    assert_eq!(fs::read(&path).unwrap(), b"replacement");
    assert_eq!(fs::read(&prior).unwrap(), b"original");
    let current = root.open_file(OsStr::new("photo.jpg")).unwrap();
    let alias = fixture.0.join("alias.jpg");
    fs::hard_link(&path, &alias).unwrap();
    assert!(current.delete_current().is_err());
    fs::remove_file(&alias).unwrap();
    current.delete_current().unwrap();
    drop(current);
    assert!(!path.exists());
    assert_eq!(fs::read(&prior).unwrap(), b"original");
}

#[test]
fn file_observation_survives_rename_and_distinguishes_unlink_replacement_and_alias() {
    let fixture = Synthetic::new();
    let root = fixture.root();
    let original = fixture.0.join("photo.jpg");
    let renamed = fixture.0.join("other.jpg");
    fs::write(&original, b"media").unwrap();
    let pin = root.observe_child_file(OsStr::new("photo.jpg")).unwrap();
    fs::rename(&original, &renamed).unwrap();
    assert!(!pin.is_unlinked().unwrap());
    assert_eq!(
        pin.identity(),
        root.single_link_identity(OsStr::new("other.jpg")).unwrap()
    );
    fs::write(&original, b"media").unwrap();
    let replacement = root.single_link_identity(OsStr::new("photo.jpg")).unwrap();
    assert_ne!(pin.identity(), replacement);
    fs::hard_link(&renamed, fixture.0.join("alias.jpg")).unwrap();
    assert!(root.observe_child_file(OsStr::new("alias.jpg")).is_err());
    assert!(root.observe_child_file(OsStr::new("other.jpg")).is_err());
    fs::remove_file(fixture.0.join("alias.jpg")).unwrap();
    fs::remove_file(&renamed).unwrap();
    #[cfg(windows)]
    let smb = support::smb_fixture_name().is_some();
    #[cfg(windows)]
    let local_ntfs = smb && root.is_local_ntfs().unwrap();
    #[cfg(not(windows))]
    let (smb, local_ntfs) = (false, false);
    if smb {
        // A UNC client cannot prove irreversible NTFS detachment from
        // delete-pending or a zero link count. Only this refusal is expected.
        assert!(!local_ntfs);
        let error = pin.is_unlinked().unwrap_err();
        assert_eq!(error.kind(), std::io::ErrorKind::Other);
        assert_eq!(
            error.to_string(),
            "filesystem cannot confirm a detached final link"
        );
    } else {
        assert!(pin.is_unlinked().unwrap());
    }
    drop(pin);
    assert!(!root.entry_present(OsStr::new("other.jpg")).unwrap());
    assert!(!root.entry_present(OsStr::new("alias.jpg")).unwrap());
    assert_eq!(
        root.single_link_identity(OsStr::new("photo.jpg")).unwrap(),
        replacement
    );
    assert_eq!(fs::read(original).unwrap(), b"media");
    if smb {
        println!("smb_final_unlink_refused=true");
    }
}

#[cfg(windows)]
#[test]
fn file_observation_rejects_an_ntfs_short_filename() {
    use std::os::windows::ffi::{OsStrExt, OsStringExt};
    #[link(name = "kernel32")]
    unsafe extern "system" {
        fn GetShortPathNameW(path: *const u16, short: *mut u16, capacity: u32) -> u32;
    }
    let fixture = Synthetic::new();
    let filename = OsStr::new("ordinary media for short-name comparison.jpg");
    let path = fixture.0.join(filename);
    fs::write(&path, b"media").unwrap();
    let units: Vec<_> = path.as_os_str().encode_wide().chain([0]).collect();
    let mut output = vec![0; 32768];
    // SAFETY: units is NUL-terminated and output owns the entire indicated buffer.
    let n = unsafe { GetShortPathNameW(units.as_ptr(), output.as_mut_ptr(), output.len() as u32) }
        as usize;
    assert!(n > 0 && n < output.len());
    let short = std::path::PathBuf::from(std::ffi::OsString::from_wide(&output[..n]));
    let alias = short.file_name().unwrap();
    if alias == filename {
        assert_ne!(
            std::env::var_os("IFW_RUST_REQUIRE_WINDOWS_SHORT_NAME").as_deref(),
            Some(OsStr::new("1"))
        );
        return;
    }
    assert!(fixture.root().observe_child_file(alias).is_err());
    assert!(fixture.root().observe_child_file(filename).is_ok());
}
