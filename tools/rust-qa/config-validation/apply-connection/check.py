"""Observe the product apply path on three ephemeral numeric TLS loopback peers."""
import argparse
from contextlib import ExitStack, contextmanager
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import re
import ssl
import subprocess
import sys
import tempfile
import threading

# Embedded Windows Python uses an isolated search path.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import ARTIFACTS, HERE, QA, checked_sources, digest, fresh
sys.path.insert(0, str(QA / "realtime"))
from verify import make_trust, peer, proxy_environment, server_context


SCENARIOS = {
    "first": [("server/ping", 200), ("albums", 403)],
    "second": [("server/ping", 404), ("server-info/ping", 404), ("server-info", 401), ("albums", 204)],
    "invalid": [],
}


def key_digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


class Observer(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_):
        pass

    def handle_request(self):
        origin = self.server
        key = self.headers.get_all("x-api-key", [])
        row = {"method": self.command, "path": self.path, "host": self.headers.get("Host"),
               "keySha256": [key_digest(value) for value in key], "userAgent": self.headers.get("User-Agent"),
               "hasAuthorization": "Authorization" in self.headers, "requestBytes": self.headers.get("Content-Length", "0"),
               "tls": self.connection.version()}
        index = len(origin.observed)
        origin.observed.append(row)
        plan = SCENARIOS.get(origin.scenario, ())
        status = 500
        if index < len(plan) and self.command == "GET" and self.path == f"/{origin.scenario}/api/{plan[index][0]}":
            status = plan[index][1]
        row["status"] = status
        self.send_response(status)
        self.send_header("Content-Length", "0")
        self.end_headers()

    do_GET = do_POST = do_DELETE = do_PATCH = do_PUT = do_HEAD = handle_request


class PermissionObserver(BaseHTTPRequestHandler):
    """Check the ordinary application against the signed client's request shapes."""

    protocol_version = "HTTP/1.1"
    ids = b'{"ids":["not-a-valid-id"]}'
    album_ids = b'{"albumId":"not-a-valid-id","ids":["not-a-valid-id"]}'
    plan = (
        ("GET", "server/ping", None, 200),
        ("GET", "albums", None, 200),
        ("POST", "assets", "multipart", 400),
        ("GET", "albums", None, 200),
        ("POST", "albums", b"{}", 400),
        ("PUT", "albums/not-a-valid-id/assets", ids, 404),
        ("POST", "albums/not-a-valid-id/assets", ids, 405),
        ("PUT", "albums/assets", album_ids, 404),
        ("POST", "albums/assets", album_ids, 400),
        ("GET", "assets/not-a-valid-id/original", None, 200),
        ("POST", "search/metadata", b'{"isNotInAlbum":true,"size":1}', 200),
        ("DELETE", "assets", b'{"ids":["not-a-valid-id"],"force":false}', 403),
        ("DELETE", "albums/not-a-valid-id/assets", ids, 200),
        ("DELETE", "albums/not-a-valid-id", None, 200),
        ("PATCH", "albums/not-a-valid-id", b'{"albumName":"probe"}', 200),
    )

    def log_message(self, *_):
        pass

    def handle_request(self):
        origin = self.server
        index = len(origin.observed)
        length = self.headers.get("Content-Length", "0")
        if index >= len(self.plan) or not length.isdecimal() or int(length) > 256:
            origin.errors.append("Unexpected permission request or oversized body")
            self.send_error(400)
            return
        method, route, expected, status = self.plan[index]
        body = self.rfile.read(int(length))
        types = self.headers.get_all("Content-Type", [])
        if expected == "multipart":
            pattern = r'multipart/form-data; boundary="([0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12})"'
            marker = re.fullmatch(pattern, types[0]) if len(types) == 1 else None
            body_ok = marker is not None and body == f"--{marker[1]}\r\n\r\n--{marker[1]}--\r\n".encode()
        else:
            body_ok = types == ([] if expected is None else ["application/json; charset=utf-8"]) and body == (expected or b"")
        matched = (self.command == method and self.path == "/second/api/" + route and body_ok
                   and "Transfer-Encoding" not in self.headers and "Authorization" not in self.headers
                   and self.headers.get_all("x-api-key") == ["synthetic-second"]
                   and self.headers.get_all("User-Agent") == ["immich-folder-watch-gui/3.0.4"]
                   and self.headers.get("Host") == f"127.0.0.1:{origin.server_port}")
        origin.observed.append({"method": self.command, "path": self.path, "contentType": types,
                                "bodySha256": hashlib.sha256(body).hexdigest(), "bytes": len(body),
                                "tls": self.connection.version(), "matched": matched, "status": status})
        if not matched:
            origin.errors.append("Invalid permission request at " + route)
        self.send_response(status if matched else 400)
        self.send_header("Content-Length", "0")
        self.end_headers()

    do_GET = do_POST = do_DELETE = do_PATCH = do_PUT = handle_request


