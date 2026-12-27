"""Offline unit checks with private Unix socket pairs only. No desktop, guest or Docker."""
from copy import deepcopy
import hashlib
import io
import json
import os
from pathlib import Path
import socket
import struct
import subprocess
import sys
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

import media
import fedora
import guest
import relay
import run
import shell_smoke


CANDIDATE = "bb98cf11ca2b64e9f710f77fe8d7f1dbee013170"
COLD_RESULTS = {
    media.REVISION: "645647662a29a830397de0aefaf869c4bc9cb1b9773e4c765ccbaf3e3cebf9d1",
    CANDIDATE: "a12cbe430b79bbcf4a6aa727bfdbd56087f47d5ea24e1dc23e0c5a3e123df892",
}


def example(revision=media.REVISION):
    # The cold run only supplies the observed schema. It must fail live acceptance unchanged.
    path = run.checks(revision)/"flatpak-menu-cold-01/result.json"
    assert media.sha(path) == COLD_RESULTS[revision]
    cold = json.loads(path.read_bytes())
    transfer, = cold["transfers"]
    size = cold["beforeRepair"]["state"]["rowsAndClocks"][0][0][3]
    upload = dict(id=transfer["id"], status=201, sha256=transfer["sha256"], bytes=size)
    counts = dict(uploads=1, originals=2, upload=upload, readbacks=[dict(upload, status=200) for _ in range(2)])
    data = dict(cold, beforeInstall=deepcopy(cold["afterUninstall"]), menuObservation="live-refresh",
                liveMenuRefreshVerified=True, exportWatchErrno=0, afterUninstallShellPid=cold["shellPid"])
    return cold, data, counts


