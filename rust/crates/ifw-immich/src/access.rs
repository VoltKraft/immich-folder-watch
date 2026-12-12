//! Immich access-check results and their user-facing diagnostics.

pub mod connection;
mod permissions;
mod request;
pub use permissions::check_access;

use std::borrow::Cow;

mod requirements;
pub use requirements::PermissionRequirements;

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub enum CheckState {
    #[default]
    NotChecked,
    Checking,
    Passed,
    Warning,
    Failed,
}

#[derive(Clone, Debug, Default, Eq, PartialEq)]
pub struct CheckOutcome {
    pub state: CheckState,
    pub message: String,
}

#[derive(Clone, Debug, Default, Eq, PartialEq)]
pub struct PermissionCheckResult {
    pub permission_name: String,
    pub display_name: String,
    pub outcome: CheckOutcome,
    pub blocks_config_verification: bool,
}

#[derive(Clone, Debug, Default, Eq, PartialEq)]
pub struct AccessCheckResult {
    pub url: CheckOutcome,
    pub api_key: CheckOutcome,
    pub permissions_summary: CheckOutcome,
    pub permission_results: Vec<PermissionCheckResult>,
}

impl AccessCheckResult {
    /// Yields blocking messages in shipping order, preserving their text and duplicates.
    /// An unchecked result also yields no messages. Callers must obtain a fresh access
    /// check for the configuration they intend to apply.
    pub fn blocking_errors(&self) -> impl Iterator<Item = Cow<'_, str>> {
        let connection_errors = [&self.url, &self.api_key]
            .into_iter()
            .filter(|check| check.state == CheckState::Failed && !check.message.trim().is_empty())
            .map(|check| Cow::Borrowed(check.message.as_str()));
        let permission_errors = self
            .permission_results
            .iter()
            .filter(|row| row.blocks_config_verification && row.outcome.state == CheckState::Failed)
            .map(|row| Cow::Owned(format!("{}: {}", row.display_name, row.outcome.message)));
        connection_errors.chain(permission_errors)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn outcome(state: CheckState, message: &str) -> CheckOutcome {
        CheckOutcome {
            state,
            message: message.into(),
        }
    }

    fn permission(state: CheckState, message: &str, required: bool) -> PermissionCheckResult {
        PermissionCheckResult {
            permission_name: "asset.upload".into(),
            display_name: "Upload".into(),
            outcome: outcome(state, message),
            blocks_config_verification: required,
        }
    }

    #[test]
    fn preserves_url_key_and_required_permission_messages_in_reported_order() {
        let failed = permission(CheckState::Failed, "  denied  ", true);
        let result = AccessCheckResult {
            url: outcome(CheckState::Failed, "  first  "),
            api_key: outcome(CheckState::Failed, "  first  "),
            permissions_summary: outcome(CheckState::Failed, "summary"),
            permission_results: vec![
                failed.clone(),
                permission(CheckState::Failed, "optional", false),
                permission(CheckState::Warning, "warning", true),
                PermissionCheckResult {
                    blocks_config_verification: true,
                    outcome: outcome(CheckState::Failed, ""),
                    ..Default::default()
                },
                failed,
            ],
        };
        assert_eq!(
            result.blocking_errors().collect::<Vec<_>>(),
            [
                "  first  ",
                "  first  ",
                "Upload:   denied  ",
                ": ",
                "Upload:   denied  "
            ]
        );
    }

    #[test]
    fn skips_blank_connection_errors_and_keeps_visible_or_nonwhite_scalars() {
        let result = AccessCheckResult {
            url: outcome(CheckState::Failed, "\u{85}\u{a0}\u{2028}"),
            api_key: outcome(CheckState::Failed, "\0\u{200b}\u{feff}"),
            ..Default::default()
        };
        assert_eq!(
            result.blocking_errors().collect::<Vec<_>>(),
            ["\0\u{200b}\u{feff}"]
        );
    }

    #[test]
    fn unchecked_and_in_progress_results_can_have_no_blocking_messages() {
        assert_eq!(
            AccessCheckResult::default().url.state,
            CheckState::NotChecked
        );
        for state in [
            CheckState::NotChecked,
            CheckState::Checking,
            CheckState::Passed,
            CheckState::Warning,
        ] {
            let result = AccessCheckResult {
                url: outcome(state, "URL"),
                api_key: outcome(state, "key"),
                permissions_summary: outcome(CheckState::Failed, "summary"),
                permission_results: vec![permission(state, "permission", true)],
            };
            assert_eq!(result.blocking_errors().count(), 0);
        }
    }
}