def profile(folder, name, port, *, upload_only=False):
    directory = folder / name
    directory.mkdir(mode=0o700)
    (directory / "qa.marker").write_bytes(b"ifw-apply-connection-qa-v1")
    (directory / "Média").mkdir(mode=0o700)
    named_album = "'  Travel  '" if name == "second" else "''"
    mode = "'upload'" if upload_only else ("' SYNC '" if name == "second" else "'unknown'")
    insecure = "true" if name == "second" else "false"
    # The second profile gets a new URL and key in the editor before Apply.
    stored = "previous" if name == "second" else name
    text = (f"immich:\n  serverApiUrl: ' https://127.0.0.1:{port}/{stored}/api '\n"
            f"  apiKey: ' synthetic-{stored} '\n  allowInsecureHttp: {insecure}\n"
            f"watch:\n  extensions: [JPG]\n  sources: [{{path: 'Média', albumName: {named_album}, syncMode: {mode}}}]\n"
            f"retry: {{maxAttempts: {0 if name == 'invalid' else 3}}}\n")
    raw = (b"\xff\xfe" + text.encode("utf-16-le")) if name == "second" else b"\xef\xbb\xbf" + text.encode("utf-8")
    config = directory / "config.yaml"
    with config.open("xb") as handle:
        handle.write(raw)
    config.chmod(0o600)
    return digest(config)


@contextmanager
def platform_trust(out, der, disposable_windows_user):
    fingerprint = hashlib.sha256(der).hexdigest()
    if os.name != "nt":
        certificates = out / "empty-ca-directory"
        certificates.mkdir(mode=0o700)
        yield {"SSL_CERT_FILE": str(out / "ca.crt"), "SSL_CERT_DIR": str(certificates)}, {
            "scope": "process", "caDerSha256": fingerprint}
        return
    if not disposable_windows_user:
        raise ValueError("Windows platform trust requires --disposable-windows-user")
    certificate = out / "ca.der"
    certificate.write_bytes(der)
    shell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"

    def store(operation):
        # The disposable account can need time to inspect the public certificate
        # in the Windows confirmation dialog for a store change.
        timeout = 120 if operation in ("add", "remove") else 30
        subprocess.run([str(shell), "-NoLogo", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                        "-File", HERE / "windows-trust.ps1", operation, certificate, fingerprint],
                       check=True, timeout=timeout, stdin=subprocess.DEVNULL)

    store("absent")
    receipt = {"scope": "CurrentUser/Root", "caDerSha256": fingerprint, "absentBefore": True,
               "helper": digest(HERE / "windows-trust.ps1")}
    try:
        store("add")
        store("present")
        receipt["publicOnly"] = True
        yield {}, receipt
    finally:
        store("remove")
        store("absent")
        receipt["absentAfter"] = True
        (out / "windows-trust.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")


def checked_binary(build, binary, expected):
    if build:
        build = build.absolute()
        if build != build.resolve() or build == ARTIFACTS or not build.is_relative_to(ARTIFACTS):
            raise ValueError("Use the native build in a private repository artifacts/rust directory")
        if os.name != "nt" and (build.stat().st_uid != os.geteuid() or build.stat().st_mode & 0o077):
            raise ValueError("Use a private build directory owned by this user")
        receipt = build / "build.json"
        if not receipt.is_file() or receipt.is_symlink():
            raise ValueError("Expected the original native build receipt")
        manifest = json.loads(receipt.read_bytes())
        if checked_sources() != manifest["firstPartySources"]:
            raise ValueError("The native build sources changed")
        binary, expected, origin = Path(manifest["program"]), manifest["programSha256"], digest(receipt)
    else:
        origin = None
    binary = binary.absolute()
    if binary != binary.resolve() or not binary.is_file() or not expected or digest(binary) != expected:
        raise ValueError("The native Cargo test does not match its compiler archive")
    return binary, origin


class UntrustedPeer(HTTPServer):
    """Record the TLS alert before HTTPServer discards an unsuccessful accept."""

    def __init__(self, context):
        super().__init__(("127.0.0.1", 0), Observer)
        self.context = context
        self.scenario = "untrusted"
        self.observed = []
        self.client_hellos = 0
        self.accepted_tls = 0
        self.alerts = []
        self.context.set_servername_callback(self.hello)

    def hello(self, *_):
        self.client_hellos += 1

    def get_request(self):
        sock, address = super().get_request()
        try:
            sock.settimeout(5)
            connection = self.context.wrap_socket(sock, server_side=True)
        except OSError as error:
            sock.close()
            self.alerts.append(getattr(error, "reason", None))
            raise
        self.accepted_tls += 1
        return connection, address


