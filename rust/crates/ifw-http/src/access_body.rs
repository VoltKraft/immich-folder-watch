//! Bounded diagnostic bodies for the Immich access checker.

use crate::content_coding::{self, BodyLimit};
use ifw_immich::access::connection::AccessFailure;
use reqwest::{Response, header::CONTENT_TYPE};
use std::time::Duration;
use tokio::time::{Instant, timeout_at};

const LIMIT: usize = 64 * 1024;
const INACTIVITY: Duration = Duration::from_secs(60);
const TOTAL: Duration = Duration::from_secs(300);
pub(crate) const METADATA_LIMIT: usize = 16 * 1024 * 1024;

/// Successful metadata must arrive completely before callers can use it as inventory.
pub(crate) async fn metadata(mut response: Response) -> Result<String, crate::Error> {
    use crate::Error;
    if response
        .content_length()
        .is_some_and(|size| size > METADATA_LIMIT as u64)
    {
        return Err(Error::Limit);
    }
    let encoding = encoding(response.headers().get(CONTENT_TYPE).map(|h| h.as_bytes()))
        .map_err(|_| Error::Protocol)?;
    if let Some(coding) = content_coding::from_headers(response.headers())? {
        let bytes = content_coding::body(
            response,
            coding,
            BodyLimit::Complete(METADATA_LIMIT),
            INACTIVITY,
            TOTAL,
        )
        .await?;
        return Ok(decode(encoding, &bytes));
    }
    let end = Instant::now() + TOTAL;
    let mut idle_end = Instant::now() + INACTIVITY;
    let mut bytes = Vec::new();
    loop {
        let deadline = end.min(idle_end);
        if Instant::now() >= deadline {
            return Err(Error::Timeout);
        }
        let Some(chunk) = timeout_at(deadline, response.chunk()).await?? else {
            break;
        };
        if chunk.len() > METADATA_LIMIT - bytes.len() {
            return Err(Error::Limit);
        }
        if !chunk.is_empty() {
            bytes.extend_from_slice(&chunk);
            idle_end = Instant::now() + INACTIVITY;
        }
    }
    Ok(decode(encoding, &bytes))
}

pub(crate) async fn read(response: Response) -> Result<String, AccessFailure> {
    read_with_timeouts(response, INACTIVITY, TOTAL).await
}

async fn read_with_timeouts(
    mut response: Response,
    inactivity: Duration,
    total: Duration,
) -> Result<String, AccessFailure> {
    let start = Instant::now();
    let end = start + total;
    let mut idle_end = start + inactivity;
    let encoding = encoding(response.headers().get(CONTENT_TYPE).map(|h| h.as_bytes()));
    let read_error = |error| match error {
        crate::Error::Timeout => timeout_error(),
        _ => AccessFailure::Failed("Could not read the Immich response body.".into()),
    };
    if let Some(coding) = content_coding::from_headers(response.headers()).map_err(read_error)? {
        let bytes = content_coding::body(
            response,
            coding,
            BodyLimit::Prefix(LIMIT),
            inactivity,
            total,
        )
        .await
        .map_err(read_error)?;
        return Ok(decode(encoding?, &bytes));
    }
    let mut bytes = Vec::new();
    while bytes.len() < LIMIT {
        let deadline = end.min(idle_end);
        if Instant::now() >= deadline {
            return Err(timeout_error());
        }
        let frame = timeout_at(deadline, response.chunk())
            .await
            .map_err(|_| timeout_error())?
            .map_err(|_| {
                AccessFailure::Failed("Could not read the Immich response body.".into())
            })?;
        let Some(chunk) = frame else { break };
        if !chunk.is_empty() {
            bytes.extend_from_slice(&chunk[..chunk.len().min(LIMIT - bytes.len())]);
            idle_end = Instant::now() + inactivity;
        }
    }
    Ok(decode(encoding?, &bytes))
}

fn timeout_error() -> AccessFailure {
    AccessFailure::Failed("Timed out reading the Immich response body.".into())
}

