//! Configuration checks shared by the product's desktop hosts.
#![forbid(unsafe_code)]

#[cfg(target_os = "linux")]
mod linux_launch_path;
#[cfg(target_os = "linux")]
pub mod linux_legacy;
pub mod settings_session;
pub mod storage_session;
pub mod upload_worker;

use ifw_immich::access::{
    AccessCheckResult, PermissionRequirements,
    connection::{AccessTarget, AccessTransport, Cancelled, ConnectionCheck, check_connection},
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
/// through the subsequent permission checks.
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

    /// A terminal failure can be shown immediately. An accepted key still needs permission checks.
    pub fn failure_result(&self) -> Option<AccessCheckResult> {
        self.connection.failure_result(self.requirements)
    }
}

/// Start a fresh connection check on the normalized Save and Apply draft. The host
/// supplies directory existence and the HTTP transport. A local error stops before
/// the first GET. Dropping this future discards its result and stops later checks.
pub async fn check_apply_connection<'a>(
    draft: &'a RuntimeConfig,
    directory_exists: impl FnMut(&Path) -> bool,
    transport: &mut impl AccessTransport,
) -> Result<DraftConnection<'a>, ApplyCheckError<'a>> {
    let (requirements, target) = validate_connection(draft, directory_exists)?;
    check_validated_connection(draft, requirements, target, transport).await
}

/// Use the native HTTP adapter and the desktop user's TLS trust and proxy settings.
/// A successful result still requires permission checks.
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
    Ok(connection_parameters(draft))
}

fn connection_parameters(draft: &RuntimeConfig) -> (PermissionRequirements, AccessTarget<'_>) {
    let model = draft.settings();
    let sources = &model.watch.sources;
    let requirements = PermissionRequirements::new(
        sources.iter().any(|s| !s.album_name().is_empty()),
        sources.iter().any(|s| s.sync_mode() == "sync"),
    )
    .with_upload_cleanup(
        sources
            .iter()
            .any(|s| s.sync_mode() != "sync" && s.delete_after_upload()),
    );
    let target = AccessTarget::new(
        model.immich.server_api_url(),
        model.immich.expose_api_key(),
        model.immich.allow_insecure_http(),
    );
    (requirements, target)
}

/// Inspect the connection before a folder has been selected. The result carries
/// no authorization to apply or save the draft.
pub async fn inspect_connection_http<'a>(
    draft: &'a RuntimeConfig,
    product_version: &str,
) -> Result<AccessCheckResult, ApplyCheckError<'a>> {
    let errors: Vec<_> = draft
        .server_url_error()
        .map_err(ApplyCheckError::UnresolvedServer)?
        .into_iter()
        .map(LocalConfigError::Server)
        .chain(draft.api_key_error().map(LocalConfigError::ApiKey))
        .collect();
    if !errors.is_empty() {
        return Err(ApplyCheckError::LocalSettings(errors));
    }
    let (requirements, target) = connection_parameters(draft);
    let mut transport = editor_transport(target, product_version)?;
    ifw_immich::access::check_access(target, requirements, &mut transport)
        .await
        .map_err(ApplyCheckError::Cancelled)
}

async fn check_validated_connection<'a>(
    draft: &'a RuntimeConfig,
    requirements: PermissionRequirements,
    target: AccessTarget<'a>,
    transport: &mut impl AccessTransport,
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

/// A complete access report and the immutable normalized draft that was checked.
pub struct DraftAccess<'a> {
    draft: &'a RuntimeConfig,
    result: AccessCheckResult,
}

impl<'a> DraftAccess<'a> {
    pub fn draft(&self) -> &'a RuntimeConfig {
        self.draft
    }

    pub fn result(&self) -> &AccessCheckResult {
        &self.result
    }
}

/// Verify connection, key and all ten access permissions for the current Save and Apply draft.
pub async fn check_apply_access<'a>(
    draft: &'a RuntimeConfig,
    directory_exists: impl FnMut(&Path) -> bool,
    transport: &mut impl AccessTransport,
) -> Result<DraftAccess<'a>, ApplyCheckError<'a>> {
    let (requirements, target) = validate_connection(draft, directory_exists)?;
    check_validated_access(draft, requirements, target, transport).await
}

/// Use a single native HTTP adapter with the desktop user's trust and proxy settings
/// for the complete access check. Local validation precedes transport construction.
pub async fn check_apply_access_http<'a>(
    draft: &'a RuntimeConfig,
    directory_exists: impl FnMut(&Path) -> bool,
    product_version: &str,
) -> Result<DraftAccess<'a>, ApplyCheckError<'a>> {
    let (requirements, target) = validate_connection(draft, directory_exists)?;
    let mut transport = ifw_http::AccessHttp::for_system(target, product_version)
        .map_err(ApplyCheckError::TransportSetup)?;
    check_validated_access(draft, requirements, target, &mut transport).await
}

/// Check the full immutable draft for Apply while keeping response bodies
/// out of the report sent to the desktop.
pub async fn check_editor_apply_access_http<'a>(
    draft: &'a RuntimeConfig,
    directory_exists: impl FnMut(&Path) -> bool,
    product_version: &str,
) -> Result<DraftAccess<'a>, ApplyCheckError<'a>> {
    let (requirements, target) = validate_connection(draft, directory_exists)?;
    let mut transport = editor_transport(target, product_version)?;
    check_validated_access(draft, requirements, target, &mut transport).await
}

/// Report a proxy or TLS setup failure alongside the other access outcomes.
/// A locally invalid draft never starts an access check.
pub async fn editor_apply_report<'a>(
    draft: &'a RuntimeConfig,
    directory_exists: impl FnMut(&Path) -> bool,
    product_version: &str,
) -> Result<AccessCheckResult, ApplyCheckError<'a>> {
    match check_editor_apply_access_http(draft, directory_exists, product_version).await {
        Ok(verified) => Ok(verified.result),
        Err(ApplyCheckError::TransportSetup(error)) => {
            let (requirements, _) = connection_parameters(draft);
            Ok(requirements.unexpected_failure(&error.to_string()))
        }
        Err(error) => Err(error),
    }
}

fn editor_transport<'a>(
    target: AccessTarget<'a>,
    product_version: &str,
) -> Result<ifw_http::AccessHttp<'a>, ApplyCheckError<'a>> {
    Ok(ifw_http::AccessHttp::for_system(target, product_version)
        .map_err(ApplyCheckError::TransportSetup)?
        .without_diagnostic_bodies())
}

async fn check_validated_access<'a>(
    draft: &'a RuntimeConfig,
    requirements: PermissionRequirements,
    target: AccessTarget<'a>,
    transport: &mut impl AccessTransport,
) -> Result<DraftAccess<'a>, ApplyCheckError<'a>> {
    let result = ifw_immich::access::check_access(target, requirements, transport)
        .await
        .map_err(ApplyCheckError::Cancelled)?;
    Ok(DraftAccess { draft, result })
}
