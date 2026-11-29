"""Observe the product apply path on three ephemeral numeric TLS loopback peers."""
import argparse
from contextlib import ExitStack
import hashlib
from http.server import BaseHTTPRequestHandler
import json
import os
from pathlib import Path
import ssl
import subprocess
import sys
import tempfile

from build import ARTIFACTS, HERE, QA, ROOT, digest, fresh
sys.path.insert(0, str(QA / "realtime"))
from verify import make_trust, peer, proxy_environment


SCENARIOS = {
    "first": [("server/ping", 200), ("albums", 403)],
    "second": [("server/ping", 404), ("server-info/ping", 401), ("albums", 204)],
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


def trial(build, destination):
    build = build.absolute()
    if build != build.resolve() or build == ARTIFACTS or not build.is_relative_to(ARTIFACTS.resolve()):
        raise ValueError("Use the native build in a private repository artifacts/rust directory")
    info = build.stat()
    if not build.is_dir() or info.st_uid != os.geteuid() or info.st_mode & 0o077:
        raise ValueError("Use a private build directory owned by this user")
    binary = build / "apply-connection"
    for path in (binary, build / "build.json"):
        if path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1:
            raise ValueError("Expected ordinary build outputs")
    manifest = json.loads((build / "build.json").read_bytes())
    if digest(binary) != manifest["programSha256"] or digest(HERE / "subject.rs") != manifest["firstPartySources"][str((HERE / "subject.rs").relative_to(ROOT))]:
        raise ValueError("The binary or its single-process subject differs from the compiler receipt")
    out = fresh(destination)
    (out / "qa.marker").write_bytes(b"ifw-apply-connection-qa-v1")
    checks = {}
    with tempfile.TemporaryDirectory(dir=out) as temporary, ExitStack() as stack:
        temp = Path(temporary)
        _, leaves = make_trust(temp)
        (out / "ca.crt").write_bytes((temp / "ca.crt").read_bytes())
        peers = {}
        ports = []
        for name in SCENARIOS:
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.load_cert_chain(temp / "peer-3.crt", temp / "peer.key")
            listener = stack.enter_context(peer(name, tls=context, handler=Observer))
            listener.observed = []
            peers[name] = listener
            port = listener.server_port
            ports.append(str(port))
            checks[name] = {"port": port, "configSha256": profile(out, name, port)}

        env = {**proxy_environment(out), "IFW_APPLY_FIXTURE": str(out), "IFW_APPLY_PORTS": ",".join(ports)}
        test = "apply_connection::two_checked_drafts_and_a_local_refusal"
        with (out / "process.log").open("xb") as log:
            result = subprocess.run([binary, "--exact", test, "--test-threads=1"], cwd=out, env=env,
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
    report = {"build": digest(build / "build.json"), "program": digest(binary), "peer": digest(out / "peer.json"),
              "testLog": digest(out / "process.log"), "caPem": digest(out / "ca.crt"), "serverCertificateDer": leaves["127.0.0.1"],
              "observer": digest(Path(__file__)), "loopbackFixture": digest(QA / "realtime/verify.py"),
              "files": {n: r["configSha256"] for n, r in checks.items()}, "test": test,
              "requests": {n: len(r["requests"]) for n, r in checks.items()}}
    (out / "result.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    trial(args.build, args.output)
