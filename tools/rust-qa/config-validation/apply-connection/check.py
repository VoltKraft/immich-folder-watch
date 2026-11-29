"""Observe the product apply path on three ephemeral numeric TLS loopback peers."""
import argparse
from contextlib import ExitStack, contextmanager
import hashlib
from http.server import BaseHTTPRequestHandler
import json
import os
from pathlib import Path
import ssl
import subprocess
import sys
import tempfile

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
        plan = SCENARIOS[origin.scenario]
        status = 500
        if index < len(plan) and self.command == "GET" and self.path == f"/{origin.scenario}/api/{plan[index][0]}":
            status = plan[index][1]
        row["status"] = status
        self.send_response(status)
        self.send_header("Content-Length", "0")
        self.end_headers()

    do_GET = do_POST = do_DELETE = do_PATCH = do_PUT = do_HEAD = handle_request


def profile(folder, name, port):
    directory = folder / name
    directory.mkdir(mode=0o700)
    (directory / "qa.marker").write_bytes(b"ifw-apply-connection-qa-v1")
    (directory / "Média").mkdir(mode=0o700)
    named_album = "'  Travel  '" if name == "second" else "''"
    mode = "' SYNC '" if name == "second" else "'unknown'"
    insecure = "true" if name == "second" else "false"
    text = (f"immich:\n  serverApiUrl: ' https://127.0.0.1:{port}/{name}/api '\n"
            f"  apiKey: ' synthetic-{name} '\n  allowInsecureHttp: {insecure}\n"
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
        subprocess.run([str(shell), "-NoLogo", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                        "-File", HERE / "windows-trust.ps1", operation, certificate, fingerprint],
                       check=True, timeout=30, stdin=subprocess.DEVNULL)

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


def trial(build, binary, expected, destination, disposable_windows_user):
    binary, build_hash = checked_binary(build, binary, expected)
    if os.name == "nt" and not disposable_windows_user:
        raise ValueError("Run the Windows trial only on a disposable account with --disposable-windows-user")
    # The archived guest executable writes only into a new child of the caller's
    # disposable QA results directory. Create it once, without touching siblings.
    if build is None and destination.absolute().is_relative_to(ARTIFACTS):
        destination = destination.absolute()
    out = fresh(destination, external=build is None)
    (out / "qa.marker").write_bytes(b"ifw-apply-connection-qa-v1")
    checks = {}
    with tempfile.TemporaryDirectory(dir=out) as temporary, ExitStack() as stack:
        temp = Path(temporary)
        _, leaves = make_trust(temp)
        # No CA private key survives into the trust-store phase.
        (temp / "ca.key").unlink()
        (temp / "other.key").unlink()
        (out / "ca.crt").write_bytes((temp / "ca.crt").read_bytes())
        ca_der = ssl.PEM_cert_to_DER_cert((out / "ca.crt").read_text("ascii"))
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

        # An explicit, bypassed proxy keeps the Windows child out of system proxy discovery.
        env = {**proxy_environment(out), **trust_env, "HTTPS_PROXY": f"http://127.0.0.1:{ports[0]}",
               "NO_PROXY": "127.0.0.1", "IFW_APPLY_FIXTURE": str(out), "IFW_APPLY_PORTS": ",".join(ports)}
        test = "two_checked_drafts_and_a_local_refusal"
        with (out / "process.log").open("xb") as log:
            result = subprocess.run([binary, "--exact", test, "--ignored", "--test-threads=1"], cwd=out, env=env,
                                    timeout=75, stdout=log, stderr=subprocess.STDOUT)
        for name, origin in peers.items():
            checks[name].update(tcp=origin.accepted_connections, tlsHello=origin.tls_client_hello.is_set(), requests=origin.observed)
        (out / "peer.json").write_text(json.dumps(checks, indent=2) + "\n")
        if result.returncode or f"test {test} ... ok" not in (out / "process.log").read_text():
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
    report = {"build": build_hash, "trust": trust, "program": digest(binary), "peer": digest(out / "peer.json"),
              "testLog": digest(out / "process.log"), "caPem": digest(out / "ca.crt"), "serverCertificateDer": leaves["127.0.0.1"],
              "observer": digest(Path(__file__)), "loopbackFixture": digest(QA / "realtime/verify.py"),
              "files": {n: r["configSha256"] for n, r in checks.items()}, "test": test,
              "requests": {n: len(r["requests"]) for n, r in checks.items()}}
    (out / "result.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--build", type=Path, help="Directory containing the normal Cargo build receipt")
    source.add_argument("--binary", type=Path, help="Native Cargo test from a verified compiler archive")
    parser.add_argument("--sha256", help="Expected SHA-256, required with --binary")
    parser.add_argument("--disposable-windows-user", action="store_true",
                        help="Temporarily trust the generated public CA in the disposable account")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if bool(args.binary) != bool(args.sha256):
        parser.error("Supply --sha256 only and always with --binary")
    trial(args.build, args.binary, args.sha256, args.output, args.disposable_windows_user)
