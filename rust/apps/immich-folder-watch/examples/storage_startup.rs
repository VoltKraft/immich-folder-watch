//! Start the application storage session on a marked private interoperability profile.
use ifw_persistence::{
    account_history::HistoryError,
    backup::BackupError,
    config_file::ConfigFileError,
    config_yaml::LegacyTextProfile,
    initialization::SourceJournal,
    recovery::{CheckpointError, RecoveryError},
    worker::{MappingReadBudget, ReceiptError, SubmitError},
};
use immich_folder_watch::storage_session::{
    StartupProfile, StorageSession, StorageStartError, UtcTicks,
};
use std::{cell::Cell, error::Error, fs, io::ErrorKind, path::Path, process::Command};

fn digest(value: &str) -> Result<[u8; 32], Box<dyn Error>> {
    if value.len() != 64 || !value.bytes().all(|b| b.is_ascii_hexdigit()) {
        return Err("expected a hexadecimal SHA-256 value".into());
    }
    let mut result = [0; 32];
    for (i, byte) in result.iter_mut().enumerate() {
        *byte = u8::from_str_radix(&value[2 * i..2 * i + 2], 16)?;
    }
    Ok(result)
}

fn writer_busy(profile: StartupProfile<'_>, cutoff: UtcTicks) -> bool {
    let called = Cell::new(false);
    let result = StorageSession::start(
        profile,
        |_| called.set(true),
        || {
            called.set(true);
            cutoff
        },
    );
    matches!(
        result,
        Err(StorageStartError::Profile(ConfigFileError::Io(
            ErrorKind::WouldBlock
        )))
    ) && !called.get()
}

