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
        // DeletePending can describe the particular link used to open the
        // handle even while another link to this exact object is still live.
        Ok(self.accessible == 0 && (self.total == 0 || self.delete_pending == 1))
    }
}

#[cfg(windows)]
pub(super) fn last_link_removed(file: &std::fs::File) -> io::Result<bool> {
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
    let mut links = StandardLinkInfo::default();
    // SAFETY: media observations hold synchronous file objects. Both output
    // objects remain writable and have their complete native layouts.
    let result = unsafe {
        NtQueryInformationFile(
            file.as_raw_handle(),
            &raw mut status,
            (&raw mut links).cast(),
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
    links.last_removed(status.information)
}

#[cfg(test)]
mod tests {
    use super::*;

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
        assert!(!removed(0, 1, 0).unwrap());
        assert!(removed(0, 1, 1).unwrap());
        assert!(removed(0, 0, 0).unwrap());
        assert!(removed(2, 1, 1).is_err());
        assert!(StandardLinkInfo::default().last_removed(10).is_err());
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
