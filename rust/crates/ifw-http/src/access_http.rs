//! Authenticated settings probes on the reviewed no-redirect HTTP client.
use super::{Error, REQUEST_TIMEOUT, Transport};
use ifw_immich::access::connection::{
    AccessFailure, AccessRequest, AccessResponse, AccessTarget, AccessTransport,
};
use reqwest::{Certificate, Method, Url, header};
use std::time::Duration;

#[path = "upload.rs"]
mod upload;
pub use upload::UploadInfo;
#[path = "albums.rs"]
mod albums;
#[path = "inventory.rs"]
mod inventory;
pub use inventory::RemoteAsset;

pub struct AccessHttp<'a> {
    target: AccessTarget<'a>,
    transport: Transport,
    user_agent: header::HeaderValue,
    worker_agent: header::HeaderValue,
    include_diagnostic_body: bool,
}

impl<'a> AccessHttp<'a> {
    #[cfg(feature = "realtime")]
    pub fn realtime_transport(&self) -> &Transport {
        &self.transport
    }

    /// Check the shipping worker's reachability routes without reading media or changing permissions.
    pub async fn server_reachable(&self) -> bool {
        self.observe_reachability(|_, _| {}).await
    }

    /// Report each completed reachability request in order, even when a later fallback succeeds.
    /// The observer receives only a fixed probe, its HTTP status or a transport error class.
    pub async fn observe_reachability(
        &self,
        mut observe: impl FnMut(AccessRequest, Result<u16, Error>),
    ) -> bool {
        for route in [
            AccessRequest::ServerPing,
            AccessRequest::ServerInfoPing,
            AccessRequest::ServerInfo,
        ] {
            let result = self
                .response(route)
                .await
                .map(|response| response.status().as_u16());
            observe(route, result);
            if matches!(result, Ok(200..=299)) {
                return true;
            }
            // In the shipping monitor a ping deadline cancels this round. Ordinary
            // HTTP and connection failures can still try the next compatibility route.
            if result == Err(Error::Timeout) {
                return false;
            }
        }
        false
    }

    fn product_url(&self, segments: &[&str]) -> Result<Url, Error> {
        if !self.target.expose_api_key().is_ascii()
            || segments.iter().any(|s| {
                s.trim().is_empty()
                    || matches!(*s, "." | "..")
                    || s.bytes()
                        .any(|b| b.is_ascii_control() || matches!(b, b'/' | b'\\'))
            })
        {
            return Err(Error::Protocol);
        }
        let mut url = self.transport.api.clone();
        url.path_segments_mut()
            .map_err(|_| Error::Origin)?
            .pop_if_empty()
            .extend(segments);
        Ok(url)
    }

    #[cfg(any(test, feature = "realtime"))]
    pub(crate) fn with_options(
        target: AccessTarget<'a>,
        product_version: &str,
        roots: Option<Vec<Certificate>>,
        proxy: Option<Url>,
    ) -> Result<Self, Error> {
        let endpoint = crate::server_url::ServerUrl::parse(target.server_api_url())?;
        Self::for_endpoint(target, product_version, endpoint, roots, proxy)
    }

    pub(crate) fn for_endpoint(
        target: AccessTarget<'a>,
        product_version: &str,
        endpoint: crate::server_url::ServerUrl,
        roots: Option<Vec<Certificate>>,
        proxy: Option<Url>,
    ) -> Result<Self, Error> {
        if endpoint.url.query().is_some() || endpoint.url.fragment().is_some() {
            return Err(Error::Origin);
        }
        let transport = Transport::for_endpoint(
            endpoint,
            target.allow_insecure_http(),
            target.expose_api_key(),
            roots,
            proxy,
        )?;
        if !transport
            .api
            .path()
            .trim_end_matches('/')
            .rsplit('/')
            .next()
            .is_some_and(|segment| segment.eq_ignore_ascii_case("api"))
        {
            return Err(Error::Origin);
        }
        let user_agent =
            header::HeaderValue::from_str(&format!("immich-folder-watch-gui/{product_version}"))
                .map_err(|_| Error::Protocol)?;
        Ok(Self {
            target,
            transport,
            user_agent,
            include_diagnostic_body: true,
            worker_agent: header::HeaderValue::from_str(&format!(
                "immich-folder-watch/{product_version}"
            ))
            .map_err(|_| Error::Protocol)?,
        })
    }

