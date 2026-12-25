"""Acquire the fixed Ubuntu source package and authenticate the native distro control."""
import concurrent.futures
from email.utils import parsedate_to_datetime
import hashlib
from http.client import RemoteDisconnected
import os
from pathlib import Path
import re
import tempfile
import time
from urllib.error import HTTPError
import urllib.request
from urllib.parse import quote, urlsplit

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ART = ROOT / "artifacts/rust"
BASE = ART / "portal-noble"
VERSION = "1.18.4-1ubuntu2.24.04.3"
SOURCE = "xdg-desktop-portal"
POOL = "pool/main/x/xdg-desktop-portal/"
SOURCE_SNAPSHOT = "20261121T210000Z"
SOURCE_RELEASE = "8be819b6d76c7d2490956220620307768159877e9d7a838508a41b0c3bfa6398"
PATCH = HERE.parent / "portal-reference/flock-upstream.patch"
PATCH_SHA = "5d7a386866288358b46621e85cbb68e9f008a19f669acc18859cd82f82f7fc5b"
ORIGINALS = {
    SOURCE + "_1.18.4.orig.tar.xz": "b858aa1e74e80c862790dbb912906e6eab8b1e4db9339cd759473af62b461e65",
    SOURCE + "_1.18.4.orig-libglnx.tar.gz": "93c3faf43e1952b95a8e3fbd3228de6f8b690749e16e6bfb80410b39196cffe5",
    SOURCE + "_" + VERSION + ".debian.tar.xz": "9a646551b1be31a3a839cc11ecb1ace8eaa849a28aae377874b5a1dd97e48175",
    SOURCE + "_" + VERSION + ".dsc": "4e30107a2658217129bcb0db8d88bab9a8f07b4c5339c7b7852b709f13eb7049",
}
KEYRING = "80a36b0a6de2f69f49d2df75ef473ccde121e9e190b9ea01d20a4f63778d5c31"
SIGNER = "F6ECB3762474EDA9D21B7022871920D1991BC93C"
CONNECTION_ATTEMPTS = 3
MAX_RETRY_AFTER_SECONDS = 30


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def snapshot_url(timestamp, relative):
    if (not re.fullmatch(r"[0-9]{8}T[0-9]{6}Z", timestamp)
            or not relative.startswith(("pool/", "dists/")) or ".." in relative.split("/")):
        raise ValueError("Expected a dated Ubuntu archive member")
    return f"https://snapshot.ubuntu.com/ubuntu/{timestamp}/" + quote(relative, safe="/+~")


def retry_delay(header, attempt):
    value = (header or "").strip()
    if not value:
        return attempt
    if value.isascii() and value.isdecimal():
        seconds = float(value)
    else:
        try:
            when = parsedate_to_datetime(value)
            if when.tzinfo is None:
                return attempt
            seconds = when.timestamp() - time.time()
        except (ValueError, OSError, OverflowError):
            return attempt
    return max(attempt, seconds)


def fetch(url, path, digest, download, max_bytes=16_000_000, *, exact_size=False, fallback_url=None,
          fallback_statuses=(503, 504)):
    """Use the alternate only after every primary request returned an eligible status at the exact URL."""
    if (path.is_file() and not path.is_symlink() and (not exact_size or path.stat().st_size == max_bytes)
            and sha(path) == digest):
        return path
    if path.exists() or path.is_symlink() or not download:
        raise ValueError(f"Missing or changed checked input {path.name}")
    retry_statuses = fallback_statuses if fallback_url else (503,)
    for attempt in range(1, CONNECTION_ATTEMPTS + 1):
        delay = attempt
        try:
            response = urllib.request.urlopen(url, timeout=60)
            break
        except HTTPError as error:
            error.add_note(f"Ubuntu archive input: {url}")
            error.close()
            # A redirected error does not establish repeated unavailability of the requested package.
            if error.geturl() != url:
                fallback_url = None
            if (error.code not in retry_statuses or (attempt == CONNECTION_ATTEMPTS and fallback_url is None)
                    or urlsplit(error.geturl())[:2] != urlsplit(url)[:2]):
                raise
            delay = retry_delay(error.headers.get("Retry-After"), attempt)
            if delay > MAX_RETRY_AFTER_SECONDS:
                raise
            if attempt == CONNECTION_ATTEMPTS:
                print(f"Fetching {path.name} from {urlsplit(fallback_url).netloc} after HTTP {error.code} "
                      f"from {urlsplit(url).netloc}", flush=True)
                return fetch(fallback_url, path, digest, download, max_bytes, exact_size=exact_size)
        except RemoteDisconnected as error:
            fallback_url = None
            if attempt == CONNECTION_ATTEMPTS:
                raise RemoteDisconnected(
                    f"Ubuntu closed the connection before sending headers for {path.name} on all {attempt} attempts"
                ) from error
        time.sleep(delay)
    with response as data, tempfile.NamedTemporaryFile(dir=path.parent) as temp:
        if urlsplit(data.geturl())[:2] != urlsplit(url)[:2]:
            raise ValueError("Unexpected Ubuntu archive redirect")
        while chunk := data.read(262144):
            if temp.tell() + len(chunk) > max_bytes:
                raise ValueError("Oversize archive file")
            temp.write(chunk)
        temp.flush()
        if exact_size and temp.tell() != max_bytes:
            raise ValueError(f"Unexpected Ubuntu input size for {path.name}")
        if sha(Path(temp.name)) != digest:
            raise ValueError(f"Unexpected Ubuntu input {path.name}")
        os.link(temp.name, path)
    return path


def source_inputs(download):
    cache = BASE / "cache"
    cache.mkdir(parents=True, exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda entry: fetch(snapshot_url(SOURCE_SNAPSHOT, POOL + entry[0]), cache / entry[0], entry[1], download),
                      ORIGINALS.items()))
    if sha(PATCH) != PATCH_SHA:
        raise ValueError("Changed upstream flock implementation")
    return cache
