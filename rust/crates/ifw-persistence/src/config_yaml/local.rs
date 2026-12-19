//! Local Save and Apply diagnostics on the normalized model.
use super::{ApiKeyError, LoggingError, RuntimeConfig, UnresolvedServerUri, WatchSourceError};
use crate::config_validation::NonPositiveSetting;
use std::{fmt, path::Path};

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ServerUrlError {
    Required,
    InvalidAbsoluteUri,
    Scheme,
    InsecureHttp,
    ExtraComponents,
    ApiPath,
}

impl fmt::Display for ServerUrlError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(match self {
            Self::Required => "immich.serverApiUrl is required.",
            Self::InvalidAbsoluteUri => "immich.serverApiUrl must be a valid absolute URL.",
            Self::Scheme => "immich.serverApiUrl must use HTTPS (or explicitly permitted HTTP).",
            Self::InsecureHttp => "immich.serverApiUrl must use HTTPS. To explicitly accept unencrypted API keys and media, set immich.allowInsecureHttp: true in config.yaml.",
            Self::ExtraComponents => "immich.serverApiUrl must not contain user credentials, a query, or a fragment.",
            Self::ApiPath => "immich.serverApiUrl must include '/api' at the end of the path.",
        })
    }
}

#[derive(Debug, Eq, PartialEq)]
pub enum LocalConfigError<'a> {
    Server(ServerUrlError),
    ApiKey(ApiKeyError),
    Source(WatchSourceError<'a>),
    Scheduling(NonPositiveSetting),
    Logging(LoggingError),
}

impl fmt::Display for LocalConfigError<'_> {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Server(error) => error.fmt(f),
            Self::ApiKey(error) => error.fmt(f),
            Self::Source(error) => error.fmt(f),
            Self::Scheduling(error) => error.fmt(f),
            Self::Logging(error) => error.fmt(f),
        }
    }
}

impl RuntimeConfig {
    /// Check the normalized server URL without resolving it or constructing a request.
    pub fn server_url_error(&self) -> Result<Option<ServerUrlError>, UnresolvedServerUri> {
        let server = &self.settings.immich;
        super::server_uri::diagnose(server.server_api_url(), server.allow_insecure_http())
    }

    /// Evaluate local settings in the same order as Save and Apply. An unresolved
    /// URI stops validation before any directory is probed.
    pub fn local_errors(
        &self,
        directory_exists: impl FnMut(&Path) -> bool,
    ) -> Result<Vec<LocalConfigError<'_>>, UnresolvedServerUri> {
        let server_error = self.server_url_error()?;
        let mut errors = Vec::new();
        errors.extend(server_error.map(LocalConfigError::Server));
        errors.extend(self.api_key_error().map(LocalConfigError::ApiKey));
        errors.extend(
            self.watch_source_errors(directory_exists)
                .into_iter()
                .map(LocalConfigError::Source),
        );
        errors.extend(
            self.settings()
                .scheduling_errors()
                .map(LocalConfigError::Scheduling),
        );
        errors.extend(self.logging_errors().map(LocalConfigError::Logging));
        Ok(errors)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::config_yaml::{LegacyTextProfile, decode_with_profile};

    fn runtime(document: &[u8]) -> RuntimeConfig {
        decode_with_profile(document, LegacyTextProfile::IcuUnicode15_1)
            .unwrap()
            .into_editable()
            .unwrap()
            .runtime_settings(&std::env::temp_dir())
            .unwrap()
    }

    #[test]
    fn orders_all_field_groups_and_each_source_on_the_same_draft() {
        let config = runtime(b"immich: {serverApiUrl: 'http://user@example.invalid/api'}\nwatch: {sources: [{path: missing}], maxBatchSize: -1}\nretry: {maxAttempts: 0}\nlogging: {level: '  '}");
        let path = &config.settings().watch.sources[0].path;
        assert_eq!(
            config.local_errors(|_| false).unwrap(),
            [
                LocalConfigError::Server(ServerUrlError::InsecureHttp),
                LocalConfigError::ApiKey(ApiKeyError::Required),
                LocalConfigError::Source(WatchSourceError::MissingDirectory { index: 0, path }),
                LocalConfigError::Source(WatchSourceError::NoExtensions(0)),
                LocalConfigError::Scheduling(NonPositiveSetting::MaxBatchSize),
                LocalConfigError::Scheduling(NonPositiveSetting::MaxAttempts),
                LocalConfigError::Logging(LoggingError::MissingLevel),
            ]
        );
    }

    #[test]
    fn indeterminate_uri_stops_before_visiting_the_configured_source() {
        let config = runtime(b"immich: {serverApiUrl: 'https://[fe80::1/64]/api'}\nwatch: {sources: [{path: media}]}");
        assert_eq!(
            config.local_errors(|_| panic!("directory probe before resolving the URI")),
            Err(UnresolvedServerUri)
        );
    }
}
