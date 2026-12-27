"""Offline-only checks using temporary files, in-memory events and local pipes."""
from contextlib import nullcontext
from email.message import Message
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import struct
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import end_guest
import end_host as case
import launch
import sources
from test_login import example


def sample():
    _, report, _ = example()
    report.update(logoutUpload=True, revision=sources.DISCONNECT_REVISION)
    report["package"]["revision"] = report["revision"]
    events = [dict(trial=report["trial"], stage=s) for s in case.STAGES]
    data = events[-1]
    normal = example()[0][-1]
    a, b = normal["first"], normal["second"]
    c = dict(b, Id="8")
    for pos, session in ((4, a), (9, a), (10, b), (13, b), (16, b), (19, c)):
        events[pos]["session"] = session["Id"]
    for pos, session in ((7, a), (8, a), (11, b), (12, b), (14, b), (20, c)):
        events[pos].update(session=session["Id"], sessionCheck="active", activation=False, foreground=True)
    events[15].update(stopBeforeReply="EOF", workerPresent=True, logoutMs=370,
                      worker=dict(state="S", status=0), socketReadable=False)
    events[18].update(posts=["held.png"], mappings=1, reply="sent")
    media = {name:dict(inode=i, sha256=h) for i, (name,h) in enumerate(case.FILES.items(), 1)}
    state = dict(originals=media, rows=case.ROWS[:1], database=452, clocks=["2026-12-17T13:52:27.3712528+00:00"])
    after = dict(state, rows=case.ROWS, clocks=["2026-12-17T13:52:28.1455068+00:00"])
    owner = dict(shell=1000, editor=1023, worker=1024, portalLogin=True, entry="4"*64, database=452)
    last = dict(owner, shell=1214, editor=1322, worker=1323, firstRestart=after, secondRestart=after,
                scan=dict(uploaded=0, failed=0, downloaded=0, pending=0))
    data.update(access=dict(permissionProbes=list(case.permission_control()["PROBES"])*3, unexpectedRequests=0),
                initialPings=2, baseline="0 uploaded  ·  0 downloaded  ·  1 unchanged  ·  0 pending  ·  0 failed",
                first=a, second=b, third=c, enabled=normal["enabled"], owner=owner, reopened=last,
                originals=media, afterExit=state, posts=["held.png","late.png"], enforcing=True, loopback=True,
                gnome="GNOME Shell 51.1", installed=normal["installed"])
    return json.loads(json.dumps(events)), report


