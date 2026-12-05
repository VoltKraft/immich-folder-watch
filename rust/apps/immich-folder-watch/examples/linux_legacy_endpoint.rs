//! Observe the ordinary product endpoint in the signed Linux coordinator comparison.
#[cfg(target_os = "linux")]
fn main() -> std::io::Result<()> {
    use immich_folder_watch::linux_legacy::LegacyRuntime;
    use std::{env, fs, io, path::PathBuf};

    let home = PathBuf::from(env::var_os("HOME").ok_or(io::ErrorKind::InvalidInput)?);
    if env::args().skip(1).collect::<Vec<_>>() != ["observe"]
        || fs::read_to_string(home.join("synthetic-only"))? != "private test\n"
    {
        return Err(io::ErrorKind::InvalidInput.into());
    }
    let endpoint = match LegacyRuntime::for_current_process()?.claim() {
        Ok(endpoint) => endpoint,
        Err(error) if error.kind() == io::ErrorKind::AlreadyExists => {
            println!("occupied");
            return Ok(());
        }
        Err(error) => return Err(error),
    };
    endpoint.verify_current()?;
    println!("claimed");
    let mut input = String::new();
    io::stdin().read_line(&mut input)?;
    if input.trim_end() != "quit" {
        return Err(io::ErrorKind::InvalidInput.into());
    }
    endpoint.verify_current()?;
    println!("released {}", endpoint.release()?);
    Ok(())
}

#[cfg(not(target_os = "linux"))]
fn main() {
    eprintln!("This observer requires a native Linux host.");
    std::process::exit(1);
}
