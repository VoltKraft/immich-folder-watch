//! Start the application storage session on a marked private interoperability profile.
use ifw_persistence::{
    account_history::HistoryError,
    backup::BackupError,
    config_file::{ConfigDirectory, ConfigFileError, PrivateProfileWriter},
    config_yaml::{LegacyTextProfile, PreparedConfigSave},
    initialization::SourceJournal,
    recovery::{CheckpointError, RecoveryError, SettingsDiscard, verify_settings_stage},
    worker::{MappingReadBudget, ReceiptError, SubmitError},
};
use immich_folder_watch::settings_session::{PreparedSettingsApply, SettingsSession};
use immich_folder_watch::storage_session::{
    QuiescedStorage, StartupProfile, StorageSession, StorageStartError, UtcTicks,
};
use std::{
    cell::Cell,
    error::Error,
    fs,
    io::{self, ErrorKind, Read, Write},
    path::Path,
    process::{Command, Stdio},
};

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

fn require_reserved_start(
    profile: StartupProfile<'_>,
    cutoff: UtcTicks,
    reserve_at_clear: bool,
) -> Result<(), Box<dyn Error>> {
    let mut history = Vec::new();
    let mut clock_calls = 0;
    let mut reservation_result = Ok(());
    let reservation = profile.directory.join("settings-transactions");
    let result = StorageSession::start(
        profile,
        |value| {
            history.push(value);
            if reserve_at_clear && history.as_slice() == [None] {
                reservation_result = fs::create_dir(&reservation).and_then(|()| {
                    fs::write(
                        reservation.join("fixture-data"),
                        b"reserved at status clear",
                    )
                });
            }
        },
        || {
            clock_calls += 1;
            cutoff
        },
    );
    reservation_result?;
    let expected_history: &[Option<UtcTicks>] = if reserve_at_clear { &[None] } else { &[] };
    if !matches!(
        result,
        Err(StorageStartError::Profile(
            ConfigFileError::SettingsTransactionReservationPresent
        ))
    ) || history != expected_history
        || clock_calls != 0
    {
        return Err("expected the reserved profile to stop before storage startup".into());
    }
    let history_calls = history.len();
    let clear_calls = history.iter().filter(|value| value.is_none()).count();
    println!(
        "{{\"refused\":\"settings-transaction-reservation-present\",\"historyCallbacks\":{history_calls},\"clearCallbacks\":{clear_calls},\"clockCallbacks\":{clock_calls}}}"
    );
    Ok(())
}

fn open_editor(path: &Path) -> Result<SettingsSession, Box<dyn Error>> {
    Ok(SettingsSession::open(
        ConfigDirectory::open(path)?,
        LegacyTextProfile::IcuUnicode15_1,
    )?)
}

fn require_foreign_editor_refusal(
    path: &Path,
    drained: &mut QuiescedStorage,
    sequence: u64,
) -> Result<(), Box<dyn Error>> {
    let mut editor = open_editor(path)?;
    if !matches!(
        prepare_editor(&mut editor)?.0.back_up(drained, sequence),
        Err(CheckpointError::Profile(ConfigFileError::DifferentProfile))
    ) {
        return Err("expected an editor holding a different original to be refused".into());
    }
    Ok(())
}

fn prepare_editor(
    session: &mut SettingsSession,
) -> Result<(PreparedSettingsApply<'_>, PreparedConfigSave), Box<dyn Error>> {
    use ifw_immich::access::connection::{
        AccessFailure, AccessRequest, AccessResponse, AccessTarget, AccessTransport,
    };
    struct Approved;
    impl AccessTransport for Approved {
        async fn send(
            &mut self,
            _: AccessTarget<'_>,
            _: AccessRequest,
        ) -> Result<AccessResponse, AccessFailure> {
            Ok(AccessResponse {
                status: 200,
                body: String::new(),
            })
        }
    }
    session.set_immich_connection("https://edited.example.invalid/api", "synthetic-edited-key")?;
    let draft = session.begin_apply()?;
    let rt = tokio::runtime::Builder::new_current_thread().build()?;
    let check = rt
        .block_on(immich_folder_watch::check_apply_access(
            &draft,
            Path::is_dir,
            &mut Approved,
        ))
        .map_err(|_| "synthetic editor access check failed")?;
    let expected = check.draft().prepare_save()?;
    Ok((session.prepare_apply(check)?, expected))
}

