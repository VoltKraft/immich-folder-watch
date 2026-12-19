//! Check bounded worker reads against marked synthetic fixtures. Emit only outcome classes.
use ifw_persistence::{
    SnapshotError, SyncEntry,
    account_history::HistoryError,
    config_yaml::LegacyTextProfile,
    repair_json::DecodeError,
    repair_model::ModelError,
    worker::{
        MappingPathMode, MappingReadBudget, MappingSource, ReceiptError, StorageHandle,
        StorageWorker,
    },
};
use rusqlite::{Connection, OpenFlags};
use serde_json::{Value, json};
use std::{error::Error, fs, path::Path};

fn fields(row: SyncEntry) -> Value {
    json!({
        "RowId": row.rowid, "SourceKey": row.source_key, "RelativePathKey": row.relative_path_key,
        "AccountScope": row.account_scope, "SourcePath": row.source_path,
        "RelativePath": row.relative_path, "AssetId": row.asset_id, "AlbumName": row.album_name,
        "FileSize": row.file_size, "LastWriteTimeUtc": row.last_write_time_utc.format_sql(),
        "Direction": row.direction as i64, "Status": row.status as i64,
        "LastSynchronizedAtUtc": row.last_synchronized_at_utc.format_sql(),
        "TombstoneExpiresAtUtc": row.tombstone_expires_at_utc.map(|t| t.format_sql())
    })
}

fn read(
    handle: &StorageHandle,
    q: &Value,
    cwd: &Path,
    profile: LegacyTextProfile,
) -> Result<(&'static str, Value), Box<dyn Error>> {
    let budget = MappingReadBudget {
        max_rows: usize::try_from(q["maxRows"].as_u64().unwrap_or(100))?,
        max_bytes: usize::try_from(q["maxBytes"].as_u64().unwrap_or(1_048_576))?,
    };
    let source = MappingSource::new(
        q["account"].as_str().ok_or("missing fixture account")?,
        q["source"].as_str().ok_or("missing fixture source")?,
        cwd,
        profile,
    );
    let source = match source {
        Ok(source) => source,
        Err(HistoryError::InvalidAccount | HistoryError::UnresolvedMappingKey) => {
            return Ok(("argument", Value::Null));
        }
        Err(error) => return Err(error.into()),
    };
    let result = if q["operation"] == "repairs" {
        let journal_cwd = match q["journalDirectory"].as_str() {
            None => Some(cwd.to_owned()),
            Some("unknown") => None,
            _ => return Err("invalid synthetic journal directory".into()),
        };
        match handle
            .try_get_timestamp_repairs(source, budget, journal_cwd, |_| None)?
            .wait()
        {
            Ok(repairs) => {
                let records = repairs
                    .iter()
                    .map(|repair| serde_json::from_str(&repair.encode_json()))
                    .collect::<Result<Vec<_>, _>>()?;
                Ok(("repairs", Value::Array(records)))
            }
            Err(error) => Err(error),
        }
    } else if let Some(relative) = q.get("relative") {
        let file = match source.file(relative.as_str().ok_or("invalid fixture relative path")?) {
            Ok(file) => file,
            Err(HistoryError::UnresolvedMappingKey) => return Ok(("argument", Value::Null)),
            Err(error) => return Err(error.into()),
        };
        handle
            .try_get_mapping(file, budget)?
            .wait()
            .map(|entry| match entry {
                Some(row) => ("point", fields(row)),
                None => ("missing", Value::Null),
            })
    } else {
        handle
            .try_get_source_entries(source, budget)?
            .wait()
            .map(|rows| ("list", Value::Array(rows.into_iter().map(fields).collect())))
    };
    Ok(match result {
        Ok(value) => value,
        Err(ReceiptError::History(HistoryError::MappingReadLimit)) => ("limit", Value::Null),
        Err(ReceiptError::History(HistoryError::UnresolvedMappingKey)) => ("origin", Value::Null),
        Err(ReceiptError::History(HistoryError::RepairDecode(DecodeError::InvalidRecord))) => {
            ("json", Value::Null)
        }
        Err(ReceiptError::History(HistoryError::RepairModel(
            ModelError::InvalidWorkingDirectory,
        ))) => ("cwd", Value::Null),
        Err(ReceiptError::History(HistoryError::Source(SnapshotError::InvalidValue(_)))) => {
            ("format", Value::Null)
        }
        Err(error) => return Err(error.into()),
    })
}

fn main() -> Result<(), Box<dyn Error>> {
    let args: Vec<_> = std::env::args().skip(1).collect();
    let [directory, mode, profile] = args.as_slice() else {
        return Err("expected a marked source reads directory, path mode and text profile".into());
    };
    let root = Path::new(directory);
    if !root.is_absolute()
        || !fs::canonicalize(root)?.starts_with(fs::canonicalize("artifacts/rust")?)
        || fs::read(root.join("qa.marker"))? != b"ifw-source-reads-v1"
    {
        return Err("invalid synthetic source reads directory".into());
    }
    let profile = match profile.as_str() {
        "unicode-15.1.0" => LegacyTextProfile::IcuUnicode15_1,
        "unicode-17.0.0" => LegacyTextProfile::IcuUnicode17_0,
        "managed-invariant-10.0.12" => LegacyTextProfile::ManagedInvariant10_0_12,
        _ => return Err("unknown qualified fixture casing profile".into()),
    };
    let db = Connection::open_with_flags(
        root.join("rust.db"),
        OpenFlags::SQLITE_OPEN_READ_WRITE | OpenFlags::SQLITE_OPEN_NOFOLLOW,
    )?;
    db.execute_batch("PRAGMA main.synchronous=FULL; PRAGMA trusted_schema=OFF")?;
    let worker = match mode.as_str() {
        "native" => StorageWorker::start(db)?,
        "sensitive" => StorageWorker::start_with_path_mode(db, MappingPathMode::Sensitive)?,
        "insensitive" => StorageWorker::start_with_path_mode(db, MappingPathMode::Insensitive)?,
        _ => return Err("unknown path mode".into()),
    };
    let plan: Vec<Value> = serde_json::from_slice(&fs::read(root.join("cases.json"))?)?;
    let cwd = std::env::current_dir()?;
    let handle = worker.handle();
    let mut outcomes = Vec::new();
    for (ordinal, query) in plan.iter().enumerate() {
        let (outcome, value) = read(&handle, query, &cwd, profile)?;
        let expected = query.get("rust").unwrap_or(&query["shipping"]);
        if expected["outcome"].as_str() != Some(outcome) || expected["value"] != value {
            return Err(
                format!("source read differs at fixture ordinal {ordinal} ({outcome})").into(),
            );
        }
        outcomes.push(outcome);
    }
    let drained = worker.shutdown()?;
    if drained.failed_writes != 0 || drained.connection.total_changes() != 0 {
        return Err("unexpected write while reading fixture".into());
    }
    println!("{}", json!({"outcomes": outcomes, "writes": 0}));
    Ok(())
}