fn main() -> Result<(), Box<dyn Error>> {
    let supplied: Vec<_> = std::env::args().skip(1).collect();
    let (contender, args) = match supplied.split_first() {
        Some((flag, rest)) if flag == "--contend" => (true, rest),
        _ => (false, supplied.as_slice()),
    };
    let [directory, journal, phase, id, approved, account] = args else {
        return Err(
            "expected a marked startup fixture, journal, phase, identity, approval and account"
                .into(),
        );
    };
    let area = Path::new(directory);
    if !area.is_absolute()
        || !fs::canonicalize(area)?.starts_with(fs::canonicalize("artifacts/rust")?)
        || fs::read(area.join("qa.marker"))? != b"ifw-recovery-profile-v1"
    {
        return Err("invalid synthetic startup directory".into());
    }
    let journal = match journal.as_str() {
        "delete" => SourceJournal::Rollback,
        "wal" => SourceJournal::Wal,
        _ => return Err("unexpected journal family".into()),
    };
    let sequence = match phase.as_str() {
        "1" => 1,
        "2" => 2,
        _ => return Err("unexpected startup phase".into()),
    };
    let profile = area.join("profile");
    let backups = area.join("backups");
    let cutoff = UtcTicks::from_ticks(638_447_727_651_234_567 + sequence - 1)?;
    let profile_id = digest(id)?;
    let approved_config_sha256 = digest(approved)?;
    let startup_profile = |sequence| StartupProfile {
        directory: &profile,
        backup_root: &backups,
        journal,
        sequence,
        profile_id,
        approved_config_sha256,
        text_profile: LegacyTextProfile::IcuUnicode15_1,
    };
    if contender {
        if !writer_busy(startup_profile(sequence + 200), cutoff) {
            return Err("expected the other process to hold the selected profile".into());
        }
        println!("writer-busy");
        return Ok(());
    }
    let clock_called_after_restore = Cell::new(false);
    let busy_at_clock = Cell::new(false);
    let status_calls = Cell::new(0);
    let mut history = Vec::new();
    let session = StorageSession::start(
        startup_profile(sequence),
        |value| {
            history.push(value);
            status_calls.set(history.len());
        },
        || {
            clock_called_after_restore.set(status_calls.get() == 2);
            busy_at_clock.set(writer_busy(startup_profile(sequence + 100), cutoff));
            cutoff
        },
    )?;
    let [None, Some(restored)] = history.as_slice() else {
        return Err("expected reset followed by the account's restored history".into());
    };
    let sealed = session.initialization();
    let generation = format!("backups/ifw-backup-{sequence:016x}/snapshot.db");
    if !clock_called_after_restore.get()
        || !busy_at_clock.get()
        || sealed.backup_path != area.join(&generation)
    {
        return Err("unexpected startup order or recovery generation".into());
    }
    let other = Command::new(std::env::current_exe()?)
        .arg("--contend")
        .args(args)
        .output()?;
    if !other.status.success() || std::str::from_utf8(&other.stdout)?.trim_end() != "writer-busy" {
        return Err("competing application process did not observe the live writer lock".into());
    }
    let layout = &sealed.previous;
    // Only the two documented fixture layouts may appear in the receipt.
    // Keep the application's observed profile metadata inside the comparison.
    let fixture_version = if sequence == 1 { 0 } else { 1 };
    if layout.user_version != fixture_version
        || !layout.has_account_status
        || !layout.has_owned_albums
        || !layout.has_timestamp_repairs
    {
        return Err("the initialized profile differs from the startup fixture layout".into());
    }
    let handle = session.handle();
    if handle
        .try_get_last_successful_sync(account.clone())?
        .wait()?
        != Some(*restored)
    {
        return Err("running worker and restored status disagree".into());
    }
    // The approved YAML spells its first source this way. Its path is relative
    // to the configuration directory and the second account owns the same key.
    let source = session.mapping_source(" media/../Média ")?;
    let budget = MappingReadBudget {
        max_rows: 2,
        max_bytes: 32 * 1024,
    };
    let listed = handle
        .try_get_source_entries(source.clone(), budget)?
        .wait()?;
    let point = handle
        .try_get_mapping(source.clone().file("scoped-read.jpg")?, budget)?
        .wait()?;
    let ([listed], Some(point)) = (listed.as_slice(), point) else {
        return Err("unexpected number of configured fixture rows".into());
    };
    if listed.rowid != point.rowid
        || point.account_scope != *account
        || point.file_size != 77
        || point.asset_id.as_deref() != Some("configured-fixture")
        || point.relative_path != "scoped-read.jpg"
    {
        return Err("unexpected configured fixture mapping".into());
    }
    let album_session = session.albums();
    let album =
        |name: &str| handle.try_get_owned_album(album_session, source.clone(), name.to_owned());
    if album("ſ:moved")?.wait()?.is_some() {
        return Err("startup retained ownership from a previous run".into());
    }
    if sequence == 1 {
        handle
            .try_save_owned_album(
                album_session,
                source.clone(),
                "ſ:trip".into(),
                "Album-A".into(),
            )?
            .wait()?;
        let removed = handle
            .try_remove_owned_album(
                album_session,
                source.clone(),
                "ſ:trip".into(),
                "album-a".into(),
            )?
            .wait()?;
        if removed || album("ſ:trip")?.wait()?.as_deref() != Some("Album-A") {
            return Err("mismatched album ID changed the live binding".into());
        }
        handle
            .try_move_owned_album(
                album_session,
                source.clone(),
                "ſ:trip".into(),
                "ſ:moved".into(),
                "Album-A".into(),
            )?
            .wait()?;
        if album("ſ:trip")?.wait()?.is_some() {
            return Err("album move retained its original directory".into());
        }
    }
    let configured_album = album("ſ:moved")?.wait()?;
    if configured_album.as_deref() != (sequence == 1).then_some("Album-A") {
        return Err("unexpected album ownership on the configured source".into());
    }
    let configured_album_present = configured_album.is_some();
    let revoked = session.revoked_albums();
    let expired = session.expired_tombstones();
    let write_account = if sequence == 1 {
        account.clone()
    } else {
        String::new()
    };
    let final_write = handle.try_record_successful_sync(
        write_account,
        UtcTicks::from_ticks(639_976_142_459_999_999)?,
    )?;
    let mut drained = session.quiesce()?;
    match (sequence, final_write.wait()) {
        (1, Ok(())) | (2, Err(ReceiptError::History(HistoryError::InvalidAccount))) => {}
        _ => return Err("unexpected result from the final accepted write".into()),
    }
    let failed = drained.failed_writes();
    if failed != u64::from(sequence == 2)
        || !matches!(
            handle.try_get_last_successful_sync(account.clone()),
            Err(SubmitError::Stopped)
        )
    {
        return Err("storage worker shutdown did not finish cleanly".into());
    }
    if !matches!(
        drained.backup(sequence),
        Err(CheckpointError::Snapshot(BackupError::Collision))
    ) {
        return Err("expected the pre-start recovery generation to remain reserved".into());
    }
    let other = Command::new(std::env::current_exe()?)
        .arg("--contend")
        .args(args)
        .output()?;
    if !other.status.success() || std::str::from_utf8(&other.stdout)?.trim_end() != "writer-busy" {
        return Err(
            "the drained session released its writer lease after a backup collision".into(),
        );
    }
    let after_seq = sequence + 100;
    // A different file with the approved bytes must not become the rollback source.
    let config = profile.join("config.yaml");
    let original = profile.join("original.yaml");
    fs::rename(&config, &original)?;
    fs::copy(&original, &config)?;
    let refused = drained.backup(after_seq);
    fs::remove_file(&config)?;
    fs::rename(&original, &config)?;
    if !matches!(
        refused,
        Err(CheckpointError::Recovery(RecoveryError::InvalidFile))
    ) {
        return Err("expected the substituted YAML to be refused before backup".into());
    }
    let after = drained.backup(after_seq)?;
    if after.sequence != after_seq
        || after.profile_id != profile_id
        || after.config.sha256 != approved_config_sha256
        || after.layout.user_version != 1
        || !after.layout.has_account_status
        || !after.layout.has_owned_albums
        || !after.layout.has_timestamp_repairs
    {
        return Err("unexpected recovery generation after draining the worker".into());
    }
    let post_backup = format!("backups/ifw-backup-{after_seq:016x}/snapshot.db");
    drop(drained);
    let restored = restored.ticks();
    println!(
        "{{\"backup\":\"{generation}\",\"version\":{fixture_version},\"accounts\":true,\"albums\":true,\
          \"repairs\":true,\"history\":[null,{restored}],\"clockAfterRestore\":true,\
          \"contendedAtClock\":true,\"competingProcess\":true,\"revoked\":{revoked},\"expired\":{expired},\
          \"failedWrites\":{failed},\"stopped\":true,\"configuredSourceRead\":true,\"configuredAlbumPresent\":{configured_album_present},\"drainedWriterBusy\":true,\"postBackup\":\"{post_backup}\"}}"
    );
    Ok(())
}
