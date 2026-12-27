"""Run or replay the native namespace-refusal comparison with the original stock server."""

import argparse
import base64
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import hashlib
import http.client
import io
import json
from pathlib import Path
import platform
import re
import subprocess
from urllib.parse import parse_qs, urlsplit


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
ASSESSMENT = ROOT / "artifacts/rust/realtime-assessment"
STOCK = ASSESSMENT / "stock-socketio-01"
REFERENCE = ASSESSMENT / "direct-refusal-reference-02/manifest.json"
BUILD = ASSESSMENT / "namespace-refusal-57cd937"
SDK = ROOT / "artifacts/flatpak-local-2.11.2/sdk"
STOCK_DIGEST = "c19d22a02b6f691194f1320fe65362a8b46aa17c5d9997f5e9a00f4b33d37646"
HISTORICAL_DIGEST = "3cab46d8df9258a1bb4e8f3a4469d460be0bc32adcbeb6bc1234b7c66bddcdf2"
MODES = ("upgrade", "polling", "rejoin", "rejoin-polling")
CASES = [(client, mode, namespace) for client in ("signed", "historical", "candidate")
         for mode in MODES for namespace in ("/", "/collection")]


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def write(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def verify_inputs():
    assert digest(STOCK / "readback.json") == STOCK_DIGEST
    previous = read(STOCK / "readback.json")
    pins = previous["inputs"]
    for name in ("peer.js", "inside.py", "pnpm-lock.yaml", "packages.json"):
        assert digest(STOCK / name) == pins[name], name
    assert digest(REFERENCE) == pins["signedFixtureManifest"]
    signed = read(REFERENCE)
    package = STOCK / "signed-files"
    for name, expected in signed["assemblies"].items():
        assert digest(package / name) == expected, name
    for path, expected in signed["inputs"].items():
        name = Path(path).name
        if name in ("twice.dll", "immich-folder-watch.deps.json", "immich-folder-watch.runtimeconfig.json"):
            assert digest(package / name) == expected, name
    assert digest(SDK / "dotnet") == signed["inputs"][(SDK / "dotnet").relative_to(ROOT).as_posix()]
    files = {}
    for row in read(STOCK / "packages.json")["packages"].values():
        archive = STOCK / "archives" / (row["name"].replace("/", "_") + "-" + row["version"] + ".tgz")
        assert digest(archive) == row["archiveSha256"]
        for item in row["files"]:
            path = Path("node_modules", row["name"], item["path"])
            assert digest(STOCK / path) == item["sha256"], path
            files[path.as_posix()] = item["sha256"]
    assert len(files) == 363
    modules = previous["cases"][0]["loadedModuleSha256s"]
    assert len(modules) == 73 and modules == {name: files[name] for name in modules}
    assert all(case["loadedModuleSha256s"] == modules for case in previous["cases"])
    assert all((STOCK / "node_modules" / p).is_file() for p in ("socket.io/dist/socket.js", "engine.io/build/socket.js"))
    return previous, modules


def generate_peer(mode, middleware):
    # Reuse the pinned HTTP, transport listeners and client driver from the
    # original comparison. Replace its application-level abrupt loss scenario.
    original = (STOCK / "peer.js").read_text()
    listeners, application = original.split("let sequence=0;")
    _, ending = application.split("const mods=")
    listeners = listeners.replace('req.headers.host, "127.0.0.1:"+server.address().port',
                                  'req.headers.host, "127.0.0.1:"+ingress.address().port')
    if mode == "polling":
        listeners = listeners.replace("{ serveClient:false }", '{ serveClient:false, transports:["polling"] }')
    if mode == "rejoin-polling":
        listeners = listeners.replace("{ serveClient:false }",
                                      '{ serveClient:false, transports:["polling"], pingInterval:650, pingTimeout:1700 }')
    start = 'server.listen(0,"127.0.0.1",()=>record("ready",{port:server.address().port}));'
    assert start in ending
    ending = ending.replace(start, 'server.listen(0,"127.0.0.1",()=>ingress.listen(0,"127.0.0.1",'
                                    '()=>record("ready",{port:ingress.address().port})));')
    setup = f"const refuseAttempt = {2 if mode.startswith('rejoin') else 1};\n" if "refuseAttempt" in middleware else ""
    return listeners + setup + middleware + "\nconst mods=" + ending


def filename(client, mode, namespace):
    return f"{client}-{mode}-{namespace.strip('/') or 'root'}.json"


def capture(output, build, subject):
    client, mode, namespace = subject
    binary = build / ("after-probe" if client == "candidate" else "before-probe")
    command = ["bwrap", "--die-with-parent", "--new-session", "--unshare-all", "--clearenv",
               "--ro-bind", "/usr", "/usr", "--symlink", "usr/lib", "/lib",
               "--symlink", "usr/lib64", "/lib64", "--symlink", "usr/bin", "/bin",
               "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
               "--ro-bind", "/etc/ld.so.cache", "/etc/ld.so.cache"]
    for path, mount in ((STOCK / "node_modules", "/qa/node_modules"), (STOCK / "inside.py", "/qa/inside.py"),
                        (output / f"peer-{mode}.js", "/qa/peer.js"), (SDK, "/sdk"),
                        (STOCK / "signed-files", "/package"), (binary, "/binprobe")):
        command.extend(("--ro-bind", str(path.resolve(strict=True)), mount))
    command.extend(("--chdir", "/tmp", "--", "/usr/bin/python3", "-B", "/qa/inside.py",
                    "signed" if client == "signed" else "rust", namespace))
    result = subprocess.run(command, timeout=35, capture_output=True)
    path = output / filename(*subject)
    path.write_bytes(result.stdout)
    path.with_suffix(".stderr").write_bytes(result.stderr)
    if result.returncode:
        raise RuntimeError(f"{path.name} exited {result.returncode}: {result.stderr.decode()[-450:]}")


def tcp_streams(rows):
    streams = defaultdict(bytearray)
    for row in rows:
        if row["kind"] == "tcp":
            streams[(row["id"], row["direction"])].extend(base64.b64decode(row["base64"], validate=True))
    return streams


def wire_error(rows, mode, error, sid):
    streams = tcp_streams(rows)
    payload = ("4" + error).encode()
    matches = []
    for (connection, direction), outgoing in streams.items():
        if direction != "out":
            continue
        incoming = streams[(connection, "in")]
        if mode != "polling":
            # Each refusal is one uncompressed, unmasked RFC 6455 server text frame.
            marker = bytes([0x81, len(payload)]) + payload
            if marker not in outgoing:
                continue
            assert b"HTTP/1.1 101 " in outgoing
            upgraded = outgoing.split(b"HTTP/1.1 101 ", 1)[1].split(b"\r\n\r\n", 1)[1]
            assert upgraded.count(marker) == 1
        else:
            if payload not in outgoing:
                continue
            header = outgoing[:outgoing.index(payload)].rsplit(b"HTTP/1.1 200 ", 1)[-1]
            assert header.endswith(b"\r\n\r\n") and f"Content-Length: {len(payload)}\r\n".encode() in header
        requests = re.findall(rb"GET (/socket\.io/\?[^ ]+) HTTP/1\.1\r\n", incoming)
        queries = [parse_qs(urlsplit(target.decode()).query) for target in requests]
        transport = "polling" if mode == "polling" else "websocket"
        if mode == "rejoin":
            assert any("sid" not in q and q.get("transport") == [transport] for q in queries)
            assert f'"sid":"{sid}"'.encode() in upgraded[:upgraded.index(marker)]
        else:
            assert any(q.get("sid") == [sid] and q.get("transport") == [transport] for q in queries)
        matches.append(connection)
    assert len(matches) == 1, matches
    return matches[0]


def direct_client_frames(rows, connection):
    stream = bytes(tcp_streams(rows)[(connection, "in")])
    request, = re.findall(rb"GET /socket\.io/\?[^ ]*transport=websocket[^ ]* HTTP/1\.1\r\n", stream)
    data = stream.split(request, 1)[1].split(b"\r\n\r\n", 1)[1]
    frames = []
    while data:
        opcode, size = data[:2]
        assert opcode in (0x81, 0x88) and size & 0x80
        length = size & 0x7f
        assert length < 126 and len(data) >= 6 + length
        mask = data[2:6]
        frames.append((opcode & 0x0f, bytes(b ^ mask[i % 4] for i, b in enumerate(data[6:6 + length]))))
        data = data[6 + length:]
    return frames


class ResponseStream(io.BytesIO):
    """Let HTTPResponse finish one message while retaining subsequent keep-alive responses."""

    def makefile(self, *_):
        return self

    def close(self):
        pass


def stop_replies(rows, sid, prefix):
    replies = []
    streams = tcp_streams(rows)
    for (connection, direction), incoming in streams.items():
        if direction != "in":
            continue
        source = io.BytesIO(incoming)
        response_bytes = ResponseStream(streams.get((connection, "out"), b""))
        while line := source.readline():
            method, target, protocol = line.decode("ascii").split()
            assert protocol == "HTTP/1.1"
            headers = http.client.parse_headers(source)
            assert not headers.get("Transfer-Encoding")
            body = source.read(int(headers.get("Content-Length", 0)))
            # Closing a hanging GET may leave it without any response bytes.
            if response_bytes.tell() == len(response_bytes.getbuffer()):
                break
            response = http.client.HTTPResponse(response_bytes, method=method)
            response.begin()
            raw = response.read()
            params = parse_qs(urlsplit(target).query)
            if method == "POST" and body == ("41" + prefix).encode() and params.get("sid") == [sid]:
                assert urlsplit(target).path == "/socket.io/" and params["transport"] == ["polling"]
                assert headers.get_all("x-api-key") == ["synthetic"] and params["EIO"] == ["4"]
                replies.append(dict(connection=connection, packet=body.decode(), status=response.status, body=raw.decode()))
    return replies


def check_rejoin(path, trial, client, mode, namespace):
    rows = trial["server"]
    def events(kind):
        return [row for row in rows if row["kind"] == kind]
    polling = mode == "rejoin-polling"
    transport = "polling" if polling else "websocket"
    prefix = "" if namespace == "/" else namespace + ","
    first, refused, *later = events("admission")
    sid = refused["sid"]
    assert [first["attempt"], refused["attempt"]] == [1, 2] and first["sid"] != sid
    assert all(r["namespace"] == namespace for r in events("admission") + events("accepted"))
    assert [r["sid"] for r in events("owned-abrupt-loss")] == [first["sid"]]
    assert [r["transport"] for r in events("engine-open")[:2]] == ["polling", transport]
    error = '4' + prefix + '{"message":"synthetic admission temporarily refused"}'
    flush, = [r for r in events("flush") if {"type": "message", "data": error} in r["packets"]]
    assert flush["sid"] == sid and flush["transport"] == transport
    connection = wire_error(rows, "polling" if polling else "rejoin", error, sid)
    frames = [] if polling else direct_client_frames(rows, connection)
    inventory = [r for r in events("http") if r["url"] == namespace.rstrip("/") + "/api/albums"]
    assert all(r["synthetic"] and r["method"] == "GET" for r in inventory)
    assert inventory[0]["ms"] < flush["ms"] < inventory[-1]["ms"]
    closed = [r for r in events("ws-close") if r["sid"] == sid]
    assert len(closed) == int(not polling)
    posts = [r for r in events("disconnect-post") if r["sid"] == sid]
    pongs = [r for r in events("packet-in") if r["sid"] == sid and r["type"] == "pong"]
    join = (1, ("40" + prefix).encode())
    lines = Counter(trial["clientStdout"])
    if client == "historical":
        assert len(later) == 1 and later[0]["attempt"] == 3 and later[0]["sid"] not in (first["sid"], sid)
        assert [r["sid"] for r in events("accepted")] == [first["sid"], later[0]["sid"]]
        assert lines["Connected"] == lines["Event"] == 2 and lines["Attempt"] == 3
        if polling:
            assert not posts and not stop_replies(rows, sid, prefix)
        else:
            assert frames == [join] and closed[0]["code"] == 1006 and closed[0]["ms"] < later[0]["ms"]
    else:
        assert not later and len(events("engine-open")) == 2
        assert [r["sid"] for r in events("accepted")] == [first["sid"]]
        if polling:
            post, = posts
            reply, = stop_replies(rows, sid, prefix)
            assert post["packet"] == "41" + prefix and len(post["activePolls"]) == 1
            assert [r["data"] for r in events("packet-in") if r["sid"] == sid and r["type"] == "message"] == ["0" + prefix, "1" + prefix]
            assert len(pongs) >= 5 and flush["ms"] < pongs[0]["ms"] < pongs[-1]["ms"] < post["ms"]
            assert reply["status"] == 200 and reply["body"] == "ok"
            shutdown_ms = post["ms"]
        else:
            assert frames == [join, (1, ("41" + prefix).encode()), (8, b"\x03\xe8io client disconnect")]
            assert closed[0]["code"] == 1000 and closed[0]["reason"] == "io client disconnect"
            shutdown_ms = closed[0]["ms"]
        assert shutdown_ms >= inventory[-1]["ms"] and shutdown_ms - flush["ms"] >= 6_000
        if client == "signed":
            assert lines["event 1"] == lines["end 1"] == lines["stop-request"] == 1 and len(inventory) == 2
        else:
            assert lines["Connected"] == lines["Event"] == lines["NamespaceRejected"] == 1 and lines["Attempt"] == 2
    if client != "signed":
        assert lines["Stopped"] == 1 and lines["Inventory"] == len(inventory)
    result = dict(client=client, mode=mode, namespace=namespace, receiptSha256=digest(path),
                admissionAttempts=len(events("admission")), accepted=len(events("accepted")), refusalPacket="4" + error,
                refusalMs=flush["ms"], tcpConnection=connection, websocketClose=closed, inventoryCount=len(inventory),
                firstInventoryMs=inventory[0]["ms"], lastInventoryMs=inventory[-1]["ms"],
                clientFrames=[{"opcode": op, "payloadHex": value.hex()} for op, value in frames],
                serverStoppedMs=rows[-1]["ms"], observationArgumentMs=9000)
    if polling:
        result.update(refusedSid=sid, pongs=len(pongs), stopPosts=posts, stopReplies=stop_replies(rows, sid, prefix))
    return result


def check_case(path, client, mode, namespace, modules, release_first_polling=True):
    trial = read(path)
    assert not path.with_suffix(".stderr").read_bytes() and not trial["clientStderr"]
    assert trial["netDevices"] == [[1, "lo"]] and len(trial["routes"]) == 1
    assert trial["serverExit"] == trial["clientExit"] == 0 and trial["namespace"] == namespace
    assert trial["language"] == ("signed" if client == "signed" else "rust")
    rows = trial["server"]
    def events(kind):
        return [row for row in rows if row["kind"] == kind]
    assert rows[-1]["kind"] == "server-stopped"
    files = events("module-files")[0]["files"]
    assert len(files) == len(modules) and set(files) == {"/qa/" + path for path in modules}
    if mode.startswith("rejoin"):
        return check_rejoin(path, trial, client, mode, namespace)
    first, *later = events("admission")
    sid = first["sid"]
    assert first["attempt"] == 1 and first["namespace"] == namespace
    prefix = "" if namespace == "/" else namespace + ","
    error = '4' + prefix + '{"message":"synthetic admission temporarily refused"}'
    initial = [r for r in events("packet-in") if r["sid"] == sid]
    assert [(r["type"], r.get("data")) for r in initial] == [("message", "0" + prefix)]
    flush, = [row for row in events("flush") if {"type": "message", "data": error} in row["packets"]]
    assert flush["sid"] == sid and flush["transport"] == ("websocket" if mode == "upgrade" else "polling")
    connection = wire_error(rows, mode, error, sid)
    http = [r for r in rows if r["kind"] in ("http", "http-upgrade")]
    assert all(r["synthetic"] for r in http)
    inventory = [r for r in http if r["url"] == namespace.rstrip("/") + "/api/albums"]
    assert inventory and all(r["method"] == "GET" for r in inventory)
    after = [r for r in inventory if r["ms"] >= flush["ms"]]
    assert after and after[-1]["ms"] - flush["ms"] >= 8_000
    lines = Counter(trial["clientStdout"])
    if client == "historical":
        retry, = later
        assert retry["namespace"] == namespace and retry["attempt"] == 2 and retry["sid"] != sid
        accepted, = events("accepted")
        assert accepted["sid"] == retry["sid"] and accepted["namespace"] == namespace
        assert lines["Attempt"] == 2 and lines["Connected"] == lines["Event"] == lines["Stopped"] == 1
    else:
        assert not later and len(events("engine-open")) == 1 and not events("accepted")
        if client == "signed":
            assert trial["clientStdout"] == ["start-observation", "post-close-inventory-complete", "stop-request", "end 0"]
            assert len(inventory) == 2
        else:
            assert lines["Attempt"] == lines["NamespaceRejected"] == lines["Stopped"] == 1
            assert not lines["Event"] and not lines["Connected"]
    if client != "signed":
        assert lines["Inventory"] == len(inventory) and len(after) >= 20
    ws_close = [r for r in events("ws-close") if r["sid"] == sid]
    if mode == "upgrade":
        assert len(ws_close) == 1 and ws_close[0]["code"] == 1006
        assert flush["ms"] <= ws_close[0]["ms"] < after[-1]["ms"]
    else:
        assert not ws_close
    ended = [r for r in events("engine-closed") if r["sid"] == sid]
    if mode == "polling" and client != "historical" and release_first_polling:
        assert len(ended) == 1 and flush["ms"] <= ended[0]["ms"] < after[-1]["ms"]
        if client == "candidate":
            assert ended[0]["reason"] == "transport close"
            posts = []
            for (_, direction), stream in tcp_streams(rows).items():
                if direction != "in":
                    continue
                for match in re.finditer(rb"POST (/socket\.io/\?[^ ]+) HTTP/1\.1\r\n(.*?)\r\n\r\n(.)", stream, re.S):
                    if b"content-length: 1\r\n" in match[2].lower() + b"\r\n" and match[3] == b"1":
                        posts.append(parse_qs(urlsplit(match[1].decode()).query))
            assert len(posts) == 1 and posts[0]["sid"] == [sid] and posts[0]["transport"] == ["polling"]
        else:
            assert ended[0]["reason"] == "transport error"
    return dict(client=client, mode=mode, namespace=namespace, receiptSha256=digest(path),
                admissionAttempts=len(events("admission")), accepted=len(events("accepted")),
                refusalPacket="4" + error, refusalMs=flush["ms"], tcpConnection=connection,
                websocketClose=ws_close, initialEngineClosed=ended, inventoryCount=len(inventory),
                firstInventoryMs=inventory[0]["ms"], lastInventoryMs=inventory[-1]["ms"],
                serverStoppedMs=rows[-1]["ms"], observationArgumentMs=9000)


def replay(output):
    previous, modules = verify_inputs()
    manifest = read(output / "inputs.json")
    assert manifest["stockReadbackSha256"] == STOCK_DIGEST
    modes = [mode for mode in MODES if f"peer-{mode}.js" in manifest["sources"]]
    prior = {
        "3e9867594f4e4f2e8129901892bd0a2be79b83dd296d8acbfc0e285f0b11ffc3": ["upgrade", "polling"],
        "b590bf41d6189bdf2f7b330d7ba799dc2b6e792182b97271c9b93cd173bc0f0d": ["upgrade", "polling", "rejoin"],
    }
    assert modes == list(MODES) or prior.get(digest(output / "inputs.json")) == modes
    assert set(manifest["sources"]) == {"compare.py", "admission.js", *(f"peer-{mode}.js" for mode in modes)}
    for name, sha in manifest["sources"].items():
        assert digest(output / name) == sha
    for mode in modes:
        assert (output / f"peer-{mode}.js").read_text() == generate_peer(mode, (output / "admission.js").read_text())
    return dict(stockVersions=previous["stockVersions"], immichCommit=previous["immichCommit"],
                inputSha256=digest(output / "inputs.json"),
                cases=[check_case(output / filename(*case), *case, modules, "rejoin" in modes) for case in CASES if case[1] in modes])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="operation", required=True)
    run = sub.add_parser("run")
    run.add_argument("--build", type=Path, default=BUILD, help="directory of before/after-probe and matching JSON receipts")
    run.add_argument("--output", type=Path, required=True)
    sub.add_parser("replay").add_argument("output", type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    if args.operation == "replay":
        assert replay(output) == read(output / "result.json")
        print(digest(output / "result.json"))
        return
    previous, _ = verify_inputs()
    build = args.build.resolve(strict=True)
    before, after = read(build / "before.json"), read(build / "after.json")
    assert digest(build / "before-probe") == before["rust"] == HISTORICAL_DIGEST
    assert digest(build / "after-probe") == after["rust"] != before["rust"]
    assert digest(build / "compiler.txt") == after["compiler"]
    for name, expected in after["logs"].items():
        assert digest(build / name) == expected, name
    for name, expected in after["source"].items():
        assert digest(ROOT / name) == expected, name
    assert platform.system() == "Linux" and platform.machine() == "x86_64"
    output.mkdir(exist_ok=False, parents=True)
    sources = {}
    for name, path in (("compare.py", Path(__file__)), ("admission.js", HERE / "admission.js")):
        (output / name).write_bytes(path.read_bytes())
        sources[name] = digest(output / name)
    for mode in MODES:
        target = output / f"peer-{mode}.js"
        target.write_text(generate_peer(mode, (HERE / "admission.js").read_text()))
        sources[target.name] = digest(target)
    write(output / "inputs.json", dict(stockReadbackSha256=STOCK_DIGEST, stockInputs=previous["inputs"],
          before=before, after=after,
          sources=sources, nodeExecutedSha256=digest(Path("/usr/bin/node")), host=platform.uname()._asdict()))
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda case: capture(output, build, case), CASES))
    write(output / "result.json", replay(output))
    print(digest(output / "result.json"))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Qualification requires Python assertions")
    main()
