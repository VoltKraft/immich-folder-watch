//! Observe the shipping permission checks on the same authenticated, immutable target.
use super::connection::{
    AccessFailure, AccessRequest, AccessResponse, AccessTarget, AccessTransport, Cancelled,
    body_message, check_connection, display_detail, outcome,
};
use super::{
    AccessCheckResult, CheckOutcome, CheckState, PermissionCheckResult, PermissionRequirements,
};

enum RequiredFor {
    Upload,
    Album,
    VerifyOriginal,
    Sync,
}

pub(super) struct Permission {
    name: &'static str,
    display: &'static str,
    operation: &'static str,
    required: RequiredFor,
    first: AccessRequest,
    allowed: &'static [u16],
}

use AccessRequest::*;
use RequiredFor::*;

const UPLOAD_STATUSES: &[u16] = &[200, 201, 202, 204, 400, 409, 415, 422];
const INVALID_ID_STATUSES: &[u16] = &[200, 204, 400, 404, 422];

pub(super) const PERMISSIONS: [Permission; 10] = [
    Permission {
        name: "asset.upload",
        display: "Asset Upload",
        operation: "Upload assets",
        required: Upload,
        first: EmptyAssetUpload,
        allowed: UPLOAD_STATUSES,
    },
    Permission {
        name: "album.read",
        display: "Album Read",
        operation: "Read albums",
        required: Album,
        first: Albums,
        allowed: &[200, 204],
    },
    Permission {
        name: "album.create",
        display: "Album Create",
        operation: "Create albums",
        required: Album,
        first: CreateAlbum,
        allowed: &[200, 201, 400, 409, 422],
    },
    Permission {
        name: "albumAsset.create",
        display: "Add Asset To Album",
        operation: "Add assets to albums",
        required: Album,
        first: PutAlbumAssets,
        allowed: UPLOAD_STATUSES,
    },
    Permission {
        name: "asset.download",
        display: "Asset Download",
        operation: "Download assets",
        required: VerifyOriginal,
        first: DownloadInvalidAsset,
        allowed: INVALID_ID_STATUSES,
    },
    Permission {
        name: "asset.read",
        display: "Asset Read",
        operation: "Read assets",
        required: VerifyOriginal,
        first: SearchAssets,
        allowed: &[200, 201, 204, 400, 422],
    },
    Permission {
        name: "asset.delete",
        display: "Asset Delete",
        operation: "Trash assets",
        required: Sync,
        first: TrashInvalidAsset,
        allowed: INVALID_ID_STATUSES,
    },
    Permission {
        name: "albumAsset.delete",
        display: "Remove Asset From Album",
        operation: "Remove assets from albums",
        required: Sync,
        first: RemoveAlbumAssets,
        allowed: INVALID_ID_STATUSES,
    },
    Permission {
        name: "album.delete",
        display: "Album Delete",
        operation: "Delete albums",
        required: Sync,
        first: DeleteInvalidAlbum,
        allowed: INVALID_ID_STATUSES,
    },
    Permission {
        name: "album.update",
        display: "Album Update",
        operation: "Update albums",
        required: Sync,
        first: UpdateInvalidAlbum,
        allowed: INVALID_ID_STATUSES,
    },
];

impl Permission {
    pub(super) fn row(
        &self,
        needed: PermissionRequirements,
        outcome: CheckOutcome,
    ) -> PermissionCheckResult {
        PermissionCheckResult {
            permission_name: self.name.into(),
            display_name: self.display.into(),
            outcome,
            blocks_config_verification: match self.required {
                Upload => true,
                Album => needed.album,
                VerifyOriginal => needed.verify_original,
                Sync => needed.sync,
            },
        }
    }

    fn interpret(
        &self,
        reply: Result<AccessResponse, AccessFailure>,
        target: AccessTarget<'_>,
    ) -> Result<CheckOutcome, Cancelled> {
        let operation = self.operation;
        use CheckState::{Failed, Passed, Warning};
        let reply = match reply {
            Err(AccessFailure::Cancelled) => return Err(Cancelled),
            Err(AccessFailure::Failed(detail)) => {
                return Ok(outcome(
                    Failed,
                    format!(
                        "{operation} check failed: {}",
                        display_detail(&detail, target)
                    ),
                ));
            }
            Ok(reply) => reply,
        };
        Ok(match reply.status {
            accepted if self.allowed.contains(&accepted) => {
                outcome(Passed, format!("{operation} is permitted."))
            }
            401 => outcome(Failed, "Immich rejected the API key."),
            403 => outcome(
                Failed,
                format!("{operation} is not permitted for this API key."),
            ),
            404 | 405 if self.first == EmptyAssetUpload => outcome(
                Failed,
                format!(
                    "{operation} could not be verified because the expected endpoint was not available."
                ),
            ),
            404 | 405 => outcome(
                Warning,
                format!(
                    "{operation} could not be verified because the current Immich endpoint shape did not match the probe."
                ),
            ),
            status => outcome(
                Failed,
                format!(
                    "{operation} check failed with HTTP {status}: {}",
                    body_message(display_detail(&reply.body, target))
                ),
            ),
        })
    }

