//! Read-only reachability and the first API-key check for a single configuration.

use super::{CheckOutcome, CheckState};
use std::{fmt, future::Future};

/// The caller's normalized server, key and explicit HTTP policy for this check.
#[derive(Clone, Copy)]
pub struct AccessTarget<'a> {
    server_api_url: &'a str,
    api_key: &'a str,
    allow_insecure_http: bool,
}

impl<'a> AccessTarget<'a> {
    pub fn new(server_api_url: &'a str, api_key: &'a str, allow_insecure_http: bool) -> Self {
        Self {
            server_api_url,
            api_key,
            allow_insecure_http,
        }
    }

    pub fn server_api_url(self) -> &'a str {
        self.server_api_url
    }

    pub fn expose_api_key(self) -> &'a str {
        self.api_key
    }

    pub fn allow_insecure_http(self) -> bool {
        self.allow_insecure_http
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum GetRoute {
    ServerPing,
    ServerInfoPing,
    ServerInfo,
    Albums,
}

impl GetRoute {
    pub fn relative_path(self) -> &'static str {
        match self {
            Self::ServerPing => "server/ping",
            Self::ServerInfoPing => "server-info/ping",
            Self::ServerInfo => "server-info",
            Self::Albums => "albums",
        }
    }
}

/// The transport decodes at most the first 64 KiB of the response using the
/// declared charset, defaulting to UTF-8. It releases the response after reading.
pub struct GetResponse {
    pub status: u16,
    pub body: String,
}

pub enum GetFailure {
    /// The caller requested cancellation of this check.
    Cancelled,
    /// A transport failure or timeout with a displayable, credential-free detail.
    Failed(String),
}

/// Issues each GET beneath the supplied API base with the supplied key and no
/// redirects. The adapter must enforce the target's explicit plaintext opt-in,
/// bound response reads and timeouts, and distinguish caller cancellation.
pub trait GetTransport {
    fn get(
        &mut self,
        target: AccessTarget<'_>,
        route: GetRoute,
    ) -> impl Future<Output = Result<GetResponse, GetFailure>> + Send;
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Cancelled;

impl fmt::Display for Cancelled {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str("The access check was cancelled.")
    }
}

impl std::error::Error for Cancelled {}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ConnectionStep {
    UrlFailed,
    KeyRejected,
    /// The album GET could not establish whether the key is accepted.
    KeyFallbackRequired,
    /// The key was accepted. Individual permissions still need to be checked.
    PermissionChecksRequired,
}

/// Observations apply only to the borrowed configuration used for these GETs.
pub struct ConnectionCheck<'a> {
    target: AccessTarget<'a>,
    url: CheckOutcome,
    api_key: CheckOutcome,
    next: ConnectionStep,
}

impl<'a> ConnectionCheck<'a> {
    pub fn target(&self) -> AccessTarget<'a> {
        self.target
    }

    pub fn url(&self) -> &CheckOutcome {
        &self.url
    }

    pub fn api_key(&self) -> &CheckOutcome {
        &self.api_key
    }

    pub fn next(&self) -> ConnectionStep {
        self.next
    }
}

fn outcome(state: CheckState, message: impl Into<String>) -> CheckOutcome {
    CheckOutcome {
        state,
        message: message.into(),
    }
}

