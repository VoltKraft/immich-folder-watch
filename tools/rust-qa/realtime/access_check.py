"""Exercise the product's reachability and first key GET against a numeric loopback peer."""

import argparse
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import platform
import select
import socket
import subprocess
import sys
import tempfile

# The embedded Windows QA interpreter does not add the script directory.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify import Handler, make_trust, peer, proxy_environment


API = "/reverse/Media/API/"
PING = "server/ping"
SECOND = "server-info/ping"
THIRD = "server-info"
ALBUMS = "albums"
AGENT = "immich-folder-watch-gui/3.0.4"
UNCHECKED = "Not checked because the URL could not be verified."


@dataclass(frozen=True)
class Reply:
    route: str
    status: int
    body: bytes = b""
    content_type: str = "text/plain"
    hold_final_chunk: bool = False


class GetHandler(Handler):
    def parse_request(self):
        if not super().parse_request():
            return False
        if self.command != "GET":
            self.server.errors.append("Unexpected method " + self.command)
            self.send_error(405)
            return False
        return True

    def do_GET(self):
        origin = self.server
        index = len(origin.requests)
        key_ok = self.headers.get_all("x-api-key") == ["synthetic"]
        agent_ok = self.headers.get_all("User-Agent") == [AGENT]
        no_body = self.headers.get("Content-Length") in (None, "0") and "Transfer-Encoding" not in self.headers
        origin.requests.append({"method": self.command, "path": self.path, "keyMatched": key_ok,
                                "userAgentMatched": agent_ok, "noRequestBody": no_body})
        if index >= len(origin.replies) or self.path != API + origin.replies[index].route:
            origin.errors.append("Unexpected path " + self.path)
            self.send_error(404)
            return
        if not key_ok or not agent_ok or not no_body:
            origin.errors.append("Unexpected GET headers")
        reply = origin.replies[index]
        self.send_response(reply.status)
        self.send_header("Content-Type", reply.content_type)
        if reply.status == 302:
            self.send_header("Location", f"https://127.0.0.1:{origin.redirect_port}/elsewhere")
        if reply.hold_final_chunk:
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            self.wfile.write(f"{len(reply.body):x}\r\n".encode("ascii") + reply.body + b"\r\n")
            self.wfile.flush()
            # The peer keeps the final chunk outstanding until the client has returned.
            origin.stopping.wait(30)
            self.close_connection = True
        else:
            self.send_header("Content-Length", str(len(reply.body)))
            self.end_headers()
            self.wfile.write(reply.body)


def url_failed(message):
    return {"next": "UrlFailed", "urlState": "Failed", "urlMessage": message,
            "keyState": "NotChecked", "keyMessage": UNCHECKED}


def reached(route=PING, *, next_step="PermissionChecksRequired"):
    key_state, key_message = {
        "PermissionChecksRequired": ("Passed", "API key accepted by Immich."),
        "KeyRejected": ("Failed", "Immich rejected the API key."),
        "KeyFallbackRequired": ("Checking", ""),
    }[next_step]
    return {"next": next_step, "urlState": "Passed", "urlMessage": f"Immich URL reached successfully via '{route}'.",
            "keyState": key_state, "keyMessage": key_message}


def run_case(executable, directory, name, replies, expected, tls, root, policy="https", operation="access-get"):
    with socket.socket() as destination, peer(name, api=API, tls=tls, handler=GetHandler) as origin:
        # A second local origin accepts no TLS or HTTP data. A queued connection alone fails the check.
        destination.bind(("127.0.0.1", 0))
        destination.listen()
        origin.redirect_port = destination.getsockname()[1]
        origin.requests = []
        origin.replies = replies
        if tls is not None:
            def count_hello(connection, server_name, context):
                origin.mark("clientHello")

            tls.set_servername_callback(count_hello)
        scheme = "https" if tls is not None else "http"
        url = f"{scheme}://127.0.0.1:{origin.server_port}{API}"
        result = subprocess.run([str(executable), operation, url, policy, str(root)], cwd=directory,
                                env=proxy_environment(directory), capture_output=True, timeout=15)
        if select.select([destination], [], [], 0)[0]:
            raise ValueError("The client connected to the redirect destination")
        if origin.errors or origin.counts["httpRequests"] != len(replies) or len(origin.requests) != len(replies):
            raise ValueError(f"Unexpected exchange in {name}: {origin.errors}, {origin.requests}")
        if operation == "access-get-nonascii" and origin.accepted_connections:
            raise ValueError("A non-ASCII header must be rejected before sending")
        if name == "http-without-opt-in":
            if result.returncode == 0 or result.stdout or result.stderr.strip() != b"Origin" or origin.accepted_connections:
                raise ValueError("Plain HTTP must be rejected before connecting")
            response = {"refused": "Origin"}
        else:
            if result.returncode != 0 or result.stderr:
                raise ValueError(f"Client failed in {name} (exit {result.returncode}, stderr {result.stderr[:160]!r})")
            response = json.loads(result.stdout)
            if name == "untrusted-tls":
                if origin.counts["clientHello"] != 3:
                    raise ValueError("Expected three TLS attempts and zero HTTP requests")
                detail = response.get("urlMessage", "")
                prefix = f"URL check failed. URL check failed for '{THIRD}': "
                if not detail.startswith(prefix) or not detail[len(prefix):] or "synthetic" in detail:
                    raise ValueError("Missing credential-free final TLS failure")
                expected = url_failed(detail)
            if response != expected:
                raise ValueError(f"Unexpected access result in {name}: {response!r}")
        return {"requests": origin.requests, "connections": origin.accepted_connections, "clientHello": origin.counts["clientHello"],
                "redirectConnected": False, "result": response}


