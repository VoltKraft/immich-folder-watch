//! Initialize one marked synthetic database using the product's atomic startup operation.
use ifw_persistence::initialization::{SourceJournal, initialize_existing};
use serde_json::json;
use std::{error::Error, fs, path::PathBuf};

fn main() -> Result<(), Box<dyn Error>> {
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    let [root, journal, sequence] = args.as_slice() else {
        return Err("expected a marked private directory, source journal and sequence".into());
    };
    let root = PathBuf::from(root);
    if !root.is_absolute()
        || !fs::canonicalize(&root)?.starts_with(fs::canonicalize("artifacts/rust")?)
        || fs::read(root.join("qa.marker"))? != b"ifw-initialize-existing-v1"
    {
        return Err("expected the private initialization fixture".into());
    }
    let mode = match journal.to_str() {
        Some("delete") => SourceJournal::Rollback,
        Some("wal") => SourceJournal::Wal,
        _ => return Err("unknown source journal".into()),
    };
    let sequence = sequence.to_str().ok_or("invalid sequence")?.parse()?;
    let result = initialize_existing(&root.join("state.db"), mode, &root, sequence)?;
    let previous = result.previous;
    println!(
        "{}",
        json!({
            "version": previous.user_version,
            "accounts": previous.has_account_status,
            "albums": previous.has_owned_albums,
            "repairs": previous.has_timestamp_repairs,
            "backup": result.backup_path.strip_prefix(&root)?.to_str().ok_or("invalid backup name")?,
        })
    );
    Ok(())
}