fn marked_area(path: &str) -> Result<&Path, Box<dyn Error>> {
    let area = Path::new(path);
    if !area.is_absolute()
        || !fs::canonicalize(area)?.starts_with(fs::canonicalize("artifacts/rust")?)
        || fs::read(area.join("qa.marker"))? != b"ifw-recovery-profile-v1"
    {
        return Err("invalid synthetic startup directory".into());
    }
    Ok(area)
}

fn verify_stage(directory: &str, sequence: &str, id: &str) -> Result<(), Box<dyn Error>> {
    let backups = marked_area(directory)?.join("backups");
    match verify_settings_stage(&backups, sequence.parse()?, digest(id)?) {
        Ok(stage) => println!(
            "{{\"sequence\":{},\"profileId\":{:?},\"original\":{:?},\"snapshot\":{:?},\"bytes\":{},\"sha256\":{:?}}}",
            stage.generation.sequence,
            stage.generation.profile_id,
            stage.generation.config.sha256,
            stage.generation.snapshot.sha256,
            stage.proposed.bytes,
            stage.proposed.sha256
        ),
        Err(RecoveryError::InvalidFile) => println!("{{\"refused\":\"invalid-file\"}}"),
        Err(RecoveryError::WrongGeneration) => println!("{{\"refused\":\"wrong-generation\"}}"),
        Err(other) => return Err(other.into()),
    }
    Ok(())
}

fn discard_stage(
    mode: &str,
    directory: &str,
    sequence: &str,
    id: &str,
) -> Result<(), Box<dyn Error>> {
    let area = marked_area(directory)?;
    let backups = area.join("backups");
    let sequence = sequence.parse()?;
    let id = digest(id)?;
    let mut editor = open_editor(&area.join("profile"))?;
    let result = if mode == "--begin-discard" {
        let mut reader =
            fs::File::open(backups.join(format!("ifw-settings-{sequence:016x}/proposed.yaml")))?;
        let result = editor.begin_discard(&backups, sequence, id)?;
        if reader.read(&mut [0; 1])? != 0 {
            return Err("the original staged file is still readable after discard".into());
        }
        result
    } else {
        editor.resume_discard(&backups, sequence, id)?
    };
    let (state, stage) = match result {
        SettingsDiscard::NotStarted(stage) => ("prepared", stage),
        SettingsDiscard::Discarded(stage) => ("discarded", stage),
    };
    println!(
        "{{\"state\":\"{state}\",\"sequence\":{},\"bytes\":{}}}",
        stage.generation.sequence, stage.proposed.bytes
    );
    Ok(())
}

// The observer reads exact files in a separate process. Closing a raw database fd in the
// SQLite owner process could release its process-scoped record locks.
fn emit_live_files(directory: &str) -> Result<(), Box<dyn Error>> {
    let root = safe_fs::Directory::open_root(marked_area(directory)?)?;
    let profile = root.open_directory("profile".as_ref())?;
    let mut out = io::stdout().lock();
    for name in [
        "config.yaml",
        "sync-state.db",
        "sync-state.db-wal",
        "sync-state.db-shm",
        "sync-state.db-journal",
    ] {
        match profile.open_single_link_file(name.as_ref()) {
            Ok(file) => {
                let size = file.metadata()?.len();
                if size > 4 * 1024 * 1024 {
                    return Err("live fixture file exceeds the observation limit".into());
                }
                out.write_all(&size.to_be_bytes())?;
                if io::copy(&mut file.take(size + 1), &mut out)? != size {
                    return Err("live fixture member changed while reading".into());
                }
            }
            Err(error) if error.kind() == ErrorKind::NotFound => {
                out.write_all(&u64::MAX.to_be_bytes())?
            }
            Err(error) => return Err(error.into()),
        }
    }
    Ok(())
}

fn live_files(directory: &Path) -> Result<Vec<u8>, Box<dyn Error>> {
    let result = Command::new(std::env::current_exe()?)
        .arg("--stage-live-files")
        .arg(directory)
        .output()?;
    if !result.status.success() {
        return Err("independent observation of the live fixture files failed".into());
    }
    Ok(result.stdout)
}

