//! Emit the complete rows of a disposable QA snapshot for independent comparison.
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

fn dump(path: &Path) -> Result<(), Box<dyn Error>> {
    let snapshot = Snapshot::open(path)?;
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
    out.flush()?;
    Ok(())
}

fn main() -> ExitCode {
    let mut args = std::env::args_os().skip(1);
    match (args.next(), args.next()) {
        (Some(path), None) => match dump(Path::new(&path)) {
            Ok(()) => ExitCode::SUCCESS,
            Err(error) => {
                eprintln!("{error}");
                ExitCode::FAILURE
            }
        },
        _ => {
            eprintln!("usage: snapshot_rows <standalone-synthetic-snapshot>");
            ExitCode::FAILURE
        }
    }
}
