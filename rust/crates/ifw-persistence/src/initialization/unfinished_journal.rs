//! Pin the files and classify an interrupted private SQLite rollback transaction.
use crate::backup::BackupError;
use safe_fs::{Directory, FileObservation};
use std::{
    ffi::OsStr,
    io::{Read, Seek, SeekFrom},
};

pub(super) const MAIN: &str = "sync-state.db";
pub(super) const JOURNAL: &str = "sync-state.db-journal";

struct Original {
    object: FileObservation,
    stamp: [u8; 16],
}

impl Original {
    fn observe(directory: &Directory, name: &str) -> Result<Self, BackupError> {
        let object = directory.observe_child_file(OsStr::new(name))?;
        let stamp = object.change_stamp()?;
        Ok(Self { object, stamp })
    }

    fn check(&self, directory: &Directory, name: &str) -> Result<(), BackupError> {
        let current = Self::observe(directory, name)?;
        if self.object.identity() != current.object.identity() || self.stamp != current.stamp {
            return Err(BackupError::UnsafeJournal);
        }
        Ok(())
    }
}

pub(crate) struct Interrupted {
    pub(super) published: bool,
    database: Original,
    journal: Original,
}

impl Interrupted {
    pub(super) fn inspect(directory: &Directory) -> Result<Self, BackupError> {
        let mut files = Self {
            published: false,
            database: Original::observe(directory, MAIN)?,
            journal: Original::observe(directory, JOURNAL)?,
        };
        // Close both raw data handles before opening SQLite. Keep only the
        // metadata witnesses while SQLite holds its POSIX byte-range locks.
        let mut db = directory.open_single_link_file(OsStr::new(MAIN))?;
        let mut log = directory.open_single_link_file(OsStr::new(JOURNAL))?;
        if db.identity() != files.database.object.identity()
            || log.identity() != files.journal.object.identity()
        {
            return Err(BackupError::UnsafeJournal);
        }
        let db_len = db.metadata()?.len();
        let log_len = log.metadata()?.len();
        let mut magic = [0; 8];
        log.read_exact(&mut magic)?;
        log.rewind()?;
        files.published = magic == super::hot_journal::MAGIC;
        if files.published {
            super::hot_journal::verify_records(&mut db, db_len, &mut log, log_len)?;
        } else {
            verify_preimages(&mut db, db_len, &mut log, log_len)?;
        }
        files.check(directory)?;
        Ok(files)
    }

    pub(super) fn into_database(self) -> FileObservation {
        self.database.object
    }

    pub(super) fn check(&self, directory: &Directory) -> Result<(), BackupError> {
        self.database.check(directory, MAIN)?;
        self.journal.check(directory, JOURNAL)?;
        for name in ["sync-state.db-shm", "sync-state.db-wal"] {
            if directory.entry_present(OsStr::new(name))? {
                return Err(BackupError::UnsafeJournal);
            }
        }
        Ok(())
    }
}

fn verify_preimages(
    db: &mut (impl Read + Seek),
    db_len: u64,
    log: &mut (impl Read + Seek),
    log_len: u64,
) -> Result<(), BackupError> {
    let mut db_header = [0; 20];
    db.read_exact(&mut db_header)?;
    let mut header = [0; 28];
    log.read_exact(&mut header)?;
    // writeJournalHdr leaves both the magic and record count zero until the
    // pager syncs the journal. Finalized, zeroed headers take the normal path.
    let page_size = u32::from_be_bytes(header[24..28].try_into().unwrap());
    let sector = u32::from_be_bytes(header[20..24].try_into().unwrap());
    let pages = u32::from_be_bytes(header[16..20].try_into().unwrap());
    let salt = u32::from_be_bytes(header[12..16].try_into().unwrap());
    let encoded = u16::from_be_bytes([db_header[16], db_header[17]]);
    let db_page_size = if encoded == 1 {
        65536
    } else {
        u32::from(encoded)
    };
    if header[..12] != [0; 12]
        || &db_header[..16] != b"SQLite format 3\0"
        || db_header[18..20] != [1, 1]
        || page_size != db_page_size
        || !valid_size(page_size)
        || !valid_size(sector)
        || pages == 0
        || u64::from(pages) * u64::from(page_size) != db_len
        || log_len < u64::from(sector)
        || log_len > u64::from(sector) + u64::from(pages) * u64::from(page_size + 8)
    {
        return Err(BackupError::UnsafeJournal);
    }
    log.seek(SeekFrom::Start(u64::from(sector)))?;
    verify_unpublished_records(db, log, log_len - u64::from(sector), pages, page_size, salt)
}

pub(super) fn verify_unpublished_records(
    db: &mut (impl Read + Seek),
    log: &mut impl Read,
    mut remaining: u64,
    pages: u32,
    page_size: u32,
    salt: u32,
) -> Result<(), BackupError> {
    let mut preimage = vec![0; page_size as usize];
    let mut actual = vec![0; preimage.len()];
    while remaining > 0 {
        if remaining < 4 {
            return Err(BackupError::UnsafeJournal);
        }
        let mut word = [0; 4];
        log.read_exact(&mut word)?;
        let page = u32::from_be_bytes(word);
        if !(1..=pages).contains(&page) {
            return Err(BackupError::UnsafeJournal);
        }
        db.seek(SeekFrom::Start(u64::from(page - 1) * u64::from(page_size)))?;
        remaining -= 4;
        let bytes = remaining.min(u64::from(page_size)) as usize;
        log.read_exact(&mut preimage[..bytes])?;
        db.read_exact(&mut actual[..bytes])?;
        if preimage[..bytes] != actual[..bytes] {
            return Err(BackupError::UnsafeJournal);
        }
        remaining -= bytes as u64;
        if remaining > 0 {
            // SQLite writes the checksum after the page. A stop in either
            // write can leave the final preimage or its checksum incomplete.
            let checksum = page_checksum(&preimage, salt);
            let bytes = remaining.min(4) as usize;
            log.read_exact(&mut word[..bytes])?;
            if word[..bytes] != checksum.to_be_bytes()[..bytes] {
                return Err(BackupError::UnsafeJournal);
            }
            remaining -= bytes as u64;
        }
    }
    Ok(())
}

pub(super) fn valid_size(size: u32) -> bool {
    (512..=65536).contains(&size) && size.is_power_of_two()
}

pub(super) fn page_checksum(page: &[u8], salt: u32) -> u32 {
    (1..=page.len() - 200)
        .rev()
        .step_by(200)
        .fold(salt, |sum, i| sum.wrapping_add(u32::from(page[i])))
}
