use super::*;
use crate::install_tls_provider;
use std::fs::{self, File};
use std::io::{Cursor, Seek, SeekFrom};
use std::sync::{Arc, Mutex};
use tokio::io::{AsyncBufReadExt, AsyncReadExt, AsyncWriteExt, BufReader};
use tokio::net::{TcpListener, TcpStream};

struct Exchange {
    socket: TcpStream,
    method: String,
    headers: String,
    body: Vec<u8>,
}

impl Exchange {
    async fn from(listener: &TcpListener) -> Self {
        let socket = listener.accept().await.unwrap().0;
        let mut reader = BufReader::new(socket);
        let mut method = String::new();
        reader.read_line(&mut method).await.unwrap();
        let mut headers = String::new();
        let mut length = 0;
        loop {
            let mut line = String::new();
            assert!(reader.read_line(&mut line).await.unwrap() > 0);
            if line == "\r\n" {
                break;
            }
            let lower = line.to_ascii_lowercase();
            if let Some(size) = lower.strip_prefix("content-length:") {
                length = size.trim().parse().unwrap();
            }
            headers.push_str(&lower);
        }
        let mut body = vec![0; length];
        reader.read_exact(&mut body).await.unwrap();
        Self {
            socket: reader.into_inner(),
            method: method.trim().to_owned(),
            headers,
            body,
        }
    }

    async fn respond(mut self, status: &str, headers: &str, body: &str) {
        let response = format!(
            "HTTP/1.1 {status}\r\nConnection: close\r\nContent-Type: application/json\r\n{headers}Content-Length: {}\r\n\r\n{body}",
            body.len()
        );
        self.socket.write_all(response.as_bytes()).await.unwrap();
    }
}

fn client(url: &str) -> AccessHttp<'_> {
    install_tls_provider().unwrap();
    AccessHttp::with_options(
        AccessTarget::new(url, "synthetic-access", true),
        "prototype",
        None,
        None,
    )
    .unwrap()
}

fn info() -> UploadInfo<'static> {
    UploadInfo {
        display_path: "/synthetic/Camera/Ünicode.jpg",
        filename: "Ünicode.jpg",
        length: 17,
        created_ticks: 638_425_299_060_000_000,
        modified_ticks: 638_425_299_060_000_000,
    }
}