#[cfg(windows)]
fn reserve_original(
    area: &Path,
    startup: StartupProfile<'_>,
    cutoff: UtcTicks,
) -> Result<(), Box<dyn Error>> {
    let sequence = startup.sequence + 400;
    let mut editor = open_editor(startup.directory)?;
    let session = StorageSession::start(startup, |_| {}, || cutoff)?;
    let mut drained = session.quiesce()?;
    let (checked, expected) = prepare_editor(&mut editor)?;
    let backed = checked.back_up(&mut drained, sequence)?;
    let proposed = backed.proposed_sha256();
    if backed.generation().config.sha256 != expected.original_sha256()
        || proposed != expected.proposed_sha256()
    {
        return Err("the reserved settings do not belong to the checked edit".into());
    }
    fs::write(area.join("checked.yaml"), expected.yaml())?;
    backed.reserve_original()?;
    println!(
        "{{\"sequence\":{sequence},\"proposed\":{proposed:?},\"pid\":{}}}",
        std::process::id()
    );
    Ok(())
}

#[cfg(windows)]
fn recover_original(
    mode: &str,
    directory: &str,
    sequence: &str,
    id: &str,
    approved: &str,
) -> Result<(), Box<dyn Error>> {
    use ifw_persistence::recovery::{inspect_settings_original, withdraw_settings_publication};
    let area = marked_area(directory)?;
    let recover = if mode == "--inspect-original" {
        inspect_settings_original
    } else {
        withdraw_settings_publication
    };
    match recover(
        &area.join("profile"),
        &area.join("backups"),
        sequence.parse()?,
        digest(id)?,
        digest(approved)?,
    ) {
        Ok(generation) => println!(
            "{{\"sequence\":{},\"profileId\":{:?},\"original\":{:?},\"snapshot\":{:?},\"pid\":{}}}",
            generation.sequence,
            generation.profile_id,
            generation.config.sha256,
            generation.snapshot.sha256,
            std::process::id()
        ),
        Err(CheckpointError::Recovery(RecoveryError::ConfigApprovalMismatch)) => {
            println!("{{\"refused\":\"config-approval-mismatch\"}}");
        }
        Err(other) => return Err(other.into()),
    }
    Ok(())
}

fn observe_competing_writer(area: &Path, phase: &str, args: &[String]) -> io::Result<()> {
    let child = Command::new(std::env::current_exe()?)
        .arg("--contend")
        .args(args)
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()?;
    let pid = child.id();
    let result = child.wait_with_output()?;
    if !result.status.success() || result.stdout.trim_ascii() != b"writer-busy" {
        return Err(io::Error::other(format!(
            "competing writer at {phase}: {}",
            String::from_utf8_lossy(&result.stderr)
        )));
    }
    let mut observed = fs::File::create_new(area.join(format!("contender-{phase}.json")))?;
    writeln!(observed, "{{\"pid\":{pid},\"outcome\":\"writer-busy\"}}")
}

