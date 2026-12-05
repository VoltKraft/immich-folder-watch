//! Exercise initialization and verification in a marked, disposable native profile.
use ifw_persistence::{
    config_file::ActiveConfigFile,
    config_yaml::{ConfigView, Failure, LegacyTextProfile, MAX_FILE_BYTES, decode_with_profile},
    initialization::{
        Initialization, InitializationFailure, SourceJournal, SourceOutcome, initialize_existing,
        initialize_profile,
    },
    recovery::{RecoveryError, restore_profile_copy, verify_generation},
};
use serde_json::json;
use std::{
    error::Error,
    ffi::OsStr,
    fs,
    io::{self, Read},
    path::{Path, PathBuf},
    process::ExitCode,
};

fn marked_root(path: &OsStr, marker: &[u8]) -> Result<PathBuf, Box<dyn Error>> {
    let root = PathBuf::from(path);
    if !root.is_absolute()
        || !fs::canonicalize(&root)?.starts_with(fs::canonicalize("artifacts/rust")?)
        || fs::read(root.join("qa.marker"))? != marker
    {
        return Err("expected a marked private test directory".into());
    }
    Ok(root)
}

fn journal(input: &OsStr) -> Result<SourceJournal, Box<dyn Error>> {
    match input.to_str() {
        Some("delete") => Ok(SourceJournal::Rollback),
        Some("wal") => Ok(SourceJournal::Wal),
        _ => Err("unknown source journal".into()),
    }
}

fn sequence(input: &OsStr) -> Result<u64, Box<dyn Error>> {
    Ok(input.to_str().ok_or("invalid sequence")?.parse()?)
}

fn hex32(input: &OsStr) -> Result<[u8; 32], Box<dyn Error>> {
    let text = input.to_str().ok_or("invalid hexadecimal value")?;
    if text.len() != 64 || !text.bytes().all(|c| c.is_ascii_hexdigit()) {
        return Err("expected a 32-byte hexadecimal value".into());
    }
    let mut value = [0; 32];
    for (i, byte) in value.iter_mut().enumerate() {
        *byte = u8::from_str_radix(&text[2 * i..2 * i + 2], 16)?;
    }
    Ok(value)
}

fn report(root: &Path, result: Initialization) -> Result<(), Box<dyn Error>> {
    let previous = result.previous;
    println!(
        "{}",
        json!({
            "version": previous.user_version,
            "accounts": previous.has_account_status,
            "albums": previous.has_owned_albums,
            "repairs": previous.has_timestamp_repairs,
            "backup": result.backup_path.strip_prefix(root)?.to_str().ok_or("invalid backup name")?,
        })
    );
    Ok(())
}

// These synthetic scheduling cases contain no profile-dependent casing.
fn input_bytes() -> Result<Vec<u8>, io::Error> {
    let mut bytes = Vec::new();
    io::stdin()
        .lock()
        .take(MAX_FILE_BYTES as u64 + 1)
        .read_to_end(&mut bytes)?;
    Ok(bytes)
}

fn check_scheduling() -> Result<(), Box<dyn Error>> {
    let report = match decode_with_profile(&input_bytes()?, LegacyTextProfile::IcuUnicode15_1) {
        Ok(doc) => json!({
            "parsed": true,
            "sha256": doc.original_sha256(),
            "codePage": doc.encoding() as u32,
            "hadDecodingErrors": doc.had_decoding_errors(),
            "schedulingErrors": doc.settings().scheduling_errors()
                .map(|error| error.to_string()).collect::<Vec<_>>()
        }),
        Err(Failure::InvalidYaml | Failure::InvalidDocument) => json!({"parsed": false}),
        Err(error) => return Err(error.into()),
    };
    println!("{report}");
    Ok(())
}

fn paths(view: ConfigView<'_>) -> serde_json::Value {
    json!({
        "sources": view.watch.sources.iter().map(|source| &source.path).collect::<Vec<_>>(),
        "logDirectory": view.logging.log_directory,
        "attempts": view.retry.max_attempts,
    })
}

fn check_settings(profile: &Path, all_fields: bool) -> Result<(), Box<dyn Error>> {
    let directory = safe_fs::Directory::open_root(profile)?;
    let (_, document) = ActiveConfigFile::open(&directory, LegacyTextProfile::IcuUnicode15_1)?;
    let draft = document.into_editable()?;
    for source in &draft.document().settings().watch.sources {
        if !matches!(
            source.path.as_str(),
            "" | "Média" | "ordinary-file" | "missing"
        ) {
            return Err("unexpected path in synthetic watch source trial".into());
        }
    }
    let runtime = draft.runtime_settings(profile)?;
    let mut report = json!({"originalSha256": draft.document().original_sha256()});
    if all_fields {
        match runtime.local_errors(Path::is_dir) {
            Ok(errors) => {
                report["messages"] =
                    json!(errors.iter().map(ToString::to_string).collect::<Vec<_>>())
            }
            Err(_) => report["unresolvedUri"] = json!(true),
        }
    } else {
        report["messages"] = json!(
            runtime
                .watch_source_errors(Path::is_dir)
                .iter()
                .map(ToString::to_string)
                .collect::<Vec<_>>()
        );
    }
    println!("{report}");
    Ok(())
}

