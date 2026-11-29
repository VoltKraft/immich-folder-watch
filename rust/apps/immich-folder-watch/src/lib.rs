//! Configuration checks shared by the product's desktop hosts.
#![forbid(unsafe_code)]

pub mod settings_session;
pub mod storage_session;

use ifw_immich::access::{
    AccessCheckResult, PermissionRequirements,
    connection::{
        AccessTarget, Cancelled, ConnectionCheck, ConnectionStep, GetTransport, check_connection,
    },
};
use ifw_persistence::config_yaml::{LocalConfigError, RuntimeConfig, UnresolvedServerUri};
use std::path::Path;

/// An apply attempt that stopped before a connection result was available.
#[derive(Debug)]
pub enum ApplyCheckError<'a> {
    LocalSettings(Vec<LocalConfigError<'a>>),
    UnresolvedServer(UnresolvedServerUri),
    Cancelled(Cancelled),
    TransportSetup(ifw_http::Error),
}

/// The original immutable draft and its observed connection result are kept together
/// through the subsequent key fallback or permission checks.
pub struct DraftConnection<'a> {
    draft: &'a RuntimeConfig,
    requirements: PermissionRequirements,
    connection: ConnectionCheck<'a>,
}

impl<'a> DraftConnection<'a> {
    pub fn draft(&self) -> &'a RuntimeConfig {
        self.draft
    }

    pub fn connection(&self) -> &ConnectionCheck<'a> {
        &self.connection
    }

    pub fn requirements(&self) -> PermissionRequirements {
        self.requirements
    }

    /// A terminal failure can be shown immediately. Both other steps need further checks.
    pub fn failure_result(&self) -> Option<AccessCheckResult> {
        match self.connection.next() {
            ConnectionStep::UrlFailed => Some(
                self.requirements
                    .url_failure(&self.connection.url().message),
            ),
            ConnectionStep::KeyRejected => Some(self.requirements.api_key_failure(
                &self.connection.url().message,
                &self.connection.api_key().message,
            )),
            ConnectionStep::KeyFallbackRequired | ConnectionStep::PermissionChecksRequired => None,
        }
    }
}

/// Start a fresh connection check on the normalized Save and Apply draft. The host
/// supplies directory existence and the HTTP transport. A local error stops before
/// the first GET. Dropping this future discards its result and stops later checks.
pub async fn check_apply_connection<'a>(
    draft: &'a RuntimeConfig,
    directory_exists: impl FnMut(&Path) -> bool,
    transport: &mut impl GetTransport,
) -> Result<DraftConnection<'a>, ApplyCheckError<'a>> {
    let (requirements, target) = validate_connection(draft, directory_exists)?;
    check_validated_connection(draft, requirements, target, transport).await
}

/// Use the native HTTP adapter and the desktop user's TLS trust and proxy settings.
/// A successful result may still require further key or permission checks.
pub async fn check_apply_connection_http<'a>(
    draft: &'a RuntimeConfig,
    directory_exists: impl FnMut(&Path) -> bool,
    product_version: &str,
) -> Result<DraftConnection<'a>, ApplyCheckError<'a>> {
    let (requirements, target) = validate_connection(draft, directory_exists)?;
    let mut transport = ifw_http::AccessHttp::for_system(target, product_version)
        .map_err(ApplyCheckError::TransportSetup)?;
    check_validated_connection(draft, requirements, target, &mut transport).await
}

fn validate_connection<'a>(
    draft: &'a RuntimeConfig,
    directory_exists: impl FnMut(&Path) -> bool,
) -> Result<(PermissionRequirements, AccessTarget<'a>), ApplyCheckError<'a>> {
    let errors = draft
        .local_errors(directory_exists)
        .map_err(ApplyCheckError::UnresolvedServer)?;
    if !errors.is_empty() {
        return Err(ApplyCheckError::LocalSettings(errors));
    }
    let model = draft.settings();
    let sources = &model.watch.sources;
    let requirements = PermissionRequirements::new(
        sources.iter().any(|s| !s.album_name().is_empty()),
        sources.iter().any(|s| s.sync_mode() == "sync"),
    );
    let target = AccessTarget::new(
        model.immich.server_api_url(),
        model.immich.expose_api_key(),
        model.immich.allow_insecure_http(),
    );
    Ok((requirements, target))
}

async fn check_validated_connection<'a>(
    draft: &'a RuntimeConfig,
    requirements: PermissionRequirements,
    target: AccessTarget<'a>,
    transport: &mut impl GetTransport,
) -> Result<DraftConnection<'a>, ApplyCheckError<'a>> {
    let connection = check_connection(target, transport)
        .await
        .map_err(ApplyCheckError::Cancelled)?;
    Ok(DraftConnection {
        draft,
        requirements,
        connection,
    })
}
