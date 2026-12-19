//! Complete album lookup and membership updates for a confirmed upload.
use super::{AccessHttp, Error, REQUEST_TIMEOUT};
use reqwest::{Method, StatusCode, header};
use serde_json::{Value, json};
use std::time::Duration;

impl AccessHttp<'_> {
    pub(super) async fn json_request(
        &self,
        method: Method,
        path: &[&str],
        payload: Option<&Value>,
    ) -> Result<String, Error> {
        let read_only = method == Method::GET;
        let url = self.product_url(path)?;
        let body_budget = Duration::from_secs(300);
        let mut request = self
            .transport
            .request(method, url)?
            .header(header::ACCEPT_ENCODING, crate::content_coding::ACCEPT)
            .header(header::USER_AGENT, &self.worker_agent)
            .timeout(REQUEST_TIMEOUT + body_budget);
        if let Some(payload) = payload {
            request = request
                .header(header::CONTENT_TYPE, "application/json; charset=utf-8")
                .body(payload.to_string());
        }
        let response = tokio::time::timeout(
            REQUEST_TIMEOUT,
            self.transport.send_with_body_budget(request, body_budget),
        )
        .await??;
        if !response.status().is_success() {
            return Err(Error::Status(response.status().as_u16()));
        }
        if response.status() == StatusCode::NO_CONTENT && read_only && path == ["albums"] {
            return Ok("[]".into());
        }
        if response.status() == StatusCode::PARTIAL_CONTENT
            || response.headers().contains_key(header::CONTENT_RANGE)
            || read_only && response.status() != StatusCode::OK
        {
            return Err(Error::Protocol);
        }
        crate::access_body::metadata(response).await
    }

    /// List (ID, name) pairs from a complete album inventory.
    pub async fn list_albums(&self) -> Result<Vec<(String, String)>, Error> {
        let body = self.json_request(Method::GET, &["albums"], None).await?;
        let json: Value = serde_json::from_str(&body).map_err(|_| Error::Protocol)?;
        let rows = json
            .as_array()
            .or_else(|| {
                if json.get("nextPage").is_some_and(|page| !page.is_null()) {
                    return None;
                }
                json.get("albums").or_else(|| json.get("items"))?.as_array()
            })
            .ok_or(Error::Protocol)?;
        let mut albums = Vec::with_capacity(rows.len());
        let mut seen = std::collections::HashSet::new();
        for row in rows {
            let (id, album_name) = album(row).ok_or(Error::Protocol)?;
            if !seen.insert(id) {
                return Err(Error::Protocol);
            }
            albums.push((id.to_owned(), album_name.to_owned()));
        }
        Ok(albums)
    }

    async fn exact_album(&self, name: &str) -> Result<Option<String>, Error> {
        let mut matching = self
            .list_albums()
            .await?
            .into_iter()
            .filter(|(_, n)| n == name);
        let first = matching.next();
        if matching.next().is_some() {
            return Err(Error::Protocol);
        }
        Ok(first.map(|(id, _)| id))
    }

    /// Return ownership only for a uniquely confirmed album created by this POST.
    /// An existing album or concurrent creator confers no destructive authority.
    pub async fn create_owned_album(&self, name: &str) -> Result<Option<String>, Error> {
        let name = name.trim();
        if name.is_empty() {
            return Err(Error::Protocol);
        }
        let before = self.list_albums().await?;
        if before.iter().any(|(_, n)| n == name) {
            return Ok(None);
        }
        let reply = match self
            .json_request(Method::POST, &["albums"], Some(&json!({"albumName":name})))
            .await
        {
            Err(Error::Status(409)) => return Ok(None),
            reply => reply?,
        };
        let created: Value = serde_json::from_str(&reply).map_err(|_| Error::Protocol)?;
        let (id, returned_name) = album(&created).ok_or(Error::Protocol)?;
        if returned_name != name
            || !safe_album_id(id)
            || before.iter().any(|(old_id, _)| old_id == id)
        {
            return Err(Error::Protocol);
        }
        if self.exact_album(name).await?.as_deref() != Some(id) {
            return Err(Error::Protocol);
        }
        Ok(Some(id.to_owned()))
    }

    /// Resolve one exact album or create it after a complete, unambiguous lookup.
    /// Concurrent creation conflicts trigger one new lookup before returning.
    pub async fn ensure_album(&self, name: &str) -> Result<String, Error> {
        let name = name.trim();
        if name.is_empty() {
            return Err(Error::Protocol);
        }
        if let Some(id) = self.exact_album(name).await? {
            return Ok(id);
        }
        let result = self
            .json_request(Method::POST, &["albums"], Some(&json!({"albumName": name})))
            .await;
        let missing = match result {
            Ok(body) => {
                if let Ok(value) = serde_json::from_str::<Value>(&body)
                    && let Some((id, given)) = album(&value)
                {
                    return if given == name {
                        Ok(id.to_owned())
                    } else {
                        Err(Error::Protocol)
                    };
                }
                Error::Protocol
            }
            Err(Error::Status(409)) => Error::Status(409),
            Err(error) => return Err(error),
        };
        self.exact_album(name).await?.ok_or(missing)
    }

    /// Add a confirmed asset to the selected album ID. Only unavailable routes
    /// trigger fallback to the legacy request shapes supported by the shipping client.
    pub async fn add_asset_to_album(&self, album_id: &str, asset_id: &str) -> Result<(), Error> {
        if asset_id.trim().is_empty() {
            return Err(Error::Protocol);
        }
        let primary = self
            .json_request(
                Method::PUT,
                &["albums", album_id, "assets"],
                Some(&json!({"ids": [asset_id]})),
            )
            .await;
        let original = match primary {
            Ok(body) => return check_assignment(&body, asset_id),
            Err(error @ Error::Status(404 | 405)) => error,
            Err(error) => return Err(error),
        };
        for payload in [
            json!({"albumIds": [album_id], "assetIds": [asset_id]}),
            json!({"albumId": album_id, "ids": [asset_id]}),
        ] {
            for method in [Method::PUT, Method::POST] {
                match self
                    .json_request(method, &["albums", "assets"], Some(&payload))
                    .await
                {
                    Ok(body) => return check_assignment(&body, asset_id),
                    Err(Error::Status(404 | 405)) => {}
                    Err(error) => return Err(error),
                }
            }
        }
        Err(original)
    }

    /// Remove this asset's membership from an album chosen by its exact ID.
    pub async fn remove_asset_from_album(
        &self,
        album_id: &str,
        asset_id: &str,
    ) -> Result<(), Error> {
        if asset_id.trim().is_empty() {
            return Err(Error::Protocol);
        }
        let body = self
            .json_request(
                Method::DELETE,
                &["albums", album_id, "assets"],
                Some(&json!({"ids": [asset_id]})),
            )
            .await?;
        check_membership_result(&body, asset_id, false)
    }

    /// Move one confirmed remote asset to the Immich trash.
    pub async fn trash_asset(&self, asset_id: &str) -> Result<(), Error> {
        if asset_id.trim().is_empty() {
            return Err(Error::Protocol);
        }
        self.json_request(
            Method::DELETE,
            &["assets"],
            Some(&json!({"ids": [asset_id], "force": false})),
        )
        .await?;
        Ok(())
    }

    /// Delete the exact album already authorized by the worker's ownership record.
    pub async fn delete_album(&self, album_id: &str) -> Result<(), Error> {
        if !safe_album_id(album_id) {
            return Err(Error::Protocol);
        }
        self.json_request(Method::DELETE, &["albums", album_id], None)
            .await?;
        Ok(())
    }

    /// Rename the worker's exact owned ID after verifying current ID and destination name.
    pub async fn rename_album(&self, album_id: &str, name: &str) -> Result<(), Error> {
        let name = name.trim();
        if name.is_empty() || !safe_album_id(album_id) {
            return Err(Error::Protocol);
        }
        let current = self.list_albums().await?;
        if !current.iter().any(|(id, _)| id == album_id) {
            return Err(Error::Status(404));
        }
        if current.iter().any(|(id, n)| n == name && id != album_id) {
            return Err(Error::Status(409));
        }
        self.json_request(
            Method::PATCH,
            &["albums", album_id],
            Some(&json!({"albumName": name})),
        )
        .await?;
        Ok(())
    }
}

