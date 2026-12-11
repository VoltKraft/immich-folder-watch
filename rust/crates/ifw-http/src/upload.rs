//! Multipart uploads from an already authorized media handle.
use super::{AccessHttp, Error, REQUEST_TIMEOUT, multipart_boundary};
use base64::prelude::{BASE64_STANDARD, Engine as _};
use hyper::body::{Body, Bytes, Frame};
use ifw_legacy::timestamp::UtcTicks;
use reqwest::{Method, RequestBuilder, Response, StatusCode, header};
use sha2::{Digest, Sha256};
use std::fmt::Write as _;
use std::io::{self, Read, Seek, SeekFrom};
use std::pin::Pin;
use std::sync::{Arc, Mutex};
use std::task::{Context, Poll};
use std::time::Duration;
use tokio::sync::mpsc;

/// Display spellings and metadata of the caller's held media, captured together.
/// Timestamps are UTC .NET ticks (100 ns since 0001-01-01).
pub struct UploadInfo<'a> {
    pub display_path: &'a str,
    pub filename: &'a str,
    pub length: u64,
    pub created_ticks: u64,
    pub modified_ticks: u64,
}

struct Multipart {
    boundary: String,
    prefix: Bytes,
    suffix: Bytes,
}

impl Multipart {
    fn new(info: &UploadInfo<'_>, legacy: Option<&str>) -> Result<Self, Error> {
        let filename = info.filename;
        if filename.is_empty() || filename.bytes().any(|b| b.is_ascii_control() || b == b'/') {
            return Err(Error::Protocol);
        }
        let quoted = if filename.is_ascii() {
            filename.replace('\\', "\\\\").replace('"', "\\\"")
        } else {
            format!("=?utf-8?B?{}?=", BASE64_STANDARD.encode(filename))
        };
        let mut extended = String::new();
        for b in filename.bytes() {
            if b.is_ascii_alphanumeric() || b"!#$&+-.^_`|~".contains(&b) {
                extended.push(char::from(b));
            } else {
                write!(extended, "%{b:02X}").expect("writing to a String");
            }
        }
        let boundary = multipart_boundary()?;
        let prefix = format!(
            "--{boundary}\r\nContent-Type: application/octet-stream\r\nContent-Disposition: form-data; name=\"assetData\"; filename=\"{quoted}\"; filename*=utf-8''{extended}\r\n\r\n"
        );
        let mut suffix = String::new();
        let mut field = |name: &str, value: &str| {
            write!(suffix, "\r\n--{boundary}\r\nContent-Type: text/plain; charset=utf-8\r\nContent-Disposition: form-data; name=\"{name}\"\r\n\r\n{value}").expect("writing to a String");
        };
        field("filename", filename);
        if let Some(id) = legacy {
            field("deviceAssetId", id);
            field("deviceId", "immich-folder-watch");
        }
        field("fileCreatedAt", &form_time(info.created_ticks)?);
        field("fileModifiedAt", &form_time(info.modified_ticks)?);
        field("isFavorite", "false");
        write!(suffix, "\r\n--{boundary}--\r\n").expect("writing to a String");
        Ok(Self {
            boundary,
            prefix: prefix.into(),
            suffix: suffix.into(),
        })
    }

    fn length(&self, media: u64) -> Result<u64, Error> {
        media
            .checked_add(self.prefix.len() as u64)
            .and_then(|n| n.checked_add(self.suffix.len() as u64))
            .ok_or(Error::Limit)
    }
}

fn form_time(ticks: u64) -> Result<String, Error> {
    let utc = UtcTicks::from_ticks(ticks)
        .map_err(|_| Error::Protocol)?
        .format_sql();
    Ok(format!("{}Z", &utc[..27]))
}

type MediaFrames = mpsc::Receiver<io::Result<Bytes>>;

// Each producer retains the original handle. A proxy is allowed to challenge before
// consuming its first body, so overlapping producer lifetimes must never share a cursor.
fn file_frames<R: Read + Seek + Send + 'static>(
    file: Arc<Mutex<R>>,
    length: u64,
    prefix: Bytes,
    suffix: Bytes,
) -> MediaFrames {
    const BLOCK: usize = 128 * 1024;
    let (tx, rx) = mpsc::channel(1);
    tokio::task::spawn_blocking(move || {
        if !prefix.is_empty() && tx.blocking_send(Ok(prefix)).is_err() {
            return;
        }
        let mut offset = 0;
        while offset < length && !tx.is_closed() {
            let size = (length - offset).min(BLOCK as u64) as usize;
            let read = || -> io::Result<Bytes> {
                let mut file = file
                    .lock()
                    .map_err(|_| io::Error::other("Media handle unavailable"))?;
                file.seek(SeekFrom::Start(offset))?;
                let mut bytes = vec![0; size];
                file.read_exact(&mut bytes)?;
                Ok(Bytes::from(bytes))
            };
            match read() {
                Ok(bytes) => {
                    offset += size as u64;
                    if tx.blocking_send(Ok(bytes)).is_err() {
                        return;
                    }
                }
                Err(error) => {
                    let _ = tx.blocking_send(Err(error));
                    return;
                }
            }
        }
        if !suffix.is_empty() {
            let _ = tx.blocking_send(Ok(suffix));
        }
    });
    rx
}

struct MediaBody(MediaFrames);

impl Body for MediaBody {
    type Data = Bytes;
    type Error = io::Error;

    fn poll_frame(
        mut self: Pin<&mut Self>,
        cx: &mut Context<'_>,
    ) -> Poll<Option<io::Result<Frame<Bytes>>>> {
        self.0
            .poll_recv(cx)
            .map(|frame| frame.map(|bytes| bytes.map(Frame::data)))
    }
}

