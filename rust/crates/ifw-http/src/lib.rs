//! Native HTTP for settings checks and Immich transfers.
#![deny(unsafe_code)]

mod access_body;
#[cfg(target_os = "linux")]
mod digest_proxy;
mod plaintext_proxy;
#[cfg(feature = "realtime")]
pub mod transport;
#[cfg(not(feature = "realtime"))]
mod transport;
#[cfg(any(windows, test))]
mod windows_proxy;
#[cfg(windows)]
mod windows_settings;

pub use transport::{AccessHttp, RemoteAsset, UploadInfo};

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Error {
    Origin,
    TlsProvider,
    Transport,
    Status(u16),
    Protocol,
    Limit,
    Timeout,
    #[cfg(any(windows, test))]
    SystemProxy,
    #[cfg(windows)]
    AutomaticProxy,
    Disconnected,
    NamespaceRejected,
    PeerClosed,
}

impl From<tokio::time::error::Elapsed> for Error {
    fn from(_: tokio::time::error::Elapsed) -> Self {
        Self::Timeout
    }
}

/// Install the reviewed ring provider once for this process before constructing
/// a native client. A provider already selected outside this library is reported
/// to the host so its choice cannot silently change the transport.
pub fn install_tls_provider() -> Result<(), Error> {
    static INSTALLED: std::sync::OnceLock<Result<(), Error>> = std::sync::OnceLock::new();
    *INSTALLED.get_or_init(|| {
        rustls::crypto::ring::default_provider()
            .install_default()
            .map_err(|_| Error::TlsProvider)
    })
}

impl<'a> AccessHttp<'a> {
    /// Use the platform TLS roots and proxy selection for one normalized draft.
    pub fn for_system(
        target: ifw_immich::access::connection::AccessTarget<'a>,
        product_version: &str,
    ) -> Result<Self, Error> {
        install_tls_provider()?;
        let api = reqwest::Url::parse(target.server_api_url()).map_err(|_| Error::Origin)?;
        let read = |name: &str| std::env::var(name).ok();
        #[cfg(windows)]
        let selected = match transport::SelectedProxy::windows(&api, read) {
            Some(selected) => selected,
            None => windows_proxy::current_user(&api)?,
        };
        #[cfg(target_os = "linux")]
        let selected = transport::SelectedProxy::unix(&api, read);
        AccessHttp::with_options(target, product_version, None, selected.route())
    }
}

#[cfg(all(feature = "realtime", windows))]
pub use windows_proxy::current_user as current_user_proxy;
