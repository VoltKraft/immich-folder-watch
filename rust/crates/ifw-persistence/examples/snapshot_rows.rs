//! Emit the transfer history or all four v1 tables of a disposable QA snapshot.
//! The TSV preserves SQL text as lowercase hexadecimal UTF-8, SQL NULL as "-",
//! and integers as decimal. Entry fields follow the v1 schema order after rowid.
use ifw_persistence::Snapshot;
use std::error::Error;
use std::io::{self, Write};
use std::path::Path;
use std::process::ExitCode;

fn hex(text: &str) -> String {
    const DIGITS: &[u8; 16] = b"0123456789abcdef";
    let mut result = String::with_capacity(text.len() * 2);
    for byte in text.bytes() {
        result.push(DIGITS[usize::from(byte >> 4)] as char);
        result.push(DIGITS[usize::from(byte & 15)] as char);
    }
    result
}

fn dump(path: &Path, all_tables: bool) -> Result<(), Box<dyn Error>> {
    let snapshot = Snapshot::open(path)?;
    let additional = if all_tables {
        Some(snapshot.album_and_repair_tables()?)
    } else {
        None
    };
    let mut out = io::BufWriter::new(io::stdout().lock());
    snapshot.visit_entries(|e| -> Result<(), Box<dyn Error>> {
        let expiry = e
            .tombstone_expires_at_utc
            .map(|time| hex(&time.format_sql()));
        writeln!(
            out,
            "entry\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}",
            e.rowid,
            hex(&e.account_scope),
            hex(&e.source_path),
            hex(&e.source_key),
            hex(&e.relative_path),
            hex(&e.relative_path_key),
            e.asset_id.as_deref().map(hex).as_deref().unwrap_or("-"),
            hex(&e.album_name),
            e.file_size,
            hex(&e.last_write_time_utc.format_sql()),
            e.direction as i64,
            e.status as i64,
            hex(&e.last_synchronized_at_utc.format_sql()),
            expiry.as_deref().unwrap_or("-"),
        )?;
        Ok(())
    })?;
    snapshot.visit_account_status(|a| -> Result<(), Box<dyn Error>> {
        writeln!(
            out,
            "account\t{}\t{}\t{}",
            a.rowid,
            hex(&a.account_scope),
            hex(&a.last_successful_sync_utc.format_sql())
        )?;
        Ok(())
    })?;
    if let Some(tables) = additional {
        tables.visit_owned_albums(|album| -> Result<(), Box<dyn Error>> {
            writeln!(
                out,
                "album\t{}\t{}\t{}\t{}\t{}",
                album.rowid,
                hex(&album.account_scope),
                hex(&album.source_key),
                hex(&album.directory_key),
                hex(&album.album_id),
            )?;
            Ok(())
        })?;
        tables.visit_timestamp_repairs(|repair| -> Result<(), Box<dyn Error>> {
            writeln!(
                out,
                "repair\t{}\t{}\t{}\t{}\t{}",
                repair.rowid,
                hex(&repair.account_scope),
                hex(&repair.source_key),
                hex(&repair.relative_path_key),
                hex(&repair.repair_json),
            )?;
            Ok(())
        })?;
    }
    out.flush()?;
    Ok(())
}

fn main() -> ExitCode {
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    let (path, all_tables) = match args.as_slice() {
        [path] => (path, false),
        [flag, path] if flag == "--all-tables" => (path, true),
        _ => {
            eprintln!("usage: snapshot_rows [--all-tables] <standalone-synthetic-snapshot>");
            return ExitCode::FAILURE;
        }
    };
    match dump(Path::new(path), all_tables) {
        Ok(()) => ExitCode::SUCCESS,
        Err(error) => {
            eprintln!("{error}");
            ExitCode::FAILURE
        }
    }
}
