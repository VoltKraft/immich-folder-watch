//! Run one product journal operation on a marked, detached synthetic C# database.
use ifw_legacy::casing::ReferenceCaseMap;
use ifw_persistence::{
    account_history::HistoryError,
    config_yaml::LegacyTextProfile,
    repair_json::decode_repair,
    repair_model::{ValidatedEntry, ValidatedRepair},
    repair_store::{RepairError, RepairPaths, RepairStore},
    worker::{MappingPathMode, MappingSource, ReceiptError, StorageWorker},
};
use rusqlite::{Connection, OpenFlags};
use std::{error::Error, ffi::OsStr, fs, path::Path, process::ExitCode};

enum Operation {
    Save,
    Complete(Option<ValidatedEntry>),
}

fn queued(
    db: Connection,
    mode: MappingPathMode,
    source: MappingSource,
    repair: ValidatedRepair,
    operation: Operation,
    cwd: &Path,
) -> Result<(), Box<dyn Error>> {
    let worker = StorageWorker::start_with_path_mode(db, mode)?;
    let handle = worker.handle();
    let cwd = Some(cwd.to_owned());
    let receipt = match operation {
        Operation::Save => handle.try_save_timestamp_repair(source, repair, cwd, |_| None)?,
        Operation::Complete(update) => {
            handle.try_complete_timestamp_repair(source, repair, update, cwd, |_| None)?
        }
    };
    let outcome = receipt.wait();
    let drained = worker.shutdown()?;
    if drained.failed_writes != u64::from(outcome.is_err()) {
        return Err("worker shutdown disagrees with its repair receipt".into());
    }
    drained.connection.close().map_err(|(_, error)| error)?;
    println!("{}", drained.failed_writes);
    match outcome {
        Err(ReceiptError::History(HistoryError::RepairWrite(error))) => Err(error.into()),
        other => Ok(other?),
    }
}

fn run() -> Result<(), Box<dyn Error>> {
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    let (worker, args) = match args.as_slice() {
        [switch, profile, identity, rest @ ..] if switch == "--worker" => {
            let profile = match profile.to_str() {
                Some("unicode-15.1.0") => LegacyTextProfile::IcuUnicode15_1,
                Some("unicode-17.0.0") => LegacyTextProfile::IcuUnicode17_0,
                Some("managed-invariant-10.0.12") => LegacyTextProfile::ManagedInvariant10_0_12,
                _ => return Err("unknown native casing profile".into()),
            };
            (Some((profile, identity)), rest)
        }
        direct => (None, direct),
    };
    let (db, mode, intent, update) =
        match args {
            [op, db, mode, intent] if op == "save" => (db, mode, intent, None),
            [op, db, mode, intent, update] if op == "complete" => (db, mode, intent, Some(update)),
            _ => return Err(
                "expected save <db> <mode> <repair> or complete <db> <mode> <repair> <updated|->"
                    .into(),
            ),
        };
    let mut marker = db.clone();
    marker.push(".ifw-repair-qa");
    if !fs::symlink_metadata(db)?.is_file()
        || !fs::symlink_metadata(&marker)?.is_file()
        || fs::read(marker)? != b"ifw-synthetic-repair-v1"
    {
        return Err("expected a marked synthetic database".into());
    }
    let mut db = Connection::open_with_flags(
        db,
        OpenFlags::SQLITE_OPEN_READ_WRITE | OpenFlags::SQLITE_OPEN_NOFOLLOW,
    )?;
    db.pragma_update(None, "trusted_schema", false)?;
    let cwd = std::env::current_dir()?;
    let raw = |p: &OsStr| -> Result<_, Box<dyn Error>> {
        Ok(decode_repair(&fs::read_to_string(Path::new(p))?, |_| None)?)
    };
    let repair = ValidatedRepair::from_raw(raw(intent)?, &cwd)?;
    let operation = match update {
        None => Operation::Save,
        Some(path) if path == "-" => Operation::Complete(None),
        Some(path) => Operation::Complete(Some(ValidatedEntry::from_raw(
            raw(path)?
                .original_entry
                .ok_or("updated entry is missing")?,
            &cwd,
        )?)),
    };
    let mode = match mode.to_str() {
        Some("sensitive") => MappingPathMode::Sensitive,
        Some("insensitive") => MappingPathMode::Insensitive,
        _ => return Err("unknown profile case mode".into()),
    };
    if let Some((profile, identity)) = worker {
        let configured = ValidatedRepair::from_raw(raw(identity)?, &cwd)?;
        let entry = configured.original_entry();
        let source = MappingSource::new(entry.account_scope(), entry.source_path(), &cwd, profile)?;
        return queued(db, mode, source, repair, operation, &cwd);
    }
    let reference;
    let maps;
    let paths = match mode {
        MappingPathMode::Sensitive => RepairPaths::Sensitive,
        MappingPathMode::Insensitive => {
            let path = std::env::var_os("IFW_REPAIR_QA_CASE_MAP")
                .ok_or("expected a qualified QA casing table")?;
            reference = ReferenceCaseMap::from_reference_tsv(&fs::read_to_string(path)?)?;
            maps = [&reference];
            RepairPaths::Insensitive(&maps)
        }
    };
    let mut store = RepairStore::new(&mut db, &cwd, paths)?;
    match operation {
        Operation::Save => store.save(&repair, |_| None)?,
        Operation::Complete(entry) => store.complete(&repair, entry.as_ref(), |_| None)?,
    }
    Ok(())
}

fn main() -> ExitCode {
    match run() {
        Ok(()) => ExitCode::SUCCESS,
        Err(error) => {
            let status = match error.downcast_ref::<RepairError>() {
                Some(RepairError::JournalConflict) => 3,
                Some(RepairError::MappingChanged) => 4,
                Some(RepairError::WrongIdentity) => 5,
                _ => 1,
            };
            eprintln!("{error}");
            ExitCode::from(status)
        }
    }
}
