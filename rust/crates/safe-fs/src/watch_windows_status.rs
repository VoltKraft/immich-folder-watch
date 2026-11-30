//! Windows identity eligibility and ReadDirectoryChangesW status decisions.

use super::{FileIdentity, Reason, RenameObservation, Shared};
use std::io;
use std::path::PathBuf;

const ERROR_IO_PENDING: i32 = 997;
pub(super) const ERROR_NOTIFY_ENUM_DIR: i32 = 1022;

struct Name {
    path: PathBuf,
    file: FileIdentity,
}

/// Keep at most one old-name record across two consecutive native completions.
#[derive(Default)]
pub(super) struct RenameDecoder {
    old: Option<(Name, u64)>,
}

impl RenameDecoder {
    pub(super) fn record(&mut self, bytes: &[u8], parent: FileIdentity, shared: &Shared) {
        let previous = self.old.take();
        let mut records = bytes;
        let event = (|| {
            let (action, first) = name(&mut records, parent)?;
            let (old, new, generation) = match (action, records.is_empty()) {
                (4, true) => {
                    let generation = shared.record_event(Reason::Changed, None);
                    self.old = Some((first, generation));
                    return None;
                }
                (4, false) => {
                    let (5, new) = name(&mut records, parent)? else {
                        return None;
                    };
                    (first, new, None)
                }
                (5, true) => {
                    let (old, generation) = previous?;
                    (old, first, Some(generation))
                }
                _ => return None,
            };
            (records.is_empty() && old.file == new.file && old.path != new.path).then_some((
                RenameObservation {
                    old: old.path,
                    new: new.path,
                    parent,
                    file: old.file,
                },
                generation,
            ))
        })();
        if self.old.is_none() {
            shared.record_event(Reason::Changed, event);
        }
    }
}

// FILE_NOTIFY_EXTENDED_INFORMATION uses a byte-counted UTF-16 name at offset 84.
// Read by byte offset so padding and buffer alignment never produce typed references.
fn name(records: &mut &[u8], parent: FileIdentity) -> Option<(u32, Name)> {
    let raw = *records;
    let word = |offset| {
        Some(u32::from_le_bytes(
            raw.get(offset..offset + 4)?.try_into().ok()?,
        ))
    };
    let quad = |offset| {
        Some(u64::from_le_bytes(
            raw.get(offset..offset + 8)?.try_into().ok()?,
        ))
    };
    let next = word(0)? as usize;
    let action = word(4)?;
    let attributes = word(56)?;
    let file = quad(64)?;
    let parent_id = quad(72)?;
    let length = word(80)? as usize;
    let end = 84usize.checked_add(length)?;
    // Refuse directories, devices, reparse points, partial pairs and nested names.
    if !matches!(action, 4 | 5)
        || attributes & (0x10 | 0x40 | 0x400) != 0
        || parent_id == 0
        || parent.file != u128::from(parent_id)
        || file == 0
        || length == 0
        || length > 510
        || !length.is_multiple_of(2)
        || next != 0
            && ((next != end.next_multiple_of(4) && next != end.next_multiple_of(8))
                || next >= raw.len())
        || next == 0 && raw.len() > end.next_multiple_of(8)
    {
        return None;
    }
    let units: Vec<_> = raw
        .get(84..end)?
        .as_chunks::<2>()
        .0
        .iter()
        .map(|pair| u16::from_le_bytes(*pair))
        .collect();
    let path = PathBuf::from(String::from_utf16(&units).ok()?);
    let spelling = path.to_str()?;
    if spelling.contains(['\\', '/', ':'])
        || spelling.ends_with([' ', '.'])
        || crate::validate_child(path.as_os_str()).is_err()
    {
        return None;
    }
    *records = if next == 0 { &[] } else { &raw[next..] };
    Some((
        action,
        Name {
            path,
            file: FileIdentity {
                volume: parent.volume,
                file: file.into(),
            },
        },
    ))
}

pub(super) fn require_file_id(file_id: &[u8; 16]) -> io::Result<()> {
    // MS-FSCC FileIdInformation can succeed with zero when 128-bit IDs are
    // unsupported. Such a value cannot bind two independently opened objects.
    if *file_id == [0; 16] {
        return Err(io::Error::new(
            io::ErrorKind::Unsupported,
            "the filesystem did not provide a 128-bit file identity",
        ));
    }
    Ok(())
}

#[derive(Debug, PartialEq, Eq)]
pub(super) enum Next {
    Continue,
    ReplaceAfterInventory,
}