async fn hash_frames<H: Digest>(mut frames: MediaFrames) -> Result<String, Error> {
    let mut hash = H::new();
    while let Some(bytes) = frames.recv().await {
        hash.update(bytes.map_err(|_| Error::Transport)?);
    }
    Ok(lower_hex(&hash.finalize()))
}

fn lower_hex(bytes: &[u8]) -> String {
    let mut hex = String::with_capacity(bytes.len() * 2);
    for byte in bytes {
        write!(hex, "{byte:02x}").expect("writing to a String");
    }
    hex
}

impl AccessHttp<'_> {
    /// Upload the bytes from one held file. Only the legacy device-ID validation response
    /// triggers a second upload. A successful HTTP response can omit the asset ID.
    pub async fn upload_asset<R: Read + Seek + Send + 'static>(
        &self,
        file: Arc<Mutex<R>>,
        info: UploadInfo<'_>,
    ) -> Result<Option<String>, Error> {
        let mut legacy_id = None;
        loop {
            let parts = Multipart::new(&info, legacy_id.as_deref())?;
            let response = tokio::time::timeout(
                REQUEST_TIMEOUT,
                self.send_upload(&file, info.length, &parts),
            )
            .await??;
            let status = response.status();
            if status.is_success() {
                let body = crate::access_body::metadata(response).await?;
                let json = serde_json::from_str::<serde_json::Value>(&body).ok();
                return Ok(json
                    .as_ref()
                    .and_then(|value| value.get("id")?.as_str())
                    .map(str::to_owned));
            }
            if legacy_id.is_some()
                || !matches!(
                    status,
                    StatusCode::BAD_REQUEST | StatusCode::UNPROCESSABLE_ENTITY
                )
            {
                return Err(Error::Status(status.as_u16()));
            }
            let message = crate::access_body::read(response)
                .await
                .map_err(|_| Error::Transport)?
                .to_ascii_lowercase();
            if !message.contains("deviceassetid") && !message.contains("deviceid") {
                return Err(Error::Status(status.as_u16()));
            }
            let hash = hash_frames::<Sha256>(file_frames(
                file.clone(),
                info.length,
                Bytes::new(),
                Bytes::new(),
            ))
            .await?;
            let input = format!(
                "{}|{}|{}|{}",
                info.display_path,
                info.length,
                info.modified_ticks,
                hash.to_ascii_uppercase()
            );
            legacy_id = Some(lower_hex(&Sha256::digest(input.as_bytes())));
        }
    }

    async fn send_upload<R: Read + Seek + Send + 'static>(
        &self,
        file: &Arc<Mutex<R>>,
        length: u64,
        parts: &Multipart,
    ) -> Result<Response, Error> {
        let url = self.product_url(&["assets"])?;
        let make = || -> Result<RequestBuilder, Error> {
            let frames = file_frames(
                file.clone(),
                length,
                parts.prefix.clone(),
                parts.suffix.clone(),
            );
            Ok(self
                .transport
                .request(Method::POST, url.clone())?
                .header(header::ACCEPT_ENCODING, crate::content_coding::ACCEPT)
                .header(header::USER_AGENT, &self.worker_agent)
                .header(
                    header::CONTENT_TYPE,
                    format!("multipart/form-data; boundary=\"{}\"", parts.boundary),
                )
                .header(header::CONTENT_LENGTH, parts.length(length)?)
                .timeout(REQUEST_TIMEOUT + Duration::from_secs(300))
                .body(reqwest::Body::wrap(MediaBody(frames))))
        };
        let response = match make()?.send().await {
            Err(error) => {
                let Some(proxy) = &self.transport.tls_proxy else {
                    return Err(error.into());
                };
                let Some(authenticated) = proxy.challenged_client(&error, &url)? else {
                    return Err(error.into());
                };
                return Ok(authenticated.execute(make()?.build()?).await?);
            }
            Ok(response) => response,
        };
        let Some(credentials) = &self.transport.plaintext_credentials else {
            return Ok(response);
        };
        if response.status() != StatusCode::PROXY_AUTHENTICATION_REQUIRED {
            return Ok(response);
        }
        let headers = response.headers().clone();
        drop(response);
        #[cfg(target_os = "linux")]
        let authorization = {
            use crate::digest_proxy::{
                Algorithm, DigestRequest, authorization_with_hash, required_entity_hash,
            };
            let entity_hash = match required_entity_hash(&headers) {
                None => None,
                Some(algorithm) => {
                    let frames = file_frames(
                        file.clone(),
                        length,
                        parts.prefix.clone(),
                        parts.suffix.clone(),
                    );
                    Some(match algorithm {
                        Algorithm::Md5 => hash_frames::<md5::Md5>(frames).await?,
                        Algorithm::Sha256 => hash_frames::<Sha256>(frames).await?,
                    })
                }
            };
            let exchange = DigestRequest {
                method: &Method::POST,
                target: url.as_str(),
                entity: &[],
            };
            authorization_with_hash(
                &headers,
                &credentials.url,
                &exchange,
                &credentials.digest,
                entity_hash.as_deref(),
            )?
            .or_else(|| {
                crate::plaintext_proxy::offers_basic(&headers).then(|| credentials.basic.clone())
            })
        };
        #[cfg(windows)]
        let authorization = credentials.challenged(&headers, &Method::POST, url.as_str(), &[])?;
        let authorization = authorization.ok_or(Error::Status(407))?;
        Ok(make()?
            .header(header::PROXY_AUTHORIZATION, authorization)
            .send()
            .await?)
    }
}