    async fn check(
        &self,
        target: AccessTarget<'_>,
        transport: &mut impl AccessTransport,
    ) -> Result<CheckOutcome, Cancelled> {
        let mut result = self.interpret(transport.send(target, self.first).await, target)?;
        if self.first == PutAlbumAssets {
            for alternative in [PostAlbumAssets, PutAlbumsAssets, PostAlbumsAssets] {
                if result.state != CheckState::Warning {
                    break;
                }
                result = self.interpret(transport.send(target, alternative).await, target)?;
            }
        }
        Ok(result)
    }
}

fn summary(rows: &[PermissionCheckResult], needed: PermissionRequirements) -> CheckOutcome {
    let extended = needed.album || needed.sync;
    let cleanup = needed.verify_original && !needed.sync;
    if rows
        .iter()
        .any(|p| p.blocks_config_verification && p.outcome.state == CheckState::Failed)
    {
        return outcome(
            CheckState::Failed,
            if cleanup {
                "A required permission is missing for uploads with local cleanup."
            } else if extended {
                "A permission required for uploads or album placement is missing."
            } else {
                "A permission required for uploads is missing."
            },
        );
    }
    if rows.iter().all(|p| p.outcome.state == CheckState::Passed) {
        return outcome(
            CheckState::Passed,
            if cleanup {
                "All required permissions for uploads with local cleanup are available."
            } else if extended {
                "All required Immich permissions for uploads and album placement are available."
            } else {
                "All required Immich permissions for uploads are available."
            },
        );
    }
    if cleanup {
        return outcome(
            CheckState::Warning,
            if rows
                .iter()
                .any(|p| p.blocks_config_verification && p.outcome.state != CheckState::Passed)
            {
                "Immich could not verify every required permission for uploads with local cleanup."
            } else {
                "Some optional permissions are missing or could not be verified."
            },
        );
    }
    outcome(
        if extended {
            CheckState::Warning
        } else {
            CheckState::Passed
        },
        "Album-related permissions are optional until a source uses an album name.",
    )
}

/// Verify connection and key, then issue every permission probe in shipping order.
/// Optional rights are observed even when the current settings do not require them.
pub async fn check_access(
    target: AccessTarget<'_>,
    requirements: PermissionRequirements,
    transport: &mut impl AccessTransport,
) -> Result<AccessCheckResult, Cancelled> {
    let connection = check_connection(target, transport).await?;
    if let Some(failure) = connection.failure_result(requirements) {
        return Ok(failure);
    }
    let mut rows = Vec::with_capacity(PERMISSIONS.len());
    for permission in &PERMISSIONS {
        let result = permission.check(target, transport).await?;
        rows.push(permission.row(requirements, result));
    }
    Ok(AccessCheckResult {
        url: connection.url().clone(),
        api_key: connection.api_key().clone(),
        permissions_summary: summary(&rows, requirements),
        permission_results: rows,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reflected_credentials_and_long_http_diagnostics_are_bounded() {
        let target = AccessTarget::new("https://example.invalid/api", "synthetic-api-key", false);
        let permission = &PERMISSIONS[1];
        for reply in [
            Err(AccessFailure::Failed(
                "response contained synthetic-api-key".into(),
            )),
            Ok(AccessResponse {
                status: 502,
                body: "response contained synthetic-api-key".into(),
            }),
        ] {
            let observed = permission.interpret(reply, target).unwrap();
            assert_eq!(observed.state, CheckState::Failed);
            assert!(
                observed
                    .message
                    .ends_with("Diagnostic text containing the API key was withheld.")
            );
        }
        let prefix = "a".repeat(255);
        let observed = permission
            .interpret(
                Ok(AccessResponse {
                    status: 500,
                    body: format!("\u{feff}{prefix}😀truncated"),
                }),
                target,
            )
            .unwrap();
        assert_eq!(
            observed.message,
            format!("Read albums check failed with HTTP 500: {prefix}\u{fffd}")
        );
    }
}
