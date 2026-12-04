//! Resolve the two generations separately. Windows can have a login shortcut for each.
use crate::{autostart, controller::SelectedProfile};
use std::path::Path;

#[derive(Clone)]
pub(crate) struct PreviousLogin {
    pub profile: SelectedProfile,
    entry: autostart::RetiredEntry,
}

pub(crate) enum LoginAction {
    Check,
    Set(bool),
    Remove(PreviousLogin),
}

pub(crate) struct LoginSettings {
    pub current: Result<bool, String>,
    pub previous: Option<PreviousLogin>,
}

impl LoginSettings {
    pub fn failed(reason: String) -> Self {
        Self {
            current: Err(reason),
            previous: None,
        }
    }

    pub fn run(worker: &Path, profile: &SelectedProfile, action: LoginAction) -> Self {
        let current = match action {
            LoginAction::Check => autostart::status(profile),
            LoginAction::Set(enabled) => autostart::set(profile, enabled),
            LoginAction::Remove(previous) => {
                let remove = || {
                    if profile.retired_login_profile(worker)?.as_ref() != Some(&previous.profile) {
                        return Err(
                            "The selected import changed. Check login startup again.".into()
                        );
                    }
                    autostart::remove_retired(&previous.entry)
                };
                if let Err(error) = remove() {
                    return Self::failed(error);
                }
                autostart::status(profile)
            }
        };
        // A missing former directory or an unrelated shortcut must not prevent
        // the user from managing an independently owned current login entry.
        let previous = profile
            .retired_login_profile(worker)
            .ok()
            .flatten()
            .and_then(|old| {
                let entry = autostart::inspect_retired(&old.path, old.import_token()?).ok()??;
                Some(PreviousLogin {
                    profile: old,
                    entry,
                })
            });
        Self { current, previous }
    }
}
