//! Native HTTP for settings checks and Immich transfers.
#![deny(unsafe_code)]

mod access_body;
mod content_coding;
#[cfg(target_os = "linux")]
mod digest_proxy;
mod local_time;
mod plaintext_proxy;
#[cfg(feature = "realtime")]
pub mod realtime;
pub mod releases;
mod server_url;
#[cfg(feature = "realtime")]
pub mod transport;
#[cfg(not(feature = "realtime"))]
mod transport;
#[cfg(any(windows, test))]
mod windows_proxy;
#[cfg(windows)]
mod windows_settings;

pub use local_time::local_time_of_day;
pub use transport::{AccessHttp, RemoteAsset, UploadInfo};

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Error {
    Origin,
    TlsProvider,
    Transport,
    DownloadDestination(std::io::ErrorKind),
    Status(u16),
    Protocol,
    Limit,
    Timeout,
    #[cfg(any(windows, test))]
    SystemProxy,
    #[cfg(any(windows, test))]
    AutomaticProxy,
    Disconnected,
    NamespaceRejected,
    PeerClosed,
}

impl std::fmt::Display for Error {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            #[cfg(any(windows, test))]
            Self::AutomaticProxy => f.write_str("Windows selected an automatic proxy script. Set HTTP_PROXY or HTTPS_PROXY for this application to the approved proxy address and NO_PROXY for any direct destinations."),
            #[cfg(any(windows, test))]
            Self::SystemProxy => f.write_str("Windows could not determine the current proxy route. Check the network connection or configure HTTP_PROXY or HTTPS_PROXY for this application."),
            Self::Status(status) => write!(f, "Immich returned HTTP {status}"),
            Self::Origin => f.write_str("Invalid Immich server or proxy URL"),
            Self::TlsProvider => f.write_str("The TLS provider could not be initialized"),
            Self::Timeout => f.write_str("The Immich request timed out"),
            Self::Limit => f.write_str("The Immich response exceeded its size limit"),
            Self::Protocol => f.write_str("Invalid or incomplete Immich response"),
            Self::DownloadDestination(kind) => write!(f, "Local I/O failed while processing the downloaded original: {kind}"),
            _ => f.write_str("The connection to Immich failed"),
        }
    }
}

/// A checked download keeps the caller's destination diagnostic separate from
/// the HTTP status, response limits and transport deadlines.
#[derive(Debug)]
pub enum DownloadError {
    Request(Error),
    Destination(std::io::Error),
}

impl From<Error> for DownloadError {
    fn from(error: Error) -> Self {
        Self::Request(error)
    }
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
        let endpoint = server_url::ServerUrl::parse(target.server_api_url())?;
        let api = &endpoint.url;
        let read = |name: &str| std::env::var(name).ok();
        #[cfg(windows)]
        let selected = match transport::SelectedProxy::windows(api, read) {
            Some(selected) => selected,
            None => windows_proxy::current_user(api)?,
        };
        #[cfg(target_os = "linux")]
        let selected = transport::SelectedProxy::unix(api, read);
        AccessHttp::for_endpoint(target, product_version, endpoint, None, selected.route())
    }
}

#[cfg(all(feature = "realtime", windows))]
pub use windows_proxy::current_user as current_user_proxy;
