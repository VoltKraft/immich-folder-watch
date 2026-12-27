//! HTTP content codings for API replies. Original media uses a separate identity-only stream.

use crate::Error;
use brotli_decompressor::{BrotliDecoderParameter, Decompressor};
use flate2::{Decompress, FlushDecompress, Status, bufread::MultiGzDecoder};
use hyper::body::Bytes;
use reqwest::{Response, header};
use std::io::{self, BufRead, Read};
use std::time::Duration;
use tokio::time::{Instant, timeout_at};

pub(crate) const ACCEPT: &str = "gzip, deflate, br";

#[derive(Clone, Copy)]
pub(crate) enum Coding {
    Gzip,
    Deflate,
    Brotli,
}

pub(crate) fn from_headers(headers: &header::HeaderMap) -> Result<Option<Coding>, Error> {
    let mut values = headers.get_all(header::CONTENT_ENCODING).iter();
    let Some(value) = values.next() else {
        return Ok(None);
    };
    if values.next().is_some() {
        return Err(Error::Protocol);
    }
    let value = value.as_bytes().trim_ascii();
    if value.eq_ignore_ascii_case(b"identity") {
        Ok(None)
    } else if value.eq_ignore_ascii_case(b"gzip") {
        Ok(Some(Coding::Gzip))
    } else if value.eq_ignore_ascii_case(b"deflate") {
        Ok(Some(Coding::Deflate))
    } else if value.eq_ignore_ascii_case(b"br") {
        Ok(Some(Coding::Brotli))
    } else {
        Err(Error::Protocol)
    }
}

#[derive(Clone, Copy)]
pub(crate) enum BodyLimit {
    Complete(usize),
    Prefix(usize),
}

impl BodyLimit {
    fn capacity(self) -> usize {
        match self {
            Self::Complete(limit) => limit + 1,
            Self::Prefix(limit) => limit,
        }
    }

    fn check(self, size: usize) -> io::Result<()> {
        if matches!(self, Self::Complete(limit) if size > limit) {
            return Err(io::ErrorKind::FileTooLarge.into());
        }
        Ok(())
    }

    fn need_end(self, size: usize) -> bool {
        !matches!(self, Self::Prefix(limit) if size == limit)
    }
}

fn read_output(reader: &mut impl Read, limit: BodyLimit) -> io::Result<Vec<u8>> {
    let mut bytes = Vec::new();
    reader
        .take(limit.capacity() as u64)
        .read_to_end(&mut bytes)?;
    limit.check(bytes.len())?;
    Ok(bytes)
}

fn require_eof(reader: &mut impl BufRead) -> io::Result<()> {
    if reader.fill_buf()?.is_empty() {
        Ok(())
    } else {
        Err(io::ErrorKind::InvalidData.into())
    }
}

fn inflate(mut input: impl BufRead, limit: BodyLimit) -> io::Result<Vec<u8>> {
    // HTTP deflate is a zlib stream. Require its checksum and end marker
    // even if an interrupted response already produced a complete JSON value.
    let mut decoder = Decompress::new(true);
    let mut output = Vec::new();
    let mut buffer = [0; 8192];
    let mut drain = false;
    loop {
        let bytes = if drain { &[][..] } else { input.fill_buf()? };
        let available = buffer.len().min(limit.capacity() - output.len());
        let (before_in, before_out) = (decoder.total_in(), decoder.total_out());
        let status = decoder.decompress(bytes, &mut buffer[..available], FlushDecompress::None)?;
        let consumed = (decoder.total_in() - before_in) as usize;
        let produced = (decoder.total_out() - before_out) as usize;
        input.consume(consumed);
        output.extend_from_slice(&buffer[..produced]);
        limit.check(output.len())?;
        if !limit.need_end(output.len()) {
            return Ok(output);
        }
        if status == Status::StreamEnd {
            require_eof(&mut input)?;
            return Ok(output);
        }
        if !drain && consumed == 0 && produced == 0 {
            return Err(io::ErrorKind::InvalidData.into());
        }
        drain = produced == available;
    }
}

fn decode(input: impl BufRead, coding: Coding, limit: BodyLimit) -> io::Result<Vec<u8>> {
    match coding {
        Coding::Gzip => read_output(&mut MultiGzDecoder::new(input), limit),
        Coding::Deflate => inflate(input, limit),
        Coding::Brotli => {
            let mut reader = Decompressor::new(input, 4096);
            if !reader.set_parameter(BrotliDecoderParameter::BROTLI_DECODER_PARAM_LARGE_WINDOW, 0) {
                return Err(io::ErrorKind::InvalidData.into());
            }
            let bytes = read_output(&mut reader, limit)?;
            if limit.need_end(bytes.len()) {
                // A second EOF checks trailing bytes already buffered by this decoder.
                if reader.read(&mut [0])? != 0 {
                    return Err(io::ErrorKind::InvalidData.into());
                }
                require_eof(reader.get_mut())?;
            }
            Ok(bytes)
        }
    }
}

// Read a frame only when the decoder needs input. A diagnostic prefix can
// complete even when the server keeps the connection open. Dropping the
// caller also cancels a network read on the blocking decoder thread.
struct WireBody {
    response: Response,
    chunk: Bytes,
    eof: bool,
    remaining: usize,
    idle: Duration,
    idle_end: Instant,
    end: Instant,
    cancel: tokio::sync::oneshot::Sender<()>,
}