def run_test(binary, out, test, ports, trust_env):
    # An explicit bypassed loopback proxy keeps Windows out of system proxy discovery.
    env = {**proxy_environment(out), **trust_env, "HTTPS_PROXY": f"http://127.0.0.1:{ports[0]}",
           "NO_PROXY": "127.0.0.1", "IFW_APPLY_FIXTURE": str(out), "IFW_APPLY_PORTS": ",".join(ports)}
    with (out / "process.log").open("xb") as log:
        result = subprocess.run([binary, "--exact", test, "--ignored", "--test-threads=1"], cwd=out, env=env,
                                timeout=75, stdout=log, stderr=subprocess.STDOUT)
    return result.returncode == 0 and f"test {test} ... ok" in (out / "process.log").read_text()


def require_absent_root(der):
    if any(encoded == "x509_asn" and certificate == der for certificate, encoded, _ in ssl.enum_certificates("ROOT")):
        raise ValueError("The fresh fixture root is already trusted on Windows")


def untrusted_trial(binary, out, temp, der):
    trust = {"scope": "system-default", "caDerSha256": hashlib.sha256(der).hexdigest()}
    if os.name == "nt":
        require_absent_root(der)
        trust.update(store="ROOT", absentBefore=True)
    # Present a complete, correctly named server chain, including its untrusted issuer.
    leaf = (temp / "peer-3.crt").read_bytes()
    (out / "leaf.crt").write_bytes(leaf)
    chain = temp / "chain.pem"
    chain.write_bytes(leaf + (out / "ca.crt").read_bytes())
    test = "ordinary_apply_rejects_an_untrusted_tls_peer"
    with UntrustedPeer(server_context(chain, temp / "peer.key")) as server:
        port = server.server_port
        config = profile(out, "untrusted", port)
        thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
        thread.start()
        try:
            passed = run_test(binary, out, test, [str(port)], {})
        finally:
            server.shutdown()
            thread.join()
        case = {"port": port, "clientHellos": server.client_hellos, "acceptedTls": server.accepted_tls,
                "tlsAlerts": server.alerts, "requests": server.observed, "configSha256": config}
    if os.name == "nt":
        require_absent_root(der)
        trust.update(absentAfter=True)
    (out / "peer.json").write_text(json.dumps({"untrusted": case}, indent=2) + "\n")
    if (not passed or case["clientHellos"] != 3 or case["tlsAlerts"] != ["TLSV1_ALERT_UNKNOWN_CA"] * 3
            or case["acceptedTls"] or case["requests"] or digest(out / "untrusted/config.yaml") != config):
        raise ValueError("Expected three unknown-CA alerts and zero completed TLS or HTTP requests; see peer.json")
    return test, trust, {"untrusted": case}