    /// Keep server-supplied response text out of user-visible connection reports.
    /// Reading and validating the response still has the same limits and outcomes.
    pub fn without_diagnostic_bodies(mut self) -> Self {
        self.include_diagnostic_body = false;
        self
    }

    /// Construct the same adapter for a host-controlled transport fixture.
    #[cfg(feature = "realtime")]
    pub fn new(
        target: AccessTarget<'a>,
        product_version: &str,
        roots: Option<Vec<Certificate>>,
        proxy: Option<Url>,
    ) -> Result<Self, Error> {
        Self::with_options(target, product_version, roots, proxy)
    }

    async fn response(&self, route: AccessRequest) -> Result<reqwest::Response, Error> {
        let mut url = self.transport.api.clone();
        url.path_segments_mut()
            .map_err(|_| Error::Origin)?
            .pop_if_empty()
            .extend(route.relative_path().split('/'));
        let method = Method::from_bytes(route.method().as_bytes()).map_err(|_| Error::Protocol)?;
        let request = self.transport.request(method, url)?;
        let request = if route == AccessRequest::EmptyAssetUpload {
            // Match the empty MultipartFormDataContent used to validate the key.
            // Only the delimiters are sent. A proxy-auth retry replays this same body.
            let boundary = multipart_boundary()?;
            request
                .header(
                    header::CONTENT_TYPE,
                    format!("multipart/form-data; boundary=\"{boundary}\""),
                )
                .body(format!("--{boundary}\r\n\r\n--{boundary}--\r\n"))
        } else if let Some(json) = route.json_body() {
            request
                .header(header::CONTENT_TYPE, "application/json; charset=utf-8")
                .body(json)
        } else {
            request
        };
        let body_budget = Duration::from_secs(300);
        let request = request
            .header(header::ACCEPT_ENCODING, crate::content_coding::ACCEPT)
            .header(header::USER_AGENT, &self.user_agent)
            .timeout(REQUEST_TIMEOUT + body_budget);
        tokio::time::timeout(
            REQUEST_TIMEOUT,
            self.transport.send_with_body_budget(request, body_budget),
        )
        .await?
    }
}

fn multipart_boundary() -> Result<String, Error> {
    let mut bytes = [0_u8; 16];
    rustls::crypto::ring::default_provider()
        .secure_random
        .fill(&mut bytes)
        .map_err(|_| Error::Protocol)?;
    bytes[6] = (bytes[6] & 0x0f) | 0x40;
    bytes[8] = (bytes[8] & 0x3f) | 0x80;
    let hex = format!("{:032x}", u128::from_be_bytes(bytes));
    Ok(format!(
        "{}-{}-{}-{}-{}",
        &hex[..8],
        &hex[8..12],
        &hex[12..16],
        &hex[16..20],
        &hex[20..]
    ))
}

impl AccessTransport for AccessHttp<'_> {
    async fn send(
        &mut self,
        target: AccessTarget<'_>,
        route: AccessRequest,
    ) -> Result<AccessResponse, AccessFailure> {
        if self.target.server_api_url() != target.server_api_url()
            || self.target.expose_api_key() != target.expose_api_key()
            || self.target.allow_insecure_http() != target.allow_insecure_http()
        {
            return Err(AccessFailure::Failed(
                "The access check configuration changed.".into(),
            ));
        }
        // The shipping HTTP/1 client uses the default ASCII request-header encoding.
        if !target.expose_api_key().is_ascii() {
            return Err(AccessFailure::Failed(
                "Request headers must contain only ASCII characters.".into(),
            ));
        }
        let response = self.response(route).await.map_err(|error| {
            AccessFailure::Failed(
                match error {
                    Error::Timeout => "The Immich request timed out.",
                    _ => "The request to the configured Immich server failed.",
                }
                .into(),
            )
        })?;
        let status = response.status().as_u16();
        let mut body = crate::access_body::read(response).await?;
        if !self.include_diagnostic_body && !body.is_empty() {
            body = "Response details omitted.".into();
        }
        Ok(AccessResponse { status, body })
    }
}

#[cfg(test)]
#[path = "transfer_tests.rs"]
mod transfer_tests;