fn prepare_config_save(attempts: &OsStr, profile: Option<PathBuf>) -> Result<(), Box<dyn Error>> {
    let attempts = attempts.to_str().ok_or("invalid retry value")?.parse()?;
    let text = LegacyTextProfile::IcuUnicode15_1;
    let (document, source) = match profile {
        Some(profile) => {
            let directory = safe_fs::Directory::open_root(&profile)?;
            let (source, document) = ActiveConfigFile::open(&directory, text)?;
            (document, Some((source, profile)))
        }
        None => (decode_with_profile(&input_bytes()?, text)?, None),
    };
    let mut editing = document.into_editable()?;
    let previous = editing.document().settings().retry.max_attempts;
    editing.set_retry_max_attempts(attempts);
    let (save, views) = if let Some((mut source, profile)) = source {
        let runtime = editing.runtime_settings(&profile)?;
        let save = runtime.prepare_save()?;
        source.verify_source(&save)?;
        let views = json!({
            "editing": paths(editing.document().settings()),
            "runtime": paths(runtime.settings()),
        });
        (save, Some(views))
    } else {
        (editing.prepare_save()?, None)
    };
    let mut result = json!({
        "originalSha256": save.original_sha256(),
        "previousAttempts": previous,
        "yaml": std::str::from_utf8(save.yaml())?,
    });
    if let Some(views) = views {
        result["views"] = views;
        result["heldSourceVerified"] = true.into();
    }
    println!("{result}");
    Ok(())
}

fn main() -> Result<ExitCode, Box<dyn Error>> {
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    match args.as_slice() {
        [op] if op == "--check-scheduling" => check_scheduling()?,
        [op, dir] if op == "--check-watch-sources" || op == "--check-local-settings" => {
            check_settings(
                &marked_root(dir, b"ifw-recovery-profile-v1")?,
                op == "--check-local-settings",
            )?;
        }
        [op, attempts] if op == "--prepare-config-save" => prepare_config_save(attempts, None)?,
        [op, dir, attempts] if op == "--prepare-runtime-save" => {
            let root = marked_root(dir, b"ifw-recovery-profile-v1")?;
            prepare_config_save(attempts, Some(root))?;
        }
        [dir, mode, seq] => {
            let root = marked_root(dir, b"ifw-initialize-existing-v1")?;
            let result = initialize_existing(
                &root.join("state.db"),
                journal(mode)?,
                &root,
                sequence(seq)?,
            )?;
            report(&root, result)?;
        }
        [op, dir, mode, seq, id, approved] if op == "--profile-set" => {
            let root = marked_root(dir, b"ifw-recovery-profile-v1")?;
            match initialize_profile(
                &root.join("profile"),
                journal(mode)?,
                &root.join("backups"),
                sequence(seq)?,
                hex32(id)?,
                hex32(approved)?,
            ) {
                Ok(result) => report(&root, result)?,
                Err(error)
                    if error.cause
                        == InitializationFailure::Recovery(
                            RecoveryError::ConfigApprovalMismatch,
                        ) =>
                {
                    println!(
                        "{}",
                        json!({
                            "refused": "configApprovalMismatch",
                            "sourceUnchanged": error.outcome == SourceOutcome::Unchanged,
                            "backupPublished": error.backup_path.is_some(),
                        })
                    );
                    return Ok(ExitCode::from(3));
                }
                Err(error) => return Err(error.into()),
            }
        }
        [op, dir, seq, id] if op == "--restore-set" => {
            let root = marked_root(dir, b"ifw-recovery-profile-v1")?;
            match restore_profile_copy(
                &root.join("backups"),
                sequence(seq)?,
                hex32(id)?,
                &root.join("restored"),
            ) {
                Ok(path) => println!(
                    "{}",
                    json!({"restored": path.strip_prefix(&root)?.to_str().ok_or("invalid restored path")?})
                ),
                Err(error) => {
                    println!("{}", json!({"refused": error.to_string()}));
                    return Ok(ExitCode::from(3));
                }
            }
        }
        [op, dir, seq, id] if op == "--verify-set" => {
            let root = marked_root(dir, b"ifw-recovery-profile-v1")?;
            match verify_generation(&root.join("backups"), sequence(seq)?, hex32(id)?) {
                Ok(set) => println!(
                    "{}",
                    json!({"sequence": set.sequence, "profileId": set.profile_id,
                    "version": set.layout.user_version, "accounts": set.layout.has_account_status,
                    "albums": set.layout.has_owned_albums, "repairs": set.layout.has_timestamp_repairs,
                    "configBytes": set.config.bytes, "configSha256": set.config.sha256,
                    "dbBytes": set.snapshot.bytes, "dbSha256": set.snapshot.sha256})
                ),
                Err(error) => {
                    println!("{}", json!({"refused": error.to_string()}));
                    return Ok(ExitCode::from(3));
                }
            }
        }
        _ => return Err("expected an initialization or verification request".into()),
    }
    Ok(ExitCode::SUCCESS)
}