fn publish_settings(
    area: &Path,
    startup: StartupProfile<'_>,
    cutoff: UtcTicks,
    restart_args: Option<&[String]>,
) -> Result<(), Box<dyn Error>> {
    let profile = startup.directory;
    let sequence = startup.sequence + 400;
    let generation_path = startup
        .backup_root
        .join(format!("ifw-backup-{sequence:016x}"));
    let lease = PrivateProfileWriter::acquire(profile)?;
    if let Some(args) = restart_args {
        observe_competing_writer(area, "acquired", args)?;
    }
    let mut editor = open_editor(profile)?;
    let original_account = editor.document().sync_account_scope()?;
    let session = StorageSession::start_with_writer(startup, lease, |_| {}, || cutoff)?;
    let old_handle = session.handle();
    let old_album = session.albums().clone();
    let mut drained = session.quiesce()?;
    let (checked, expected) = prepare_editor(&mut editor)?;
    let backed = checked.back_up(&mut drained, sequence)?;
    if let Some(args) = restart_args {
        observe_competing_writer(area, "drained", args)?;
    }
    let approved = backed.proposed_sha256();
    let original = backed.generation().config.sha256;
    let snapshot = backed.generation().snapshot.sha256;
    if original != expected.original_sha256() || approved != expected.proposed_sha256() {
        return Err("the publication was prepared from different settings".into());
    }
    fs::write(area.join("checked.yaml"), expected.yaml())?;
    let before = area.join("before-publication");
    fs::create_dir(&before)?;
    for member in ["snapshot.db", "config.yaml", "recovery.manifest"] {
        fs::copy(generation_path.join(member), before.join(member))?;
    }
    let applied = backed.publish()?;
    if applied.config.sha256 != approved
        || applied.config.bytes != expected.yaml().len() as u64
        || applied.generation.sequence != sequence
        || applied.generation.config.sha256 != original
        || applied.generation.snapshot.sha256 != snapshot
        || !matches!(
            editor.recheck_original(),
            Err(ConfigFileError::EntryChanged)
        )
    {
        return Err("the confirmed publication does not belong to this edit and checkpoint".into());
    }
    if let Some(args) = restart_args {
        observe_competing_writer(area, "published", args)?;
        let restored = 639_976_142_460_000_000;
        let fresh_sequence = sequence + 100;
        let mut history = Vec::new();
        let mut contender_busy = false;
        let mut clock_calls = 0;
        let restarted = drained.restart_after_publication(
            &applied,
            fresh_sequence,
            |value| {
                if history.is_empty() {
                    contender_busy = observe_competing_writer(area, "restarting", args).is_ok();
                }
                history.push(value.map(|clock| clock.ticks()));
            },
            || {
                clock_calls += 1;
                cutoff
            },
        )?;
        let new_handle = restarted.handle();
        let source = restarted.mapping_source(" media/../Média ")?;
        if history != [None, Some(restored)]
            || clock_calls != 1
            || !contender_busy
            || !matches!(
                old_handle.try_get_last_successful_sync(original_account),
                Err(SubmitError::Stopped)
            )
            || !matches!(
                new_handle
                    .try_get_owned_album(&old_album, source.clone(), "trip".into())?
                    .wait(),
                Err(ReceiptError::History(HistoryError::AlbumSession))
            )
            || new_handle
                .try_get_owned_album(restarted.albums(), source, "trip".into())?
                .wait()?
                .is_some()
            || restarted.initialization().backup_path
                != area.join(format!(
                    "backups/ifw-backup-{fresh_sequence:016x}/snapshot.db"
                ))
            || restarted.shutdown()? != 0
        {
            return Err(
                "the restarted worker lost its lease or restored an unexpected session".into(),
            );
        }
        fs::write(
            area.join("restart.json"),
            format!(
                "{{\"sequence\":{fresh_sequence},\"history\":[null,{restored}],\"clockCalls\":{clock_calls},\"competingWriterBusy\":{contender_busy},\"oldQueueClosed\":true,\"oldAlbumRefused\":true}}"
            ),
        )?;
    }
    print_publication(&applied);
    Ok(())
}

fn print_publication(applied: &ifw_persistence::recovery::AppliedSettings) {
    println!(
        "{{\"sequence\":{},\"original\":{:?},\"published\":{:?},\"snapshot\":{:?}}}",
        applied.generation.sequence,
        applied.generation.config.sha256,
        applied.config.sha256,
        applied.generation.snapshot.sha256
    );
}

fn reopen_published(directory: &str, approved: &str) -> Result<(), Box<dyn Error>> {
    // Independent SHA-256 reference for the fixed synthetic URL, newline and API key.
    const EDITED_SCOPE: &str = "00e240ac122c8bca6703a16802ec51b52407f72ad2e69cb8380c9c9f7b0f589f";
    let mut editor = open_editor(&marked_area(directory)?.join("profile"))?;
    let settings = editor.runtime_settings()?;
    let connection = settings.settings().immich;
    if editor.document().original_sha256() != digest(approved)?
        || connection.server_api_url() != "https://edited.example.invalid/api"
        || connection.expose_api_key() != "synthetic-edited-key"
        || editor.document().sync_account_scope()? != EDITED_SCOPE
    {
        return Err("reopened editor read different settings".into());
    }
    editor.recheck_original()?;
    println!("{{\"sha256\":\"{approved}\",\"accountMatched\":true}}");
    Ok(())
}

