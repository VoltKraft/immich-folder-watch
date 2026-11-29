//! Submit ordinary mapped entries to the worker in a marked interoperability fixture.
use ifw_persistence::repair_json::decode_repair;
use ifw_persistence::repair_model::ValidatedEntry;
use ifw_persistence::worker::{MappingPathMode, StorageWorker};
use rusqlite::{Connection, OpenFlags};
use serde_json::{Value, json};
use std::{error::Error, fs, path::PathBuf};

fn main() -> Result<(), Box<dyn Error>> {
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    let [directory, mode, phase] = args.as_slice() else {
        return Err("expected the marked mapping fixture, case mode and phase".into());
    };
    let root = PathBuf::from(directory);
    let mode = match mode.to_str() {
        Some("sensitive") => MappingPathMode::Sensitive,
        Some("insensitive") => MappingPathMode::Insensitive,
        _ => return Err("unexpected mapping path mode".into()),
    };
    let plan = match phase.to_str() {
        Some("first") => "first.json",
        Some("second") => "second.json",
        _ => return Err("unexpected mapping phase".into()),
    };
    if !root.is_absolute()
        || !fs::canonicalize(&root)?.starts_with(fs::canonicalize("artifacts/rust")?)
        || fs::read(root.join("qa.marker"))? != b"ifw-mapping-operations-v1"
    {
        return Err("invalid synthetic mapping fixture".into());
    }
    let db = Connection::open_with_flags(
        root.join("state.db"),
        OpenFlags::SQLITE_OPEN_READ_WRITE | OpenFlags::SQLITE_OPEN_NOFOLLOW,
    )?;
    db.execute_batch("PRAGMA main.synchronous=FULL; PRAGMA trusted_schema=OFF")?;
    let worker = StorageWorker::start_with_path_mode(db, mode)?;
    let handle = worker.handle();
    let entries: Vec<Value> = serde_json::from_slice(&fs::read(root.join(plan))?)?;
    let cwd = std::env::current_dir()?;
    for entry in &entries {
        // The shipping journal codec reads SyncStateEntry through its OriginalEntry property.
        let raw = decode_repair(&json!({"OriginalEntry": entry}).to_string(), |_| None)?
            .original_entry
            .ok_or("missing fixture entry")?;
        handle
            .try_upsert_mapping(ValidatedEntry::from_raw(raw, &cwd)?)?
            .wait()?;
    }
    let finished = worker.shutdown()?;
    if finished.failed_writes != 0 {
        return Err("the worker reported a failed mapping write".into());
    }
    drop(finished.connection);
    println!("{}", json!({"writes": entries.len(), "failedWrites": 0}));
    Ok(())
}
