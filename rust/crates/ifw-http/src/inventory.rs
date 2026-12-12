//! Complete asset inventories and bounded original-file transfers.
use super::{AccessHttp, Error, REQUEST_TIMEOUT};
use crate::DownloadError;
use ifw_legacy::timestamp::{RepairTimestamp, UtcTicks};
use reqwest::{Method, StatusCode, header};
use serde_json::{Value, json};
use std::collections::HashSet;
use std::io::Write;
use std::path::Path;
use std::time::Duration;

const MAX_ASSETS: usize = 125_000;
const MAX_PAGES: u32 = 500;
const MAX_SEARCH_BYTES: usize = 128 * 1024 * 1024;
const MAX_ORIGINAL_BYTES: u64 = 100 * 1024 * 1024 * 1024;
const DOWNLOAD_TIMEOUT: Duration = Duration::from_secs(6 * 3600);

/// Metadata from a complete Immich search. The caller validates the destination
/// filename under its watched-directory policy before reserving a staged download.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct RemoteAsset {
    pub id: String,
    pub filename: String,
    pub modified: Option<UtcTicks>,
    pub created: Option<UtcTicks>,
}

impl AccessHttp<'_> {
    /// Confirm the trash flag for the exact mapped asset. An inaccessible or missing
    /// asset has unknown state and cannot authorize removal of the local copy.
    pub async fn asset_trashed(&self, id: &str) -> Result<bool, Error> {
        let text = self
            .json_request(Method::GET, &["assets", id], None)
            .await?;
        let json: Value = serde_json::from_str(&text).map_err(|_| Error::Protocol)?;
        if json.get("id").and_then(Value::as_str) != Some(id) {
            return Err(Error::Protocol);
        }
        json.get("isTrashed")
            .and_then(Value::as_bool)
            .ok_or(Error::Protocol)
    }

    /// Fetch every page for one exact album ID under the configured API base.
    pub async fn album_assets(&self, album_id: &str) -> Result<Vec<RemoteAsset>, Error> {
        if album_id.trim().is_empty() {
            return Err(Error::Protocol);
        }
        self.search_assets(Some(album_id)).await
    }

    /// Fetch every page for assets with no album membership.
    pub async fn unassigned_assets(&self) -> Result<Vec<RemoteAsset>, Error> {
        self.search_assets(None).await
    }

    async fn search_assets(&self, album: Option<&str>) -> Result<Vec<RemoteAsset>, Error> {
        let mut collected = Vec::new();
        let mut ids = HashSet::new();
        let mut total = 0;
        for page in 1..=MAX_PAGES {
            let request = match album {
                Some(id) => json!({"albumIds": [id], "page": page, "size": 250}),
                None => json!({"isNotInAlbum": true, "page": page, "size": 250}),
            };
            let text = self
                .json_request(Method::POST, &["search", "metadata"], Some(&request))
                .await?;
            total += text.len();
            if total > MAX_SEARCH_BYTES {
                return Err(Error::Limit);
            }
            let json: Value = serde_json::from_str(&text).map_err(|_| Error::Protocol)?;
            let (rows, continues) = search_page(&json, page)?;
            if rows.len() > MAX_ASSETS - collected.len() {
                return Err(Error::Limit);
            }
            if rows.is_empty() && continues {
                return Err(Error::Protocol);
            }
            for row in rows {
                let asset = remote_asset(row)?;
                // Repeated IDs may signal a shifting collection during pagination.
                // Returning an incomplete inventory can cause incorrect local deletion.
                if !ids.insert(asset.id.clone()) {
                    return Err(Error::Protocol);
                }
                collected.push(asset);
            }
            if !continues {
                return Ok(collected);
            }
        }
        Err(Error::Limit)
    }

    /// Stream into a caller-owned, unpublished writer on the dedicated worker thread.
    /// The caller enforces the free-space reserve on that volume and publishes only
    /// after success. A short response or failure leaves the stage for caller cleanup.
    pub async fn download_asset(
        &self,
        asset_id: &str,
        writer: &mut impl Write,
    ) -> Result<(), Error> {
        self.download_asset_with_length(asset_id, writer, None)
            .await
    }

    /// Reject a different declared size, an oversized chunk or a short EOF when
    /// the caller has the exact size of the local original it needs to verify.
    pub async fn download_asset_with_length(
        &self,
        asset_id: &str,
        writer: &mut impl Write,
        expected: Option<u64>,
    ) -> Result<(), Error> {
        self.download_asset_to(asset_id, writer, expected, |_| Ok(()))
            .await
            .map_err(|error| match error {
                DownloadError::Request(error) => error,
                DownloadError::Destination(error) => Error::DownloadDestination(error.kind()),
            })
    }

    /// Validate the destination after accepting the response headers and before
    /// reading any bytes, including when the original is empty. The writer
    /// applies its local limits to each write and owns the unpublished stage.
    pub async fn download_asset_to<W: Write>(
        &self,
        asset_id: &str,
        writer: &mut W,
        expected: Option<u64>,
        prepare: impl FnOnce(&mut W) -> std::io::Result<()>,
    ) -> Result<(), DownloadError> {
        let limit = expected.unwrap_or(MAX_ORIGINAL_BYTES);
        if limit > MAX_ORIGINAL_BYTES {
            return Err(Error::Limit.into());
        }
        let url = self.product_url(&["assets", asset_id, "original"])?;
        let end = tokio::time::Instant::now() + DOWNLOAD_TIMEOUT;
        let request = self
            .transport
            .request(Method::GET, url)?
            .header(header::ACCEPT_ENCODING, "identity")
            .header(header::USER_AGENT, &self.worker_agent)
            .timeout(DOWNLOAD_TIMEOUT);
        let mut response = tokio::time::timeout(
            REQUEST_TIMEOUT,
            self.transport
                .send_with_body_budget(request, DOWNLOAD_TIMEOUT),
        )
        .await
        .map_err(Error::from)??;
        if response.status() != StatusCode::OK {
            return Err(Error::Status(response.status().as_u16()).into());
        }
        if response.headers().contains_key(header::CONTENT_RANGE)
            || response
                .headers()
                .get_all(header::CONTENT_ENCODING)
                .iter()
                .any(|h| !h.as_bytes().eq_ignore_ascii_case(b"identity"))
        {
            return Err(Error::Protocol.into());
        }
        let declared = response.content_length();
        if declared
            .zip(expected)
            .is_some_and(|(actual, wanted)| actual != wanted)
        {
            return Err(Error::Protocol.into());
        }
        if declared.is_some_and(|n| n > limit) {
            return Err(Error::Limit.into());
        }
        prepare(writer).map_err(DownloadError::Destination)?;
        let mut transferred = 0;
        loop {
            let idle = tokio::time::Instant::now() + Duration::from_secs(60);
            let Some(chunk) = tokio::time::timeout_at(end.min(idle), response.chunk())
                .await
                .map_err(Error::from)?
                .map_err(Error::from)?
            else {
                break;
            };
            if chunk.len() as u64 > limit - transferred {
                return Err(Error::Limit.into());
            }
            writer
                .write_all(&chunk)
                .map_err(DownloadError::Destination)?;
            transferred += chunk.len() as u64;
        }
        if expected.or(declared).is_some_and(|n| n != transferred) {
            return Err(Error::Protocol.into());
        }
        writer.flush().map_err(DownloadError::Destination)
    }
}