class LiveMenu(unittest.TestCase):
    def test_private_package_keeps_product_and_observer_revisions_separate(self):
        for revision in (run.LOCAL_REVISION, run.RECOVERY_REVISION, run.MAPPING_REVISION, run.BUSY_REVISION,
                         run.INCOMPLETE_REVISION, run.BATCH_REVISION, run.PROFILE_REVISION,
                         run.WAL_REVISION, run.SEPARATION_REVISION, run.HANDOFF_REVISION,
                         run.PUBLICATION_REVISION, run.REGISTRATION_REVISION, run.STATUS_REVISION):
            with self.subTest(revision=revision):
                self.check_private_package(revision)

    def check_private_package(self, revision):
        expected = (revision if revision in (run.WAL_REVISION, run.SEPARATION_REVISION,
                                             run.HANDOFF_REVISION, run.PUBLICATION_REVISION,
                                             run.REGISTRATION_REVISION, run.STATUS_REVISION)
                    else "0a77dce020dacd7389b5f6ec2570b6cfeb3e86ec")
        self.assertEqual(run.driver_revision(revision), expected)
        with tempfile.TemporaryDirectory() as work, patch.dict(os.environ, IFW_MENU_PACKAGE_ROOT=work):
            root = Path(work)
            host = root/"checks/menu-live2/inputs.json"
            host.parent.mkdir(parents=True)
            bundle = root/"flatpak"/media.BUNDLE.name
            bundle.parent.mkdir()
            bundle.write_bytes(b"fixture")
            receipt = bundle.with_name("build.json")
            receipt.write_bytes(b"build")
            pin = dict(coldMenu=False, revision=revision, name=bundle.name, receiptSha256=media.sha(receipt),
                       sha256=media.sha(bundle))
            inputs = dict(mode="menu-repair", bundles=[pin])
            host.write_text(json.dumps(inputs))
            with self.assertRaisesRegex(ValueError, "original live menu inputs"):
                run.package_inputs(revision)
            with patch.dict(run.PACKAGES, {revision: (media.sha(host), media.sha(receipt))}):
                self.assertEqual(run.package_inputs(revision), (inputs, host, bundle))
                for other in set(run.PRIVATE_REVISIONS) - {revision}:
                    with patch.dict(run.PACKAGES, {other: run.PACKAGES[revision]}):
                        with self.assertRaisesRegex(ValueError, "Unexpected menu package"):
                            run.package_inputs(other)
                receipt.write_bytes(b"different")
                with self.assertRaisesRegex(ValueError, "Unexpected menu package"):
                    run.package_inputs(revision)
            self.assertEqual(media.medium_directory(media.PRIVATE_MEDIUM),
                             root/"checks/menu-guest-prepare-01/media-08")
            self.assertEqual(media.medium_directory(media.CURRENT_MEDIUM),
                             root/"checks/menu-guest-prepare-01/media-09")
            self.assertEqual(run.checks(media.REVISION), media.CHECKS)
            guest = root/"checks/menu-guest-prepare-01"
            guest.symlink_to(root/"flatpak")
            with self.assertRaisesRegex(ValueError, "symbolic links"):
                media.medium_directory(media.PRIVATE_MEDIUM)
            guest.unlink()
            root.chmod(0o755)
            with self.assertRaisesRegex(ValueError, "private build directory"):
                run.checks(revision)

    def test_portal_bundle_uses_the_matching_installed_observer(self):
        for revision, expected in (
                (run.PORTAL_REVISION, "a4375f1f4d18ccc78aab7f8e096b4e567c50a1e1622884e1b216dd05fd230eaa"),
                (run.DISCONNECT_REVISION, "2e0ec35770afd2990249e57df359487a0bcecf917552e2ae40fadc3f73e8e0c6"),
                (run.HIDDEN_REVISION, "2f89b3109654f71ab628b5cb7e1a855cc714b404fd38d339410fd1f39a6f7095"),
                (run.RETAINED_REVISION, "9af5cfd47c68c7a425b17b41fb10ec57a6fcd79da33326423b3d461c0e24efbb"),
                (run.REDRAW_REVISION, "2c886bd28ca85282fb9f80dcc15b01e19dddbb161929473e38f46fe33beb18e0"),
                (run.RENDER_REVISION, "e4325ce8890c39c2f19e44c6af7766419680b435ad4cd81b96ab46762e87951c"),
                (run.TRAY_REVISION, "8458d5d47e6f345242fbc1e377b34c680a2e87087c1285851508db18080505d0"),
                (run.PEER_REVISION, "24f6d5a4c03853f062f60832bec6ccfdf9fc4247ddb6b815320109e5af9adb7c"),
                (run.REMOVAL_REVISION, "e90cba96724be58cd90186e1a5889c81e3027bb66f15bfefb11320c2185ad353"),
                (run.DRIVE_REVISION, "7c6a3fbcf9594b926e5409f640856aa26b6953dceb7920827c025afac6a976ae"),
                (run.CONFIRM_REVISION, "311210d53929074909723cbfc22b044264540abdd57a291784618078dd3bd3a7"),
                (run.RETRY_REVISION, "45301a04a5630fbee400aea4c730b23e0c6f226813e3bab0370fb9d2bb7c7b41"),
                (run.CREDITS_REVISION, "b99551aa7f256652439177cce97d0bfbb7717364c05ecca941d6133fb527f2d8")):
            with self.subTest(revision=revision):
                self.check_installed_observer(revision, expected)

    def check_installed_observer(self, revision, expected):
        latest = (run.DRIVE_REVISION, run.REMOVAL_REVISION, run.PEER_REVISION, run.TRAY_REVISION,
                  run.RENDER_REVISION, run.REDRAW_REVISION, run.RETAINED_REVISION, run.HIDDEN_REVISION)
        folder = "local-1216" if revision in latest else "local-1215"
        if revision == run.DISCONNECT_REVISION:
            folder = "local-1217"
        self.assertEqual(run.checks(revision).parent.name, folder)
        self.assertEqual(run.driver_revision(revision), revision)
        self.assertEqual(run.driver_revision(CANDIDATE), media.REVISION)
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)/"seed"
            run.seed(folder, "abcd", dict(system="f"*64), revision)
            self.assertEqual(media.sha(folder/"inputs.json"), run.PACKAGES[revision][0])
            self.assertEqual(media.sha(folder/media.BUNDLE.name), expected)
            observer = folder/"drivers/prototype/flatpak/gnome_trial.py"
            self.assertEqual(media.sha(observer), "6a2cb9f03bc57744b8d53fdccfff8b604cbe8e5dbf7477eaf5aeb2d3b9ea2c46")
            self.assertNotEqual(observer.read_bytes(), run.source("prototype/flatpak/gnome_trial.py"))

    def test_candidate_seed_keeps_drivers_and_uses_its_own_host_record(self):
        self.assertEqual(run.checks(media.REVISION), media.CHECKS)
        with self.assertRaises(ValueError):
            run.package_inputs("0"*40)
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)/"seed"
            run.seed(folder, "abcd", dict(system="f"*64), CANDIDATE)
            self.assertEqual(media.sha(folder/"inputs.json"), run.PACKAGES[CANDIDATE][0])
            self.assertNotEqual(media.sha(folder/"inputs.json"), run.INPUT_SHA)
            self.assertEqual(media.sha(folder/media.BUNDLE.name),
                             "b23d89f96ba100ab39cc80a826bed5e9d315c71c4117974a006f0757a2c61d4b")
            for name in run.DRIVERS:
                self.assertEqual((folder/"drivers"/name).read_bytes(), run.source(name))
        with patch.object(run, "checks", return_value=media.CHECKS):
            with self.assertRaisesRegex(ValueError, "original live menu inputs"):
                run.package_inputs(CANDIDATE)

    def test_reject_cold_and_cross_revision_results_for_both_applications(self):
        for revision, other in ((media.REVISION, CANDIDATE), (CANDIDATE, media.REVISION)):
            with self.subTest(revision=revision):
                cold, live, counts = example(revision)
                run.inspect_result(live, counts, revision)
                with self.assertRaises(ValueError):
                    run.inspect_result(cold, counts, revision)
                with self.assertRaises(ValueError):
                    run.inspect_result(live, counts, other)

    def test_signed_fedora_base_and_private_seed(self):
        release = fedora.authenticate(run.FEDORA)
        self.assertEqual(release["sha256"], fedora.IMAGE_SHA)
        self.assertEqual(release["fingerprint"], fedora.FINGERPRINT)
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)/"seed"
            run.seed(folder, "abcd", dict(system="f"*64))
            self.assertEqual((folder/"guest-kind").read_text(), "fedora-cloud\n")
            self.assertEqual((folder/"trial-id").read_text(), "abcd\n")
            self.assertIn("/dev/vdc", (folder/"system.sha256").read_text())
            self.assertIn("python3 -IB fedora.py", (folder/"boot.sh").read_text())
            self.assertEqual(media.sha(folder/"fedora.py"), media.sha(run.HERE/"fedora.py"))
            self.assertEqual(media.sha(folder/"inputs.json"), run.INPUT_SHA)
            self.assertIn("ethernets: {}", (folder/"network-config").read_text())
            self.assertFalse(any(f.is_symlink() for f in media.entries(folder)))
            for name in ("inputs.sha256", "meta-data", "network-config", "user-data"):
                self.assertNotIn(str(media.ROOT), (folder/name).read_text())
            users = (folder/"user-data").read_text()
            self.assertIn(fedora.USERS, users)
            self.assertIn("lock_passwd: true", users)
            self.assertIn("uid: 1801", users)
            for forbidden in ("initrd", "sudo", "wheel", "authorized_keys"):
                self.assertNotIn(forbidden, users)

    def test_fedora_session_binds_only_private_output_cache_and_checked_inputs(self):
        with tempfile.TemporaryDirectory() as work:
            folder, desk, home = (Path(work)/name for name in ("seed", "desktop", "private"))
            output = home/"qa"
            output.mkdir(parents=True)
            parts = ("share/glib-2.0/schemas", "lib64/gio/modules", "lib64/gdk-pixbuf-2.0/2.10.0", "share/mime")
            for part in parts:
                (desk/"usr"/part).mkdir(parents=True)
            for name in ("performance/linux.py", "portal-dialog/flatpak_fixture.py", "portal-dialog/runtime_pin.py"):
                target = folder/"drivers"/name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(run.source(name))
            drivers = [str(folder/"drivers"/x) for x in ("performance", "portal-dialog")]
            pins = json.loads(run.INPUTS.read_bytes())
            with patch.object(guest, "SEED", folder), patch.object(guest, "DESK", desk), \
                    patch.object(sys, "path", drivers+sys.path), patch.dict(sys.modules), \
                    patch.object(fedora, "launcher", return_value=desk/"usr/bin/bwrap"):
                cmd = guest.command(output, home/"cache", pins)
            self.assertEqual(cmd[0], str(desk/"usr/bin/bwrap"))
            self.assertIn("--unshare-all", cmd)
            self.assertIn("--clearenv", cmd)
            self.assertIn("--new-session", cmd)
            self.assertIn("--die-with-parent", cmd)
            self.assertIn("/run/user/0", cmd)
            self.assertEqual(cmd[cmd.index("--uid")+1], "0")
            self.assertEqual(cmd[cmd.index("--tmpfs", cmd.index("--dev-bind"))+1], "/sys")
            def binds(option):
                return [(cmd[i+1], cmd[i+2]) for i, flag in enumerate(cmd) if flag == option]
            self.assertEqual(binds("--dev-bind"), [("/dev/fuse", "/dev/fuse")])
            self.assertEqual(binds("--bind"), [(str(output), "/qa")] +
                             [(str(home/"cache"/part), "/usr/"+part) for part in parts])
            for source, target in binds("--ro-bind"):
                self.assertTrue(any(Path(source).is_relative_to(root) for root in (folder, desk, output/"etc")))
            self.assertIn((str(folder/"immich-folder-watch.flatpak"), "/app-0.flatpak"), binds("--ro-bind"))
            for name, pin in pins["runtime"].items():
                mount = f"/tmp/private-flatpak-system/{pin['ref']}/{pin['commit']}"
                self.assertIn((str(desk/"runtime"/name), mount), binds("--ro-bind"))
            self.assertFalse(any("/report" in arg or "/dev/virtio" in arg for arg in cmd))
            self.assertIn("exec dbus-run-session", cmd[-1])

    def test_fedora_login_has_no_provisioning_fds_or_groups(self):
        command = fedora.login_command()
        self.assertEqual(command[:3], ["/usr/bin/runuser", "--login", "--command"])
        self.assertEqual(command[3], "umask 077; exec /usr/bin/timeout --kill-after=5s 375s "
                         "/usr/bin/python3 -IB /mnt/ifw/guest.py --session")
        self.assertEqual(command[4:], ["ifwmenu"])
        with patch.object(fedora.subprocess, "run") as journal:
            fedora.login_diagnostics()
            self.assertEqual(journal.call_args.args[0][-3:], ["_COMM=runuser", "+", "_SYSTEMD_UNIT=systemd-logind.service"])
            self.assertEqual(journal.call_args.kwargs["timeout"], 5)
        user = SimpleNamespace(pw_dir=str(fedora.HOME), pw_gid=1801, pw_uid=fedora.UID)
        with patch.object(fedora.pwd, "getpwnam", return_value=user), \
                patch.object(fedora.os, "getgrouplist", return_value=[1801, 0]), self.assertRaises(RuntimeError):
            fedora.check_account()

    def test_fedora_session_is_bound_to_guest(self):
        boot = dict(trial="abc", launcher="/mnt/desktop/usr/bin/bwrap", launcherSha256="a"*64)
        login = dict(boot, uid=1801, user="ifwmenu", gid=1801, session="c1", service="runuser-l",
                     context="synthetic", runtime="/run/user/1801", enforcing=True,
                     private=True, readOnly=True, fuse=True, loopback=True)
        fedora.validate_session(login, boot)
        for key, value in (("uid", 0), ("gid", 0), ("user", "root"), ("session", ""), ("service", "login"), ("service", "runuser"),
                           ("context", ""), ("runtime", "/run/user/0"), ("private", False), ("readOnly", False),
                           ("enforcing", False), ("fuse", False), ("loopback", False), ("trial", "other"),
                           ("launcher", "/usr/bin/bwrap"), ("launcherSha256", "b"*64)):
            with self.subTest(field=key), self.assertRaises(ValueError):
                fedora.validate_session(dict(login, **{key: value}), boot)

    def test_fedora_collects_only_fixed_owned_reports(self):
        with tempfile.TemporaryDirectory() as work:
            folder, report = Path(work)/"qa", Path(work)/"report"
            folder.mkdir()
            report.mkdir()
            src = folder/"result.json"
            src.write_bytes(b"synthetic")
            (folder/"complete").touch()
            names = ("result.json", "gnome-shell.log")
            with self.assertRaises(ValueError):
                fedora.collect(folder, report, names, os.getuid()+1)
            fedora.collect(folder, report, names, os.getuid())
            self.assertEqual([p.name for p in report.iterdir()], ["result.json"])
            self.assertEqual((report/"result.json").read_bytes(), b"synthetic")
            with self.assertRaises(FileExistsError):
                fedora.collect(folder, report, names, os.getuid())
            src.unlink()
            src.symlink_to("complete")
            with self.assertRaises(OSError):
                fedora.collect(folder, report, names, os.getuid())
            src.unlink()
            src.hardlink_to(folder/"complete")
            with self.assertRaises(ValueError):
                fedora.collect(folder, report, names, os.getuid())
            src.unlink()
            os.mkfifo(src)
            with self.assertRaises(ValueError):
                fedora.collect(folder, report, names, os.getuid())

    def test_fedora_rejects_bad_headers_and_unconfirmed_boot(self):
        header = [0x514649fb, 3, 0, 0, 16, fedora.VIRTUAL]
        fedora.validate_header(struct.pack(">IIQIIQ", *header))
        for field in (0, 1, 2, 3, 5):
            bad = header.copy()
            bad[field] += 1
            with self.subTest(field=field), self.assertRaises(ValueError):
                fedora.validate_header(struct.pack(">IIQIIQ", *bad))
        valid = dict(distribution="fedora", version="45", architecture="x86_64", trial="abc",
                     kernel="7.3.8-300.fc45.x86_64", enforcing=True,
                     launcher="/usr/bin/bwrap", launcherSha256="a"*64)
        fedora.validate_guest(valid, "abc")
        for key, value in (("architecture", "aarch64"), ("version", "44"), ("distribution", "ubuntu"),
                           ("kernel", "7.0.0"), ("enforcing", False), ("trial", "other"),
                           ("launcher", "/tmp/bwrap"), ("launcherSha256", "")):
            with self.subTest(field=key), self.assertRaises(ValueError):
                fedora.validate_guest(dict(valid, **{key: value}), "abc")

    def test_enumeration_error_below_empty_directory_is_fatal(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            (root/"empty").mkdir()
            manifest = {"empty": media.identity(root/"empty")}
            scan = os.scandir

            def unavailable(path):
                if Path(path) == root/"empty":
                    raise PermissionError("synthetic directory error")
                return scan(path)

            with patch.object(os, "scandir", unavailable), self.assertRaises(PermissionError):
                media.compare_tree(root, manifest)

    def test_incomplete_or_contradictory_live_evidence(self):
        _, template, counts = example()
        for field in ("shellPid", "databaseBeforeRepair", "profile", "photo", "bus", "directoryGrant",
                      "beforeInstall", "afterUninstall", "sessions", "first", "repair", "transfers"):
            data = deepcopy(template)
            del data[field]
            with self.subTest(missing=field), self.assertRaises(ValueError):
                run.inspect_result(data, counts)
        for value in (None, "", 0, -1, True):
            with self.subTest(pid=value), self.assertRaises(ValueError):
                run.inspect_result(dict(template, shellPid=value, afterUninstallShellPid=value), counts)
        for keys, value in [
                (["first", "commit"], "0"*64), (["first", "images"], {}), (["first", "location"], "/other"),
                (["sessions", 0, "owner", "worker"], "0"), (["sessions", 1, "owner", "editor"], ""),
                (["sessions", 0, "initial", "entries"], []), (["sessions", 1, "second", "stopped"], False),
                (["sessions", 1, "second", "windows"], ["open"]), (["afterUninstall", "desktop"], run.EXPORT),
                (["beforeInstall", "mapped"], True), (["sessions", 0, "exported", "path"], "/other"),
                (["sessions", 0, "exported", "originalSha256"], "0"*64), (["sessions", 1, "owner", "summary"], ""),
                (["beforeRepair", "state", "databaseInode"], -1), (["beforeRepair", "state", "rowsAndClocks"], []),
                (["beforeRepair", "state", "rowsAndClocks", 0, 0, 1], "other.png"),
                (["beforeRepair", "state", "rowsAndClocks", 0, 0, 2], "11111111-2222-3333-4444-555555555555"),
                (["beforeRepair", "state", "rowsAndClocks", 0, 0, 3], 1),
                (["beforeRepair", "state", "rowsAndClocks", 1, 0, 0], ""),
                (["beforeRepair", "state", "rowsAndClocks", 1, 0, 1], "not a clock")]:
            data = deepcopy(template)
            entry = data
            for key in keys[:-1]:
                entry = entry[key]
            entry[keys[-1]] = value
            data["afterRepair"] = deepcopy(data["first"])
            data["finalProfile"] = deepcopy(data["beforeRepair"])
            data["sessions"][1]["exported"] = deepcopy(data["sessions"][0]["exported"])
            for session in data["sessions"]:
                session["resumed"] = {k: v for k, v in session["owner"].items() if k != "summary"}
            with self.subTest(path=keys), self.assertRaises(ValueError):
                run.inspect_result(data, counts)
        for key in ("status", "id", "sha256", "bytes"):
            for index in (None, 0, 1):
                bad = deepcopy(counts)
                item = bad["upload"] if index is None else bad["readbacks"][index]
                item[key] = None
                with self.subTest(transfer=index, field=key), self.assertRaises(ValueError):
                    run.inspect_result(template, bad)

    def test_post_and_both_originals_must_match(self):
        asset = "11111111-2222-3333-4444-555555555555"
        photo = b"\x89PNG\r\n\x1a\nsynthetic"
        body = (b'--synthetic\r\nContent-Disposition: form-data; name="assetData"; filename="menu.png"\r\n'
                b'Content-Type: image/png\r\n\r\n'+photo+b'\r\n--synthetic--\r\n')
        headers = {"Content-Type": "multipart/form-data; boundary=synthetic"}
        reply = json.dumps(dict(id=asset, status="created")).encode()
        obs = relay.observations()
        for status, response in ((500, reply), (201, reply.replace(b"created", b"duplicate"))):
            with self.assertRaises(ValueError):
                relay.observe(obs, "POST", "/api/assets", headers, body, status, response)
        relay.observe(obs, "POST", "/api/assets", headers, body, 201, reply)
        self.assertEqual(obs["upload"]["sha256"], hashlib.sha256(photo).hexdigest())
        path = "/api/assets/"+asset+"/original"
        for wrong, status, data in ((path, 404, photo), (path, 200, b"other"), (path.replace("1", "2"), 200, photo)):
            with self.assertRaises(ValueError):
                relay.observe(obs, "GET", wrong, {}, b"", status, data)
        for _ in range(2):
            relay.observe(obs, "GET", path, {}, b"", 200, photo)
        self.assertEqual(len(obs["readbacks"]), 2)
        with self.assertRaises(ValueError):
            relay.observe(obs, "GET", path, {}, b"", 200, photo)

    def test_permission_posts_are_distinct_from_uploads(self):
        boundary = "11111111-2222-4333-8444-555555555555"
        headers = {"Content-Type": f'multipart/form-data; boundary="{boundary}"'}
        empty = f"--{boundary}\r\n\r\n--{boundary}--\r\n".encode()
        counts = relay.observations()
        route = ("POST", "/api/assets")
        relay.check(*route, headers, empty)
        relay.observe(counts, *route, headers, empty, 400, b"{}")
        self.assertEqual(counts, relay.observations())
        for status in (200, 201, 401, 500):
            with self.subTest(status=status), self.assertRaises(ValueError):
                relay.observe(counts, *route, headers, empty, status, b"{}")
        for body in (b"", empty[:-2], empty.replace(b"1", b"2"),
                     empty.replace(b"\r\n\r\n", b'\r\nContent-Disposition: form-data; name="assetData"\r\n\r\n')):
            with self.subTest(length=len(body)), self.assertRaises(ValueError):
                relay.check(*route, headers, body)
        photo = b"\x89PNG\r\n\x1a\n\0\xffbinary\r\n"
        actual = (f'--{boundary}\r\nContent-Type: application/octet-stream\r\n'
                  'Content-Disposition: form-data; name="assetData"; filename="menu.png"; '
                  "filename*=utf-8''menu.png\r\n\r\n").encode() + photo + f"\r\n--{boundary}--\r\n".encode()
        relay.check(*route, headers, actual)
        self.assertEqual(relay.photo_bytes(headers, actual), photo)
        with self.assertRaises(ValueError):
            relay.observe(counts, *route, headers, actual, 400, b"{}")
        with self.assertRaises(ValueError):
            relay.check(*route, {"Content-Type":"application/json"}, actual)
        relay.observe(counts, *route, headers, actual, 201,
                      b'{"id":"11111111-2222-4333-8444-555555555555","status":"created"}')
        saved = deepcopy(counts)
        relay.observe(counts, *route, headers, empty, 400, b"{}")
        self.assertEqual(counts, saved)

    def test_permission_checks_only_accept_fixed_unusable_identifiers(self):
        counts = relay.observations()
        for (method, path), body in relay.PROBES.items():
            headers = {"Content-Type":"application/json; charset=utf-8"} if body else {}
            with self.subTest(method=method, path=path):
                relay.check(method, path, headers, body)
                relay.observe(counts, method, path, headers, body, 400, b"{}")
                for invalid in (body+b" ", b'{"albumName":"real"}', b'{"ids":["real"],"force":true}'):
                    with self.assertRaises(ValueError):
                        relay.check(method, path, headers, invalid)
                with self.assertRaises(ValueError):
                    relay.check(method, path, {"Content-Type":"application/octet-stream"}, body)
                with self.assertRaises(ValueError):
                    relay.observe(counts, method, path, headers, body, 201, b"{}")
        self.assertEqual(counts, relay.observations())
        with self.assertRaises(ValueError):
            relay.check("DELETE", "/api/albums/11111111-2222-4333-8444-555555555555", {}, b"")

    def test_relay_diagnostic_only_contains_stage_and_status(self):
        host, port = socket.socketpair()
        trace = []
        peer = SimpleNamespace(url="http://10.0.0.2:2283/api")
        with host, port, port.makefile("rwb") as stream, patch.object(relay.http.client, "HTTPConnection") as http:
            relay.send(stream, "POST", "/api/albums", {"Content-Type":"application/json; charset=utf-8",
                                                       "x-api-key":"not-for-diagnostics"}, "e30=")
            response = http.return_value.getresponse.return_value
            response.status = 500
            response.read.return_value = b"not-for-diagnostics"
            with self.assertRaisesRegex(RuntimeError, "^Immich relay aborted$"):
                relay.forward(host, peer, relay.observations(), trace)
            self.assertEqual(trace, [{"stage":"empty-album-observe", "status":500}])

    def test_guest_channel_deadline_and_eof(self):
        one, two = socket.socketpair()
        with one, two:
            two.setblocking(False)
            with self.assertRaises(TimeoutError):
                relay.exchange(two, ["synthetic"], timeout=0.1)
            relay.disconnect(one)
            with self.assertRaises((OSError, EOFError)):
                relay.exchange(two, ["synthetic"], timeout=1)

    def test_relay_timeout_disconnects_and_reports_after_guest_stop(self):
        peer = SimpleNamespace(url="http://10.0.0.2:2283/api")
        for timeout in (True, False):
            host, port = socket.socketpair()
            events = []

            def boot():
                if not timeout:
                    events.append("stopped")
                    raise RuntimeError("guest failed")
                port.setblocking(False)
                with self.assertRaises(EOFError):
                    relay.exchange(port, ("GET", "/api/server/ping", {}, ""), timeout=2)
                events.append("stopped")

            def recover(*args):
                events.append("recovered")

            with host, port, patch.object(run, "recover_reports", recover), \
                    patch.object(relay.http.client, "HTTPConnection") as http:
                http.return_value.getresponse.side_effect = TimeoutError("do not log this")
                with self.assertRaisesRegex(RuntimeError, "relay failed" if timeout else "guest failed") as caught:
                    run.run_guest(boot, host, port, peer, relay.observations(), None, None)
                self.assertNotIn("do not log", str(caught.exception))
                self.assertEqual(events, ["stopped", "recovered"])
                self.assertEqual(host.fileno(), -1)
                self.assertEqual(port.fileno(), -1)

    def test_strict_extraction_preserves_modes_in_private_parent(self):
        with tempfile.TemporaryDirectory() as work:
            dest = Path(work)/"image"
            dest.mkdir()
            stage = Path(work)/"source"
            stage.mkdir()
            (stage/"program").write_bytes(b"synthetic executable")
            (stage/"program").chmod(0o755)
            (stage/"link").symlink_to("program")
            manifest = {path.name: media.identity(path) for path in stage.iterdir()}
            rpm = {"files": manifest}
            subprocess.run(["mksquashfs", stage, dest/"system.sqfs", *media.PACKING],
                           stdout=subprocess.DEVNULL, check=True)
            (dest/"rpm.json").write_bytes(media.encoded(rpm))
            (dest/"contents.json").write_bytes(media.encoded(manifest))
            record = dict(revision=media.REVISION, count=2, packing=list(media.PACKING), runtime={},
                          system=media.sha(dest/"system.sqfs"), rpmInventory=media.sha(dest/"rpm.json"),
                          contents=media.sha(dest/"contents.json"))
            previous = os.umask(0o077)
            try:
                with patch.object(media, "originals", return_value=(rpm, {}, manifest)):
                    result = media.verify_medium(dest, record)
                    self.assertEqual(result["totals"]["rpm"], dict(file=1, link=1, bytes=20))
            finally:
                self.assertEqual(os.umask(previous), 0o077)

    def test_strict_tree_checks_every_file_and_link(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            for folder in ("usr", "runtime/test"):
                base = root/folder
                base.mkdir(parents=True)
                (base/"file").write_bytes(b"abcdef")
                (base/"link").symlink_to("file")
            manifest = {path.relative_to(root).as_posix(): media.identity(path) for path in root.rglob("*")}
            result = media.compare_tree(root, manifest)
            self.assertEqual(result["rpm"], result["test"])
            self.assertEqual(result["rpm"], dict(file=1, link=1, bytes=6))
            self.assertEqual(manifest["runtime/test/link"][1], hashlib.sha256(b"file").hexdigest())
            for folder in ("usr", "runtime/test"):
                base = root/folder
                (base/"file").write_bytes(b"abcdeX")
                with self.assertRaisesRegex(ValueError, "differs from original"):
                    media.compare_tree(root, manifest)
                (base/"file").write_bytes(b"abcdef")
                (base/"link").unlink()
                (base/"link").symlink_to("./file")
                with self.assertRaisesRegex(ValueError, "differs from original"):
                    media.compare_tree(root, manifest)
                (base/"link").unlink()
                with self.assertRaisesRegex(ValueError, "missing entries"):
                    media.compare_tree(root, manifest)
                (base/"link").symlink_to("file")
            (root/"extra").touch()
            with self.assertRaisesRegex(ValueError, "Unexpected extracted"):
                media.compare_tree(root, manifest)

    def test_no_legacy_media_or_squashfs_errors(self):
        with tempfile.TemporaryDirectory() as work:
            output = Path(work)
            with self.assertRaisesRegex(ValueError, "Legacy media"):
                media.verify_medium(output, {})
            (output/"console.log").write_text("SQUASHFS error: Failed to read block")
            with self.assertRaisesRegex(ValueError, "SquashFS read error"):
                run.check_completion(output, "abcd")

    def test_private_medium_requires_the_reviewed_package_and_receipt(self):
        for revision, medium, digest in (
            (run.LOCAL_REVISION, "media-07", run.LOCAL_MEDIA_SHA),
            (run.RECOVERY_REVISION, "media-07", run.LOCAL_MEDIA_SHA),
            (run.RECOVERY_REVISION, media.PRIVATE_MEDIUM, "0"*64),
            (run.MAPPING_REVISION, "media-07", run.LOCAL_MEDIA_SHA),
            (run.MAPPING_REVISION, media.PRIVATE_MEDIUM, "0"*64),
            (run.BUSY_REVISION, "media-07", run.LOCAL_MEDIA_SHA),
            (run.BUSY_REVISION, media.PRIVATE_MEDIUM, "0"*64),
            (run.INCOMPLETE_REVISION, "media-07", run.LOCAL_MEDIA_SHA),
            (run.INCOMPLETE_REVISION, media.PRIVATE_MEDIUM, "0"*64),
            (run.STATUS_REVISION, media.PRIVATE_MEDIUM, run.LOCAL_MEDIA_SHA),
            (run.STATUS_REVISION, media.CURRENT_MEDIUM, run.LOCAL_MEDIA_SHA),
            (run.REGISTRATION_REVISION, media.PRIVATE_MEDIUM, run.LOCAL_MEDIA_SHA),
            (run.REGISTRATION_REVISION, media.CURRENT_MEDIUM, run.LOCAL_MEDIA_SHA),
            (run.PUBLICATION_REVISION, media.PRIVATE_MEDIUM, run.LOCAL_MEDIA_SHA),
            (run.PUBLICATION_REVISION, media.CURRENT_MEDIUM, run.LOCAL_MEDIA_SHA),
            (run.HANDOFF_REVISION, media.PRIVATE_MEDIUM, run.LOCAL_MEDIA_SHA),
            (run.HANDOFF_REVISION, media.CURRENT_MEDIUM, run.LOCAL_MEDIA_SHA),
            (run.SEPARATION_REVISION, media.PRIVATE_MEDIUM, run.LOCAL_MEDIA_SHA),
            (run.SEPARATION_REVISION, media.CURRENT_MEDIUM, run.LOCAL_MEDIA_SHA),
            (run.WAL_REVISION, "media-07", run.LOCAL_MEDIA_SHA),
            (run.WAL_REVISION, media.PRIVATE_MEDIUM, run.LOCAL_MEDIA_SHA),
            (run.WAL_REVISION, media.CURRENT_MEDIUM, run.LOCAL_MEDIA_SHA),
            (run.PROFILE_REVISION, media.CURRENT_MEDIUM, run.CURRENT_MEDIA_SHA),
            (run.DISCONNECT_REVISION, media.CURRENT_MEDIUM, run.CURRENT_MEDIA_SHA),
            (run.PROFILE_REVISION, "media-07", run.LOCAL_MEDIA_SHA),
            (run.PROFILE_REVISION, media.PRIVATE_MEDIUM, "0"*64),
            (run.BATCH_REVISION, "media-07", run.LOCAL_MEDIA_SHA),
            (run.BATCH_REVISION, media.PRIVATE_MEDIUM, "0"*64),
            (run.DISCONNECT_REVISION, media.PRIVATE_MEDIUM, run.LOCAL_MEDIA_SHA),
            (run.LOCAL_REVISION, media.PRIVATE_MEDIUM, "0"*64),
        ):
            with self.subTest(revision=revision, medium=medium), self.assertRaisesRegex(ValueError, "private desktop medium"):
                run.verify_inputs(digest, revision=revision, medium_name=medium)

    def test_select_desktop_medium_without_falling_back(self):
        record = dict(fullCheck=dict(strict=True), revision=media.REVISION, runtime={})
        with tempfile.TemporaryDirectory() as work, patch.object(media, "MEDIA", Path(work)/"media-06"), \
                patch.object(run, "package_inputs", return_value=({"runtime": {}}, None, None)), \
                patch.object(run, "verify_medium") as verify, patch.object(run, "verify_desktop") as desktop:
            old = media.MEDIA
            new = old.with_name("media-07")
            for path in (old, new):
                path.mkdir()
                (path/"media.json").write_text(json.dumps(dict(record, marker=path.name)))
            digest = media.sha(new/"media.json")
            with self.assertRaisesRegex(ValueError, "reviewed local media"):
                run.verify_inputs(digest)
            with self.assertRaisesRegex(ValueError, "Unknown desktop medium"):
                run.verify_inputs(digest, medium_name="../media-07")
            verify.assert_not_called()
            verify.side_effect = lambda path, data, check: check(path/"unpacked")
            selected = run.verify_inputs(digest, medium_name=new.name)
            self.assertEqual(selected["marker"], new.name)
            self.assertEqual(verify.call_args.args[:2], (new, selected))
            desktop.assert_called_once_with(new/"unpacked", new)
            (new/"media.json").unlink()
            (new/"media.json").symlink_to(old/"media.json")
            with self.assertRaisesRegex(ValueError, "reviewed local media"):
                run.verify_inputs(media.sha(old/"media.json"), medium_name=new.name)

    def test_post_boot_check_also_runs_after_failure(self):
        record = {"fullCheck": {"strict": True}}
        with tempfile.TemporaryDirectory() as work, patch.object(run, "launch") as launch, \
                patch.object(run, "verify_inputs", return_value=record) as verify, \
                patch.object(fedora, "authenticate", return_value={"sha256": fedora.IMAGE_SHA}) as authenticate:
            output = Path(work)
            receipt = dict(media="digest", medium="media-07", mediaBefore=record["fullCheck"], verified=False, revision=CANDIDATE,
                           guest="fedora-cloud", base={"sha256": fedora.IMAGE_SHA})
            launch.side_effect = RuntimeError("no completion")
            with self.assertRaisesRegex(RuntimeError, "no completion"):
                run.checked_launch(output, None, receipt, "test")
            verify.assert_called_once_with("digest", revision=CANDIDATE, medium_name="media-07")
            authenticate.assert_called_once_with(run.FEDORA)
            self.assertTrue((output/"media-after.json").is_file())
            self.assertFalse((output/"verified.json").exists())
            launch.side_effect = None
            verify.side_effect = ValueError("unreadable image")
            with self.assertRaisesRegex(ValueError, "unreadable image"):
                run.checked_launch(output, None, receipt, "test")
            self.assertFalse((output/"verified.json").exists())

    def test_incomplete_guest_diagnostics(self):
        with tempfile.TemporaryDirectory() as work:
            output = Path(work)
            for value in (None, "", "wrong"):
                if value is not None:
                    (output/"complete").write_text(value)
                with self.assertRaisesRegex(ValueError, "completion marker.*gnome-shell.log"):
                    run.check_completion(output, "abcd")
            (output/"complete").write_text("abcd\n")
            (output/"console.log").write_text("IFW-MENU-UNMOUNTED-other")
            with self.assertRaisesRegex(ValueError, "unmount"):
                run.check_completion(output, "abcd")
            (output/"console.log").write_text("IFW-MENU-UNMOUNTED-abcd")
            for name in ("inputs.json", "result.json"):
                with self.assertRaisesRegex(ValueError, name):
                    run.check_completion(output, "abcd")
                (output/name).touch()
            run.check_completion(output, "abcd")

    def test_desktop_requires_xkb_and_accessibility_data(self):
        files = {"/usr/"+part: () for part in media.REQUIRED}
        files["/usr/share/X11/xkb"] = ("link", "../xkeyboard-config-2", 0)
        for part in ("rules/evdev", "keycodes/evdev", "compat/complete", "types/complete", "symbols/us", "symbols/de"):
            files[media.XKB+"/"+part] = ()
        media.desktop_inputs(files)
        for name in files:
            with self.subTest(path=name):
                self.assertTrue(media.accepted(name))
                incomplete = files.copy()
                del incomplete[name]
                with self.assertRaises(ValueError):
                    media.desktop_inputs(incomplete)
        files["/usr/share/X11/xkb"] = ("link", "../other", 0)
        with self.assertRaisesRegex(ValueError, "XKB"):
            media.desktop_inputs(files)

    def test_desktop_launchers_are_required_and_executable_by_guest(self):
        self.assertIn("libexec/gio-launch-desktop", media.LAUNCHERS)
        self.assertFalse(media.accepted("/usr/libexec/gio-launch-desktop.local"))
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            for name in media.LAUNCHERS:
                self.assertIn(name, media.REQUIRED)
                path = root/"usr"/name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch()
                path.chmod(0o755)
            media.check_launchers(root)
            for name in media.LAUNCHERS:
                path = root/"usr"/name
                path.chmod(0o750)
                with self.subTest(path=name), self.assertRaisesRegex(ValueError, "executable Fedora launcher"):
                    media.check_launchers(root)
                path.chmod(0o755)
            helper = root/"usr/libexec/gio-launch-desktop"
            helper.unlink()
            helper.symlink_to("../bin/gio")
            with self.assertRaisesRegex(ValueError, "executable Fedora launcher"):
                media.check_launchers(root)

    def test_isolated_shell_uses_only_extracted_files_and_driver(self):
        root = Path("/private/system")
        driver = Path("/private/driver")
        command = shell_smoke.namespace(root, driver)
        for flag in ("--unshare-all", "--clearenv", "--die-with-parent"):
            self.assertIn(flag, command)
        self.assertNotIn("--share-net", command)
        mounts = [(command[i+1], command[i+2]) for i, flag in enumerate(command) if flag in ("--ro-bind", "--bind")]
        self.assertEqual(mounts[:3], [(str(root/"usr"), "/usr"), (str(root/"etc"), "/etc"), (str(driver), "/driver")])
        for source, target in mounts[3:]:
            self.assertTrue(target.startswith("/usr/"))
            self.assertEqual(source, str(root)+target)
        self.assertIn("dbus-run-session", command[-1])
        self.assertNotIn("flatpak run", command[-1])

    def test_only_the_same_live_shell_counts(self):
        cold, data, counts = example()
        with self.assertRaises(ValueError):
            run.inspect_result(cold, counts)
        run.inspect_result(data, counts)
        for key, value in [("passed", False), ("gnome", "GNOME Shell 46.0"),
                           ("menuObservation", "fresh-shell"), ("liveMenuRefreshVerified", False),
                           ("afterUninstallShellPid", 12), ("exportWatchErrno", 28),
                           ("finalProfile", {}), ("retainedOnUninstall", False)]:
            with self.subTest(field=key), self.assertRaises(ValueError):
                run.inspect_result(dict(data, **{key: value}), counts)
        with self.assertRaises(ValueError):
            run.inspect_result(data, dict(uploads=2, originals=2))
        data["sessions"][1]["resumed"]["worker"] = "99"
        with self.assertRaises(ValueError):
            run.inspect_result(data, counts)

    def test_only_the_fixture_requests(self):
        with self.assertRaises(ValueError):
            relay.check("POST", "/api/assets", {"Content-Type": "multipart/form-data"}, b"png")
        relay.check("GET", "/api/assets/" + "a"*36 + "/original", {}, b"")
        for args in [("GET", "http://localhost/api/assets", {}, b""),
                     ("GET", "/api/albums", {"Host": "example.invalid"}, b""),
                     ("POST", "/api/assets", {}, b"x" * (relay.LIMIT + 1)),
                     ("GET", "/api/albums", {"Range": "bad\nheader"}, b""),
                     ("DELETE", "/api/assets", {}, b"")]:
            with self.assertRaises(ValueError):
                relay.check(*args)

    def test_serial_frame_boundaries(self):
        stream = io.BytesIO()
        relay.send(stream, "first", 201)
        relay.send(stream, "second", 200)
        stream.seek(0)
        self.assertEqual(relay.receive(stream), ["first", 201])
        self.assertEqual(relay.receive(stream), ["second", 200])
        with self.assertRaises(EOFError):
            relay.receive(stream)
        with self.assertRaises(ValueError):
            relay.receive(io.BytesIO(b"[3]"))
        with self.assertRaises(ValueError):
            relay.send(stream, "x" * relay.FRAME)

    def test_desktop_roots_and_transient_caches(self):
        for path in ("/usr/bin/flatpak", "/usr/lib64/gio/modules/libdconfsettings.so",
                     "/usr/libexec/xdg-document-portal", "/etc/fonts/fonts.conf"):
            self.assertTrue(media.accepted(path))
        for path in ("/usr/local/bin/flatpak", "/home/example/.config/gnome", "/etc/machine-id",
                     "/usr/share/glib-2.0/schemas/gschemas.compiled", "/usr/lib64/gconv/gconv-modules.cache"):
            self.assertFalse(media.accepted(path))

if __name__ == "__main__":
    unittest.main()
