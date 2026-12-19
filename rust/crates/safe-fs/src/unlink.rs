//! Session-local observation of removal of a selected regular file.
use super::{Directory, VerifiedFile};
use std::ffi::OsStr;
use std::fs::File;
use std::io;

/// Linux shares one inode-event queue. Windows retains one share-delete
/// observation per admitted file. The caller budgets the total observations.
pub struct UnlinkObserver {
    #[cfg(target_os = "linux")]
    pool: super::unlink_linux::Pool,
}

/// This evidence describes the selected object. The caller must independently
/// verify its original directory, absence, mapping and exclusive remote ID.
pub struct UnlinkToken {
    #[cfg(target_os = "linux")]
    token: super::unlink_linux::Token,
    #[cfg(windows)]
    pin: super::FileObservation,
}

/// A metadata observation of the original parent that allows nested media
/// directories and their ancestors to be moved after the scan.
pub struct UnlinkParent(File);

impl UnlinkParent {
    pub fn observe(parent: &Directory, leaf: Option<&OsStr>) -> io::Result<Self> {
        let pin = match (&parent.0._parent, leaf) {
            (Some(ancestor), Some(name)) => ancestor.observe_child_directory(name)?,
            (None, None) => parent.0.file.try_clone()?,
            _ => return Err(super::denied("unexpected media parent during observation")),
        };
        if !parent.matches_observation(&pin)? {
            return Err(super::denied("media parent changed during observation"));
        }
        Ok(Self(pin))
    }

    pub fn matches(&self, parent: &Directory) -> io::Result<bool> {
        parent.matches_observation(&self.0)
    }
}

impl UnlinkObserver {
    pub fn new() -> io::Result<Self> {
        Ok(Self {
            #[cfg(target_os = "linux")]
            pool: super::unlink_linux::Pool::new()?,
        })
    }

    /// Attach to the selected file while its original single link is present.
    pub fn observe(&self, file: &VerifiedFile) -> io::Result<UnlinkToken> {
        #[cfg(windows)]
        let token = {
            file.parent.require_local_ntfs()?;
            let mut pin = file.parent.observe_child_file(&file.name)?;
            if pin.identity() != file.identity() {
                return Err(super::denied("file changed before unlink observation"));
            }
            pin.file = file.file.try_clone()?;
            UnlinkToken { pin }
        };
        #[cfg(target_os = "linux")]
        let token = UnlinkToken {
            token: self
                .pool
                .observe(&file.file, &file.parent.0.file, &file.name)?,
        };
        if !file.is_current_single_link()? {
            return Err(super::denied("unlink observation lost its original name"));
        }
        Ok(token)
    }
}

impl UnlinkToken {
    /// Borrow the exact NTFS object while its deletion is still pending.
    #[cfg(windows)]
    pub fn readable_observation(&self) -> &super::FileObservation {
        &self.pin
    }

    /// Check whether this token can still follow the previously named file.
    pub fn active(&self) -> io::Result<bool> {
        #[cfg(target_os = "linux")]
        return self.token.active();
        #[cfg(windows)]
        return Ok(!self.pin.is_unlinked()?);
    }

    /// Verify that the observed object lost its last live name.
    pub fn unlinked(&self) -> io::Result<bool> {
        #[cfg(target_os = "linux")]
        return self.token.unlinked();
        #[cfg(windows)]
        return self.pin.is_unlinked();
    }
}