fn url_failed(target: AccessTarget<'_>, message: String) -> ConnectionCheck<'_> {
    ConnectionCheck {
        target,
        url: outcome(CheckState::Failed, message),
        api_key: outcome(
            CheckState::NotChecked,
            "Not checked because the URL could not be verified.",
        ),
        next: ConnectionStep::UrlFailed,
    }
}

/// Keep the shipping 256 UTF-16 code-unit prefix. If the cut divides a pair,
/// use U+FFFD for the unpaired surrogate in the UTF-8 diagnostic.
fn body_message(value: &str) -> String {
    let value = value.trim_start_matches('\u{feff}');
    if value.trim().is_empty() {
        return "No response body was returned.".to_owned();
    }
    let mut prefix = String::new();
    let mut remaining = 256;
    for scalar in value.chars() {
        if remaining == 0 {
            break;
        }
        if scalar.len_utf16() > remaining {
            prefix.push(char::REPLACEMENT_CHARACTER);
            break;
        }
        prefix.push(scalar);
        remaining -= scalar.len_utf16();
    }
    prefix
}

fn display_detail<'a>(detail: &'a str, target: AccessTarget<'_>) -> &'a str {
    let key = target.expose_api_key();
    if !key.is_empty() && detail.contains(key) {
        "Diagnostic text containing the API key was withheld."
    } else {
        detail
    }
}

/// Check the shipping ping endpoints in order and, once reachable, GET albums
/// to check the key. The return value distinguishes terminal failures from
/// both continuations. Further checks use the same configuration as the result.
pub async fn check_connection<'a>(
    target: AccessTarget<'a>,
    transport: &mut impl GetTransport,
) -> Result<ConnectionCheck<'a>, Cancelled> {
    let mut last_failure = String::new();
    for route in [
        GetRoute::ServerPing,
        GetRoute::ServerInfoPing,
        GetRoute::ServerInfo,
    ] {
        let path = route.relative_path();
        match transport.get(target, route).await {
            Err(GetFailure::Cancelled) => return Err(Cancelled),
            Err(GetFailure::Failed(detail)) => {
                last_failure = format!(
                    "URL check failed for '{path}': {}",
                    display_detail(&detail, target)
                );
            }
            Ok(GetResponse { status: 404, .. }) => {
                last_failure = format!("Endpoint '{path}' was not found.");
            }
            Ok(GetResponse {
                status: 200 | 401 | 403,
                ..
            }) => {
                let url = outcome(
                    CheckState::Passed,
                    format!("Immich URL reached successfully via '{path}'."),
                );
                return check_key(target, transport, url).await;
            }
            Ok(response) => {
                let detail = body_message(display_detail(&response.body, target));
                return Ok(url_failed(
                    target,
                    format!(
                        "URL check failed on '{path}' with HTTP {}: {detail}",
                        response.status
                    ),
                ));
            }
        }
    }
    Ok(url_failed(
        target,
        format!("URL check failed. {last_failure}"),
    ))
}

