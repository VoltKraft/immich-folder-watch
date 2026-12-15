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
    pub failed_change: Option<autostart::portal::Monitor>,
}

impl LoginSettings {
    pub fn visible_error(&self) -> Option<&str> {
        let error = self.current.as_ref().err()?;
        // A retired portable entry explains why the shared Linux login path
        // is occupied. It never explains a refused portal change.
        #[cfg(target_os = "linux")]
        if self.previous.is_some() && self.failed_change.is_none() {
            return None;
        }
        Some(error)
    }

    pub fn failed(reason: String) -> Self {
        Self {
            current: Err(reason),
            previous: None,
            #[cfg(target_os = "linux")]
            failed_change: autostart::portal::Monitor::after_failed_change(),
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
        let current = match action {
            LoginAction::Check => autostart::status(profile),
            LoginAction::Set(enabled) => {
                let result = autostart::set(profile, enabled);
                drop(change);
                result
            }
            LoginAction::Remove(previous) => {
                if let Err(error) = profile.with_retired_login(worker, &previous.profile, || {
                    autostart::remove_retired(&previous.entry)
                }) {
                    return Self::failed(error);
                }
                drop(change);
                autostart::status(profile)
            }
        };
        #[cfg(target_os = "linux")]
        let failed_change = if changing && current.is_err() {
            autostart::portal::Monitor::after_failed_change()
        } else {
            None
        };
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
            failed_change,
        }
    }
}
