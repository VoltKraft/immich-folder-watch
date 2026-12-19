//! Back up the finalized after.db supplied by a synthetic shipping-worker exchange.
use ifw_persistence::{Snapshot, backup::PinnedBackup};
use serde_json::Value;
use std::{error::Error, ffi::OsStr, fs, io::Read, path::Path, process::ExitCode};

fn lower_hex(value: &str, length: usize) -> bool {
    value.len() == length
        && value
            .bytes()
            .all(|c| c.is_ascii_digit() || (b'a'..=b'f').contains(&c))
}

fn run() -> Result<(), Box<dyn Error>> {
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    let [directory, token, digest] = args.as_slice() else {
        return Err("expected the private worker exchange, token and latest donor digest".into());
    };
    let exchange = Path::new(directory);
    let token = token.to_str().ok_or("invalid worker token")?;
    let digest = digest.to_str().ok_or("invalid donor digest")?;
    if !exchange.is_absolute()
        || exchange.file_name() != Some(OsStr::new("exchange"))
        || !fs::symlink_metadata(exchange)?.is_dir()
        || !lower_hex(token, 32)
        || !lower_hex(digest, 64)
    {
        return Err("invalid synthetic worker exchange".into());
    }
    let request_path = exchange.join("request.json");
    if !fs::symlink_metadata(&request_path)?.is_file() {
        return Err("expected a regular worker request".into());
    }
    let mut bytes = Vec::new();
    fs::File::open(request_path)?
        .take(4097)
        .read_to_end(&mut bytes)?;
    if bytes.len() > 4096 {
        return Err("worker request exceeds the fixture limit".into());
    }
    let request: Value = serde_json::from_slice(&bytes)?;
    if !matches!(
        request["format"].as_str(),
        Some(
            "ifw-worker-backup-request-v1"
                | "ifw-worker-upload-backup-request-v1"
                | "ifw-worker-deletion-backup-request-v1"
                | "ifw-worker-repair-backup-request-v1"
        )
    ) || request["token"].as_str() != Some(token)
        || request["afterSha256"].as_str() != Some(digest)
    {
        return Err("the worker did not request this finalized donor".into());
    }
    let source = exchange.join("after.db");
    // The worker supplied a closed standalone copy. Verify its rollback header
    // and absent companions before selecting the product's rollback-mode pin.
    drop(Snapshot::open(&source)?);
    let pin = PinnedBackup::open_rollback(&source)?;
    let root = exchange
        .parent()
        .ok_or("missing private case directory")?
        .join("product");
    #[cfg(unix)]
    {
        use std::os::unix::fs::DirBuilderExt;
        fs::DirBuilder::new().mode(0o700).create(&root)?;
    }
    #[cfg(windows)]
    fs::create_dir(&root)?;
    let sealed = pin.save(&root, 1)?;
    if sealed != root.join("ifw-backup-0000000000000001/snapshot.db") {
        return Err("unexpected product backup path".into());
    }
    Ok(())
}

fn main() -> ExitCode {
    match run() {
        Ok(()) => ExitCode::SUCCESS,
        Err(error) => {
            eprintln!("{error}");
            ExitCode::FAILURE
        }
    }
}