async fn check_key<'a>(
    target: AccessTarget<'a>,
    transport: &mut impl GetTransport,
    url: CheckOutcome,
) -> Result<ConnectionCheck<'a>, Cancelled> {
    let (api_key, next) = match transport.get(target, GetRoute::Albums).await {
        Err(GetFailure::Cancelled) => return Err(Cancelled),
        Ok(GetResponse {
            status: 200 | 204 | 403,
            ..
        }) => (
            outcome(CheckState::Passed, "API key accepted by Immich."),
            ConnectionStep::PermissionChecksRequired,
        ),
        Ok(GetResponse { status: 401, .. }) => (
            outcome(CheckState::Failed, "Immich rejected the API key."),
            ConnectionStep::KeyRejected,
        ),
        _ => (
            outcome(CheckState::Checking, ""),
            ConnectionStep::KeyFallbackRequired,
        ),
    };
    Ok(ConnectionCheck {
        target,
        url,
        api_key,
        next,
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::{
        collections::VecDeque,
        pin::pin,
        task::{Context, Poll, Waker},
    };

    fn target() -> AccessTarget<'static> {
        AccessTarget::new(
            "https://example.invalid/prefix/api",
            "synthetic-check-key",
            false,
        )
    }

    struct Script {
        expected: AccessTarget<'static>,
        responses: VecDeque<Result<GetResponse, GetFailure>>,
        visited: Vec<GetRoute>,
    }

    impl GetTransport for Script {
        async fn get(
            &mut self,
            target: AccessTarget<'_>,
            route: GetRoute,
        ) -> Result<GetResponse, GetFailure> {
            assert!(std::ptr::eq(
                target.server_api_url(),
                self.expected.server_api_url()
            ));
            assert!(std::ptr::eq(
                target.expose_api_key(),
                self.expected.expose_api_key()
            ));
            assert_eq!(
                target.allow_insecure_http(),
                self.expected.allow_insecure_http()
            );
            self.visited.push(route);
            self.responses.pop_front().expect("unexpected request")
        }
    }

    fn reply(status: u16, body: &str) -> Result<GetResponse, GetFailure> {
        Ok(GetResponse {
            status,
            body: body.into(),
        })
    }

    fn run(
        target: AccessTarget<'static>,
        responses: impl IntoIterator<Item = Result<GetResponse, GetFailure>>,
        routes: &[GetRoute],
    ) -> Result<ConnectionCheck<'static>, Cancelled> {
        let mut script = Script {
            expected: target,
            responses: responses.into_iter().collect(),
            visited: vec![],
        };
        let value = {
            let mut check = pin!(check_connection(target, &mut script));
            let Poll::Ready(value) = check.as_mut().poll(&mut Context::from_waker(Waker::noop()))
            else {
                panic!("the fixture responses are immediately ready");
            };
            value
        };
        assert!(script.responses.is_empty());
        assert_eq!(script.visited, routes);
        if let Ok(checked) = &value {
            assert!(std::ptr::eq(
                checked.target().server_api_url(),
                target.server_api_url()
            ));
            assert!(std::ptr::eq(
                checked.target().expose_api_key(),
                target.expose_api_key()
            ));
            assert_eq!(
                checked.target().allow_insecure_http(),
                target.allow_insecure_http()
            );
        }
        value
    }

    #[test]
    fn probes_only_the_fixed_get_routes_and_takes_the_last_failure() {
        use GetRoute::*;
        assert_eq!(
            [ServerPing, ServerInfoPing, ServerInfo, Albums].map(GetRoute::relative_path),
            ["server/ping", "server-info/ping", "server-info", "albums"]
        );
        let result = run(
            target(),
            [
                reply(404, "first"),
                Err(GetFailure::Failed("intermediate".into())),
                reply(404, "last"),
            ],
            &[ServerPing, ServerInfoPing, ServerInfo],
        )
        .unwrap();
        assert_eq!(result.next(), ConnectionStep::UrlFailed);
        assert_eq!(
            result.url(),
            &outcome(
                CheckState::Failed,
                "URL check failed. Endpoint 'server-info' was not found."
            )
        );
        assert_eq!(
            result.api_key(),
            &outcome(
                CheckState::NotChecked,
                "Not checked because the URL could not be verified."
            )
        );
        let result = run(
            target(),
            [
                reply(404, ""),
                reply(404, ""),
                Err(GetFailure::Failed("timed out".into())),
            ],
            &[ServerPing, ServerInfoPing, ServerInfo],
        )
        .unwrap();
        assert_eq!(
            result.url().message,
            "URL check failed. URL check failed for 'server-info': timed out"
        );
    }

    #[test]
    fn reports_the_successful_ping_and_distinguishes_key_and_permission_continuations() {
        use GetRoute::*;
        for ping in [200, 401, 403] {
            for album in [200, 204, 403] {
                let result = run(
                    target(),
                    [
                        reply(404, ""),
                        Err(GetFailure::Failed("not connected".into())),
                        reply(ping, ""),
                        reply(album, ""),
                    ],
                    &[ServerPing, ServerInfoPing, ServerInfo, Albums],
                )
                .unwrap();
                assert_eq!(
                    result.url(),
                    &outcome(
                        CheckState::Passed,
                        "Immich URL reached successfully via 'server-info'."
                    )
                );
                assert_eq!(
                    result.api_key(),
                    &outcome(CheckState::Passed, "API key accepted by Immich.")
                );
                assert_eq!(result.next(), ConnectionStep::PermissionChecksRequired);
            }
        }
        let configured =
            AccessTarget::new("http://example.invalid/api", "synthetic-http-key", true);
        let rejected = run(
            configured,
            [reply(404, ""), reply(200, ""), reply(401, "ignored")],
            &[ServerPing, ServerInfoPing, Albums],
        )
        .unwrap();
        assert_eq!(
            rejected.url().message,
            "Immich URL reached successfully via 'server-info/ping'."
        );
        assert_eq!(
            rejected.api_key(),
            &outcome(CheckState::Failed, "Immich rejected the API key.")
        );
        assert_eq!(rejected.next(), ConnectionStep::KeyRejected);
        for album in [
            reply(201, ""),
            reply(301, ""),
            reply(404, ""),
            reply(405, ""),
            reply(503, ""),
            Err(GetFailure::Failed("timed out".into())),
        ] {
            let pending = run(target(), [reply(200, ""), album], &[ServerPing, Albums]).unwrap();
            assert_eq!(pending.url().state, CheckState::Passed);
            assert_eq!(pending.api_key(), &outcome(CheckState::Checking, ""));
            assert_eq!(pending.next(), ConnectionStep::KeyFallbackRequired);
        }
    }

    #[test]
    fn ping_http_errors_stop_immediately_with_the_bounded_shipping_message() {
        for status in [201, 204, 301, 400, 405, 429, 500, 503] {
            let result = run(
                target(),
                [reply(status, "\u{feff}\u{feff}  diagnostic\r\n")],
                &[GetRoute::ServerPing],
            )
            .unwrap();
            assert_eq!(
                result.url().message,
                format!("URL check failed on 'server/ping' with HTTP {status}:   diagnostic\r\n")
            );
            assert_eq!(result.next(), ConnectionStep::UrlFailed);
        }
        assert_eq!(
            body_message("\u{feff} \u{85}\r\n"),
            "No response body was returned."
        );
        assert_eq!(body_message(&"a".repeat(257)), "a".repeat(256));
        assert_eq!(
            body_message(&("a".repeat(255) + "😃z")),
            "a".repeat(255) + "\u{fffd}"
        );
        assert_eq!(
            body_message(&("a".repeat(254) + "😃z")),
            "a".repeat(254) + "😃"
        );
        assert_eq!(body_message(&"\0".repeat(65536)), "\0".repeat(256));
    }

    #[test]
    fn caller_cancellation_stops_without_a_diagnostic_or_another_request() {
        use GetRoute::*;
        assert!(matches!(
            run(target(), [Err(GetFailure::Cancelled)], &[ServerPing]),
            Err(Cancelled)
        ));
        assert!(matches!(
            run(
                target(),
                [reply(404, ""), Err(GetFailure::Cancelled)],
                &[ServerPing, ServerInfoPing]
            ),
            Err(Cancelled)
        ));
        assert!(matches!(
            run(
                target(),
                [reply(200, ""), Err(GetFailure::Cancelled)],
                &[ServerPing, Albums]
            ),
            Err(Cancelled)
        ));
    }

    #[test]
    fn server_and_transport_details_cannot_repeat_the_configured_key() {
        let configured = target();
        let reflected = format!("reflected: {}", configured.expose_api_key());
        let result = run(
            configured,
            [reply(500, &reflected)],
            &[GetRoute::ServerPing],
        )
        .unwrap();
        assert!(!result.url().message.contains(configured.expose_api_key()));
        let result = run(
            configured,
            [
                reply(404, ""),
                reply(404, ""),
                Err(GetFailure::Failed(reflected)),
            ],
            &[
                GetRoute::ServerPing,
                GetRoute::ServerInfoPing,
                GetRoute::ServerInfo,
            ],
        )
        .unwrap();
        assert!(!result.url().message.contains(configured.expose_api_key()));
    }
}
