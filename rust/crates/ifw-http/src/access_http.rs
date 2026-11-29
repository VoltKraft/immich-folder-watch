//! Authenticated settings GETs on the reviewed no-redirect HTTP client.
use super::{Error, REQUEST_TIMEOUT, Transport};
use ifw_immich::access::connection::{
    AccessTarget, GetFailure, GetResponse, GetRoute, GetTransport,
};
use reqwest::{Certificate, Method, Url, header};
use std::time::Duration;

pub struct AccessHttp<'a> {
    target: AccessTarget<'a>,
    transport: Transport,
    user_agent: header::HeaderValue,
}

impl<'a> AccessHttp<'a> {
    pub(crate) fn with_options(
        target: AccessTarget<'a>,
        product_version: &str,
        roots: Option<Vec<Certificate>>,
        proxy: Option<Url>,
    ) -> Result<Self, Error> {
        let spelling = target.server_api_url();
        // The WHATWG parser strips tabs and newlines. Refuse these spellings
        // until the request path can preserve their System.Uri escaping.
        if spelling.chars().any(|c| c.is_ascii_control()) {
            return Err(Error::Origin);
        }
        let api = Url::parse(spelling).map_err(|_| Error::Origin)?;
        if api.query().is_some() || api.fragment().is_some() {
            return Err(Error::Origin);
        }
        let transport = Transport::new(
            api,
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
        })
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

    async fn response(&self, route: GetRoute) -> Result<reqwest::Response, Error> {
        let mut url = self.transport.api.clone();
        url.path_segments_mut()
            .map_err(|_| Error::Origin)?
            .pop_if_empty()
            .extend(route.relative_path().split('/'));
        let body_budget = Duration::from_secs(300);
        let request = self
            .transport
            .request(Method::GET, url)?
            .header(header::USER_AGENT, &self.user_agent)
            .timeout(REQUEST_TIMEOUT + body_budget);
        tokio::time::timeout(
            REQUEST_TIMEOUT,
            self.transport.send_with_body_budget(request, body_budget),
        )
        .await?
    }
}

impl GetTransport for AccessHttp<'_> {
    async fn get(
        &mut self,
        target: AccessTarget<'_>,
        route: GetRoute,
    ) -> Result<GetResponse, GetFailure> {
        if self.target.server_api_url() != target.server_api_url()
            || self.target.expose_api_key() != target.expose_api_key()
            || self.target.allow_insecure_http() != target.allow_insecure_http()
        {
            return Err(GetFailure::Failed(
                "The access check configuration changed.".into(),
            ));
        }
        // The shipping HTTP/1 client uses the default ASCII request-header encoding.
        if !target.expose_api_key().is_ascii() {
            return Err(GetFailure::Failed(
                "Request headers must contain only ASCII characters.".into(),
            ));
        }
        let response = self.response(route).await.map_err(|error| {
            GetFailure::Failed(
                match error {
                    Error::Timeout => "The Immich request timed out.",
                    _ => "The request to the configured Immich server failed.",
                }
                .into(),
            )
        })?;
        let status = response.status().as_u16();
        let body = crate::access_body::read(response).await?;
        Ok(GetResponse { status, body })
    }
}
