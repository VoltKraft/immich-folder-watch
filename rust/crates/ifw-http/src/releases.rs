//! Read only the project's stable public release metadata, without Immich credentials.
use crate::{
    Error,
    transport::{SelectedProxy, http_client},
};
use reqwest::{Url, header};
use serde_json::Value;
use std::time::Duration;

const METADATA: &str = "https://api.github.com/repos/VoltKraft/immich-folder-watch/releases/latest";
const TAGS: &str = "https://github.com/VoltKraft/immich-folder-watch/releases/tag/";
const MAX_BYTES: usize = 1024 * 1024;

pub struct Release {
    pub version: String,
    pub url: String,
    pub newer: bool,
}

fn version(tag: &str) -> Option<[u32; 3]> {
    let mut numbers = tag.split('.');
    let mut result = [0; 3];
    for slot in &mut result {
        let part = numbers.next()?;
        if part.is_empty()
            || !part.bytes().all(|b| b.is_ascii_digit())
            || part.len() > 1 && part.starts_with('0')
        {
            return None;
        }
        *slot = u32::try_from(part.parse::<i32>().ok()?).ok()?;
    }
    numbers.next().is_none().then_some(result)
}

fn decode(data: &[u8], current: &str) -> Result<Release, Error> {
    let object: Value = serde_json::from_slice(data).map_err(|_| Error::Protocol)?;
    let tag = object["tag_name"].as_str().ok_or(Error::Protocol)?;
    let name = tag.strip_prefix('v').ok_or(Error::Protocol)?;
    let selected = version(name).ok_or(Error::Protocol)?;
    let url = format!("{TAGS}{tag}");
    if object["draft"] != false
        || object["prerelease"] != false
        || object["html_url"].as_str() != Some(&url)
    {
        return Err(Error::Protocol);
    }
    Ok(Release {
        version: name.into(),
        url,
        newer: selected > version(current).ok_or(Error::Protocol)?,
    })
}

pub async fn latest(current: &str, shipping_baseline: &str) -> Result<Release, Error> {
    crate::install_tls_provider()?;
    let api = Url::parse(METADATA).map_err(|_| Error::Origin)?;
    let read = |key: &str| std::env::var(key).ok();
    #[cfg(target_os = "linux")]
    let route = SelectedProxy::unix(&api, read);
    #[cfg(windows)]
    let route = match SelectedProxy::windows(&api, read) {
        Some(route) => route,
        None => crate::windows_proxy::current_user(&api)?,
    };
    let mut builder = http_client(false, None).timeout(Duration::from_secs(5));
    if let Some(proxy) = route.route() {
        builder = builder.proxy(reqwest::Proxy::https(proxy).map_err(|_| Error::Origin)?);
    }
    let mut response = builder
        .build()?
        .get(api)
        .header(header::USER_AGENT, format!("ImmichFolderWatch/{current}"))
        .header(header::ACCEPT, "application/vnd.github+json")
        .send()
        .await?;
    if !response.status().is_success() {
        return Err(Error::Status(response.status().as_u16()));
    }
    let mut data = Vec::new();
    while let Some(chunk) = response.chunk().await? {
        if chunk.len() > MAX_BYTES - data.len() {
            return Err(Error::Limit);
        }
        data.extend_from_slice(&chunk);
    }
    decode(&data, shipping_baseline)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn a_stable_release_is_newer_only_after_the_prototype_baseline() {
        for (name, newer) in [("2.9.2", false), ("3.0.4", false), ("3.0.5", true)] {
            let tag = format!("v{name}");
            let bytes = serde_json::to_vec(&serde_json::json!({
                "tag_name": tag, "draft": false, "prerelease": false, "html_url": format!("{TAGS}{tag}")
            })).unwrap();
            let release = decode(&bytes, "3.0.4").unwrap();
            assert_eq!(release.version, name);
            assert_eq!(release.newer, newer);
        }
    }

    #[test]
    fn only_an_exact_stable_project_tag_can_open_a_browser() {
        let mut doc = serde_json::json!({"tag_name":"v10.0.1","draft":false,"prerelease":false,"html_url":format!("{TAGS}v10.0.1")});
        let parse = |doc: &Value| decode(doc.to_string().as_bytes(), "9.10.0");
        assert!(parse(&doc).unwrap().newer);
        doc["prerelease"] = true.into();
        assert!(parse(&doc).is_err());
        doc["prerelease"] = false.into();
        doc["html_url"] = "https://example.invalid/v10.0.1".into();
        assert!(parse(&doc).is_err());
        assert!(version("1.01.1").is_none());
        assert!(version("1.0.0-rc1").is_none());
    }
}