#[tokio::test]
async fn streams_the_held_file_after_name_replacement_and_assigns_its_returned_id() {
    let peer = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let base = format!("http://{}/prefix/api", peer.local_addr().unwrap());
    let client = client(&base);
    let dir =
        std::env::temp_dir().join(format!("ifw-held-upload-{}", multipart_boundary().unwrap()));
    fs::create_dir(&dir).unwrap();
    let path = dir.join("original.jpg");
    fs::write(&path, b"synthetic media A").unwrap();
    let mut file = File::open(&path).unwrap();
    file.seek(SeekFrom::End(0)).unwrap();
    let server = tokio::spawn(async move {
        let mut previous_boundary = String::new();
        for attempt in 0..2 {
            let request = Exchange::from(&peer).await;
            assert_eq!(request.method, "POST /prefix/api/assets HTTP/1.1");
            assert!(request.headers.contains("x-api-key: synthetic-access\r\n"));
            let boundary = request
                .headers
                .lines()
                .find_map(|line| {
                    line.strip_prefix("content-type: multipart/form-data; boundary=\"")
                })
                .unwrap()
                .trim_end_matches('"');
            assert_ne!(boundary, previous_boundary);
            previous_boundary = boundary.to_string();
            let body = std::str::from_utf8(&request.body).unwrap();
            assert!(body.starts_with(&format!("--{boundary}\r\n")));
            assert!(body.ends_with(&format!("\r\n--{boundary}--\r\n")));
            assert!(
                body.contains("filename*=utf-8''%C3%9Cnicode.jpg\r\n\r\nsynthetic media A\r\n")
            );
            assert!(body.contains("name=\"filename\"\r\n\r\nÜnicode.jpg\r\n"));
            for field in ["fileCreatedAt", "fileModifiedAt"] {
                assert!(body.contains(&format!(
                    "name=\"{field}\"\r\n\r\n2024-02-03T04:05:06.0000000Z\r\n"
                )));
            }
            assert!(body.contains("name=\"isFavorite\"\r\n\r\nfalse\r\n"));
            if attempt == 0 {
                assert!(!body.contains("deviceId") && !body.contains("deviceAssetId"));
                fs::rename(&path, path.with_extension("retained")).unwrap();
                fs::write(&path, b"synthetic media B").unwrap();
                request
                    .respond(
                        "422 Unprocessable Entity",
                        "",
                        r#"{"message":"DeviceAssetID must be a string"}"#,
                    )
                    .await;
            } else {
                // Shipping behavior fixture BEH-LEGACY-01.
                assert!(body.contains("name=\"deviceAssetId\"\r\n\r\nd1201831b2e76784cf1ec0fc3f778450a2539f353490cecccfa1af212b3f41f1\r\n"));
                assert!(body.contains("name=\"deviceId\"\r\n\r\nimmich-folder-watch\r\n"));
                request
                    .respond("201 Created", "", r#"{"id":"asset-123"}"#)
                    .await;
            }
        }
        let expected = [
            ("GET /prefix/api/albums", "", "200 OK", "[]"),
            (
                "POST /prefix/api/albums",
                r#"{"albumName":"Trips"}"#,
                "409 Conflict",
                "{}",
            ),
            (
                "GET /prefix/api/albums",
                "",
                "200 OK",
                r#"[{"id":"other","name":"trips"},{"id":"chosen","albumName":"Trips"}]"#,
            ),
            (
                "PUT /prefix/api/albums/chosen/assets",
                r#"{"ids":["asset-123"]}"#,
                "405 Method Not Allowed",
                "{}",
            ),
            (
                "PUT /prefix/api/albums/assets",
                r#"{"albumIds":["chosen"],"assetIds":["asset-123"]}"#,
                "200 OK",
                r#"[{"id":"asset-123","success":true}]"#,
            ),
        ];
        for (method, body, status, reply) in expected {
            let request = Exchange::from(&peer).await;
            assert_eq!(request.method, format!("{method} HTTP/1.1"));
            assert!(request.headers.contains("x-api-key: synthetic-access\r\n"));
            assert_eq!(request.body, body.as_bytes());
            request.respond(status, "", reply).await;
        }
    });
    let id = client
        .upload_asset(Arc::new(Mutex::new(file)), info())
        .await
        .unwrap()
        .unwrap();
    let album_id = client.ensure_album(" Trips ").await.unwrap();
    client.add_asset_to_album(&album_id, &id).await.unwrap();
    server.await.unwrap();
    fs::remove_dir_all(dir).unwrap();
}

#[tokio::test]
async fn refuses_redirect_incomplete_metadata_ambiguous_album_and_partial_assignment() {
    let peer = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let target = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let base = format!("http://{}/api", peer.local_addr().unwrap());
    let redirect = format!("Location: http://{}/new\r\n", target.local_addr().unwrap());
    let server = tokio::spawn(async move {
        Exchange::from(&peer)
            .await
            .respond("307 Temporary Redirect", &redirect, "")
            .await;
        let mut over = Exchange::from(&peer).await;
        over.socket
            .write_all(b"HTTP/1.1 200 OK\r\nContent-Length: 16777217\r\nConnection: close\r\n\r\n")
            .await
            .unwrap();
        drop(over);
        for body in [
            r#"{"albums":[],"nextPage":2}"#,
            r#"[{"albumName":"Unidentified"}]"#,
            r#"[{"id":"a","name":"Trips"},{"id":"b","name":"Trips"}]"#,
        ] {
            let request = Exchange::from(&peer).await;
            assert_eq!(request.method, "GET /api/albums HTTP/1.1");
            request.respond("200 OK", "", body).await;
        }
        Exchange::from(&peer)
            .await
            .respond("200 OK", "", r#"[{"id":"wrong","success":true}]"#)
            .await;
    });
    let client = client(&base);
    let file = Arc::new(Mutex::new(Cursor::new(b"synthetic media A")));
    assert_eq!(
        client.upload_asset(file.clone(), info()).await,
        Err(Error::Status(307))
    );
    assert_eq!(client.upload_asset(file, info()).await, Err(Error::Limit));
    for _ in 0..3 {
        assert_eq!(client.ensure_album("Trips").await, Err(Error::Protocol));
    }
    assert_eq!(
        client.add_asset_to_album("chosen", "asset").await,
        Err(Error::Protocol)
    );
    server.await.unwrap();
    assert!(
        tokio::time::timeout(Duration::from_millis(25), target.accept())
            .await
            .is_err()
    );
}

#[cfg(target_os = "linux")]
#[tokio::test]
async fn proxy_auth_int_replays_the_exact_multiblock_multipart() {
    use sha2::{Digest, Sha256};
    let peer = TcpListener::bind("127.0.0.1:0").await.unwrap();
    // Keep a distinct origin listening so a proxy bypass is observable on either attempt.
    let origin = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let address = origin.local_addr().unwrap();
    let proxy = Url::parse(&format!(
        "http://worker:private@{}",
        peer.local_addr().unwrap()
    ))
    .unwrap();
    let base = format!("http://{address}/prefix/api");
    install_tls_provider().unwrap();
    let connect = |allow_http| {
        AccessHttp::with_options(
            AccessTarget::new(&base, "synthetic-access", allow_http),
            "prototype",
            None,
            Some(proxy.clone()),
        )
    };
    assert!(matches!(connect(false), Err(Error::Origin)));
    let client = connect(true).unwrap();
    let server = tokio::spawn(async move {
        let uri = format!("http://{address}/prefix/api/assets");
        let first = Exchange::from(&peer).await;
        assert_eq!(first.method, format!("POST {uri} HTTP/1.1"));
        assert!(
            first
                .headers
                .contains("user-agent: immich-folder-watch/prototype\r\n")
        );
        assert!(!first.headers.contains("proxy-authorization:"));
        assert!(first.body.len() > 700_000);
        let body = first.body.clone();
        first.respond("407 Proxy Authentication Required", "Proxy-Authenticate: Digest realm=\"fixture\", nonce=\"server\", algorithm=SHA-256, qop=\"auth-int\"\r\n", "").await;
        let second = Exchange::from(&peer).await;
        assert_eq!(second.body, body);
        assert_eq!(second.method, format!("POST {uri} HTTP/1.1"));
        let auth = second
            .headers
            .lines()
            .find_map(|line| line.strip_prefix("proxy-authorization: digest "))
            .unwrap();
        let field = |key: &str| {
            auth.split(", ")
                .find_map(|part| part.split_once('=').filter(|(name, _)| *name == key))
                .unwrap()
                .1
                .trim_matches('"')
        };
        assert_eq!(field("uri"), uri);
        assert_eq!(field("qop"), "auth-int");
        assert_eq!(field("algorithm"), "sha-256");
        let hex = |bytes: &[u8]| {
            Sha256::digest(bytes)
                .iter()
                .map(|b| format!("{b:02x}"))
                .collect::<String>()
        };
        let a1 = hex(b"worker:fixture:private");
        let a2 = hex(format!("POST:{uri}:{}", hex(&body)).as_bytes());
        let expected = hex(format!(
            "{a1}:server:{}:{}:auth-int:{a2}",
            field("nc"),
            field("cnonce")
        )
        .as_bytes());
        assert_eq!(field("response"), expected);
        second.respond("201 Created", "", r#"{"id":"large"}"#).await;
    });
    let bytes = vec![0xfau8; 700_000];
    let metadata = UploadInfo {
        length: bytes.len() as u64,
        ..info()
    };
    let file = Arc::new(Mutex::new(Cursor::new(bytes)));
    let upload = async {
        let id = client.upload_asset(file, metadata).await.unwrap();
        assert_eq!(id.as_deref(), Some("large"));
        server.await.unwrap();
    };
    tokio::select! {
        _ = origin.accept() => panic!("Multipart upload bypassed the proxy"),
        _ = tokio::time::sleep(Duration::from_secs(15)) => panic!("Proxy replay timed out"),
        _ = upload => {}
    }
    // The upload and an incoming connection could have been ready in the same poll.
    assert_eq!(
        origin.into_std().unwrap().accept().unwrap_err().kind(),
        std::io::ErrorKind::WouldBlock
    );
}

#[tokio::test]
async fn complete_paged_inventory_original_download_and_exact_id_mutations() {
    let peer = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let base = format!("http://{}/prefix/api", peer.local_addr().unwrap());
    let server = tokio::spawn(async move {
        let expected = [
            (
                "POST /search/metadata",
                r#"{"albumIds":["trip"],"page":1,"size":250}"#,
                r#"{"assets":{"items":[{"id":"a","originalFileName":"a.jpg","fileModifiedAt":"broken","fileCreatedAt":"2024-02-03T05:05:06+01:00"}],"nextPage":"2"}}"#,
            ),
            (
                "POST /search/metadata",
                r#"{"albumIds":["trip"],"page":2,"size":250}"#,
                r#"{"assets":{"items":[{"id":"b","originalPath":"folder/b.jpg"}],"nextPage":null}}"#,
            ),
            (
                "POST /search/metadata",
                r#"{"isNotInAlbum":true,"page":1,"size":250}"#,
                r#"{"items":[{"id":"u"}]}"#,
            ),
            ("GET /assets/a/original", "", "synthetic original image"),
            (
                "DELETE /albums/trip/assets",
                r#"{"ids":["a"]}"#,
                r#"[{"id":"a","success":true}]"#,
            ),
            ("GET /albums", "", r#"[{"id":"trip","name":"Trip"}]"#),
            ("PATCH /albums/trip", r#"{"albumName":"Walk"}"#, "{}"),
            ("DELETE /albums/trip", "", ""),
            ("DELETE /assets", r#"{"force":false,"ids":["a"]}"#, ""),
            ("GET /assets/a", "", r#"{"id":"a","isTrashed":true}"#),
            (
                "GET /assets/u",
                "",
                r#"{"id":"u","isArchived":true,"isTrashed":false}"#,
            ),
        ];
        for (route, body, reply) in expected {
            let request = Exchange::from(&peer).await;
            let (method, path) = route.split_once(' ').unwrap();
            assert_eq!(
                request.method,
                format!("{method} /prefix/api{path} HTTP/1.1")
            );
            assert!(request.headers.contains("x-api-key: synthetic-access\r\n"));
            assert_eq!(request.body, body.as_bytes());
            request.respond("200 OK", "", reply).await;
        }
    });
    let client = client(&base);
    let assets = client.album_assets("trip").await.unwrap();
    assert_eq!(assets.len(), 2);
    assert_eq!(assets[0].id, "a");
    assert_eq!(assets[0].created.unwrap().ticks(), 638_425_299_060_000_000);
    assert_eq!(assets[0].modified, assets[0].created);
    assert_eq!(assets[1].filename, "b.jpg");
    assert_eq!(client.unassigned_assets().await.unwrap()[0].filename, "u");
    let mut staged = Vec::new();
    client.download_asset("a", &mut staged).await.unwrap();
    assert_eq!(staged, b"synthetic original image");
    client.remove_asset_from_album("trip", "a").await.unwrap();
    client.rename_album("trip", "Walk").await.unwrap();
    client.delete_album("trip").await.unwrap();
    client.trash_asset("a").await.unwrap();
    assert!(client.asset_trashed("a").await.unwrap());
    assert!(!client.asset_trashed("u").await.unwrap());
    server.await.unwrap();
}

#[tokio::test]
async fn confirming_an_uploaded_original_requires_the_exact_held_length() {
    let peer = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let base = format!("http://{}/api", peer.local_addr().unwrap());
    let server = tokio::spawn(async move {
        Exchange::from(&peer)
            .await
            .respond("200 OK", "", "long")
            .await;
        for body in [
            "4\r\nlong\r\n0\r\n\r\n",
            "1\r\na\r\n0\r\n\r\n",
            "2\r\nok\r\n0\r\n\r\n",
        ] {
            let mut request = Exchange::from(&peer).await;
            assert_eq!(request.method, "GET /api/assets/id/original HTTP/1.1");
            let response = format!(
                "HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\nConnection: close\r\n\r\n{body}"
            );
            request.socket.write_all(response.as_bytes()).await.unwrap();
        }
    });
    let client = client(&base);
    for expected_error in [Error::Protocol, Error::Limit, Error::Protocol] {
        let mut output = Vec::new();
        assert_eq!(
            client
                .download_asset_with_length("id", &mut output, Some(2))
                .await,
            Err(expected_error)
        );
        assert!(output.len() <= 2);
    }
    let mut output = Vec::new();
    client
        .download_asset_with_length("id", &mut output, Some(2))
        .await
        .unwrap();
    assert_eq!(output, b"ok");
    server.await.unwrap();
}

#[tokio::test]
async fn download_keeps_the_local_preflight_write_or_flush_failure_after_valid_headers() {
    use crate::DownloadError;
    use std::io::{self, Write};

    struct Sink {
        fail_write: bool,
    }
    impl Write for Sink {
        fn write(&mut self, data: &[u8]) -> io::Result<usize> {
            if self.fail_write {
                Err(io::Error::other("local write failed"))
            } else {
                Ok(data.len())
            }
        }
        fn flush(&mut self) -> io::Result<()> {
            Err(io::Error::other("local flush failed"))
        }
    }
    let peer = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let base = format!("http://{}/api", peer.local_addr().unwrap());
    let server = tokio::spawn(async move {
        for (status, body) in [
            ("503 Unavailable", ""),
            ("200 OK", ""),
            ("200 OK", "a"),
            ("200 OK", "b"),
        ] {
            Exchange::from(&peer).await.respond(status, "", body).await;
        }
    });
    let client = client(&base);
    let mut sink = Sink { fail_write: true };
    let refused = client
        .download_asset_to("id", &mut sink, None, |_| {
            panic!("HTTP failure reached the destination")
        })
        .await;
    assert!(matches!(
        refused,
        Err(DownloadError::Request(Error::Status(503)))
    ));
    let empty = client
        .download_asset_to("id", &mut sink, None, |_| {
            Err(io::Error::other("local preflight failed"))
        })
        .await;
    assert!(
        matches!(empty, Err(DownloadError::Destination(e)) if e.to_string() == "local preflight failed")
    );
    for (fail_write, expected) in [(true, "local write failed"), (false, "local flush failed")] {
        sink.fail_write = fail_write;
        let result = client
            .download_asset_to("id", &mut sink, None, |_| Ok(()))
            .await;
        assert!(matches!(result, Err(DownloadError::Destination(e)) if e.to_string() == expected));
    }
    server.await.unwrap();
}

#[tokio::test]
async fn incomplete_inventory_download_or_trash_evidence_is_never_accepted() {
    let peer = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let base = format!("http://{}/api", peer.local_addr().unwrap());
    let server = tokio::spawn(async move {
        for text in [
            r#"{"assets":{"items":[{"id":"a"}],"nextPage":"2"}}"#,
            r#"{"assets":{"items":[{"id":"a"}]}}"#,
            r#"{"assets":{"items":[{"id":"a"}],"nextPage":3}}"#,
            r#"{"assets":{"items":[],"nextPage":"2"}}"#,
            r#"{"assets":{"items":[{}]}}"#,
        ] {
            Exchange::from(&peer)
                .await
                .respond("200 OK", "", text)
                .await;
        }
        let mut short = Exchange::from(&peer).await;
        short
            .socket
            .write_all(b"HTTP/1.1 200 OK\r\nContent-Length: 300\r\nConnection: close\r\n\r\nshort")
            .await
            .unwrap();
        drop(short);
        Exchange::from(&peer)
            .await
            .respond(
                "206 Partial Content",
                "Content-Range: bytes 10-12/200\r\n",
                "abc",
            )
            .await;
        Exchange::from(&peer)
            .await
            .respond("404 Not Found", "", "{}")
            .await;
        for text in [
            r#"{"id":"other","isTrashed":true}"#,
            r#"{"id":"a","isArchived":true}"#,
        ] {
            Exchange::from(&peer)
                .await
                .respond("200 OK", "", text)
                .await;
        }
    });
    let client = client(&base);
    for _ in 0..4 {
        assert_eq!(client.album_assets("trip").await, Err(Error::Protocol));
    }
    assert!(client.download_asset("a", &mut Vec::new()).await.is_err());
    assert!(client.download_asset("a", &mut Vec::new()).await.is_err());
    assert_eq!(client.asset_trashed("a").await, Err(Error::Status(404)));
    assert_eq!(client.asset_trashed("a").await, Err(Error::Protocol));
    assert_eq!(client.asset_trashed("a").await, Err(Error::Protocol));
    server.await.unwrap();
}

#[tokio::test]
async fn album_ownership_requires_acknowledgement_of_a_new_confirmed_id() {
    let peer = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let base = format!("http://{}/api", peer.local_addr().unwrap());
    let server = tokio::spawn(async move {
        let existing = r#"[{"id":"existing","name":"Family"}]"#;
        let created = r#"{"id":"mine","name":"Trip"}"#;
        let after = r#"[{"id":"mine","name":"Trip"},{"id":"existing","name":"Family"}]"#;
        let replies = [
            ("GET", "200 OK", existing),
            ("GET", "200 OK", existing),
            ("POST", "409 Conflict", "{}"),
            ("GET", "200 OK", existing),
            ("POST", "201 Created", r#"{"id":"existing","name":"Trip"}"#),
            ("GET", "200 OK", existing),
            ("POST", "201 Created", created),
            ("GET", "200 OK", after),
            ("GET", "200 OK", after),
        ];
        for (verb, status, body) in replies {
            let request = Exchange::from(&peer).await;
            assert_eq!(request.method, format!("{verb} /api/albums HTTP/1.1"));
            request.respond(status, "", body).await;
        }
    });
    let client = client(&base);
    assert_eq!(client.create_owned_album("Family").await.unwrap(), None);
    assert_eq!(client.create_owned_album("Trip").await.unwrap(), None);
    assert_eq!(
        client.create_owned_album("Trip").await,
        Err(Error::Protocol)
    );
    assert_eq!(
        client.create_owned_album("Trip").await.unwrap().as_deref(),
        Some("mine")
    );
    assert_eq!(
        client.rename_album("mine", "Family").await,
        Err(Error::Status(409))
    );
    assert_eq!(client.delete_album("../bad").await, Err(Error::Protocol));
    server.await.unwrap();
}