#[derive(Clone, Copy)]
enum Encoding {
    Utf8,
    Ascii,
    Latin1,
    Utf16Le,
    Utf16Be,
    Utf32Le,
    Utf32Be,
}

fn encoding(header: Option<&[u8]>) -> Result<Encoding, AccessFailure> {
    // The shipping HTTP header parser leaves ContentType unset for malformed values.
    let name = header.and_then(charset).unwrap_or_default();
    // HTTP header bytes above ASCII are interpreted as Latin-1 by the default CLR handler.
    if name.iter().all(|&b| char::from(b).is_whitespace()) {
        return Ok(Encoding::Utf8);
    }
    // All aliases enabled by System.Text.Encoding in the shipping .NET runtime.
    let encoding = match name.to_ascii_lowercase().as_slice() {
        b"utf-8"
        | b"unicode-1-1-utf-8"
        | b"unicode-2-0-utf-8"
        | b"x-unicode-1-1-utf-8"
        | b"x-unicode-2-0-utf-8" => Encoding::Utf8,
        b"us-ascii" | b"ansi_x3.4-1968" | b"ansi_x3.4-1986" | b"ascii" | b"cp367" | b"csascii"
        | b"ibm367" | b"iso-ir-6" | b"iso646-us" | b"iso_646.irv:1991" | b"us" => Encoding::Ascii,
        b"iso-8859-1" | b"cp819" | b"csisolatin1" | b"ibm819" | b"iso-ir-100" | b"iso8859-1"
        | b"iso_8859-1" | b"iso_8859-1:1987" | b"l1" | b"latin1" => Encoding::Latin1,
        b"utf-16" | b"utf-16le" | b"iso-10646-ucs-2" | b"ucs-2" | b"unicode" => Encoding::Utf16Le,
        b"utf-16be" | b"unicodefffe" => Encoding::Utf16Be,
        b"utf-32" | b"utf-32le" => Encoding::Utf32Le,
        b"utf-32be" => Encoding::Utf32Be,
        _ => {
            return Err(AccessFailure::Failed(
                "Unsupported Immich response charset.".into(),
            ));
        }
    };
    Ok(encoding)
}

fn ows(input: &[u8]) -> &[u8] {
    let whitespace = input
        .iter()
        .take_while(|&&b| matches!(b, b' ' | b'\t'))
        .count();
    &input[whitespace..]
}

fn token(input: &[u8]) -> Option<(&[u8], &[u8])> {
    let input = ows(input);
    let len = input
        .iter()
        .take_while(|&&b| b.is_ascii_alphanumeric() || b"!#$%&'*+-.^_`|~".contains(&b))
        .count();
    (len > 0).then(|| input.split_at(len))
}

fn parameter_value(input: &[u8]) -> Option<(&[u8], &[u8])> {
    let input = ows(input);
    let Some(quoted) = input.strip_prefix(b"\"") else {
        return token(input);
    };
    let mut iter = quoted.iter().enumerate();
    while let Some((i, byte)) = iter.next() {
        match byte {
            b'"' => return Some((&quoted[..i], &quoted[i + 1..])),
            b'\\' => {
                iter.next()?;
            }
            _ => {}
        }
    }
    None
}

fn charset(header: &[u8]) -> Option<&[u8]> {
    let (_, rest) = token(header)?;
    let (_, mut rest) = token(ows(rest).strip_prefix(b"/")?)?;
    let mut first = None;
    while !ows(rest).is_empty() {
        let (name, tail) = token(ows(rest).strip_prefix(b";")?)?;
        let value;
        (value, rest) = match ows(tail).strip_prefix(b"=") {
            Some(after_equals) => parameter_value(after_equals)?,
            None => (&b""[..], tail),
        };
        if name.eq_ignore_ascii_case(b"charset") {
            first.get_or_insert(value);
        }
    }
    first
}

