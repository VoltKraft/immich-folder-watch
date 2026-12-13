//! Query the remaining accessible links to the held NTFS object.
use std::io;

#[derive(Default)]
#[repr(C)]
struct StandardLinkInfo {
    accessible: u32,
    total: u32,
    delete_pending: u8,
    directory: u8,
    reserved: u16,
}

const _: () = assert!(size_of::<StandardLinkInfo>() == 12);

// Keep the native payload at offset zero on an eight-byte boundary. The
// trailing padding belongs to the allocation, not to the 12-byte NT record.
#[cfg(any(windows, test))]
#[repr(C, align(8))]
#[derive(Default)]
struct LinkBuffer(StandardLinkInfo);

impl StandardLinkInfo {
    fn last_removed(&self, returned: usize) -> io::Result<bool> {
        if returned != size_of::<Self>()
            || self.accessible > self.total
            || self.directory > 1
            || self.delete_pending > 1
        {
            return Err(io::Error::new(
                io::ErrorKind::InvalidData,
                "invalid NTFS link information",
            ));
        }
        if self.accessible != 0 {
            return Ok(false);
        }
        if self.total > 1 || self.total == 1 && self.delete_pending == 0 {
            return Err(io::Error::other("no confirmed final NTFS link"));
        }
        // The native caller must also prove this link was detached. An open
        // classic disposition can report zero accessible links and be undone.
        Ok(true)
    }
}

pub(super) fn detached_volume_name(name: &[u8]) -> bool {
    let Some(rest) = name.strip_prefix(br"\\?\Volume{") else {
        return false;
    };
    // VOLUME_NAME_GUID is available only on local volumes. Compare complete
    // components at the volume root, followed by one internal NTFS filename.
    rest.get(36..)
        .and_then(|path| path.strip_prefix(br"}\$Extend\$Deleted\"))
        .is_some_and(|leaf| !leaf.is_empty() && leaf.iter().all(u8::is_ascii_hexdigit))
}

#[cfg(windows)]
fn no_accessible_link(file: &std::fs::File) -> io::Result<bool> {
    use std::{
        ffi::c_void,
        os::windows::io::{AsRawHandle, RawHandle},
    };

    #[repr(C)]
    #[derive(Default)]
    struct IoStatusBlock {
        status: usize,
        information: usize,
    }
    const FILE_STANDARD_LINK_INFORMATION: i32 = 54;
    #[link(name = "ntdll")]
    unsafe extern "system" {
        fn NtQueryInformationFile(
            file: RawHandle,
            status: *mut IoStatusBlock,
            information: *mut c_void,
            length: u32,
            class: i32,
        ) -> i32;
        fn RtlNtStatusToDosError(status: i32) -> u32;
    }

    let mut status = IoStatusBlock::default();
    let mut links = LinkBuffer::default();
    // SAFETY: media observations hold synchronous file objects. Both output
    // objects remain writable and have their complete native layouts.
    let result = unsafe {
        NtQueryInformationFile(
            file.as_raw_handle(),
            &raw mut status,
            (&raw mut links.0).cast(),
            size_of::<StandardLinkInfo>() as u32,
            FILE_STANDARD_LINK_INFORMATION,
        )
    };
    if result != 0 {
        // SAFETY: this converts the returned status without dereferencing memory.
        return Err(io::Error::from_raw_os_error(
            unsafe { RtlNtStatusToDosError(result) } as i32,
        ));
    }
    links.0.last_removed(status.information)
}

#[cfg(windows)]
pub(super) fn last_link_removed(file: &std::fs::File) -> io::Result<bool> {
    if !no_accessible_link(file)? {
        return Ok(false);
    }
    if !crate::native::filesystem_name(file)?.eq_ignore_ascii_case("NTFS")
        || !detached_volume_name(crate::native::final_name(file, 1)?.as_encoded_bytes())
    {
        return Err(io::Error::other(
            "file has a potentially reversible delete disposition",
        ));
    }
    // A caller can cancel a classic disposition and create another link
    // before NTFS detaches this particular name. Count after detachment.
    no_accessible_link(file)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn link_query_aligns_each_buffer_without_extending_the_native_record() {
        let buffers = [LinkBuffer::default(), LinkBuffer::default()];
        for item in &buffers {
            assert_eq!((&raw const item.0).addr() % 8, 0);
            assert_eq!(std::mem::size_of_val(&item.0), 12);
            assert!(item.0.last_removed(size_of::<LinkBuffer>()).is_err());
        }
    }

    #[test]
    fn a_delete_pending_link_cannot_remove_a_surviving_hard_link() {
        let removed = |accessible, total, delete_pending| {
            StandardLinkInfo {
                accessible,
                total,
                delete_pending,
                ..Default::default()
            }
            .last_removed(12)
        };
        assert!(!removed(1, 1, 0).unwrap());
        assert!(!removed(1, 1, 1).unwrap());
        assert!(!removed(1, 2, 1).unwrap());
        assert!(removed(0, 1, 0).is_err());
        assert!(removed(0, 2, 1).is_err());
        assert!(removed(0, 1, 1).unwrap());
        assert!(removed(0, 0, 0).unwrap());
        assert!(removed(2, 1, 1).is_err());
        assert!(StandardLinkInfo::default().last_removed(10).is_err());
    }

    #[test]
    fn only_a_detached_leaf_of_the_local_ntfs_volume_can_confirm_removal() {
        let prefix = r"\\?\Volume{d1680449-f47c-4769-ac13-8407014e52ef}";
        for (tail, expected) in [
            (r"\$Extend\$Deleted\000B0000000263102546F01C", true),
            (r"\Users\test\photo.jpg", false),
            (r"\media\$Extend\$Deleted\1234", false),
            (r"\$Extend\$Deleted\1234\file", false),
            (r"\$Extend\$Deleted\1234:data", false),
        ] {
            assert_eq!(
                detached_volume_name(format!("{prefix}{tail}").as_bytes()),
                expected
            );
        }
        assert!(!detached_volume_name(
            br"\\server\share\$Extend\$Deleted\1234"
        ));
    }

    #[test]
    #[cfg(windows)]
    fn query_the_original_object_through_move_and_removal_of_both_names() {
        use crate::test_support::{Synthetic, smb_fixture_name};
        use std::{ffi::OsStr, fs};
        if smb_fixture_name().is_some() {
            return;
        } // This information class is local.
        let fixture = Synthetic::new();
        let root = fixture.root();
        let original = fixture.0.join("original.jpg");
        let other = fixture.0.join("moved.jpg");
        let alias = fixture.0.join("alias.jpg");
        fs::write(&original, b"photo").unwrap();
        let observed = root.observe_child_file(OsStr::new("original.jpg")).unwrap();
        assert!(!last_link_removed(&observed.file).unwrap());
        fs::rename(&original, &other).unwrap();
        assert!(!last_link_removed(&observed.file).unwrap());
        fs::hard_link(&other, &alias).unwrap();
        fs::remove_file(other).unwrap();
        assert_eq!(fs::read(&alias).unwrap(), b"photo");
        assert!(!last_link_removed(&observed.file).unwrap());
        fs::remove_file(alias).unwrap();
        assert!(last_link_removed(&observed.file).unwrap());
    }
}
