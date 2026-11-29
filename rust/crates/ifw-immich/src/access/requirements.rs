use super::{AccessCheckResult, CheckOutcome, CheckState, PermissionCheckResult};

/// Permissions needed by the normalized watch sources for one access check.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct PermissionRequirements {
    album: bool,
    sync: bool,
}

impl PermissionRequirements {
    /// Album rights are required for a named album. Sync rights are required
    /// when any source uses the two-way sync mode.
    pub const fn new(album: bool, sync: bool) -> Self {
        Self { album, sync }
    }

    /// Builds the ten permission rows in the order shown by the shipping checker.
    pub fn unchecked_permissions(self, reason: &str) -> Vec<PermissionCheckResult> {
        [
            ("asset.upload", "Asset Upload", true),
            ("album.read", "Album Read", self.album),
            ("album.create", "Album Create", self.album),
            ("albumAsset.create", "Add Asset To Album", self.album),
            ("asset.download", "Asset Download", self.sync),
            ("asset.read", "Asset Read", self.sync),
            ("asset.delete", "Asset Delete", self.sync),
            ("albumAsset.delete", "Remove Asset From Album", self.sync),
            ("album.delete", "Album Delete", self.sync),
            ("album.update", "Album Update", self.sync),
        ]
        .into_iter()
        .map(|(name, label, required)| PermissionCheckResult {
            permission_name: name.into(),
            display_name: label.into(),
            outcome: outcome(CheckState::NotChecked, reason),
            blocks_config_verification: required,
        })
        .collect()
    }

    /// Builds a result for rejected local inputs. When both diagnostics are
    /// absent or blank, the caller can proceed to the actual access check.
    pub fn local_validation_failure(
        self,
        url_error: Option<&str>,
        api_key_error: Option<&str>,
    ) -> Option<AccessCheckResult> {
        fn validation_outcome(error: Option<&str>) -> CheckOutcome {
            match error {
                Some(text) => outcome(CheckState::Failed, text),
                None => outcome(CheckState::NotChecked, "Not checked yet."),
            }
        }
        let url_error = url_error.filter(|text| !text.trim().is_empty());
        let api_key_error = api_key_error.filter(|text| !text.trim().is_empty());
        if url_error.is_none() && api_key_error.is_none() {
            return None;
        }
        Some(self.before_permissions(
            validation_outcome(url_error),
            validation_outcome(api_key_error),
            "Not checked because the Immich inputs are not valid yet.",
        ))
    }

    /// The URL probe ended before the key or permissions could be checked.
    pub fn url_failure(self, message: &str) -> AccessCheckResult {
        let reason = "Not checked because the URL could not be verified.";
        self.before_permissions(
            outcome(CheckState::Failed, message),
            outcome(CheckState::NotChecked, reason),
            reason,
        )
    }

    /// The URL probe passed and the API key probe failed.
    pub fn api_key_failure(self, url_message: &str, key_message: &str) -> AccessCheckResult {
        self.before_permissions(
            outcome(CheckState::Passed, url_message),
            outcome(CheckState::Failed, key_message),
            "Not checked because the API key was not accepted.",
        )
    }

    /// Mirrors the shared apply service's report for an unexpected checker error.
    pub fn unexpected_failure(self, detail: &str) -> AccessCheckResult {
        let reason = "Not checked because the Immich access check failed unexpectedly.";
        self.before_permissions(
            outcome(
                CheckState::Failed,
                format!("Immich access check failed unexpectedly: {detail}"),
            ),
            outcome(CheckState::NotChecked, reason),
            reason,
        )
    }

    fn before_permissions(
        self,
        url: CheckOutcome,
        api_key: CheckOutcome,
        reason: &str,
    ) -> AccessCheckResult {
        AccessCheckResult {
            url,
            api_key,
            permissions_summary: outcome(CheckState::NotChecked, reason),
            permission_results: self.unchecked_permissions(reason),
        }
    }
}

fn outcome(state: CheckState, message: impl Into<String>) -> CheckOutcome {
    CheckOutcome {
        state,
        message: message.into(),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn upload_is_always_required_while_album_and_sync_are_independent() {
        for album in [false, true] {
            for sync in [false, true] {
                let rows =
                    PermissionRequirements::new(album, sync).unchecked_permissions("pending");
                assert_eq!(rows.len(), 10);
                assert!(rows[0].blocks_config_verification);
                assert!(
                    rows[1..4]
                        .iter()
                        .all(|p| p.blocks_config_verification == album)
                );
                assert!(
                    rows[4..]
                        .iter()
                        .all(|p| p.blocks_config_verification == sync)
                );
                assert!(
                    rows.iter()
                        .all(|p| p.outcome == outcome(CheckState::NotChecked, "pending"))
                );
            }
        }
    }

    #[test]
    fn local_failures_leave_other_inputs_unchecked_and_preserve_the_diagnostic() {
        let requirements = PermissionRequirements::new(false, true);
        assert!(
            requirements
                .local_validation_failure(None, Some("\u{85}\u{a0}"))
                .is_none()
        );
        let result = requirements
            .local_validation_failure(Some(" \0 "), Some("\u{2028}"))
            .unwrap();
        assert_eq!(result.url, outcome(CheckState::Failed, " \0 "));
        assert_eq!(
            result.api_key,
            outcome(CheckState::NotChecked, "Not checked yet.")
        );
        assert_eq!(result.blocking_errors().collect::<Vec<_>>(), [" \0 "]);
    }

    #[test]
    fn url_key_and_unexpected_exits_preserve_the_progress_of_the_check() {
        let requirements = PermissionRequirements::new(true, false);
        let result = requirements.url_failure("no endpoint");
        assert_eq!(result.api_key, result.permissions_summary);
        assert_eq!(
            result.blocking_errors().collect::<Vec<_>>(),
            ["no endpoint"]
        );
        let result = requirements.api_key_failure("endpoint reached", "key rejected");
        assert_eq!(result.url, outcome(CheckState::Passed, "endpoint reached"));
        assert_eq!(
            result.blocking_errors().collect::<Vec<_>>(),
            ["key rejected"]
        );
        let result = requirements.unexpected_failure("fixture exception");
        assert_eq!(result.api_key, result.permissions_summary);
        assert_eq!(
            result.blocking_errors().collect::<Vec<_>>(),
            ["Immich access check failed unexpectedly: fixture exception"]
        );
    }
}