def run(executable, output):
    executable = executable.resolve(strict=True)
    with executable.open("rb") as stream:
        binary = hashlib.file_digest(stream, "sha256").hexdigest()
    report = {"probeSha256": binary, "platform": platform.system(), "machine": platform.machine(), "cases": {}}
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="ifw-access-") as tmp:
        directory = Path(tmp)
        contexts, certificates = make_trust(directory)
        tls = contexts["127.0.0.1"]
        ca = directory / "ca.crt"
        report["serverCertificateDerSha256"] = certificates["127.0.0.1"]
        diagnostic = f"URL check failed on '{PING}' with HTTP "
        cases = [
            ("reverse-prefix", [Reply(PING, 200), Reply(ALBUMS, 204)], reached()),
            ("key-rejected", [Reply(PING, 401), Reply(ALBUMS, 401)], reached(next_step="KeyRejected")),
            ("key-accepted-forbidden", [Reply(PING, 403), Reply(ALBUMS, 403)], reached()),
            ("fallback", [Reply(PING, 404), Reply(SECOND, 404), Reply(THIRD, 200), Reply(ALBUMS, 404)],
             reached(THIRD, next_step="KeyFallbackRequired")),
            ("all-missing", [Reply(PING, 404), Reply(SECOND, 404), Reply(THIRD, 404)],
             url_failed(f"URL check failed. Endpoint '{THIRD}' was not found.")),
            ("redirect", [Reply(PING, 302, b"moved")], url_failed(diagnostic + "302: moved")),
            ("utf8-bom", [Reply(PING, 503, "\ufeff\ufeff Café\r\n".encode())],
             url_failed(diagnostic + "503:  Café\r\n")),
            ("latin1", [Reply(PING, 500, b"Gr\xfc\xdfe", 'text/plain; charset="iso-8859-1"')],
             url_failed(diagnostic + "500: Grüße")),
            ("unknown-charset", [Reply(PING, 200, b"text", "text/plain; charset=fixture-unknown"),
                                 Reply(SECOND, 200), Reply(ALBUMS, 401)], reached(SECOND, next_step="KeyRejected")),
            ("bounded-unfinished-chunk", [Reply(PING, 500, b" " * 65_535 + b"x", hold_final_chunk=True)],
             url_failed(diagnostic + "500: " + " " * 256)),
        ]
        trials = [(name, replies, expected, tls, ca, "https") for name, replies, expected in cases]
        trials.extend([
            ("untrusted-tls", [], None, tls, "-", "https"),
            ("http-without-opt-in", [], None, None, "-", "https"),
            ("http-opt-in", [Reply(PING, 200), Reply(ALBUMS, 200)], reached(), None, "-", "allow-http"),
            ("nonascii-key", [], url_failed(f"URL check failed. URL check failed for '{THIRD}': "
                                            "Request headers must contain only ASCII characters."),
             tls, ca, "https", "access-get-nonascii"),
        ])
        for name, *parameters in trials:
            try:
                report["cases"][name] = run_case(executable, directory, name, *parameters)
            except Exception as error:
                report["failure"] = {"case": name, "error": str(error)}
                raise
            finally:
                output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--probe", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    print(f"Passed {len(run(args.probe, args.output)['cases'])} access-check cases")
