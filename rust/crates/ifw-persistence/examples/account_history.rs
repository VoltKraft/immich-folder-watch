//! Exercise account transfer history in a marked, disposable native profile.
use ifw_legacy::timestamp::UtcTicks;
use ifw_persistence::account_history::HistoryError;
use ifw_persistence::worker::{ReceiptError, StorageWorker};
use rusqlite::{Connection, OpenFlags};
use serde_json::json;
use std::{
    error::Error,
    fs,
    path::{Path, PathBuf},
    thread,
    time::{Duration, Instant},
};

fn wait_for(path: &Path) -> Result<(), Box<dyn Error>> {
    let start = Instant::now();
    while !path.try_exists()? {
        if start.elapsed() > Duration::from_secs(120) {
            return Err("timed out waiting for clock test".into());
        }
        thread::sleep(Duration::from_millis(10));
    }
    Ok(())
}

fn main() -> Result<(), Box<dyn Error>> {
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    let [directory, phase] = args.as_slice() else {
        return Err("expected the marked clock fixture and a phase".into());
    };
    let root = PathBuf::from(directory);
    let phase = phase.to_str().ok_or("invalid clock phase")?;
    if !matches!(phase, "first" | "second" | "read" | "race-rust")
        || !root.is_absolute()
        || !fs::canonicalize(&root)?.starts_with(fs::canonicalize("artifacts/rust")?)
        || fs::read(root.join("qa.marker"))? != b"ifw-account-clock-v1"
    {
        return Err("invalid synthetic clock fixture".into());
    }
    let db = Connection::open_with_flags(
        root.join("state.db"),
        OpenFlags::SQLITE_OPEN_READ_WRITE | OpenFlags::SQLITE_OPEN_NOFOLLOW,
    )?;
    db.busy_timeout(Duration::from_secs(10))?;
    db.execute_batch("PRAGMA main.synchronous=FULL")?;
    let worker = StorageWorker::start(db)?;
    let handle = worker.handle();
    let ops: Vec<serde_json::Value> =
        serde_json::from_slice(&fs::read(root.join(format!("{phase}.json")))?)?;
    let mut observations = Vec::new();
    for op in ops {
        let scope = op["scope"].as_str().ok_or("missing scope")?;
        if let Some(value) = op.get("ticks") {
            let time = UtcTicks::from_ticks(value.as_u64().ok_or("invalid clock ticks")?)
                .map_err(|_| "ticks outside the supported range")?;
            if phase == "race-rust" {
                fs::File::create_new(root.join("race-rust.ready"))?;
                wait_for(&root.join("start"))?;
                fs::File::create_new(root.join("race-rust.attempt"))?;
                let blocked = handle
                    .try_record_successful_sync(scope.to_owned(), time)?
                    .wait();
                if !matches!(blocked, Err(ReceiptError::History(HistoryError::Busy))) {
                    return Err("competing clock operation did not report Busy".into());
                }
                fs::write(root.join("race-rust.pending"), b"Busy")?;
                fs::rename(root.join("race-rust.pending"), root.join("race-rust.busy"))?;
                wait_for(&root.join("retry"))?;
            }
            handle
                .try_record_successful_sync(scope.to_owned(), time)?
                .wait()?;
        }
        let current = handle
            .try_get_last_successful_sync(scope.to_owned())?
            .wait()?;
        observations.push(current.map(UtcTicks::ticks));
    }
    let shutdown = worker.shutdown()?;
    if shutdown.failed_writes != u64::from(phase == "race-rust") {
        return Err("worker reported an unexpected number of failed writes".into());
    }
    drop(shutdown.connection);
    println!(
        "{}",
        json!({"values": observations, "failedWrites": shutdown.failed_writes})
    );
    Ok(())
}
