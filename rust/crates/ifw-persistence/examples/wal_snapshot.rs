//! Coordinate a pinned snapshot with the shipping writer on a marked synthetic profile.
use ifw_persistence::backup::PinnedBackup;
use std::{
    error::Error,
    fs,
    io::{self, Write},
    path::PathBuf,
    process::ExitCode,
};

fn run() -> Result<(), Box<dyn Error>> {
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    let [root, sequence] = args.as_slice() else {
        return Err("expected a synthetic QA directory and backup sequence".into());
    };
    let root = PathBuf::from(root);
    if !root.is_absolute() || fs::read(root.join("qa.marker"))? != b"ifw-product-wal-qa-v1" {
        return Err("expected a marked synthetic WAL fixture".into());
    }
    let sequence = sequence
        .to_str()
        .ok_or("invalid sequence")?
        .parse::<u64>()?;
    let pinned = PinnedBackup::open(&root.join("state.db"))?;
    println!("pinned");
    io::stdout().flush()?;
    let mut request = String::new();
    io::stdin().read_line(&mut request)?;
    if request.trim_end() != "save" {
        return Err("missing backup request".into());
    }
    pinned.save(&root.join("copies"), sequence)?;
    println!("saved");
    Ok(())
}

fn main() -> ExitCode {
    match run() {
        Ok(()) => ExitCode::SUCCESS,
        Err(err) => {
            eprintln!("{err}");
            ExitCode::FAILURE
        }
    }
}