fn main() -> Result<(), Box<dyn Error>> {
    let supplied: Vec<_> = std::env::args().skip(1).collect();
    #[cfg(windows)]
    if let [mode, directory, sequence, id, approved] = supplied.as_slice()
        && matches!(mode.as_str(), "--inspect-original" | "--withdraw-original")
    {
        return recover_original(mode, directory, sequence, id, approved);
    }
    if let [mode, directory, sequence, id, approved] = supplied.as_slice()
        && mode == "--resume-publish"
    {
        let area = marked_area(directory)?;
        let result = ifw_persistence::recovery::resume_settings_publication(
            &area.join("profile"),
            &area.join("backups"),
            sequence.parse()?,
            digest(id)?,
            digest(approved)?,
        )?;
        print_publication(&result);
        return Ok(());
    }
    if let [mode, directory, approved] = supplied.as_slice()
        && mode == "--reopen-published"
    {
        return reopen_published(directory, approved);
    }
    if let [mode, directory] = supplied.as_slice()
        && mode == "--stage-live-files"
    {
        return emit_live_files(directory);
    }
    if let [mode, directory, sequence, id] = supplied.as_slice()
        && mode == "--verify-stage"
    {
        return verify_stage(directory, sequence, id);
    }
    if let [mode, directory, sequence, id] = supplied.as_slice()
        && matches!(mode.as_str(), "--begin-discard" | "--resume-discard")
    {
        return discard_stage(mode, directory, sequence, id);
    }
    let (mode, args) = match supplied.split_first() {
        Some((flag, rest))
            if matches!(
                flag.as_str(),
                "--contend"
                    | "--reserved-start"
                    | "--reserve-at-clear"
                    | "--publish-settings"
                    | "--publish-and-restart"
            ) || (cfg!(windows) && flag == "--reserve-original") =>
        {
            (Some(flag.as_str()), rest)
        }
        _ => (None, supplied.as_slice()),
    };
    let [directory, journal, phase, id, approved, account] = args else {
        return Err(
            "expected a marked startup fixture, journal, phase, identity, approval and account"
                .into(),
        );
    };
    let area = marked_area(directory)?;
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
    if matches!(mode, Some("--reserved-start" | "--reserve-at-clear")) {
        return require_reserved_start(
            startup_profile(sequence),
            cutoff,
            mode == Some("--reserve-at-clear"),
        );
    }
    #[cfg(windows)]
    if mode == Some("--reserve-original") {
        return reserve_original(area, startup_profile(sequence), cutoff);
    }
    if matches!(mode, Some("--publish-settings" | "--publish-and-restart")) {
        return publish_settings(
            area,
            startup_profile(sequence),
            cutoff,
            (mode == Some("--publish-and-restart")).then_some(args),
        );
    }
    if mode == Some("--contend") {
        if !writer_busy(startup_profile(sequence + 200), cutoff) {
            return Err("expected the other process to hold the selected profile".into());
        }
        println!("writer-busy");
        return Ok(());
    }
    let clock_calls = Cell::new(0);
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
            clock_calls.set(clock_calls.get() + 1);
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
    let original_album_session = album_session.clone();
    let original_layout = *layout;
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
    // This separate proposal is explicitly discarded while the original album
    // authority, checked account and writer lease still belong to this session.
    let continue_seq = sequence + 300;
    let mut continuation_editor = open_editor(&profile)?;
    let (checked, _) = prepare_editor(&mut continuation_editor)?;
    let stage = checked.back_up(&mut drained, continue_seq)?.stage()?;
    if drained.begin_discard(continue_seq)? != SettingsDiscard::Discarded(stage) {
        return Err("expected a confirmed discard before continuing the storage session".into());
    }
    let continued = drained.continue_after_discard(continue_seq)?;
    let current = continued.handle();
    let current_source = continued.mapping_source(" media/../Média ")?;
    if current_source != source
        || continued.initialization().previous != original_layout
        || continued.initialization().backup_path != area.join(&generation)
        || (continued.revoked_albums(), continued.expired_tombstones()) != (revoked, expired)
        || (status_calls.get(), clock_calls.get()) != (2, 1)
        || !matches!(
            handle.try_get_last_successful_sync(account.clone()),
            Err(SubmitError::Stopped)
        )
        || current
            .try_get_last_successful_sync(account.clone())?
            .wait()?
            != Some(UtcTicks::from_ticks(639_976_142_459_999_999)?)
    {
        return Err("the continued queue lost the original storage session".into());
    }
    for authority in [&original_album_session, continued.albums()] {
        if current
            .try_get_owned_album(authority, current_source.clone(), "ſ:moved".into())?
            .wait()?
            != configured_album
        {
            return Err("album ownership changed while the worker was drained".into());
        }
    }
    let mut drained = continued.quiesce()?;
    if drained.failed_writes() != failed
        || !matches!(
            current.try_get_last_successful_sync(account.clone()),
            Err(SubmitError::Stopped)
        )
    {
        return Err("the continued worker did not drain cleanly".into());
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
    require_foreign_editor_refusal(&profile, &mut drained, after_seq)?;
    let refused = drained.backup(after_seq);
    fs::remove_file(&config)?;
    fs::rename(&original, &config)?;
    if !matches!(
        refused,
        Err(CheckpointError::Recovery(RecoveryError::InvalidFile))
    ) {
        return Err("expected the substituted YAML to be refused before backup".into());
    }
    let foreign = area.join(format!("other-editor-{sequence}"));
    fs::create_dir(&foreign)?;
    fs::copy(&config, foreign.join("config.yaml"))?;
    for name in ["Média", "second"] {
        fs::create_dir(foreign.join(name))?;
    }
    require_foreign_editor_refusal(&foreign, &mut drained, after_seq)?;
    let mut editor = open_editor(&profile)?;
    let (checked, _) = prepare_editor(&mut editor)?;
    // The fixture owner introduces a reservation after a successful check and
    // worker drain. Keep its original bytes for independent readback.
    let reservation = profile.join("settings-transactions");
    fs::create_dir(&reservation)?;
    fs::write(reservation.join("fixture-data"), b"reserved after drain")?;
    if !matches!(
        checked.back_up(&mut drained, after_seq),
        Err(CheckpointError::Profile(
            ConfigFileError::SettingsTransactionReservationPresent
        ))
    ) || !matches!(
        drained.backup(after_seq),
        Err(CheckpointError::Profile(
            ConfigFileError::SettingsTransactionReservationPresent
        ))
    ) || backups
        .join(format!("ifw-backup-{after_seq:016x}"))
        .try_exists()?
        || fs::read(reservation.join("fixture-data"))? != b"reserved after drain"
    {
        return Err(
            "expected the incomplete settings reservation to survive both backup refusals".into(),
        );
    }
    fs::rename(
        &reservation,
        area.join(format!("reserved-after-drain-{sequence}")),
    )?;
    let (checked, expected) = prepare_editor(&mut editor)?;
    let expected_length = checked.yaml_byte_length();
    let backed = checked.back_up(&mut drained, after_seq)?;
    if backed.failed_writes() != failed || backed.yaml_byte_length() != expected_length {
        return Err("the backup was paired with a different editor or worker".into());
    }
    let after = backed.generation();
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
    let live = live_files(area)?;
    let stage = backed.stage()?;
    let after_stage = live_files(area)?;
    fs::write(
        area.join(format!("stage-live-before-{sequence}.bin")),
        &live,
    )?;
    fs::write(
        area.join(format!("stage-live-after-{sequence}.bin")),
        &after_stage,
    )?;
    if stage.generation.sequence != after_seq
        || stage.generation.config.sha256 != expected.original_sha256()
        || stage.proposed.bytes != expected_length as u64
        || after_stage != live
        || reservation.try_exists()?
    {
        return Err(
            "private settings stage changed the approved profile or recovery binding".into(),
        );
    }
    fs::write(
        area.join(format!("checked-{sequence}.yaml")),
        expected.yaml(),
    )?;
    // Use a separate generation so that fresh verifiers can still reopen the
    // original stage and the shipping reference can read its full contents.
    let discard_sequence = sequence + 200;
    let (checked, _) = prepare_editor(&mut editor)?;
    let discard = checked.back_up(&mut drained, discard_sequence)?.stage()?;
    if !matches!(drained.resume_discard(discard_sequence)?, SettingsDiscard::NotStarted(stage) if stage == discard)
    {
        return Err("a restart consumed the prepared settings without an explicit discard".into());
    }
    if sequence == 1 {
        let mut reader = fs::File::open(backups.join(format!(
            "ifw-settings-{discard_sequence:016x}/proposed.yaml"
        )))?;
        if drained.begin_discard(discard_sequence)? != SettingsDiscard::Discarded(discard)
            || reader.read(&mut [0; 1])? != 0
        {
            return Err("the drained writer did not discard the original staged settings".into());
        }
    }
    if live_files(area)? != live {
        return Err("discard trial changed the live settings or database".into());
    }
    drop(drained);
    let restored = restored.ticks();
    println!(
        "{{\"backup\":\"{generation}\",\"version\":{fixture_version},\"accounts\":true,\"albums\":true,\
          \"repairs\":true,\"history\":[null,{restored}],\"clockAfterRestore\":true,\
          \"contendedAtClock\":true,\"competingProcess\":true,\"revoked\":{revoked},\"expired\":{expired},\
          \"failedWrites\":{failed},\"stopped\":true,\"configuredSourceRead\":true,\"configuredAlbumPresent\":{configured_album_present},\"foreignEditorRefused\":true,\"pendingBackupRefused\":true,\"drainedWriterBusy\":true,\"continuedAfterDiscard\":{continue_seq},\"postBackup\":\"{post_backup}\"}}"
    );
    Ok(())
}