fn overflow(shared: &Shared) -> Next {
    shared.record(Reason::NativeOverflow);
    Next::ReplaceAfterInventory
}

pub(super) fn submitted(error: Option<io::Error>, shared: &Shared) -> io::Result<Next> {
    match error {
        None => Ok(Next::Continue),
        Some(e) if e.raw_os_error() == Some(ERROR_IO_PENDING) => Ok(Next::Continue),
        Some(e) if e.raw_os_error() == Some(ERROR_NOTIFY_ENUM_DIR) => Ok(overflow(shared)),
        Some(e) => Err(e),
    }
}

pub(super) fn completed(result: io::Result<u32>, shared: &Shared) -> io::Result<Next> {
    match result {
        Ok(0) => Ok(overflow(shared)),
        Err(e) if e.raw_os_error() == Some(ERROR_NOTIFY_ENUM_DIR) => Ok(overflow(shared)),
        Ok(_) => {
            shared.record(Reason::Changed);
            Ok(Next::Continue)
        }
        Err(e) => Err(e),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::watch::Inventory;
    use std::path::Path;
    use std::sync::Arc;

    const ROOT: FileIdentity = FileIdentity {
        volume: 9,
        file: 81,
    };
    const FILE: FileIdentity = FileIdentity {
        volume: 9,
        file: 26,
    };

    fn record(action: u32, name: &str) -> Vec<u8> {
        let suffix: Vec<_> = name.encode_utf16().flat_map(u16::to_le_bytes).collect();
        let mut bytes = vec![0u8; 84];
        bytes[4..8].copy_from_slice(&action.to_le_bytes());
        bytes[56..60].copy_from_slice(&0x20u32.to_le_bytes());
        bytes[64..72].copy_from_slice(&(FILE.file as u64).to_le_bytes());
        bytes[72..80].copy_from_slice(&(ROOT.file as u64).to_le_bytes());
        bytes[80..84].copy_from_slice(&(suffix.len() as u32).to_le_bytes());
        bytes.extend(suffix);
        bytes
    }

    fn pair(mut first: Vec<u8>, second: &[u8]) -> Vec<u8> {
        let offset = first.len().next_multiple_of(8);
        first.resize(offset, 0);
        first[..4].copy_from_slice(&(offset as u32).to_le_bytes());
        first.extend_from_slice(second);
        first
    }

    fn capable_source() -> Arc<Shared> {
        let shared = Arc::new(Shared::new(1));
        shared.state.lock().unwrap().rename_capable = true;
        shared
    }

    fn inventory(source: &Arc<Shared>) -> Inventory {
        Inventory {
            source: Arc::clone(source),
            observed: source.state.lock().unwrap().snapshot,
            finished: false,
            hints: Vec::new(),
        }
    }

    #[test]
    fn rename_proof_requires_the_same_live_registration_and_uninterrupted_records() {
        let old = Path::new("été.jpg");
        let new = Path::new("café.jpg");
        for split in [false, true] {
            let source = capable_source();
            let baseline = inventory(&source);
            let mark = baseline.rename_window().mark().unwrap();
            assert!(baseline.finish(true));
            let other = capable_source();
            let foreign = inventory(&other);
            let foreign_mark = foreign.rename_window().mark().unwrap();
            assert!(foreign.finish(true));
            let mut decoder = RenameDecoder::default();
            let from = record(4, old.to_str().unwrap());
            let to = record(5, new.to_str().unwrap());
            if split {
                decoder.record(&from, ROOT, &source);
                decoder.record(&to, ROOT, &source);
            } else {
                decoder.record(&pair(from, &to), ROOT, &source);
            }
            let seen = inventory(&source);
            let window = seen.rename_window();
            assert!(window.proves_since(&mark, old, new, ROOT, FILE));
            assert!(!window.proves_since(&foreign_mark, old, new, ROOT, FILE));
            assert!(!window.proves_since(&mark, new, old, ROOT, FILE));
            assert!(!window.proves_since(&mark, old, new, FILE, ROOT));
            assert!(!seen.finish(false));
            let retry = inventory(&source);
            assert!(retry.observed().contains(Reason::InventoryIncomplete));
            assert!(
                retry
                    .rename_window()
                    .proves_since(&mark, old, new, ROOT, FILE)
            );
            source.record(Reason::NativeOverflow);
            assert!(!window.proves_since(&mark, old, new, ROOT, FILE));
            assert!(inventory(&source).rename_window().mark().is_none());
        }
    }

    #[test]
    fn ambiguous_or_malformed_extended_records_never_prove_a_rename() {
        let old = record(4, "a.jpg");
        let new = record(5, "b.jpg");
        let mut other_file = new.clone();
        other_file[64] += 1;
        let mut other_parent = new.clone();
        other_parent[72] += 1;
        let mut directory = new.clone();
        directory[56] |= 0x10;
        let mut reparse = new.clone();
        reparse[57] |= 4;
        let mut absent_id = new.clone();
        absent_id[64..72].fill(0);
        let mut bad_offset = pair(old.clone(), &new);
        bad_offset[0..4].copy_from_slice(&4u32.to_le_bytes());
        let mut extra = new.clone();
        extra.extend_from_slice(&new);
        for inputs in [
            vec![old.clone()],
            vec![new.clone()],
            vec![old.clone(), record(1, "a.jpg"), new.clone()],
            vec![record(2, "a.jpg"), pair(old.clone(), &new)],
            vec![pair(old.clone(), &new), record(2, "b.jpg")],
            vec![pair(old.clone(), &other_file)],
            vec![pair(old.clone(), &other_parent)],
            vec![pair(old.clone(), &directory)],
            vec![pair(old.clone(), &reparse)],
            vec![pair(old.clone(), &absent_id)],
            vec![pair(old.clone(), &new[..84])],
            vec![pair(old.clone(), &record(5, "a.jpg"))],
            vec![pair(old.clone(), &record(5, "sub\\b.jpg"))],
            vec![bad_offset],
            vec![pair(old.clone(), &extra)],
        ] {
            let source = capable_source();
            let baseline = inventory(&source);
            let mark = baseline.rename_window().mark().unwrap();
            assert!(baseline.finish(true));
            let mut decoder = RenameDecoder::default();
            for input in inputs {
                decoder.record(&input, ROOT, &source);
            }
            assert!(!inventory(&source).rename_window().proves_since(
                &mark,
                Path::new("a.jpg"),
                Path::new("b.jpg"),
                ROOT,
                FILE,
            ));
        }
    }

    #[test]
    fn missing_file_identity_is_declined() {
        assert_eq!(
            require_file_id(&[0; 16]).unwrap_err().kind(),
            io::ErrorKind::Unsupported
        );
    }

    #[test]
    fn every_byte_of_a_nonzero_128_bit_identity_is_significant() {
        for byte in 0..16 {
            let mut file_id = [0; 16];
            file_id[byte] = 1;
            require_file_id(&file_id).unwrap();
        }
    }

    #[test]
    fn immediate_enumeration_error_retires_the_registration_without_a_retry() {
        let state = Shared::new(1);
        state.record(Reason::Changed);
        assert_eq!(
            submitted(
                Some(io::Error::from_raw_os_error(ERROR_NOTIFY_ENUM_DIR)),
                &state
            )
            .unwrap(),
            Next::ReplaceAfterInventory
        );
        let snapshot = state.state.lock().unwrap().snapshot;
        assert!(snapshot.contains(Reason::NativeOverflow) && snapshot.requires_registration);
        assert!(snapshot.contains(Reason::QueueFull));
        assert_eq!(snapshot.queued, 1);
        assert_eq!(submitted(None, &state).unwrap(), Next::Continue);
        assert_eq!(
            submitted(Some(io::Error::from_raw_os_error(ERROR_IO_PENDING)), &state).unwrap(),
            Next::Continue
        );
        assert!(submitted(Some(io::Error::from_raw_os_error(5)), &state).is_err());
    }

    #[test]
    fn zero_bytes_and_enumeration_error_on_completion_each_retire_the_request() {
        for result in [
            Ok(0),
            Err(io::Error::from_raw_os_error(ERROR_NOTIFY_ENUM_DIR)),
        ] {
            let state = Shared::new(1);
            assert_eq!(
                completed(result, &state).unwrap(),
                Next::ReplaceAfterInventory
            );
            let snapshot = state.state.lock().unwrap().snapshot;
            assert!(snapshot.contains(Reason::NativeOverflow) && snapshot.requires_registration);
        }
        let state = Shared::new(1);
        assert_eq!(completed(Ok(12), &state).unwrap(), Next::Continue);
        assert!(
            state
                .state
                .lock()
                .unwrap()
                .snapshot
                .contains(Reason::Changed)
        );
        assert!(completed(Err(io::Error::from_raw_os_error(5)), &state).is_err());
    }
}