class Archive(unittest.TestCase):
    def test_candidate_uses_the_same_held_reply_inputs_and_its_own_receipt(self):
        for revision in (sources.SESSION_REVISION, sources.DOCUMENTS_REVISION, sources.PATHS_REVISION,
                         sources.STOP_REVISION, sources.PAIRED_REVISION, sources.RUNTIME_REVISION,
                         sources.DIVISION_REVISION, sources.DATABASE_REVISION, sources.NAMED_REVISION,
                         sources.LOCAL_REVISION, sources.RECOVERY_REVISION, sources.MAPPING_REVISION,
                         sources.BUSY_REVISION, sources.INCOMPLETE_REVISION, sources.BATCH_REVISION,
                         sources.PROFILE_REVISION, sources.WAL_REVISION, sources.SEPARATION_REVISION,
                         sources.HANDOFF_REVISION, sources.PUBLICATION_REVISION, sources.REGISTRATION_REVISION,
                         sources.STATUS_REVISION):
            with self.subTest(revision=revision):
                events, report = sample()
                report["revision"] = revision
                with self.assertRaises(ValueError):
                    case.validate(events, report)
                report["package"]["revision"] = revision
                case.validate(events, report)
                with tempfile.TemporaryDirectory() as tmp:
                    case.seed_files(Path(tmp), revision)
                    for name, digest in case.FIXTURE.items():
                        self.assertEqual(case.sha(Path(tmp)/name), digest)

    def test_seed_contains_only_pinned_python_controls(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            case.seed_files(root, sources.DISCONNECT_REVISION)
            self.assertEqual({p.name for p in root.iterdir()}, set(case.FIXTURE) | {"end_guest.py"})
            with self.assertRaises(ValueError):
                case.seed_files(root, sources.HIDDEN_REVISION)
            with patch.object(case.menu, "source", return_value=b"different"), self.assertRaises(ValueError):
                case.seed_files(root, sources.DISCONNECT_REVISION)

    def test_ordinary_invocation_and_foreign_build_do_not_opt_in(self):
        with patch.object(launch.sys, "argv", ["launch", "--attempt", "1", "--logout-upload"]), \
                patch.object(launch, "prepare") as prepare, patch.object(launch.os, "umask"), self.assertRaises(ValueError):
            launch.main()
        prepare.assert_not_called()
        normal, report, counts = example()
        launch.validate(normal, report, counts)
        with self.assertRaises(ValueError):
            case.validate(normal, report)
        with self.assertRaises(ValueError):
            launch.validate(*sample(), counts)

    def test_distinct_preparation_without_launch_or_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            for held in (False, True):
                argv = ["launch", "--attempt", "1", "--revision", sources.DISCONNECT_REVISION]
                with patch.object(sys, "argv", argv + (["--logout-upload"] if held else [])), \
                        patch.object(launch, "AREA", Path(tmp)), patch.object(launch.os, "umask"), \
                        patch.object(launch.src, "verify_bundles", return_value={}), \
                        patch.object(launch, "prepare", return_value={"verified":False}) as prepare, \
                        patch.object(launch.shutil, "copyfile"), patch.object(launch, "launch") as run, \
                        patch("builtins.print"):
                    launch.main()
                run.assert_not_called()
                self.assertIs(prepare.call_args.kwargs["upload"], held)
                folder = ("preflight-logout-upload" if held else "preflight")+"-d0e8d92e-01"
                report = json.loads((Path(tmp)/folder/"prepared.json").read_bytes())
                self.assertIs(report.get("logoutUpload",False), held)
                self.assertFalse(report["verified"])

    def test_no_network_adapter_or_application_relay(self):
        args = launch.command("1"*32, None, 7)
        self.assertEqual(args[args.index("-nic")+1], "none")
        self.assertFalse(any("org.ifw.menu" in arg or "id=menu" in arg for arg in args))
        self.assertIn("socket,id=keys,fd=7", args)
        self.assertIn("virtserialport,chardev=menu,name=org.ifw.menu", launch.command("1"*32, 6, 7))


class HostValidation(unittest.TestCase):
    def test_unexpected_and_incomplete_permissions_are_rejected(self):
        for key, value in (("unexpectedRequests", 1), ("permissionProbes", []),
                           ("permissionProbes", ["POST /api/assets"])):
            events, report = sample()
            events[-1]["access"][key] = value
            with self.assertRaises(ValueError):
                case.validate(events, report)

    def test_incomplete_startup_evidence_is_rejected(self):
        for key, value in (("initialPings", 1), ("initialPings", True), ("baseline", "2 unchanged")):
            events, report = sample()
            events[-1][key] = value
            with self.assertRaises(ValueError):
                case.validate(events, report)

    def test_exact_departures_and_recovery(self):
        events, report = sample()
        case.validate(events, report)
        events[15]["stopBeforeReply"] = "TCP reset"
        case.validate(events, report)

    def test_refuse_different_or_missing_trial_phases(self):
        events, report = sample()
        for i in range(len(events)):
            with self.subTest(stage=i), self.assertRaises(ValueError):
                case.validate(events[:i]+events[i+1:], report)
        events[8]["trial"] = "other"
        with self.assertRaises(ValueError):
            case.validate(events, report)

    def test_require_the_second_logout_on_the_original_desktop(self):
        for pos, changed in [(11, dict(session="2")), (12, dict(activation=True)), (14, dict(foreground=False)),
                             (15, dict(workerPresent=False)), (15, dict(stopBeforeReply="timeout")),
                             (15, dict(worker=dict(state="Z",status=15))), (15, dict(socketReadable=True)),
                             (18, dict(reply="disconnected")), (15, dict(logoutMs=45000)), (16, dict(session="2")), (18, dict(mappings=0)),
                             (18, dict(posts=["held.png","late.png"]))]:
            events, report = sample()
            events[pos].update(changed)
            with self.subTest(pos=pos, changed=changed), self.assertRaises(ValueError):
                case.validate(events, report)

    def test_wrong_profile_row_clock_or_second_upload_cannot_pass(self):
        for path, value in [(("first","LockedHint"),"yes"), (("third","Id"),"5"), (("third","User"),"1001"),
                            (("third","Type"),"x11"), (("owner","worker"),988), (("owner","entry"),"0"*64),
                            (("reopened","portalLogin"),False), (("reopened","database"),453),
                            (("afterExit","originals","late.png","inode"),123), (("afterExit","rows",0,2),"changed"),
                            (("originals","existing.png","sha256"),"b"*64), (("posts",1),"held.png"),
                            (("reopened","firstRestart","rows",0,0),3), (("reopened","secondRestart","rows"),[]),
                            (("reopened","scan","pending"),1), (("reopened","scan","uploaded"),1),
                            (("afterExit","clocks",0),"2026-12-18T00:00:00+00:00")]:
            events, report = sample()
            cursor = events[-1]
            for part in path[:-1]:
                cursor = cursor[part]
            cursor[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                case.validate(events, report)

    def test_both_greeters_only_at_signed_out_boundaries(self):
        events, report = sample()
        greeter = dict(stage="greeter", trial=report["trial"])
        sequence = events[:10]+[greeter]*3+events[10:19]+[greeter]+events[19:]
        case.validate(sequence, report)
        for pos in set(range(23))-{10,19}:
            with self.subTest(pos=pos), self.assertRaises(ValueError):
                case.validate(events[:pos]+[greeter]+events[pos:], report)
        for pos in (10,19):
            with self.assertRaises(ValueError):
                case.validate(events[:pos]+[greeter]*4+events[pos:], report)
        with self.assertRaises(ValueError):
            case.stage(events[:9]+[dict(stage="failed")], greeter)
        keys = []
        reader, writer = os.pipe()
        with os.fdopen(writer, "wb") as stream:
            for event in sequence:
                stream.write(b"IFW-LOGIN " + json.dumps(event).encode()+b"\n")
        with os.fdopen(reader, "rb") as stream:
            result = []
            launch.consume(SimpleNamespace(stdout=stream, wait=lambda timeout:0),
                           SimpleNamespace(sendall=keys.append), report["trial"], io.StringIO(), result, upload=True)
        self.assertEqual(keys,[b"sendkey ret\n"]*4)
        self.assertEqual(sequence,result)


class PermissionRequests(unittest.TestCase):
    def test_only_the_exact_permission_probe_bypasses_the_upload_observer(self):
        class Original:
            connection = None
            def do_POST(self):
                return self.rfile.read()

            def do_GET(self):
                return "ping"

            def reply(self, status, value):
                return status

        peer = SimpleNamespace(answer_ping=threading.Event(), posts=[])
        helpers = SimpleNamespace(**case.permission_control())
        with patch.dict(sys.modules, product_ime=helpers):
            end_guest.track_permissions(peer, SimpleNamespace(HeldUpload=Original, KEY="private"))
        handler = peer.RequestHandlerClass()
        handler.command, handler.path = "POST", "/api/assets"
        marker = "673114dd-8975-4db4-b7e8-053a338d9cfb"
        probe = f"--{marker}\r\n\r\n--{marker}--\r\n".encode()

        def dispatch(body, credential="private"):
            handler.headers = Message()
            handler.headers["Content-Type"] = f'multipart/form-data; boundary="{marker}"'
            handler.headers["Content-Length"] = str(len(body))
            handler.headers["x-api-key"] = credential
            handler.rfile = io.BytesIO(body)
            return handler.dispatch()

        self.assertEqual(dispatch(probe), 400)
        for other in (probe[:-1], probe + b"x", b"unrecognized photo"):
            self.assertEqual(dispatch(other), other)
        self.assertEqual(dispatch(probe, "invalid"), 403)
        self.assertEqual(peer.probes, ["POST /api/assets"])
        self.assertEqual(peer.refusals, ["POST"])
        handler.command, handler.path = "GET", "/api/server/ping"
        peer.answer_ping.set()
        dispatch(b"")
        self.assertEqual(peer.answered, ["GET /api/server/ping"])
        peer.answer_ping.clear()
        self.assertEqual(dispatch(b""), "ping")


class Supervisor(unittest.TestCase):
    def test_pending_slots_distinguish_unrecorded_and_replaced_arrivals(self):
        with tempfile.TemporaryDirectory() as tmp:
            profile = Path(tmp)
            folder = profile/"photos"
            folder.mkdir()
            late = folder/"late.png"
            late.write_bytes(b"synthetic")
            fixture = SimpleNamespace(FILES={"late.png": late.read_bytes()})

            def read():
                return end_guest.pending_state(profile, folder, fixture)

            def identity(info):
                volume = (os.major(info.st_dev) << 32) | os.minor(info.st_dev)
                return volume.to_bytes(8, "big") + info.st_ino.to_bytes(16, "big")

            self.assertEqual(read(), [])
            root = identity(folder.stat())
            info = late.stat()
            changed = struct.pack(">qq", *divmod(info.st_ctime_ns, 10**9))
            stamp = sha256(root + identity(info) + changed).digest()
            row = bytes(32) + root + sha256(b"late.png").digest() + stamp
            for generation, entries in ((2, b""), (3, row)):
                payload = b"IFWNEW01" + bytes(32) + generation.to_bytes(8, "big") + entries
                path = profile/f"upload-new-{'00'*32}-{generation%2}.pending"
                path.write_bytes(payload + sha256(payload).digest())
            self.assertEqual(read(), [dict(valid=True, generation=2, rows=[]),
                                      dict(valid=True, generation=3,
                                           rows=[dict(name="late.png", root=True, stamp=True)])])
            late.rename(folder/"old.png")
            late.write_bytes(fixture.FILES[late.name])
            self.assertFalse(read()[1]["rows"][0]["stamp"])
            path.write_bytes(payload + bytes(32))
            self.assertEqual(read()[1], dict(valid=False))

    def test_dead_process_is_not_a_live_worker_even_when_proc_still_exists(self):
        stat = "12 (worker (name)) Z " + "0 " * 48 + "15\n"
        with patch.object(Path, "read_text", return_value=stat):
            self.assertEqual(end_guest.process_sample(12), dict(state="Z", status=15))
        with patch.object(Path, "read_text", side_effect=ProcessLookupError):
            self.assertEqual(end_guest.process_sample(12), dict(state="gone"))

    def test_interrupted_reply_and_duplicate_retry_are_distinct(self):
        class Original:
            def reply(self, status, value):
                if status == 201:
                    raise BrokenPipeError()
                return status, value
        peer = SimpleNamespace(posts=["held.png"])
        fixture = SimpleNamespace(HeldUpload=Original, FIRST="held.png", IDS={"held.png": "first"})
        with patch.dict(sys.modules, product_ime=SimpleNamespace(**case.permission_control())):
            end_guest.track_permissions(peer, fixture)
        handler = peer.RequestHandlerClass()
        handler.reply(201, dict(id="first", status="created"))
        self.assertEqual(peer.write, "disconnected")
        peer.posts.append("held.png")
        self.assertEqual(handler.reply(201, dict(id="first", status="created")),
                         (200, dict(id="first", status="duplicate")))
        self.assertEqual(peer.write, "disconnected")

    def test_only_a_later_ping_can_witness_stop(self):
        helpers = SimpleNamespace(**case.permission_control())
        peer = SimpleNamespace(probes=list(helpers.PROBES), answered=[], refusals=[],
                               answer_ping=threading.Event(), ping_closed=threading.Event())
        peer.answer_ping.set()

        def during_startup(ready, limit):
            self.assertTrue(peer.answer_ping.is_set())
            peer.answered.extend(["ping", "ping"])
            self.assertFalse(ready())
            peer.probes.extend(helpers.PROBES)
            self.assertTrue(ready())

        def next_ping(limit):
            self.assertFalse(peer.answer_ping.is_set())
            return True

        boot = SimpleNamespace(wait=during_startup)
        peer.ping_started = SimpleNamespace(is_set=lambda: False, wait=next_ping)
        with patch.dict(sys.modules, product_ime=helpers):
            self.assertEqual(end_guest.hold_periodic_ping(boot, peer, len(helpers.PROBES)), 2)

    def test_ready_summary_and_editor_owner_must_match(self):
        texts = []
        app = SimpleNamespace(trial=object(), BUILD={"revision":"test"}, PROFILE="profile",
                              activation=SimpleNamespace(visible=lambda *_: "testbus"))
        def control(text, roles, application):
            self.assertEqual((roles, application), (("label",), "testbus"))
            texts.append(text)
            return SimpleNamespace(app=SimpleNamespace(bus_name=application), get_name=lambda: text)

        login = SimpleNamespace(control=control, images=lambda *_: "original")
        with patch.object(end_guest, "accessibility"):
            result = end_guest.initial_scan(app, login, "original")
            self.assertEqual(texts, ["Last scan", sample()[0][-1]["baseline"]])
            self.assertEqual(result, texts[1])
            with self.assertRaises(AssertionError):
                end_guest.initial_scan(app, login, "changed")

    def test_guest_cycle_matches_host_validator_without_starting_a_session(self):
        events, report = sample()
        initial = events[-1]
        emitted = events[:6]
        owner = initial["owner"]
        peer = SimpleNamespace(server_port=20000, posts=[], probes=[], answered=[], closure="EOF",
                               upload_socket=None, write="sent", **{
            k:threading.Event() for k in ("received","release","ping_started","ping_closed","answer_ping")})

        def marker(stage, **data):
            emitted.append(dict(stage=stage, trial=report["trial"], **data))

        def user(name, value=None, *, session=None):
            if session:
                marker(name, session=session["Id"], sessionCheck="active", activation=False, foreground=True)
            else:
                marker(name)
            if name == "enable":
                self.assertEqual(value,"20000")
                return initial["enabled"]
            if name == "logout":
                if session == initial["second"]:
                    self.assertFalse(peer.release.is_set())
                    peer.ping_closed.set()
                return {}
            if name == "held-file":
                self.assertFalse(peer.answer_ping.is_set())
                peer.ping_started.set()
                peer.posts.append("held.png")
                peer.received.set()
                return dict(owner, baseline=initial["baseline"])
            if name == "late-file":
                self.assertTrue(peer.received.is_set())
                self.assertFalse(peer.release.is_set())
                return dict(owner, originals=initial["originals"])
            if name == "snapshot":
                self.assertTrue(peer.release.is_set())
                return initial["afterExit"]
            self.assertEqual(name, "verify")
            self.assertEqual(session, initial["third"])
            peer.posts.append("late.png")
            return initial["reopened"]

        sessions = {"2":initial["second"], "5":initial["third"]}
        boot = SimpleNamespace(marker=marker, user=user, next_graphical=sessions.__getitem__)
        fixture = SimpleNamespace(FIRST="held.png", LATE="late.png", serving=lambda:nullcontext(peer))
        def departed(boot, session, _owner):
            marker("signed-out", session=session["Id"])
        def periodic(_boot, peer, prior):
            self.assertTrue(peer.answer_ping.is_set())
            peer.answer_ping.clear()
            peer.ping_started.set()
            return 2

        with patch.object(end_guest.select, "select", return_value=([], [], [])), \
                patch.object(end_guest, "process_sample", return_value=dict(state="S",status=0)), \
                patch.object(end_guest, "hold_periodic_ping", periodic), \
                patch.object(end_guest, "track_permissions"), patch.object(end_guest, "access_report", return_value=initial["access"]), \
                patch.dict(sys.modules, editor_disconnect=fixture), patch.object(end_guest,"departed",departed), \
                patch.object(Path,"exists", return_value=True), patch.object(Path,"read_text", return_value="1"), \
                patch.object(Path,"iterdir",return_value=[Path("lo")]):
            end_guest.run(boot, initial["first"], initial["gnome"], initial["installed"])
        case.validate(emitted, report)
        self.assertEqual([e["stage"] for e in emitted],list(case.STAGES))

    def test_guest_snapshots_compare_actual_files_and_complete_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            profile = Path(tmp)
            folder = profile/"photos"
            folder.mkdir()
            (profile/"active").mkdir()
            (profile/"active/sync-state.db").touch()
            files = {name:bytes([i])*67 for i,name in enumerate(case.FILES)}
            fixture = SimpleNamespace(FILES=files, IDS={r[1]:r[2] for r in case.ROWS},
                                      database=lambda _: (case.ROWS, ["2026-12-17T13:52:27.3712528+00:00"]))
            for name, body in files.items():
                (folder/name).write_bytes(body)
            state = end_guest.snapshot(profile,folder,fixture)
            self.assertEqual(state["rows"],case.ROWS)
            self.assertEqual(set(state["originals"]),set(case.FILES))
            (folder/"late.png").write_bytes(files["held.png"])
            with self.assertRaises(AssertionError):
                end_guest.snapshot(profile,folder,fixture)
            (folder/"late.png").write_bytes(files["late.png"])
            fixture.database = lambda _: ([case.ROWS[0][:2]+["different",67,0,0]], ["invalid"])
            with self.assertRaises(AssertionError):
                end_guest.snapshot(profile,folder,fixture)

    def test_response_waits_for_logout_and_stop(self):
        order = []
        def logout(name, *, session):
            self.assertTrue(peer.received.is_set())
            self.assertFalse(peer.release.is_set())
            order.append(name)
            peer.ping_closed.set()
        peer = SimpleNamespace(posts=["held.png"], closure="EOF", **{
            k:threading.Event() for k in ("received","release","ping_started","ping_closed","answer_ping")})
        peer.received.set()
        peer.ping_started.set()
        boot = SimpleNamespace(marker=lambda stage, **kw:order.append(stage), user=logout)
        owner = dict.fromkeys(("editor","worker","shell"), 1)
        peer.upload_socket = None
        with patch.object(Path, "exists", return_value=True), patch.object(end_guest.select, "select", return_value=([], [], [])):
            end_guest.release_after_logout(peer, boot, dict(Id="5"), owner, SimpleNamespace(FIRST="held.png"))
        self.assertEqual(order, ["held", "logout", "release"])
        self.assertTrue(peer.release.is_set() and peer.answer_ping.is_set())

    def test_no_reply_when_ping_precedes_logout_or_times_out(self):
        for early in (False, True):
            peer = SimpleNamespace(posts=["held.png"], **{
                k:threading.Event() for k in ("received","release","ping_started","ping_closed","answer_ping")})
            peer.received.set()
            peer.ping_started.set()
            if early:
                peer.ping_closed.set()
            owner = dict.fromkeys(("editor","worker","shell"),1)
            boot = SimpleNamespace(marker=lambda *a, **k:None, user=lambda *a, **k:None)
            with patch.object(Path, "exists", return_value=True), patch.object(peer.ping_closed,"wait",return_value=False), \
                    self.assertRaises(AssertionError):
                end_guest.release_after_logout(peer, boot, dict(Id="5"), owner, SimpleNamespace(FIRST="held.png"))
            self.assertFalse(peer.release.is_set())


if __name__ == "__main__":
    unittest.main()
