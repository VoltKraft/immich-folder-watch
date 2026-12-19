//! Additional live unlink observations share the existing per-source index budget.
use super::*;
use safe_fs::{UnlinkObserver, UnlinkParent, UnlinkToken};
use std::io::Seek;
use std::sync::{Arc, Weak};

#[derive(Default)]
pub(super) struct Pool {
    native: Option<UnlinkObserver>,
    parents: HashMap<[u8; 24], Weak<UnlinkParent>>,
}

pub(super) struct Observation {
    parent: Arc<UnlinkParent>,
    state: State,
    token: Option<UnlinkToken>,
    restored_digest: Option<String>,
    pub(super) observed_album: bool,
}

enum State {
    Watching,
    Removed,
    Refused,
}

fn bounded_digest(mut reader: impl Read + Seek, size: u64) -> io::Result<String> {
    reader.rewind()?;
    let mut digest = super::super::repairs::MediaDigest::default();
    if io::copy(&mut (&mut reader).take(size), &mut digest)? != size
        || reader.read(&mut [0u8])? != 0
    {
        return Err(io::Error::other(
            "mapped file size changed during observation",
        ));
    }
    Ok(digest.finish())
}

impl Pool {
    pub(super) fn observe(
        &mut self,
        parent: &Directory,
        path: &Path,
        held: &VerifiedFile,
        restored: bool,
        fingerprint: Fingerprint,
    ) -> io::Result<Observation> {
        if self.native.is_none() {
            self.native = Some(UnlinkObserver::new()?);
        }
        let token = self.native.as_ref().unwrap().observe(held)?;
        let stamp = held.change_stamp()?;
        let digest = if cfg!(target_os = "linux") && restored {
            Some(bounded_digest(held.reader(), fingerprint.size)?)
        } else {
            None
        };
        if !held.is_current_single_link()?
            || held.change_stamp()? != stamp
            || Fingerprint::read(held)? != fingerprint
            || !token.active()?
        {
            return Err(io::Error::other(
                "mapped file changed during unlink observation",
            ));
        }
        let key = parent.directory_identity()?.to_bytes();
        let slot = self.parents.entry(key).or_default();
        let parent = match slot.upgrade() {
            Some(pin) => pin,
            None => {
                let pin = Arc::new(UnlinkParent::observe(
                    parent,
                    path.parent().and_then(Path::file_name),
                )?);
                *slot = Arc::downgrade(&pin);
                pin
            }
        };
        Ok(Observation {
            parent,
            state: State::Watching,
            token: Some(token),
            restored_digest: digest,
            observed_album: false,
        })
    }

    pub(super) fn prune(&mut self) {
        self.parents.retain(|_, pin| pin.strong_count() > 0);
    }
}

impl Observation {
    #[cfg(windows)]
    pub(super) fn pins_original(
        &self,
        parent: &Directory,
        identity: FileIdentity,
    ) -> io::Result<bool> {
        Ok(self
            .token
            .as_ref()
            .is_some_and(|token| token.readable_observation().identity() == identity)
            && self.watches_current_name(parent)?)
    }

    pub(super) fn watches_current_name(&self, parent: &Directory) -> io::Result<bool> {
        Ok(matches!(self.state, State::Watching)
            && self.parent.matches(parent)?
            && match &self.token {
                Some(token) => token.active()?,
                None => false,
            })
    }

    pub(super) fn needs_rearm(&self) -> bool {
        matches!(self.state, State::Watching)
            && self
                .token
                .as_ref()
                .is_some_and(|t| !t.active().unwrap_or(false))
    }

    pub(super) fn release(&mut self, _size: u64) {
        if matches!(self.state, State::Watching)
            && let Some(token) = &self.token
        {
            match token.unlinked() {
                Ok(false) => {}
                Ok(true) => {
                    self.state = State::Removed;
                    // NTFS completes classic delete-on-close once the observer lets go.
                    // Keep the Linux name watch through the final server request.
                    #[cfg(windows)]
                    {
                        let file = token.readable_observation();
                        let read = (|| {
                            let before = file.change_stamp()?;
                            let digest = bounded_digest(file.reader(), _size)?;
                            if file.change_stamp()? != before {
                                return Err(io::Error::other(
                                    "removed file changed during comparison",
                                ));
                            }
                            Ok(digest)
                        })();
                        match read {
                            Ok(digest) => self.restored_digest = Some(digest),
                            Err(_) => self.state = State::Refused,
                        }
                        self.token.take();
                    }
                }
                Err(_) => self.reject(),
            }
        }
    }

    pub(super) fn reject(&mut self) {
        self.token.take();
        self.state = State::Refused;
    }

    pub(super) fn saw_name(&mut self) {
        if matches!(self.state, State::Removed) {
            self.reject();
        }
    }

    pub(super) fn removed(&self, parent: &Directory) -> io::Result<Option<Option<&str>>> {
        Ok((matches!(self.state, State::Removed)
            && self.parent.matches(parent)?
            && match &self.token {
                Some(token) => token.unlinked()?,
                None => true,
            })
        .then_some(self.restored_digest.as_deref()))
    }
}