impl BufRead for WireBody {
    fn fill_buf(&mut self) -> io::Result<&[u8]> {
        while self.chunk.is_empty() && !self.eof {
            let deadline = self.end.min(self.idle_end);
            if Instant::now() >= deadline {
                return Err(io::ErrorKind::TimedOut.into());
            }
            let next = tokio::runtime::Handle::current().block_on(async {
                tokio::select! {
                    _ = self.cancel.closed() => Err(io::ErrorKind::ConnectionAborted),
                    result = timeout_at(deadline, self.response.chunk()) => {
                        result.map_err(|_| io::ErrorKind::TimedOut)?
                            .map_err(|_| io::ErrorKind::ConnectionAborted)
                    }
                }
            })?;
            match next {
                Some(chunk) => {
                    self.remaining = self
                        .remaining
                        .checked_sub(chunk.len())
                        .ok_or(io::ErrorKind::FileTooLarge)?;
                    if !chunk.is_empty() {
                        self.idle_end = Instant::now() + self.idle;
                    }
                    self.chunk = chunk;
                }
                None => self.eof = true,
            }
        }
        Ok(&self.chunk)
    }

    fn consume(&mut self, amount: usize) {
        let _ = self.chunk.split_to(amount);
    }
}

impl Read for WireBody {
    fn read(&mut self, mut buffer: &mut [u8]) -> io::Result<usize> {
        use io::Write;
        if buffer.is_empty() {
            return Ok(0);
        }
        let size = buffer.write(self.fill_buf()?)?;
        self.consume(size);
        Ok(size)
    }
}

pub(crate) async fn body(
    response: Response,
    coding: Coding,
    limit: BodyLimit,
    idle: Duration,
    total: Duration,
) -> Result<Vec<u8>, Error> {
    let (cancel, _lifetime) = tokio::sync::oneshot::channel();
    let start = Instant::now();
    let wire = WireBody {
        response,
        chunk: Bytes::new(),
        eof: false,
        remaining: crate::access_body::METADATA_LIMIT,
        idle,
        idle_end: start + idle,
        end: start + total,
        cancel,
    };
    tokio::task::spawn_blocking(move || decode(wire, coding, limit))
        .await
        .map_err(|_| Error::Transport)?
        .map_err(|error| match error.kind() {
            io::ErrorKind::FileTooLarge => Error::Limit,
            io::ErrorKind::TimedOut => Error::Timeout,
            io::ErrorKind::ConnectionAborted => Error::Transport,
            _ => Error::Protocol,
        })
}

#[cfg(test)]
mod tests {
    use super::*;
    use flate2::{
        Compression,
        write::{GzEncoder, ZlibEncoder},
    };
    use std::io::Write;

    fn gzip(bytes: &[u8]) -> Vec<u8> {
        let mut writer = GzEncoder::new(Vec::new(), Compression::fast());
        writer.write_all(bytes).unwrap();
        writer.finish().unwrap()
    }

    fn deflate(bytes: &[u8]) -> Vec<u8> {
        let mut writer = ZlibEncoder::new(Vec::new(), Compression::fast());
        writer.write_all(bytes).unwrap();
        writer.finish().unwrap()
    }

    #[test]
    fn complete_metadata_needs_the_entire_stream_even_after_valid_json() {
        let text = b"[]";
        let br: &[u8] = &[0x8b, 0x00, 0x80, b'[', b']', 0x03];
        for (coding, bytes) in [
            (Coding::Gzip, gzip(text)),
            (Coding::Deflate, deflate(text)),
            (Coding::Brotli, br.to_vec()),
        ] {
            let complete = |source: &[u8]| decode(source, coding, BodyLimit::Complete(2));
            assert_eq!(complete(&bytes).unwrap(), text);
            for end in 0..bytes.len() {
                assert!(complete(&bytes[..end]).is_err());
            }
            let mut trailing = bytes.clone();
            trailing.extend_from_slice(b"trailing data");
            assert!(complete(&trailing).is_err());
            assert_eq!(
                decode(bytes.as_slice(), coding, BodyLimit::Complete(1))
                    .unwrap_err()
                    .kind(),
                io::ErrorKind::FileTooLarge
            );
        }
    }

    #[test]
    fn bounds_expanded_bytes_and_checks_both_trailers() {
        let photo_list = vec![b'x'; 65_536];
        for (coding, bytes) in [
            (Coding::Gzip, gzip(&photo_list)),
            (Coding::Deflate, deflate(&photo_list)),
        ] {
            assert_eq!(
                decode(
                    bytes.as_slice(),
                    coding,
                    BodyLimit::Complete(photo_list.len())
                )
                .unwrap(),
                photo_list
            );
            assert_eq!(
                decode(bytes.as_slice(), coding, BodyLimit::Prefix(1024)).unwrap(),
                photo_list[..1024]
            );
            let mut damaged = bytes;
            *damaged.last_mut().unwrap() ^= 1;
            assert!(
                decode(
                    damaged.as_slice(),
                    coding,
                    BodyLimit::Complete(photo_list.len())
                )
                .is_err()
            );
        }
        let mut members = gzip(b"[");
        members.extend(gzip(b"]"));
        assert_eq!(
            decode(members.as_slice(), Coding::Gzip, BodyLimit::Complete(2)).unwrap(),
            b"[]"
        );
    }

    #[test]
    fn refuses_unknown_or_ambiguous_codings() {
        let mut headers = header::HeaderMap::new();
        for rejected in ["zstd", "", "gzip, br"] {
            headers.insert(header::CONTENT_ENCODING, rejected.parse().unwrap());
            assert!(from_headers(&headers).is_err());
        }
        headers.insert(header::CONTENT_ENCODING, "GZip".parse().unwrap());
        assert!(matches!(from_headers(&headers), Ok(Some(Coding::Gzip))));
        headers.append(header::CONTENT_ENCODING, "identity".parse().unwrap());
        assert!(from_headers(&headers).is_err());
    }
}