fn decode(encoding: Encoding, bytes: &[u8]) -> String {
    let mut text: String = match encoding {
        Encoding::Utf8 => String::from_utf8_lossy(bytes).into_owned(),
        Encoding::Ascii => bytes
            .iter()
            .map(|&b| if b.is_ascii() { char::from(b) } else { '?' })
            .collect(),
        Encoding::Latin1 => bytes.iter().copied().map(char::from).collect(),
        Encoding::Utf16Le | Encoding::Utf16Be => {
            let (pairs, remainder) = bytes.as_chunks::<2>();
            let units = pairs.iter().map(|&pair| match encoding {
                Encoding::Utf16Le => u16::from_le_bytes(pair),
                _ => u16::from_be_bytes(pair),
            });
            let mut text: String = char::decode_utf16(units)
                .map(|r| r.unwrap_or(char::REPLACEMENT_CHARACTER))
                .collect();
            if !remainder.is_empty() {
                text.push(char::REPLACEMENT_CHARACTER);
            }
            text
        }
        Encoding::Utf32Le | Encoding::Utf32Be => {
            let (quads, remainder) = bytes.as_chunks::<4>();
            let mut text: String = quads
                .iter()
                .map(|&bytes| {
                    let scalar = match encoding {
                        Encoding::Utf32Le => u32::from_le_bytes(bytes),
                        _ => u32::from_be_bytes(bytes),
                    };
                    char::from_u32(scalar).unwrap_or(char::REPLACEMENT_CHARACTER)
                })
                .collect();
            if !remainder.is_empty() {
                text.push(char::REPLACEMENT_CHARACTER);
            }
            text
        }
    };
    let skip = text.len() - text.trim_start_matches('\u{feff}').len();
    text.drain(..skip);
    text
}

#[cfg(test)]
mod tests {
    use super::*;
    use hyper::body::{Body, Bytes, Frame};
    use std::{
        convert::Infallible,
        pin::Pin,
        task::{Context, Poll},
    };

    struct UnfinishedBody {
        chunks: std::vec::IntoIter<Bytes>,
        allow_wait: bool,
    }

    impl Body for UnfinishedBody {
        type Data = Bytes;
        type Error = Infallible;

        fn poll_frame(
            mut self: Pin<&mut Self>,
            _: &mut Context<'_>,
        ) -> Poll<Option<Result<Frame<Bytes>, Infallible>>> {
            match self.chunks.next() {
                Some(bytes) => Poll::Ready(Some(Ok(Frame::data(bytes)))),
                None if self.allow_wait => Poll::Pending,
                None => panic!("The bounded reader polled past the diagnostic prefix"),
            }
        }
    }

    fn unfinished(chunks: Vec<Bytes>, allow_wait: bool) -> Response {
        hyper::Response::new(reqwest::Body::wrap(UnfinishedBody {
            chunks: chunks.into_iter(),
            allow_wait,
        }))
        .into()
    }

    #[tokio::test]
    async fn releases_the_body_at_the_limit_without_polling_for_eof() {
        for extra in [0, 7] {
            let first = vec![b'x'; LIMIT - 1];
            let tail = vec![b'y'; 1 + extra];
            let result = read(unfinished(vec![first.into(), tail.into()], false)).await;
            let Ok(body) = result else {
                panic!("Expected the diagnostic prefix");
            };
            assert_eq!(body.len(), LIMIT);
            assert_eq!(body.as_bytes()[LIMIT - 1], b'y');
        }
    }

    #[tokio::test]
    async fn a_compressed_diagnostic_stops_at_the_decoded_prefix() {
        use flate2::{Compression, write::GzEncoder};
        use std::io::Write;
        let mut writer = GzEncoder::new(Vec::new(), Compression::fast());
        writer.write_all(&vec![b'x'; LIMIT + 1]).unwrap();
        let mut response = unfinished(vec![writer.finish().unwrap().into()], false);
        response
            .headers_mut()
            .insert(reqwest::header::CONTENT_ENCODING, "gzip".parse().unwrap());
        assert!(matches!(read(response).await, Ok(body) if body == "x".repeat(LIMIT)));
    }