fn safe_album_id(id: &str) -> bool {
    !id.is_empty()
        && id
            .bytes()
            .all(|b| b.is_ascii_alphanumeric() || matches!(b, b'-' | b'_'))
}

fn album(row: &Value) -> Option<(&str, &str)> {
    let id = row.get("id")?.as_str()?;
    if id.trim() != id {
        return None;
    }
    let name = ["albumName", "name"].iter().find_map(|key| {
        row.get(key)?
            .as_str()
            .map(str::trim)
            .filter(|s| !s.is_empty())
    })?;
    (!id.is_empty()).then_some((id, name))
}

fn check_assignment(body: &str, id: &str) -> Result<(), Error> {
    check_membership_result(body, id, true)
}

fn check_membership_result(body: &str, id: &str, adding: bool) -> Result<(), Error> {
    if body.trim().is_empty() {
        return Ok(());
    }
    let value: Value = serde_json::from_str(body).map_err(|_| Error::Protocol)?;
    if value.as_object().is_some_and(|object| object.is_empty()) {
        return Ok(());
    }
    // The bulk endpoint reports per-asset failure inside successful HTTP responses.
    let [result] = value.as_array().ok_or(Error::Protocol)?.as_slice() else {
        return Err(Error::Protocol);
    };
    if result.get("id").and_then(Value::as_str) != Some(id) {
        return Err(Error::Protocol);
    }
    match result.get("success").and_then(Value::as_bool) {
        Some(true) => Ok(()),
        Some(false)
            if adding && result.get("error").and_then(Value::as_str) == Some("duplicate") =>
        {
            Ok(())
        }
        _ => Err(Error::Protocol),
    }
}