fn search_page(json: &Value, page: u32) -> Result<(&[Value], bool), Error> {
    if let Some(rows) = json.as_array() {
        return Ok((rows, false));
    }
    let assets = json.get("assets");
    let container = match assets {
        Some(Value::Object(_)) => assets.ok_or(Error::Protocol)?,
        Some(Value::Array(_)) | None => json,
        _ => return Err(Error::Protocol),
    };
    let rows = assets
        .and_then(Value::as_array)
        .or_else(|| container.get("items")?.as_array())
        .ok_or(Error::Protocol)?;
    let next = |marker: &Value| -> Option<u64> {
        let s = marker.as_str()?;
        if s.is_empty() || !s.bytes().all(|b| b.is_ascii_digit()) {
            return None;
        }
        s.parse().ok()
    };
    let mut more = false;
    // Both envelopes are encountered in older deployments. Conflicting progress
    // markers cannot authorize a completed snapshot.
    let enclosing = json.get("nextPage");
    let nested = container.get("nextPage");
    for marker in [enclosing, nested].into_iter().flatten() {
        if marker.is_null() {
            continue;
        }
        if marker.as_u64().or_else(|| next(marker)) != Some(u64::from(page + 1)) {
            return Err(Error::Protocol);
        }
        more = true;
    }
    if enclosing.is_some_and(Value::is_null) && more || nested.is_some_and(Value::is_null) && more {
        return Err(Error::Protocol);
    }
    Ok((rows, more))
}