    #[tokio::test]
    async fn an_interrupted_compressed_diagnostic_obeys_the_deadline() {
        let mut response = unfinished(vec![Bytes::from_static(&[0x1f, 0x8b])], true);
        response
            .headers_mut()
            .insert(reqwest::header::CONTENT_ENCODING, "gzip".parse().unwrap());
        let short = Duration::from_millis(20);
        let result = read_with_timeouts(response, short, Duration::from_secs(30)).await;
        assert!(matches!(result, Err(AccessFailure::Failed(text)) if text.contains("Timed out")));
    }

    #[tokio::test]
    async fn empty_data_frames_do_not_renew_a_compressed_response_deadline() {
        struct EmptyFrames(usize);
        impl Body for EmptyFrames {
            type Data = Bytes;
            type Error = Infallible;
            fn poll_frame(
                mut self: Pin<&mut Self>,
                _: &mut Context<'_>,
            ) -> Poll<Option<Result<Frame<Bytes>, Infallible>>> {
                if self.0 == 0 {
                    return Poll::Ready(None);
                }
                self.0 -= 1;
                std::thread::sleep(Duration::from_millis(5));
                Poll::Ready(Some(Ok(Frame::data(Bytes::new()))))
            }
        }
        let response = hyper::Response::builder()
            .header(reqwest::header::CONTENT_ENCODING, "gzip")
            .body(reqwest::Body::wrap(EmptyFrames(20)))
            .unwrap()
            .into();
        let result =
            read_with_timeouts(response, Duration::from_millis(15), Duration::from_secs(2)).await;
        assert!(matches!(result, Err(AccessFailure::Failed(text)) if text.contains("Timed out")));
    }

    #[tokio::test]
    async fn both_deadlines_bound_an_unfinished_response() {
        let short = Duration::from_millis(10);
        let long = Duration::from_secs(60);
        for (idle, overall) in [(short, long), (long, short)] {
            let response = unfinished(vec![Bytes::from_static(b"prefix")], true);
            let result = tokio::time::timeout(
                Duration::from_secs(3),
                read_with_timeouts(response, idle, overall),
            )
            .await;
            assert!(matches!(result, Ok(Err(AccessFailure::Failed(_)))));
        }
    }

    #[test]
    fn declared_charset_precedes_bom_removal_and_handles_partial_code_units() {
        assert_eq!(
            decode(Encoding::Utf8, b"\xef\xbb\xbf\xef\xbb\xbftext"),
            "text"
        );
        assert_eq!(decode(Encoding::Utf8, b"\xff\xfeA\0"), "��A\0");
        assert_eq!(
            decode(Encoding::Utf16Le, b"\xff\xfe\xff\xfeA\0\0\xd8a"),
            "A��"
        );
        assert_eq!(
            decode(Encoding::Utf32Be, b"\0\0\xfe\xff\0\0\0A\0\x11\0\0\0\0"),
            "A��"
        );
        assert_eq!(decode(Encoding::Ascii, b"\xe9\xff"), "??");
        assert_eq!(decode(Encoding::Latin1, b"\xe9\xff"), "éÿ");
    }

    #[test]
    fn respects_quoted_parameters_and_the_first_charset_of_a_valid_header() {
        let header =
            br#"text/plain; note="ignored; charset=us-ascii"; Charset="IP"; charset=utf-8"#;
        assert!(encoding(Some(header)).is_err());
        assert!(matches!(
            encoding(Some(b"text/plain; charset=ascii; x=(")),
            Ok(Encoding::Utf8)
        ));
        assert!(matches!(
            encoding(Some(br#"text/plain; charset="ISO_646.irv:1991""#)),
            Ok(Encoding::Ascii)
        ));
        assert!(matches!(
            encoding(Some(b"text/plain; charset=UTF8")),
            Err(AccessFailure::Failed(_))
        ));
    }
}
