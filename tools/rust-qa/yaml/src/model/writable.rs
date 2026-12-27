//! Borrow the normalized model in the file writer's established key order.
use super::{Config, Immich, Localization, Logging, Retry, Source, Watch};
use serde::{Serialize, Serializer};

#[derive(Serialize)]
pub(crate) struct WritableConfig<'a>(#[serde(with = "FileConfig")] pub &'a Config);

// Serde's remote derives borrow the actual struct fields. Inherited extension
// strings are visited only as each source reaches the bounded output writer.
#[derive(Serialize)]
#[serde(remote = "Config", rename_all = "camelCase")]
struct FileConfig {
    #[serde(with = "FileImmich")]
    immich: Immich,
    localization: Localization,
    #[serde(with = "FileLogging")]
    logging: Logging,
    #[serde(with = "FileRetry")]
    retry: Retry,
    #[serde(with = "FileWatch")]
    watch: Watch,
}

#[derive(Serialize)]
#[serde(remote = "Immich", rename_all = "camelCase")]
struct FileImmich {
    allow_insecure_http: bool,
    api_key: String,
    server_api_url: String,
}

#[derive(Serialize)]
#[serde(remote = "Logging", rename_all = "camelCase")]
struct FileLogging {
    level: String,
    log_directory: String,
    target: String,
}

#[derive(Serialize)]
#[serde(remote = "Retry", rename_all = "camelCase")]
struct FileRetry {
    base_delay_milliseconds: i32,
    max_attempts: i32,
}

#[derive(Serialize)]
#[serde(remote = "Watch", rename_all = "camelCase")]
struct FileWatch {
    batch_interval_seconds: i32,
    file_ready_timeout_seconds: i32,
    max_batch_size: i32,
    #[serde(serialize_with = "write_sources")]
    sources: Vec<Source>,
    transfer_order: String,
}

fn write_sources<S: Serializer>(sources: &[Source], serializer: S) -> Result<S::Ok, S::Error> {
    #[derive(Serialize)]
    struct Ref<'a>(#[serde(with = "FileSource")] &'a Source);

    serializer.collect_seq(sources.iter().map(Ref))
}

#[derive(Serialize)]
#[serde(remote = "Source", rename_all = "camelCase")]
struct FileSource {
    album_name: String,
    delete_after_upload: bool,
    exclude_directories: Vec<String>,
    exclude_file_names: Vec<String>,
    #[serde(serialize_with = "<[String]>::serialize")]
    extensions: std::sync::Arc<[String]>,
    include_subdirectories: bool,
    path: String,
    sync_mode: String,
}
