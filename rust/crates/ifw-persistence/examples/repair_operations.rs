//! Run one product journal operation on a marked, detached synthetic C# database.
use ifw_legacy::casing::ReferenceCaseMap;
use ifw_persistence::{
    repair_json::decode_repair,
    repair_model::{ValidatedEntry, ValidatedRepair},
    repair_store::{RepairError, RepairPaths, RepairStore},
};
use rusqlite::{Connection, OpenFlags};
use std::{error::Error, ffi::OsStr, fs, path::Path, process::ExitCode};

fn run() -> Result<(), Box<dyn Error>> {
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    let (db, mode, intent, update) =
        match &args[..] {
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
    let reference;
    let maps;
    let paths = match mode.to_str() {
        Some("sensitive") => RepairPaths::Sensitive,
        Some("insensitive") => {
            let path = std::env::var_os("IFW_REPAIR_QA_CASE_MAP")
                .ok_or("expected a qualified QA casing table")?;
            reference = ReferenceCaseMap::from_reference_tsv(&fs::read_to_string(path)?)?;
            maps = [&reference];
            RepairPaths::Insensitive(&maps)
        }
        _ => return Err("unknown profile case mode".into()),
    };
    let mut store = RepairStore::new(&mut db, &cwd, paths)?;
    match update {
        None => store.save(&repair, |_| None)?,
        Some(path) => {
            let entry = if path == "-" {
                None
            } else {
                Some(ValidatedEntry::from_raw(
                    raw(path)?
                        .original_entry
                        .ok_or("updated entry is missing")?,
                    &cwd,
                )?)
            };
            store.complete(&repair, entry.as_ref(), |_| None)?;
        }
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