def trusted_trial(binary, out, temp, ca_der, disposable_windows_user):
    checks = {}
    with ExitStack() as stack:
        trust_env, trust = stack.enter_context(platform_trust(out, ca_der, disposable_windows_user))
        peers = {}
        ports = []
        for name in SCENARIOS:
            # Each peer installs its own ClientHello observer on its TLS context.
            context = server_context(temp / "peer-3.crt", temp / "peer.key")
            listener = stack.enter_context(peer(name, tls=context, handler=Observer))
            listener.observed = []
            peers[name] = listener
            port = listener.server_port
            ports.append(str(port))
            checks[name] = {"port": port, "configSha256": profile(out, name, port)}

        test = "two_checked_drafts_and_a_local_refusal"
        passed = run_test(binary, out, test, ports, trust_env)
        for name, origin in peers.items():
            checks[name].update(tcp=origin.accepted_connections, tlsHello=origin.tls_client_hello.is_set(), requests=origin.observed)
        (out / "peer.json").write_text(json.dumps(checks, indent=2) + "\n")
        if not passed:
            raise RuntimeError("The apply/transport subject failed; see process.log and peer.json")

        for name, calls in SCENARIOS.items():
            case = checks[name]
            rows = case["requests"]
            if (len(rows) != len(calls) or case["tlsHello"] != bool(calls) or bool(case["tcp"]) != bool(calls)
                    or digest(out / name / "config.yaml") != case["configSha256"]):
                raise ValueError("Unexpected connections or changed configuration for " + name)
            for row, (route, status) in zip(rows, calls, strict=True):
                if (row["method"] != "GET" or row["path"] != f"/{name}/api/{route}" or row["status"] != status
                        or row["host"] != f"127.0.0.1:{case['port']}" or row["keySha256"] != [key_digest("synthetic-" + name)]
                        or row["hasAuthorization"] or row["requestBytes"] != "0" or row["tls"] not in ("TLSv1.2", "TLSv1.3")
                        or row["userAgent"] != "immich-folder-watch-gui/3.0.4"):
                    raise ValueError("Unexpected observed HTTP request for " + name)
        # Exercise the whole edited draft during the same temporary CA installation.
        for name, test_name, upload_only in (
            ("permissions", "edited_draft_checks_all_permissions_with_the_original_key", False),
            ("optional-delete", "optional_delete_denial_allows_the_checked_upload_profile", True),
        ):
            folder = out / name
            folder.mkdir(mode=0o700)
            (folder / "qa.marker").write_bytes((out / "qa.marker").read_bytes())
            context = server_context(temp / "peer-3.crt", temp / "peer.key")
            with peer("permissions", tls=context, handler=PermissionObserver) as listener:
                listener.observed, listener.errors = [], []
                config = profile(folder, "second", listener.server_port, upload_only=upload_only)
                complete = run_test(binary, folder, test_name, [str(listener.server_port)], trust_env)
                (folder / "peer.json").write_text(json.dumps(listener.observed, indent=2) + "\n")
                if (not complete or listener.errors or len(listener.observed) != len(PermissionObserver.plan)
                        or not listener.tls_client_hello.is_set() or digest(folder / "second/config.yaml") != config):
                    raise ValueError(f"Permission check failed in {folder.name}; see peer.json and process.log")
    return test, trust, checks


def trial(build, binary, expected, destination, disposable_windows_user, system_untrusted=False):
    binary, build_hash = checked_binary(build, binary, expected)
    if os.name == "nt" and not (disposable_windows_user or system_untrusted):
        raise ValueError("Run the Windows trial only on a disposable account with --disposable-windows-user")
    # The archived guest executable writes only into a new child of the caller's
    # disposable QA results directory. Create it once, without touching siblings.
    if build is None and destination.absolute().is_relative_to(ARTIFACTS):
        destination = destination.absolute()
    out = fresh(destination, external=build is None)
    (out / "qa.marker").write_bytes(b"ifw-apply-connection-qa-v1")
    with tempfile.TemporaryDirectory(dir=out) as temporary:
        temp = Path(temporary)
        _, leaves = make_trust(temp)
        # No CA private key survives into the trust-store phase.
        (temp / "ca.key").unlink()
        (temp / "other.key").unlink()
        (out / "ca.crt").write_bytes((temp / "ca.crt").read_bytes())
        ca_der = ssl.PEM_cert_to_DER_cert((out / "ca.crt").read_text("ascii"))
        if system_untrusted:
            test, trust, checks = untrusted_trial(binary, out, temp, ca_der)
        else:
            test, trust, checks = trusted_trial(binary, out, temp, ca_der, disposable_windows_user)
    report = {"build": build_hash, "trust": trust, "program": digest(binary), "peer": digest(out / "peer.json"),
              "testLog": digest(out / "process.log"), "caPem": digest(out / "ca.crt"), "serverCertificateDer": leaves["127.0.0.1"],
              "observer": digest(Path(__file__)), "loopbackFixture": digest(QA / "realtime/verify.py"),
              "files": {n: r["configSha256"] for n, r in checks.items()}, "test": test,
              "requests": {n: len(r["requests"]) for n, r in checks.items()}}
    if not system_untrusted:
        for field, name in (("permissionCheck", "permissions"), ("optionalDelete", "optional-delete")):
            report[field] = {member: digest(out / name / member)
                             for member in ("peer.json", "process.log", "second/config.yaml")}
    (out / "result.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    print("Application TLS checks passed. See result.json.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--build", type=Path, help="Directory containing the normal Cargo build receipt")
    source.add_argument("--binary", type=Path, help="Native Cargo test from a verified compiler archive")
    parser.add_argument("--sha256", help="Expected SHA-256, required with --binary")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--system-untrusted", action="store_true", help="Observe certificate refusal with the normal OS verifier")
    mode.add_argument("--disposable-windows-user", action="store_true",
                        help="Temporarily trust the generated public CA in the disposable account")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if bool(args.binary) != bool(args.sha256):
        parser.error("Supply --sha256 only and always with --binary")
    trial(args.build, args.binary, args.sha256, args.output, args.disposable_windows_user, args.system_untrusted)
