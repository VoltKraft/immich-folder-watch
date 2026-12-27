//! Check the commit recorded in a stopped profile before SQLite can rebuild
//! the SHM from a shorter valid prefix. SQLite still performs all recovery.
use super::unfinished_journal::valid_size;
use crate::backup::BackupError;
use safe_fs::Directory;
use std::{ffi::OsStr, io::Read};

const VERSION: u32 = 3_007_000;

fn be(bytes: &[u8]) -> u32 {
    u32::from_be_bytes(bytes[..4].try_into().unwrap())
}

fn native(bytes: &[u8]) -> u32 {
    u32::from_ne_bytes(bytes[..4].try_into().unwrap())
}

// SQLite file format §4.2. The WAL magic selects the word order, while
// checksums themselves are stored big-endian in the WAL and native in SHM.
fn extend(sum: &mut [u32; 2], bytes: &[u8], big: bool) {
    for pair in bytes.as_chunks::<8>().0 {
        let word = |bytes: &[u8]| {
            let raw = bytes[..4].try_into().unwrap();
            if big {
                u32::from_be_bytes(raw)
            } else {
                u32::from_le_bytes(raw)
            }
        };
        sum[0] = sum[0].wrapping_add(word(pair)).wrapping_add(sum[1]);
        sum[1] = sum[1].wrapping_add(word(&pair[4..])).wrapping_add(sum[0]);
    }
}

fn read(file: &mut impl Read, bytes: &mut [u8]) -> Result<(), BackupError> {
    file.read_exact(bytes)
        .map_err(|_| BackupError::UnsafeJournal)
}

/// Call only before opening SQLite, with no other connection to this
/// database in this process. Closing a raw SHM descriptor releases POSIX
/// locks held by other connections in the same process.
pub(crate) fn verify(directory: &Directory) -> Result<(), BackupError> {
    let mut shm = directory.open_single_link_file(OsStr::new("sync-state.db-shm"))?;
    let mut wal = directory.open_single_link_file(OsStr::new("sync-state.db-wal"))?;
    let mut index = [0; 96];
    read(&mut shm, &mut index)?;
    let mut sum = [0; 2];
    extend(&mut sum, &index[..40], cfg!(target_endian = "big"));
    if index[..48] != index[48..]
        || native(&index) != VERSION
        || index[12] != 1
        || sum != [native(&index[40..]), native(&index[44..])]
    {
        return Err(BackupError::UnsafeJournal);
    }
    let frames = native(&index[16..]);
    if frames != 0 {
        verify_frames(&mut wal, &index, frames)?;
    }
    if !shm.is_current_single_link()? || !wal.is_current_single_link()? {
        return Err(BackupError::UnsafeJournal);
    }
    Ok(())
}

fn verify_frames(wal: &mut impl Read, index: &[u8; 96], frames: u32) -> Result<(), BackupError> {
    let mut header = [0; 32];
    read(wal, &mut header)?;
    let size = be(&header[8..]);
    let big = header[3] & 1 != 0;
    let mut sum = [0; 2];
    extend(&mut sum, &header[..24], big);
    if be(&header) & !1 != 0x377f_0682
        || be(&header[4..]) != VERSION
        || !valid_size(size)
        || index[13] != u8::from(big)
        || index[14..16] != (if size == 65536 { 1 } else { size as u16 }).to_ne_bytes()
        || index[32..40] != header[16..24]
        || sum != [be(&header[24..]), be(&header[28..])]
    {
        return Err(BackupError::UnsafeJournal);
    }
    // A transaction interrupted after the last commit and stale bytes after
    // WAL reuse are valid. Check through mxFrame only, one page at a time.
    let mut page = vec![0; size as usize];
    let mut frame = [0; 24];
    for _ in 0..frames {
        read(wal, &mut frame)?;
        read(wal, &mut page)?;
        extend(&mut sum, &frame[..8], big);
        extend(&mut sum, &page, big);
        if be(&frame) == 0
            || frame[8..16] != header[16..24]
            || sum != [be(&frame[16..]), be(&frame[20..])]
        {
            return Err(BackupError::UnsafeJournal);
        }
    }
    if be(&frame[4..]) == 0
        || be(&frame[4..]) != native(&index[20..])
        || sum != [native(&index[24..]), native(&index[28..])]
    {
        return Err(BackupError::UnsafeJournal);
    }
    Ok(())
}