fn remote_asset(row: &Value) -> Result<RemoteAsset, Error> {
    let text = |k| {
        row.get(k)
            .and_then(Value::as_str)
            .filter(|v| !v.trim().is_empty())
    };
    let id = text("id").ok_or(Error::Protocol)?;
    if id != id.trim() {
        return Err(Error::Protocol);
    }
    // An explicit filename is one leaf. Preserve it for destination validation
    // even if the client's OS would interpret part of it as a directory.
    let filename = if let Some(name) = text("originalFileName") {
        name
    } else if let Some(path) = text("originalPath") {
        original_path_filename(path)
    } else {
        id
    };
    let timestamp = |k| match RepairTimestamp::parse(text(k)?).ok()? {
        RepairTimestamp::Utc(utc) => Some(utc),
        RepairTimestamp::Local(clock) => crate::local_time::to_utc(clock),
    };
    let created = timestamp("fileCreatedAt");
    Ok(RemoteAsset {
        id: id.to_owned(),
        filename: filename.to_owned(),
        created,
        modified: timestamp("fileModifiedAt")
            .or(created)
            .or_else(|| timestamp("createdAt")),
    })
}

fn original_path_filename(path: &str) -> &str {
    if let Some((_, filename)) = path.rsplit_once('/') {
        // Immich's POSIX server path can end in a leaf containing a literal
        // backslash, including when a Windows client receives the inventory.
        return filename;
    }
    let native = Path::new(path);
    if native.is_absolute() {
        // Preserve the shipping Windows fallback for a drive-qualified or UNC
        // path. A relative string without a slash can be a single Linux leaf.
        return native.file_name().and_then(|f| f.to_str()).unwrap_or("");
    }
    path
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn declared_filename_is_preserved_and_only_a_fallback_path_is_split() {
        for name in [r"album\photo.jpg", "album/photo.jpg", "."] {
            let row =
                json!({"id":"a", "originalFileName":name, "originalPath":"uploads/other.jpg"});
            assert_eq!(remote_asset(&row).unwrap().filename, name);
        }
        let row = json!({"id":"a", "originalPath":"uploads/photo.jpg"});
        assert_eq!(remote_asset(&row).unwrap().filename, "photo.jpg");
        let row = json!({"id":"a", "originalPath":"/"});
        assert_eq!(remote_asset(&row).unwrap().filename, "");
    }

    #[test]
    fn fallback_server_path_preserves_the_complete_posix_leaf_on_every_client() {
        for path in [
            r"/library/Roll One\Slide Two.jpg",
            r"Roll One\Slide Two.jpg",
        ] {
            let row = json!({"id":"a", "originalPath":path});
            assert_eq!(
                remote_asset(&row).unwrap().filename,
                r"Roll One\Slide Two.jpg"
            );
        }
        let windows = r"C:\library\photo.jpg";
        assert_eq!(
            original_path_filename(windows),
            if cfg!(windows) { "photo.jpg" } else { windows }
        );
        assert_eq!(original_path_filename("/library/"), "");
    }
}
