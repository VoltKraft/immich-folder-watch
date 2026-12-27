//! Resolve the two generations separately. Windows can have a login shortcut for each.
use crate::{autostart, controller::SelectedProfile, platform::Control};
use std::path::Path;
use std::sync::{
    Arc,
    atomic::{AtomicBool, Ordering},
};

#[derive(Clone)]
pub(crate) struct PreviousLogin {
    pub profile: SelectedProfile,
    entry: autostart::RetiredEntry,
}

impl PreviousLogin {
    pub(crate) fn new(profile: SelectedProfile, entry: autostart::RetiredEntry) -> Self {
        Self { profile, entry }
    }
}

pub(crate) enum LoginAction {
    Check,
    Set(bool),
    Remove(PreviousLogin),
}

// Quit must wait for an approved login change, even after Settings closes.
// Neither the initial check nor a later lookup of the retired profile writes.
pub(crate) struct LoginChange {
    pending: Arc<AtomicBool>,
    wake: Control,
}

impl LoginChange {
    pub fn track(action: &LoginAction, wake: Control) -> (Arc<AtomicBool>, Option<Self>) {
        let writes = !matches!(action, LoginAction::Check);
        let pending = Arc::new(AtomicBool::new(writes));
        (pending.clone(), writes.then(|| Self { pending, wake }))
    }
}

impl Drop for LoginChange {
    fn drop(&mut self) {
        self.pending.store(false, Ordering::Release);
        self.wake.notify();
    }
}

#[test]
fn only_the_login_mutation_holds_quit_until_it_finishes() {
    for action in [
        LoginAction::Check,
        LoginAction::Set(true),
        LoginAction::Set(false),
    ] {
        let (control, _commands) = Control::channel();
        let (pending, change) = LoginChange::track(&action, control);
        assert_eq!(
            pending.load(Ordering::Acquire),
            matches!(action, LoginAction::Set(_))
        );
        drop(change);
        assert!(!pending.load(Ordering::Acquire));
    }
}

pub(crate) struct LoginSettings {
    pub current: Result<autostart::Status, String>,
    pub previous: Option<PreviousLogin>,
    #[cfg(target_os = "linux")]
    pub portal_monitor: Option<autostart::portal::Monitor>,
}

impl LoginSettings {
    pub fn visible_error(&self) -> Option<&str> {
        let error = self.current.as_ref().err()?;
        // A retired portable entry explains why the shared Linux login path
        // is occupied. It never explains a refused portal change.
        #[cfg(target_os = "linux")]
        if self.previous.is_some() && self.portal_monitor.is_none() {
            return None;
        }
        Some(error)
    }

    pub fn failed(reason: String) -> Self {
        Self {
            current: Err(reason),
            previous: None,
            #[cfg(target_os = "linux")]
            portal_monitor: autostart::portal::Monitor::capture(),
        }
    }

    pub fn run(
        worker: &Path,
        profile: &SelectedProfile,
        action: LoginAction,
        change: Option<LoginChange>,
    ) -> Self {
        #[cfg(target_os = "linux")]
        let changing = !matches!(action, LoginAction::Check);
        #[cfg(target_os = "linux")]
        let mut portal_monitor = None;
        let current = match action {
            LoginAction::Set(enabled) => {
                let result = autostart::set(
                    profile,
                    enabled,
                    #[cfg(target_os = "linux")]
                    &mut portal_monitor,
                );
                drop(change);
                result
            }
            LoginAction::Check | LoginAction::Remove(_) => {
                if let LoginAction::Remove(previous) = action {
                    if let Err(error) =
                        profile.with_retired_login(worker, &previous.profile, || {
                            autostart::remove_retired(&previous.entry)
                        })
                    {
                        return Self::failed(error);
                    }
                    drop(change);
                }
                // A page may reopen before a previous change has finished.
                // Baseline the receipt *before* reading it, including after a
                // removal. Later writers remain visible to the next poll.
                #[cfg(target_os = "linux")]
                {
                    portal_monitor = autostart::portal::Monitor::capture();
                }
                autostart::status(profile)
            }
        };
        #[cfg(target_os = "linux")]
        if changing && current.is_err() && portal_monitor.is_none() {
            portal_monitor = autostart::portal::Monitor::capture();
        }
        // A missing former directory or an unrelated shortcut must not prevent
        // the user from managing an independently owned current login entry.
        let previous = profile
            .retired_login_profile(worker)
            .ok()
            .flatten()
            .and_then(|old| {
                let entry = autostart::inspect_retired(&old.path, old.import_token()?).ok()??;
                Some(PreviousLogin::new(old, entry))
            });
        Self {
            current,
            previous,
            #[cfg(target_os = "linux")]
            portal_monitor,
        }
    }
}
