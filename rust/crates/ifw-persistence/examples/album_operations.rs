//! Create one disposable v1 database for shipping C# readback of Rust album writes.
use ifw_persistence::album_store::{AlbumError, AlbumKey, AlbumStore};
use rusqlite::{Connection, OpenFlags};
use std::error::Error;
use std::fs::{self, File};
use std::path::Path;
use std::process::ExitCode;

fn fixture(family: &str, mode: &str) -> Result<&'static str, &'static str> {
    match (family, mode) {
        ("linux", "sensitive") => Ok(include_str!(
            "../../../tests/fixtures/legacy/linux/sqlite/sensitive.sql"
        )),
        ("linux", "insensitive") => Ok(include_str!(
            "../../../tests/fixtures/legacy/linux/sqlite/insensitive.sql"
        )),
        ("windows", "sensitive") => Ok(include_str!(
            "../../../tests/fixtures/legacy/windows/sqlite/sensitive.sql"
        )),
        ("windows", "insensitive") => Ok(include_str!(
            "../../../tests/fixtures/legacy/windows/sqlite/insensitive.sql"
        )),
        _ => Err("unknown fixture family or casing mode"),
    }
}

fn exercise(path: &Path, sql: &str) -> Result<(), Box<dyn Error>> {
    let mut db = Connection::open_with_flags(
        path,
        OpenFlags::SQLITE_OPEN_READ_WRITE | OpenFlags::SQLITE_OPEN_NOFOLLOW,
    )?;
    db.execute_batch(sql)?;
    let mut tx = db.transaction()?;
    let (account, source, directory): (String, String, String) = tx.query_one(
        "SELECT account_scope,source_key,directory_key FROM main.owned_albums WHERE album_id='album-exact-id'",
        [], |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?)),
    )?;
    let key = AlbumKey {
        account_scope: &account,
        source_key: &source,
        directory_key: &directory,
    };
    let saved = AlbumKey {
        directory_key: "SAVED",
        ..key
    };
    let removed = AlbumKey {
        directory_key: "REMOVED",
        ..key
    };
    let revoked = AlbumKey {
        account_scope: "qa-revoked",
        ..key
    };
    let store = AlbumStore::new(&mut tx)?;
    store.save(saved, "album-new-id")?;
    if store.save(key, "album-other-id") != Err(AlbumError::Conflict)
        || store.save(removed, "album-exact-id") != Err(AlbumError::Conflict)
        || store.remove(key, "ALBUM-EXACT-ID")?
        || store.rename(key, "MOVED", "ALBUM-EXACT-ID") != Err(AlbumError::OwnershipChanged)
        || store.rename(key, "SAVED", "album-exact-id") != Err(AlbumError::Conflict)
    {
        return Err("album identity or conflict check failed".into());
    }
    store.rename(key, "MOVED", "album-exact-id")?;
    store.save(removed, "album-removed-id")?;
    if !store.remove(removed, "album-removed-id")? || store.get(removed)?.is_some() {
        return Err("exact removal did not remove the temporary binding".into());
    }
    store.save(revoked, "album-exact-id")?;
    store.save(
        AlbumKey {
            source_key: "/another-synthetic-source",
            ..revoked
        },
        "album-exact-id",
    )?;
    if store.revoke(revoked.account_scope)? != 2 || store.get(revoked)?.is_some() {
        return Err("account revocation did not remove both temporary bindings".into());
    }
    tx.commit()?;
    Ok(())
}

fn run() -> Result<(), Box<dyn Error>> {
    let mut args = std::env::args_os().skip(1);
    let (Some(path), Some(family), Some(mode), None) =
        (args.next(), args.next(), args.next(), args.next())
    else {
        return Err(
            "usage: album_operations <new-db-path> <linux|windows> <sensitive|insensitive>".into(),
        );
    };
    let sql = fixture(family.to_str().unwrap_or(""), mode.to_str().unwrap_or(""))?;
    let path = std::path::absolute(path)?;
    // Only write a fresh synthetic database in the caller's disposable directory.
    // Orphaned journals from a different database must never be replayed here.
    for suffix in ["-wal", "-shm", "-journal"] {
        let mut sibling = path.as_os_str().to_owned();
        sibling.push(suffix);
        if !matches!(fs::symlink_metadata(sibling), Err(err) if err.kind() == std::io::ErrorKind::NotFound)
        {
            return Err("snapshot output already has a SQLite sidecar".into());
        }
    }
    drop(File::create_new(&path)?);
    if let Err(err) = exercise(&path, sql) {
        fs::remove_file(&path)?;
        return Err(err);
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
