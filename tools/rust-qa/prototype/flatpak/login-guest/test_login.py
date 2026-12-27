"""Offline-only checks. No guest, D-Bus or workload is started."""
from copy import deepcopy
import io
import json
import os
import subprocess
from types import SimpleNamespace
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch

import activation
import launch
import sources
import boot
import bundle_install
import editor_diagnostics


def example():
    test = "1" * 32
    report = dict(trial=test, package=dict(commit="2"*64, images={"worker":"3"*64}, revision="a"*40))
    events = [dict(trial=test, stage=s) for s in launch.STAGES]
    markers = {e["stage"]:e for e in events}
    markers["first-session"]["session"] = "2"
    markers["second-session"]["session"] = "5"
    session = {"Name":"liveuser", "User":"1000", "Class":"user", "Seat":"seat0",
               "Remote":"no", "Type":"wayland", "State":"active", "Active":"yes", "LockedHint":"no"}
    first = dict(session, Id="2", Service="gdm-autologin")
    second = dict(session, Id="5", Service="gdm-password")
    for name, sid in (("enable","2"), ("logout","2"), ("reopen","5")):
        markers[name].update(session=sid, foreground=True, activation=False, sessionCheck="active")
    enabled = dict(shell=900, editor=987, worker=988, empty=True, entry="4"*64, database=452)
    photo = dict(sha256="6"*64, bytes=123)
    asset = "11111111-2222-4333-8444-555555555555"
    reopened = dict(**photo, shell=1000, editor=1023, worker=1024, portalLogin=True, activatedSameOwner=True,
                    asset=asset, entry=enabled["entry"], database=enabled["database"])
    reopened["activation"] = dict(tray=False, visibleAtLogin=True, hiddenBeforeLaunch=True, visibleAfterLaunch=True,
                                  revision="a"*12, settingsChecked=True, sameBusOwner=True, sameHiddenPair=True)
    events[-1].update(enforcing=True, loopback=True, gnome="GNOME Shell 51.1", first=first, second=second,
                      installed=dict(commit="2"*64, images={"worker":"3"*64}), enabled=enabled, reopened=reopened, media=photo)
    upload = dict(photo, status=201, id=asset)
    counts = dict(uploads=1, originals=2, upload=upload, readbacks=[dict(upload,status=200) for _ in range(2)])
    return events, report, counts


class Activation(unittest.TestCase):
    def setUp(self):
        self.login = login = MagicMock(PROGRAM="immich-folder-watch", TABS=("button",), LABEL="Start in background at login")
        login.GLib.Error = OSError
        login.GLib.MainContext.default.return_value.pending.return_value = False
        login.wait_for.side_effect = self.wait_once
        self.root = root = login.Atspi.get_desktop.return_value
        root.get_child_count.return_value = 2
        self.foreign, self.app, self.frame = MagicMock(), MagicMock(), MagicMock()
        self.foreign.get_name.return_value = "Settings"
        root.get_child_at_index.side_effect = [self.foreign, self.app].__getitem__
        self.app.get_name.return_value = login.PROGRAM
        self.app.get_role.return_value = login.Atspi.Role.APPLICATION
        self.app.app.bus_name = self.frame.app.bus_name = ":1.31"
        self.app.get_child_count.return_value = 1
        self.app.get_child_at_index.return_value = self.frame
        self.frame.get_role.return_value = login.Atspi.Role.FRAME
        self.frame.get_state_set.return_value.contains.return_value = True
        self.bounds = SimpleNamespace(width=800, height=600)
        login.Atspi.Component.get_extents.return_value = self.bounds
        self.header = "Rust prototype version: 0.0.0 (aaaaaaaaaaaa)"
        self.controls = {name:MagicMock() for name in (self.header, "Settings", login.LABEL)}
        for name, node in self.controls.items():
            node.app.bus_name = ":1.31"
            node.get_name.return_value = name
        self.controls[login.LABEL].get_state_set.return_value.contains.return_value = True
        login.control.side_effect = lambda name, roles, *, application: self.controls[name]

    @staticmethod
    def wait_once(probe, timeout, message):
        value = probe()
        if not value:
            raise TimeoutError(message)
        return value

    def test_surface_distinguishes_hidden_from_unreadable_or_wrong_app(self):
        self.assertEqual(activation.surface(self.login), ":1.31")
        self.root.get_child_count.return_value = 1
        self.assertIs(activation.surface(self.login), False)
        self.root.get_child_count.return_value = 0
        self.assertIsNone(activation.surface(self.login))
        self.root.get_child_count.return_value = 2
        self.app.get_child_count.return_value = 0
        self.assertIs(activation.surface(self.login), False)
        self.app.get_child_count.return_value = 1
        self.bounds.width = 0
        self.assertIsNone(activation.surface(self.login))
        self.bounds.width = 400
        self.frame.get_state_set.return_value.contains.return_value = False
        self.assertIsNone(activation.surface(self.login))
        self.frame.get_state_set.side_effect = OSError("private")
        self.assertIsNone(activation.surface(self.login))
        self.foreign.get_name.return_value = self.login.PROGRAM
        with self.assertRaises(AssertionError):
            activation.surface(self.login)

    def run_reopen(self, *, close=True, open_window=True, changed=False, changed_bus=False):
        self.trial = trial = MagicMock(REF="app/synthetic")
        owner = dict(name="test-profile", editor=2, worker=3)
        if close:
            self.login.send.side_effect = lambda *_: setattr(self.app.get_child_count, "return_value", 0)
        if open_window:
            trial.command.side_effect = lambda *_: setattr(self.app.get_child_count, "return_value", 1)
        self.login.images.side_effect = [dict(owner,worker=7) if changed else owner, owner]
        with patch.object(activation, "primary", side_effect=[":1.11", ":1.11", ":1.12" if changed_bus else ":1.11"]):
            return activation.reopen(self.login, trial, "profile", {"revision":"a"*40}, owner)

    def test_scoped_settings_checked_only_after_visible_hidden_visible_cycle(self):
        self.assertEqual(self.run_reopen(), example()[0][-1]["reopened"]["activation"])
        self.login.send.assert_called_once_with("test-profile", "close")
        self.trial.command.assert_called_once_with(["flatpak", "run", "--user", self.trial.REF])
        self.login.Atspi.Action.do_action.assert_called_once_with(self.controls["Settings"], 0)
        self.assertEqual([call.args[0] for call in self.login.control.call_args_list],
                         [self.header, self.header, "Settings", self.login.LABEL])
        self.assertTrue(all(call.kwargs == {"application":":1.31"} for call in self.login.control.call_args_list))

    def test_close_reopen_and_continuous_pair_are_mandatory(self):
        for key in ("close", "open_window", "changed", "changed_bus"):
            self.app.get_child_count.return_value = 1
            self.login.send.side_effect = None
            with self.subTest(key=key), self.assertRaises((TimeoutError, AssertionError)):
                self.run_reopen(**{key:key.startswith("changed")})

    def test_reject_controls_from_another_application_and_unchecked_setting(self):
        for node in self.controls.values():
            with patch.object(node.app, "bus_name", ":1.99"), self.assertRaises(AssertionError):
                self.run_reopen()
        self.controls[self.login.LABEL].get_state_set.return_value.contains.return_value = False
        with self.assertRaises(TimeoutError):
            self.run_reopen()

    def test_fresh_results_require_all_activation_observations(self):
        events,report,counts = example()
        evidence = events[-1]["reopened"]["activation"]
        for key in evidence:
            with self.subTest(key=key), patch.dict(evidence, {key:None}), self.assertRaises(ValueError):
                launch.validate(events, report, counts)
        del events[-1]["reopened"]["activation"]
        launch.validate_transfer(events, report, counts)
        with self.assertRaises(ValueError):
            launch.validate(events, report, counts)

    def test_historical_05_is_transfer_evidence_only(self):
        if not (sources.AREA/"run-bb98cf11-05").exists():
            self.skipTest("Private historical observation is unavailable")
        self.assertEqual(launch.historical_transfer(), dict(revision="bb98cf11ca2b64e9f710f77fe8d7f1dbee013170",
                                                            transfer=True, activationVerified=False))


class Foreground(unittest.TestCase):
    def setUp(self):
        events, _, _ = example()
        self.first = events[-1]["first"]
        self.online = dict(self.first, State="online", Active="no")
        self.greeter = dict(Id="3", Class="greeter", Service="gdm-launch-environment", Seat="seat0",
                            Active="yes", State="active", Type="wayland", Remote="no")
        self.before = {"2":self.online, "3":self.greeter}
        self.after = {"2":self.first}
        for target in ("active", "marker"):
            mock = patch.object(boot, target)
            setattr(self, target, mock.start())
            self.addCleanup(mock.stop)
        for mock in (patch.object(boot, "UID", 1000, create=True), patch.object(boot.time, "sleep")):
            mock.start()
            self.addCleanup(mock.stop)
        run = patch.object(subprocess, "run")
        self.run_command = run.start()
        self.addCleanup(run.stop)

    def test_space_greeter_presses_across_startup(self):
        greeter = dict(self.greeter, LockedHint="no")
        for changes in (dict(Active="no"), dict(Remote="yes"), dict(LockedHint="yes"),
                        dict(Service="other"), dict(Class="user"), dict(Type="tty")):
            self.assertIsNone(boot.ready_greeter({"3":dict(greeter, **changes)}, "2"))
        self.assertIsNone(boot.ready_greeter({"3":greeter, "2":self.first}, "2"))
        self.assertIsNone(boot.ready_greeter({"3":greeter, "4":self.online}, "2"))
        self.active.return_value = {"3":greeter}
        times = []
        self.marker.side_effect = lambda name: times.append((name, boot.time.sleep.call_count))
        with patch.object(boot.time, "monotonic", lambda: boot.time.sleep.call_count):
            with self.assertRaises(TimeoutError):
                boot.next_graphical("2")
        self.assertEqual(times, [("greeter", 4), ("greeter", 19), ("greeter", 44)])

    def test_changed_greeter_restarts_delay_and_login_cancels_return(self):
        self.active.side_effect = [{"3":dict(self.greeter, LockedHint="no")}] * 4 + [
            {"4":dict(self.greeter, Id="4", LockedHint="no")}] * 4
        second = dict(self.first, Id="5", Service="gdm-password")
        with patch.object(boot, "graphical", side_effect=[None]*8 + [second]), \
                patch.object(boot.time, "monotonic", lambda: boot.time.sleep.call_count):
            self.assertEqual(boot.next_graphical("2"), second)
        self.marker.assert_not_called()

    def test_return_only_unlocked_original_autologin_to_foreground_once(self):
        self.active.side_effect = [self.before, self.before, self.after]
        boot.foreground("enable", self.first)
        self.run_command.assert_called_once_with(["loginctl", "--no-ask-password", "activate", "2"],
                                                 check=True, timeout=10, stdin=subprocess.DEVNULL,
                                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.marker.assert_called_once_with("enable", session="2", foreground=True, activation=True,
                                            sessionCheck="active")

    def test_already_active_needs_no_command(self):
        self.active.return_value = self.after
        for name in ("enable", "logout", "reopen"):
            boot.foreground(name, self.first)
            self.marker.assert_called_with(name, session="2", foreground=True, activation=False, sessionCheck="active")
        self.run_command.assert_not_called()

    def test_never_select_a_locked_replaced_ambiguous_or_foreign_session(self):
        missing_lock = self.online.copy()
        del missing_lock["LockedHint"]
        bad = [({}, "missing"), ({"2":missing_lock}, "unknown-lock"), ({"2":self.online}, "unexpected-greeter"),
               ({"2":dict(self.online, LockedHint="yes")}, "locked"),
               ({**self.before, "4":dict(self.online, Id="4")}, "other-session"),
               ({"2":self.first,"3":self.greeter}, "ambiguous-seat")]
        for key, value in (("Id","9"), ("Service","gdm-password"), ("Name","other"), ("User","1001"),
                           ("Class","greeter"), ("Type","tty"), ("Seat","seat1"), ("Remote","yes"),
                           ("State","closing"), ("Active","yes")):
            bad.append(({"2":dict(self.online, **{key:value}), "3":self.greeter}, "changed"))
        for key, value in (("Service","gdm-password"), ("Remote","yes"), ("Type","x11"), ("Active","no")):
            bad.append(({"2":self.online, "3":dict(self.greeter, **{key:value})}, "unexpected-greeter"))
        for records, reason in bad:
            self.active.return_value = records
            with self.subTest(records=records), self.assertRaises(RuntimeError):
                boot.foreground("enable", self.first)
            self.marker.assert_called_with("enable", session="2", foreground=False, activation=False, sessionCheck=reason)
        self.run_command.assert_not_called()

    def test_never_activate_a_later_login_or_logout(self):
        self.active.return_value = self.before
        for name in ("logout", "reopen"):
            with self.assertRaises(RuntimeError):
                boot.foreground(name, self.first)
        self.active.return_value = {"2":dict(self.online, Service="gdm-password"), "3":self.greeter}
        with self.assertRaises(RuntimeError):
            boot.foreground("enable", dict(self.first, Service="gdm-password"))
        self.run_command.assert_not_called()

    def test_refuse_changed_session_after_request_or_noninteractive_failure(self):
        for records, reason in (({"5":dict(self.first, Id="5")}, "missing"),
                                ({"2":dict(self.first, LockedHint="yes")}, "locked"),
                                ({"2":dict(self.first, User="1001")}, "changed")):
            self.active.side_effect = [self.before, records]
            with self.assertRaises(RuntimeError):
                boot.foreground("enable", self.first)
            self.marker.assert_called_with("enable", session="2", foreground=False, activation=True, sessionCheck=reason)
            self.run_command.assert_called_once()
            self.run_command.reset_mock()
        self.active.side_effect = [self.before]
        self.run_command.side_effect = subprocess.CalledProcessError(1, ["private"])
        with self.assertRaises(RuntimeError):
            boot.foreground("enable", self.first)
        self.marker.assert_called_with("enable", session="2", foreground=False, activation=True,
                                       sessionCheck="command-failed")
        self.run_command.assert_called_once()

    def test_inactive_session_after_switch_times_out_without_more_input(self):
        self.active.return_value = self.before
        with patch.object(boot.time, "monotonic", side_effect=[0, 1, 15]), self.assertRaises(RuntimeError):
            boot.foreground("enable", self.first)
        self.run_command.assert_called_once()
        self.marker.assert_called_once_with("enable", session="2", foreground=False, activation=True,
                                            sessionCheck="timeout")

    def test_host_requires_foreground_and_unchanged_id_for_all_desktop_operations(self):
        events, report, counts = example()
        markers = {event["stage"]:event for event in events}
        markers["enable"]["activation"] = True
        launch.validate(events, report, counts)
        for name in ("enable", "logout", "reopen"):
            for change in (dict(session="7"), dict(foreground=False), dict(sessionCheck="locked"), dict(activation=None)):
                with patch.dict(markers[name], change), self.assertRaises(ValueError):
                    launch.validate(events, report, counts)
            if name != "enable":
                with patch.dict(markers[name], activation=True), self.assertRaises(ValueError):
                    launch.validate(events, report, counts)
        for key in ("first", "second"):
            with patch.dict(events[-1][key], LockedHint="yes"), self.assertRaises(ValueError):
                launch.validate(events, report, counts)


class Login(unittest.TestCase):
    def test_editor_failure_identifies_nested_observer_without_exporting_text(self):
        private = "synthetic-private-data"

        def editor():
            images()

        def images():
            raise TimeoutError(private)

        for helper in (editor, images):
            helper.__code__ = helper.__code__.replace(co_filename="/mnt/drivers/prototype/flatpak/login_profiles.py")
        with tempfile.TemporaryDirectory() as work:
            home = Path(work)
            (home/"initial.log").write_text(private+" WGPU AT-SPI")
            (home/"active").mkdir()
            (home/"active/sync-state.db").touch()
            try:
                editor()
            except TimeoutError as error:
                record = editor_diagnostics.failure(error, home, home, home/"entry")
        self.assertEqual((record["site"], record["line"], record["error"]),
                         ("images", images.__code__.co_firstlineno+1, "TimeoutError"))
        self.assertTrue(record["database"] and record["graphics"] and record["accessibility"])
        self.assertFalse(record["entry"] or record["panic"])
        self.assertNotIn(private, json.dumps(record))

    def test_editor_supervisor_rejects_noncanonical_values(self):
        private = "synthetic-private-data"
        record = editor_diagnostics.filtered(dict(site=private, error=private, line=76, entry=private, log=True,
                                                  sessionBus=1, stderr=private))
        self.assertEqual((record["site"], record["line"], record["error"]), ("other", 0, "other"))
        self.assertFalse(record["entry"] or record["sessionBus"])
        self.assertTrue(record["log"])
        self.assertNotIn(private, json.dumps(record))
        self.assertEqual(editor_diagnostics.filtered(dict(site="editor", line=10**9))["line"], 0)
        self.assertEqual(editor_diagnostics.filtered(None), {})

    def test_scratch_disk_and_reports_fit_the_preparation_budget(self):
        # Model the checked inputs and hard-linked seed without allocating disk space.
        extra = launch.STORE_BYTES + launch.REPORT_ALLOWANCE
        self.assertEqual(extra, (2048+4)*1024**2)
        self.assertEqual(launch.BUDGET, 6*1024**3)
        existing = SimpleNamespace(st_dev=1, st_ino=42, st_size=6_016_263_162 - (1664+4)*1024**2)
        source = SimpleNamespace(lstat=lambda: existing, is_file=lambda: True)
        disk = SimpleNamespace(free=extra+1)
        with patch.object(launch.media, "entries", return_value=[source,source]), \
                patch.object(launch.shutil, "disk_usage", return_value=disk):
            self.assertEqual(launch.capacity(extra), existing.st_size+extra)
            disk.free = extra
            with self.assertRaises(ValueError):
                launch.capacity(extra)
            disk.free += 1
            existing.st_size = launch.BUDGET-extra
            with self.assertRaises(ValueError):
                launch.capacity(extra)

    def test_offline_installs_keep_signature_checks_and_discard_output(self):
        seed, home = Path("/synthetic/seed"), Path("/synthetic/home")
        for name, role in bundle_install.BUNDLES.items():
            with self.subTest(role=role), patch.object(subprocess, "run", return_value=SimpleNamespace(returncode=0)) as run:
                bundle_install.install(name, seed, home)
                args = run.call_args.args[0]
                self.assertEqual(args[-1], str(seed/(name+".flatpak")))
                self.assertEqual("--gpg-file=/synthetic/seed/flathub.gpg" in args, role != "app")
                self.assertIn("--noninteractive", args)
                self.assertIn("--user", args)
                self.assertTrue(run.call_args.kwargs["capture_output"])
                self.assertEqual(run.call_args.kwargs["stdin"], subprocess.DEVNULL)

    def test_flatpak_failure_is_categorized_without_paths_or_output(self):
        private = b"synthetic-private-value"
        for text, reason in ((b"GPG verification failed", "signature"), (b"No space left on device", "space"),
                             (b"/tmp: No such file or directory", "missing"), (b"Inappropriate ioctl", "terminal"),
                             (b"Permission denied", "denied"), (b"Unknown option", "option"), (b"--", "other")):
            result = SimpleNamespace(returncode=1, stdout=private, stderr=text + b" " + private)
            with self.subTest(reason=reason), patch.object(subprocess, "run", return_value=result), \
                    patch.object(os, "access", return_value=True), patch.object(Path, "is_mount", return_value=False), \
                    self.assertRaises(bundle_install.InstallFailure) as failure:
                bundle_install.install("org.freedesktop.Platform", Path("/seed"), Path("/home/synthetic"))
            details = failure.exception.details
            self.assertEqual(details["reason"], reason)
            self.assertEqual(details["bundle"], "platform")
            self.assertEqual(details["store"], "unmounted")
            self.assertEqual(details["tmpMentioned"], "yes" if reason == "missing" else "no")
            self.assertNotIn(private.decode(), json.dumps(details))

    def test_storage_and_supervisor_preserve_only_fixed_values(self):
        store = SimpleNamespace(is_mount=lambda: True, stat=lambda: SimpleNamespace(st_uid=os.getuid()))
        usage = SimpleNamespace(f_bavail=40000, f_frsize=4096, f_favail=2)
        with patch.object(os, "statvfs", return_value=usage), patch.object(os, "access", return_value=True):
            self.assertEqual(bundle_install.storage(store), dict(store="writable", free="below-512MiB"))
            usage.f_favail = 0
            self.assertEqual(bundle_install.storage(store)["free"], "empty")
            store.stat = lambda: SimpleNamespace(st_uid=os.getuid()+1)
            self.assertEqual(bundle_install.storage(store), dict(store="wrong-owner"))
        private = "synthetic-private-value"
        record = dict(line=26, install=dict(bundle="gl", reason=private, store="writable", stderr=private))
        result = SimpleNamespace(returncode=1, stdout=json.dumps(record), stderr=private)
        with patch.object(boot, "UID", 1000, create=True), patch.object(boot, "marker") as marker, \
                patch.object(subprocess, "run", return_value=result), self.assertRaises(RuntimeError):
            boot.user("install")
        payload = marker.call_args.kwargs
        self.assertEqual(payload["install"]["reason"], "other")
        self.assertEqual(payload["install"]["bundle"], "gl")
        self.assertNotIn(private, json.dumps(payload))

    def test_guest_diagnostics_retain_only_selected_status_fields(self):
        private = "synthetic-private-value"
        units = (f"Id=livesys.service\nLoadState=loaded\nActiveState=active\nExecMainStatus=0\n"
                 f"StatusText={private}\n\nId=gdm.service\nSubState={private}\nActiveState=failed\n"
                 f"Result=exit-code\nExecMainStatus=5\n\nId={private}\nActiveState=active")
        session = dict(Name=private, Id=private, Service="gdm-password", Class="user", Type="wayland",
                       State=private, Seat="seat0")
        with patch.object(boot,"capture",return_value=units), patch.object(boot,"active",return_value={i:session for i in range(10)}):
            details = boot.diagnostics()
        self.assertNotIn(private, json.dumps(details))
        self.assertEqual(len(details["sessions"]), 8)
        self.assertEqual(details["sessions"][0]["Service"], "gdm-password")
        self.assertEqual(details["units"]["livesys.service"]["exit"], 0)
        self.assertEqual(details["units"]["gdm.service"]["exit"], 5)
        self.assertEqual(details["units"]["gdm.service"]["Result"], "exit-code")
        with patch.object(boot,"capture",side_effect=OSError(private)):
            self.assertEqual(boot.diagnostics(), dict(units={},sessions=[]))

    def test_isolated_boot_command_and_guest_slot(self):
        args = launch.command("a"*32, 31, 32)
        launch.menu.SLOT["validate"](args)
        for option, value in (("-nic","none"), ("-m","4096"), ("-display","none"), ("-kernel","linux"),
                              ("-initrd","initrd"), ("-cdrom",str(sources.AREA/sources.ISO))):
            self.assertEqual(args[args.index(option)+1], value)
        self.assertIn("file=seed.iso,if=virtio,format=raw,readonly=on", args)
        self.assertIn("rd.live.check",args[args.index("-append")+1])
        for option in ("-virtfs","-fsdev","-netdev","-snapshot","-vnc"):
            self.assertNotIn(option,args)
        with self.assertRaises(ValueError):
            launch.command("guest", 31, 32)

    def test_two_graphical_sessions_required(self):
        events,report,counts = example()
        launch.validate(events, report, counts)
        for path, invalid in ((["first","Service"],"runuser-l"), (["second","Id"],"2"),
                              (["second","Type"],"tty"), (["second","User"],"1001"), (["second","Remote"],"yes"),
                              (["second","Seat"],"seat1"), (["second","Class"],"greeter"),
                              (["installed","commit"],"f"*64), (["installed","images"],{}),
                              (["enabled","empty"],False), (["reopened","portalLogin"],False),
                              (["reopened","activatedSameOwner"],False), (["reopened","editor"],987),
                              (["reopened","shell"],900), (["reopened","worker"],0), (["reopened","entry"],"b"*64),
                              (["reopened","database"],133), (["media","bytes"],999),
                              (["loopback"],False), (["enforcing"],False), (["gnome"],"GNOME Shell 47.1")):
            new = deepcopy(events)
            obj = new[-1]
            for key in path[:-1]:
                obj = obj[key]
            obj[path[-1]] = invalid
            with self.subTest(path=path), self.assertRaises(ValueError):
                launch.validate(new,report,counts)

    def test_logout_and_active_greeter_order(self):
        events,report,counts = example()
        greeter = dict(stage="greeter",trial=report["trial"])
        launch.validate(events[:-3]+[greeter]+events[-3:],report,counts)
        for bad in ([greeter]+events, events[:-3]+[greeter]*4+events[-3:], events[:-1]):
            with self.assertRaises(ValueError):
                launch.validate(bad,report,counts)
        for index in range(len(events)):
            with self.subTest(stage=index), self.assertRaises(ValueError):
                launch.validate(events[:index]+events[index+1:],report,counts)

    def test_both_originals_and_only_one_upload(self):
        events,report,counts = example()
        for change in (dict(uploads=2),dict(originals=0),dict(upload=None),dict(readbacks=[])):
            with self.assertRaises(ValueError):
                launch.validate(events,report,dict(counts,**change))
        for index in (0,1):
            for field in ("status","id","sha256","bytes"):
                broken = deepcopy(counts)
                broken["readbacks"][index][field] = None
                with self.subTest(index=index,field=field), self.assertRaises(ValueError):
                    launch.validate(events,report,broken)

    def test_console_only_allows_return_after_logout_and_photo(self):
        events,report,_ = example()
        greeter = dict(stage="greeter",trial=report["trial"])

        def play(sequence, keys):
            reader, writer = os.pipe()
            with os.fdopen(writer, "wb") as stream:
                stream.write(b"unrelated boot output\n")
                for event in sequence:
                    stream.write(b"IFW-LOGIN " + json.dumps(event).encode()+b"\r\n")
            with os.fdopen(reader, "rb") as stream:
                process = SimpleNamespace(stdout=stream, wait=lambda timeout:0)
                logs = io.StringIO()
                observed = []
                launch.consume(process, SimpleNamespace(sendall=keys.append), report["trial"], logs, observed)
                self.assertEqual(observed,sequence)
                self.assertNotIn("unrelated boot output", logs.getvalue())

        for bad in ([greeter], [dict(greeter,trial="other")], events+[greeter]):
            keys = []
            with self.assertRaises(ValueError):
                play(bad,keys)
            self.assertEqual(keys,[])
        keys = []
        play(events[:-3]+[greeter]+events[-3:],keys)
        self.assertEqual(keys,[b"sendkey ret\n"])

    def test_only_reviewed_application_pairs_with_the_same_runtime(self):
        revision = sources.media.REVISION
        bundle, current = sources.package(revision)
        self.assertEqual([current], json.loads(sources.menu.INPUTS.read_bytes())["bundles"])
        receipt = json.loads(bundle.with_name("build.json").read_bytes())
        other = "a"*40
        with self.assertRaises(ValueError):
            sources.package(other)
        with patch.dict(sources.PACKAGES, {other: ("b"*64, "c"*64)}):
            fresh = dict(receipt, revision=other, bundleSha256="c"*64)
            for incorrect in (receipt, dict(fresh, experimental=True), dict(fresh, bundleSha256="x"*64),
                              dict(fresh, ref="app/wrong/x86_64/master"), dict(fresh, bundleBytes=1)):
                with self.assertRaises(ValueError):
                    sources.package_record(other, incorrect, bundle.stat().st_size)
            pin = sources.package_record(other, fresh, bundle.stat().st_size)
            self.assertEqual((pin["revision"],pin["receiptSha256"],pin["sha256"]), (other,"b"*64,"c"*64))
            fresh["metadata"]["Application"]["runtime"] = "org.freedesktop.Platform/x86_64/other"
            with self.assertRaises(ValueError):
                sources.package_record(other, fresh, bundle.stat().st_size)

    def test_private_candidate_receipts_match_menu_selection(self):
        for revision in sources.PRIVATE_REVISIONS:
            with self.subTest(revision=revision):
                receipt, bundle = sources.PACKAGES[revision]
                self.assertEqual(receipt, sources.menu.PACKAGES[revision][1])
                self.assertNotEqual(receipt, bundle)

    def test_private_candidate_directories_and_boot_image(self):
        revision = sources.LOCAL_REVISION
        with tempfile.TemporaryDirectory() as work, patch.dict(os.environ, IFW_LOGIN_PACKAGE_ROOT=work):
            root = Path(work)
            area = root/"checks"/sources.AREA.name
            area.parent.mkdir(mode=0o700)
            area.mkdir(mode=0o700)
            for candidate in (revision, sources.RECOVERY_REVISION, sources.MAPPING_REVISION, sources.BUSY_REVISION,
                              sources.INCOMPLETE_REVISION, sources.BATCH_REVISION, sources.PROFILE_REVISION,
                              sources.WAL_REVISION, sources.SEPARATION_REVISION,
                              sources.HANDOFF_REVISION, sources.PUBLICATION_REVISION, sources.REGISTRATION_REVISION,
                              sources.STATUS_REVISION):
                with self.subTest(candidate=candidate):
                    self.assertEqual(launch.work_area(candidate), area)
                    self.assertEqual(sources.package_directory(candidate), root/"flatpak")
            self.assertEqual(launch.work_area(sources.NAMED_REVISION), sources.AREA)
            for peer in (None, 31):
                args = launch.command("a"*32, peer, 32, area=area)
                self.assertEqual(args[args.index("-cdrom")+1], str(area/sources.ISO))
                self.assertEqual(args[args.index("-nic")+1], "none")
            area.chmod(0o755)
            with self.assertRaisesRegex(ValueError, "private login"):
                launch.work_area(revision)
            area.rmdir()
            area.symlink_to(root)
            with self.assertRaisesRegex(ValueError, "private login"):
                launch.work_area(revision)
        with patch.dict(os.environ, IFW_LOGIN_PACKAGE_ROOT=""):
            with self.assertRaisesRegex(ValueError, "private build"):
                sources.package(revision)

    @unittest.skipUnless(os.environ.get("IFW_LOGIN_PACKAGE_ROOT"), "Private x64 package required")
    def test_private_candidate_against_its_own_receipt(self):
        receipt = json.loads((sources.private_root()/"flatpak/build.json").read_bytes())
        revision = receipt["revision"]
        self.assertIn(revision, sources.PRIVATE_REVISIONS)
        path, pin = sources.package(revision)
        self.assertEqual(path.parent, sources.private_root()/"flatpak")
        if revision == sources.STATUS_REVISION:
            self.assertEqual(pin["commit"], "07c19bfdd5742ad16f528ab7ac3e83a8997e3cb76aaa2ff3819c83d655152d51")
            self.assertEqual(pin["images"], {
                "immich-folder-watch": "e33d3eeb256f0857cc6a6d088de48fe6636235e119e87f84ba14b2acb4a98ee2",
                "immich-folder-watch-worker": "819ed3d664515f5e4de32de65ff45c0deca91dd49e24745aca9616cc7640804d",
            })
        elif revision == sources.REGISTRATION_REVISION:
            self.assertEqual(pin["commit"], "b0b0ac23d62b9c16768345584766b5e80b8da477a36c998a8c0b09b9487f8f4c")
            self.assertEqual(pin["images"], {
                "immich-folder-watch": "10afbfd3031a8b9d2ded6992a765ce20f287a6bb047622f783bebd690da7181c",
                "immich-folder-watch-worker": "4419754fb84da0a57df5c51d480bb0e993c600040a8c773e052da315a49fa5d4",
            })
        elif revision == sources.PUBLICATION_REVISION:
            self.assertEqual(pin["commit"], "165252664ca1c80fcb99f8f404d53d8ac1133c9bc759f55f996bcd44a12bd8ab")
            self.assertEqual(pin["images"], {
                "immich-folder-watch": "957f39d6d47dd308944c7e75001b80199818aa41cdbf4c1dc250718ceef636b8",
                "immich-folder-watch-worker": "ac551744770fa029bd0a4efea8f736b8d3e1040a8f41292f7a116c2e5ff34257",
            })
        elif revision == sources.HANDOFF_REVISION:
            self.assertEqual(pin["commit"], "235e8788482cdc349601918c4aa688afb1dceefc19adfa158247ab292d532acd")
            self.assertEqual(pin["images"], {
                "immich-folder-watch": "22aed47311d2af152588a55ee749e2e687c709115d26406f0534802cf1e8ce24",
                "immich-folder-watch-worker": "3f7fa1ff1100a99696fe31c6165a939d3967e4faa2af47dcab22b54966aacb50",
            })
        elif revision == sources.SEPARATION_REVISION:
            self.assertEqual(pin["commit"], "fc3c3df87f574d3018311622fdcaf09a40b1dbe23a9a8b03e28b13dfdcfceb62")
            self.assertEqual(pin["images"], {
                "immich-folder-watch": "4c8ffd3018e72cdfa0d6ce25f5d569fafd5ec8a6be91cabc43904523f79b4ab9",
                "immich-folder-watch-worker": "952b6ea43d381d692a96a9c922789a543b3de91ab42f8674e231fbda55d26cd5",
            })
        elif revision == sources.WAL_REVISION:
            self.assertEqual(pin["commit"], "04a9c6a9f3e6e4acabef4c9eb8bf48c6e1c10dfb0ea11a63621a9fd034438375")
            self.assertEqual(pin["images"], {
                "immich-folder-watch": "b907733c865749f94e2817ab8d45b7f48a97ed6e24adf78c63b66ef9315d7ed5",
                "immich-folder-watch-worker": "a566e7a353f85261af394bcdad3f15decff830e1a0f0438e840032e913b1187b",
            })
        elif revision == sources.PROFILE_REVISION:
            self.assertEqual(pin["commit"], "8c3b08b7080b9fec6ae2f06c61b4277799df0495775caeb114e4c148e8d7f2c6")
            self.assertEqual(pin["images"], {
                "immich-folder-watch": "bfec8351732aa5f2dd48eda2f9cd457a6eebdecd8a0a49aa6210149d3f5778e4",
                "immich-folder-watch-worker": "d0f1604ec388baf59e4c98d149625acf370352b487bddf705bb3b549bcb711df",
            })
        elif revision == sources.BATCH_REVISION:
            self.assertEqual(pin["commit"], "337028e8847e5d7ecf694f19c9d1568f564711ac5c7bfe591e797f9feadd351d")
            self.assertEqual(pin["images"], {
                "immich-folder-watch": "eea3f8e574208be21cd6c4eec733096f32c0d5083909f869e9a420cb072c1c40",
                "immich-folder-watch-worker": "ad55c527660a2306d919dfcdce3ada7dd525558ffbbd62e627cebbb778d595c2",
            })
        elif revision == sources.INCOMPLETE_REVISION:
            self.assertEqual(pin["commit"], "aa817ec503c549423ad701745fd55c67a2f5eb26d20ddba46ff3312e24d816e5")
            self.assertEqual(pin["images"], {
                "immich-folder-watch": "1c19375f25a5475b59a85b15549d6a9a6739bbdf4833e04e359fdc6d0b90169c",
                "immich-folder-watch-worker": "e067d84ad42722f106a70463c87aee8588af07abc7cabca02608d0c4cfa1b83b",
            })
        elif revision == sources.BUSY_REVISION:
            self.assertEqual(pin["commit"], "cf7059eff11e3ce3456d13a3b2827b7cbda110201f86f43b8fb17bb9c0cb6fa9")
            self.assertEqual(pin["images"], {
                "immich-folder-watch": "c9758a90fba83981199d65319480bf125cd3b219ce06cd9ae36bcb2ddf7d71fe",
                "immich-folder-watch-worker": "343c63120e9391c1ca39abb026f951385b04454c6ac6ed439b8ebea3f475d915",
            })
        elif revision == sources.MAPPING_REVISION:
            self.assertEqual(pin["commit"], "18325eea50bb2739863227c58f1602552ec0d3e3e3a6a82573b81dc2c3591977")
            self.assertEqual(pin["images"], {
                "immich-folder-watch": "25c8548cf828640280c0e6c7d543dae65453efecfae26c1a365e266f55da082b",
                "immich-folder-watch-worker": "a141e96a2762b8364ea7f3a014ad58e336f6936ed0d0b6722c91b00b42e34c47",
            })
        elif revision == sources.RECOVERY_REVISION:
            self.assertEqual(pin["commit"], "5f68fe6dd1efd2352653ebee9ea5cb793aae08111c39193224b8186b56205ed1")
            self.assertEqual(pin["images"], {
                "immich-folder-watch": "2672995ef838cb42f0ce32777e18de7e7a4a280e79d1da95542cdaf3721418b9",
                "immich-folder-watch-worker": "ba784c0a45bece78956add0ebbd666cfe0695ca9b19b00be5760401a9d1fc4c7",
            })
        else:
            self.assertEqual(pin["commit"], "ca9a1698080bba89cad4d58c6ebae06e8ddfed04001d8598c55e1d1387a16515")
            self.assertEqual(pin["images"], {
                "immich-folder-watch": "246a7f2f75f144dc6b99f56bc762c714e19fdc00cf3f96f3f91f1ee1c58d9bc9",
                "immich-folder-watch-worker": "1f208db8a1aeeaa679e475846ca97c804740abd38b1dc2e982e9a929f34080c0",
            })
        for other in (sources.NAMED_REVISION, *sources.PRIVATE_REVISIONS):
            if other != revision:
                with self.assertRaises(ValueError):
                    sources.package_record(other, receipt, path.stat().st_size)
                self.reject_mixed_package(revision, other)

    def test_private_candidate_rejects_replaced_runtime_receipt(self):
        argv = ["launch", "--attempt", "1", "--revision", sources.LOCAL_REVISION]
        with tempfile.TemporaryDirectory() as work, patch.dict(os.environ, IFW_LOGIN_PACKAGE_ROOT=work), \
                patch.object(launch.sys, "argv", argv), patch.object(launch.os, "umask"), \
                patch.object(launch.src, "verify_bundles", return_value={}), patch.object(launch, "prepare") as prepare:
            area = Path(work)/"checks"/sources.AREA.name
            area.parent.mkdir(mode=0o700)
            area.mkdir(mode=0o700)
            (area/"runtime-receipt.json").write_text('{"verified": true, "bundles": {}}')
            with self.assertRaisesRegex(ValueError, "runtime-receipt.json"):
                launch.main()
            prepare.assert_not_called()

    def test_named_candidate_against_its_own_receipt(self):
        path, pin = sources.package(sources.NAMED_REVISION)
        self.assertEqual(path.parent.parent.name, "cloud-50667456778")
        self.assertEqual(pin["commit"], "36d76b91576309fd4e709c0d754842abf15066a47c7577555ac3d181da532525")
        self.assertEqual(pin["images"], {
            "immich-folder-watch": "269e3df86cfe7b3376d09b3cdfa730ee11d58b339a37037425feeb46797bd53e",
            "immich-folder-watch-worker": "9b1cef208f68fe0c070483793d03996ea7703dbfba73fc5cb6046068293f679f",
        })
        receipt = json.loads(path.with_name("build.json").read_bytes())
        with self.assertRaises(ValueError):
            sources.package_record(sources.DATABASE_REVISION, receipt, path.stat().st_size)
        self.reject_mixed_package(sources.NAMED_REVISION, sources.DATABASE_REVISION)

    def test_database_candidate_against_its_own_receipt(self):
        path, pin = sources.package(sources.DATABASE_REVISION)
        self.assertEqual(path.parent.parent.name, "cloud-50641816357")
        self.assertEqual(pin["commit"], "3acf0ed84af66de63734c80fca007be3fd62a200550e62caab6dd791140ee67b")
        self.assertEqual(pin["images"], {
            "immich-folder-watch": "b30291e5ad95c4a737f99881969ac6a25855dc0df10133d18db0cf818903a483",
            "immich-folder-watch-worker": "e1fe35934accc14da9a20f5f8284e953fbb47939fc8f4dcb767ea7dc6933d2d2",
        })
        receipt = json.loads(path.with_name("build.json").read_bytes())
        with self.assertRaises(ValueError):
            sources.package_record(sources.DIVISION_REVISION, receipt, path.stat().st_size)
        self.reject_mixed_package(sources.DATABASE_REVISION, sources.DIVISION_REVISION)

    def test_division_candidate_against_its_own_receipt(self):
        path, pin = sources.package(sources.DIVISION_REVISION)
        self.assertEqual(path.parent.parent.name, "cloud-50623587776")
        self.assertEqual(pin["commit"], "c0b60abe71e410e2433f87d92bdb0c9f811e955f10a5de2367b7e50222f9ccaa")
        self.assertEqual(pin["images"], {
            "immich-folder-watch": "48a565eb26bcd117da42f923893bb0b9c4ba551aeab95bda5526718a6be2a5d7",
            "immich-folder-watch-worker": "09c7ad5313845671d0adf899dd82d874fa9e4d9f4b1cb79b5cd7f28f484d9007",
        })
        receipt = json.loads(path.with_name("build.json").read_bytes())
        with self.assertRaises(ValueError):
            sources.package_record(sources.RUNTIME_REVISION, receipt, path.stat().st_size)
        self.reject_mixed_package(sources.DIVISION_REVISION, sources.RUNTIME_REVISION)

    def test_runtime_candidate_against_its_own_receipt(self):
        path, pin = sources.package(sources.RUNTIME_REVISION)
        self.assertEqual(path.parent.parent.name, "cloud-50553290308")
        self.assertEqual(pin["commit"], "8faf1dfbd9dcb11eda6fd788934e51421f541d90614862d181b9a7120d5d5297")
        self.assertEqual(pin["images"], {
            "immich-folder-watch": "3d1b5d4a2da6cfff0e69db0785aba5dfa95461a942ca299dbe2dd90367d214d7",
            "immich-folder-watch-worker": "e0db9126197c80eab6e2ab64784827a6b18e3503c62d3d7d9e653cfe3194b5d2",
        })
        receipt = json.loads(path.with_name("build.json").read_bytes())
        with self.assertRaises(ValueError):
            sources.package_record(sources.PAIRED_REVISION, receipt, path.stat().st_size)
        self.reject_mixed_package(sources.RUNTIME_REVISION, sources.PAIRED_REVISION)

    def test_paired_candidate_against_its_own_receipt(self):
        path, pin = sources.package(sources.PAIRED_REVISION)
        self.assertEqual(path.parent.parent.name, "cloud-50549451511")
        self.assertEqual(pin["commit"], "bed94374e30a3d6f2e53f377af2d7b76ea0d03339c3aa6a4b081db79ad4d9336")
        self.assertEqual(pin["images"], {
            "immich-folder-watch": "cf9da884c1a67f8995765d75cf5617bdb6a193c456351ac3f2f44ed773644a84",
            "immich-folder-watch-worker": "dacdd617adbb78b939f6d0eaca11e28cd3499a864ee5f24fd5d24fc4aa95e955",
        })
        receipt = json.loads(path.with_name("build.json").read_bytes())
        with self.assertRaises(ValueError):
            sources.package_record(sources.STOP_REVISION, receipt, path.stat().st_size)
        self.reject_mixed_package(sources.PAIRED_REVISION, sources.STOP_REVISION)

    def reject_mixed_package(self, revision, previous):
        receipt, bundle = sources.PACKAGES[revision]
        old_receipt, old_bundle = sources.PACKAGES[previous]
        for pair in ((old_receipt, bundle), (receipt, old_bundle)):
            with self.subTest(pair=pair), patch.dict(sources.PACKAGES, {revision: pair}):
                with self.assertRaises(ValueError):
                    sources.package(revision)

    def test_stop_candidate_against_its_own_receipt(self):
        path, pin = sources.package(sources.STOP_REVISION)
        self.assertEqual(path.parent.parent.name, "cloud-1219")
        self.assertEqual(pin["commit"], "4f720ee5a9c50303e6d61eb1405742ecf6320ace86689e44dbd1fad234d77e40")
        self.assertEqual(pin["images"], {
            "immich-folder-watch": "71e7f256f51fc938a9948662d924df7b8d70dffc1434909d2368adda9941a4a4",
            "immich-folder-watch-worker": "eeb322300b685aff6f16ce06bb6df38fe0f451fc6093be9b0ed6659e1fed7dfb",
        })
        receipt = json.loads(path.with_name("build.json").read_bytes())
        with self.assertRaises(ValueError):
            sources.package_record(sources.PATHS_REVISION, receipt, path.stat().st_size)
        old_receipt, old_bundle = sources.PACKAGES[sources.PATHS_REVISION]
        for pair in ((old_receipt, pin["sha256"]), (pin["receiptSha256"], old_bundle)):
            with self.subTest(pair=pair), patch.dict(sources.PACKAGES, {sources.STOP_REVISION: pair}):
                with self.assertRaises(ValueError):
                    sources.package(sources.STOP_REVISION)

    def test_candidate_and_driver_packages_cannot_be_mixed(self):
        driver = "00ef48f4fca976135323ff8f360a69aab3244cb1"
        candidate = "bb98cf11ca2b64e9f710f77fe8d7f1dbee013170"
        self.assertEqual(sources.media.REVISION, driver)
        old_path, old = sources.package(driver)
        new_path, new = sources.package(candidate)
        self.assertEqual(new["revision"], candidate)
        self.assertEqual(new["commit"], "b27967eb56d1e81555bbe18358f0ffa42506e92c06f4d9b0ba267c0e477ad0b5")
        portal_path, portal = sources.package(sources.PORTAL_REVISION)
        self.assertEqual(portal["commit"], "66efc1773e58c47e8100a0b5fea55fd471b7de0412a8cf35192e6438382e8d21")
        self.assertEqual(portal_path.parent.parent.name, "local-1215")
        credits_path, credits = sources.package(sources.CREDITS_REVISION)
        self.assertEqual(credits["commit"], "6281757fd79e4b4840e8e755d35c215830c0ce6b7b8851a7d84881e682a9cfce")
        self.assertEqual(credits_path.parent.parent.name, "local-1215")
        retry_path, retry = sources.package(sources.RETRY_REVISION)
        self.assertEqual(retry["commit"], "89e35889cb00c371960a01f3e4e541886c471265ebfdd49aa0787a8c24278529")
        self.assertEqual(retry_path.parent.parent.name, "local-1215")
        confirm_path, confirm = sources.package(sources.CONFIRM_REVISION)
        self.assertEqual(confirm["commit"], "43d6b0da989ea24f9e725f4345cb417d30ef1ed4047321ff111b2b4cc8583788")
        self.assertEqual(confirm_path.parent.parent.name, "local-1215")
        drive_path, drive = sources.package(sources.DRIVE_REVISION)
        self.assertEqual(drive["commit"], "219902b207d75979b0627a027b9a1f183cedc25c8b12d7454909a5ce5184eea4")
        self.assertEqual(drive_path.parent.parent.name, "local-1216")
        removal_path, removal = sources.package(sources.REMOVAL_REVISION)
        self.assertEqual(removal["commit"], "a7be38c3bd54b2f7e3d84262fc4b8c5068da01ce491b8a5c5e9f4aef847aca0a")
        self.assertEqual(removal_path.parent.parent.name, "local-1216")
        peer_path, peer = sources.package(sources.PEER_REVISION)
        self.assertEqual(peer["commit"], "a8b4b49e821b37aac3ad35a8cc81c277c38ddb812eae76d287a4421e7cc5af23")
        self.assertEqual(peer_path.parent.parent.name, "local-1216")
        tray_path, tray = sources.package(sources.TRAY_REVISION)
        self.assertEqual(tray["commit"], "9f22981a17b10b24e872d3b845f2b0a46d7f25642f726d950542894c48e1d275")
        self.assertEqual(tray_path.parent.parent.name, "local-1216")
        render_path, render = sources.package(sources.RENDER_REVISION)
        self.assertEqual(render["commit"], "3e770629c2c3bf2793ba815b9db9d08605f3896715ef35fbe14128ee5dba9f6a")
        self.assertEqual(render_path.parent.parent.name, "local-1216")
        redraw_path, redraw = sources.package(sources.REDRAW_REVISION)
        self.assertEqual(redraw["commit"], "ac8ccf2a752e779aa55ffe673819f4ec432fbf973376ae5d8670d8eae2e6bbc3")
        self.assertEqual(redraw_path.parent.parent.name, "local-1216")
        retained_path, retained = sources.package(sources.RETAINED_REVISION)
        self.assertEqual(retained["commit"], "ee46eaa196816c2f83b6e885f4fa977eb2f5fb8724f0e976ce4f07edb227da8f")
        self.assertEqual(retained_path.parent.parent.name, "local-1216")
        hidden_path, hidden = sources.package(sources.HIDDEN_REVISION)
        self.assertEqual(hidden["commit"], "e7898ae7d0f69f21fd3a1251bfa9a5f02e5a306f3ec9714ba86778e1c716f106")
        self.assertEqual(hidden_path.parent.parent.name, "local-1216")
        disconnect_path, disconnect = sources.package(sources.DISCONNECT_REVISION)
        self.assertEqual(disconnect["commit"], "9a985807fcd626d972c688535b8723ca984dcbca1eb491076e41d104b6d313cf")
        self.assertEqual(disconnect_path.parent.parent.name, "local-1217")
        session_path, session = sources.package(sources.SESSION_REVISION)
        self.assertEqual(session["commit"], "4faffd4eb8c92d4def38bd8705bfcbdf3f83b134f7e880df5cc5095afb60dbeb")
        self.assertEqual(session_path.parent.parent.name, "local-1218")
        paths_path, paths = sources.package(sources.PATHS_REVISION)
        self.assertEqual(paths["commit"], "6671ea4a7897c008d5042012cdb26e3a433c07161678554157064219a34c4d8a")
        self.assertEqual(paths_path.parent.parent.name, "local-1218")
        documents_path, documents = sources.package(sources.DOCUMENTS_REVISION)
        self.assertEqual(documents["commit"], "e39ff2ddedce3e6ba6d02ca5f2b001bc2ac415c9e6baa0b726b39c7e08c41a95")
        self.assertEqual(documents_path.parent.parent.name, "local-1218")
        for key in ("sha256", "receiptSha256", "commit", "images"):
            self.assertNotEqual(paths[key], documents[key])
            self.assertNotEqual(documents[key], session[key])
            self.assertNotEqual(session[key], disconnect[key])
            self.assertNotEqual(disconnect[key], hidden[key])
            self.assertNotEqual(hidden[key], retained[key])
            self.assertNotEqual(retained[key], redraw[key])
            self.assertNotEqual(redraw[key], render[key])
            self.assertNotEqual(render[key], tray[key])
            self.assertNotEqual(tray[key], peer[key])
            self.assertNotEqual(peer[key], removal[key])
            self.assertNotEqual(removal[key], drive[key])
            self.assertNotEqual(drive[key], confirm[key])
            self.assertNotEqual(confirm[key], retry[key])
            self.assertNotEqual(retry[key], credits[key])
            self.assertNotEqual(credits[key], portal[key])
            self.assertNotEqual(old[key], new[key])
        for revision, original, other, other_path in (
                (sources.PATHS_REVISION,paths,documents,documents_path),
                (sources.DOCUMENTS_REVISION,documents,paths,paths_path),
                (sources.DOCUMENTS_REVISION,documents,session,session_path),
                (sources.SESSION_REVISION,session,documents,documents_path),
                (sources.SESSION_REVISION,session,disconnect,disconnect_path),
                (sources.DISCONNECT_REVISION,disconnect,session,session_path),
                (sources.DISCONNECT_REVISION,disconnect,hidden,hidden_path),
                (sources.HIDDEN_REVISION,hidden,disconnect,disconnect_path),
                (sources.HIDDEN_REVISION,hidden,retained,retained_path),
                (sources.RETAINED_REVISION,retained,hidden,hidden_path),
                (sources.RETAINED_REVISION,retained,redraw,redraw_path),
                (sources.REDRAW_REVISION,redraw,retained,retained_path),
                (sources.REDRAW_REVISION,redraw,render,render_path),
                (sources.RENDER_REVISION,render,redraw,redraw_path),
                (sources.RENDER_REVISION,render,tray,tray_path),
                (sources.TRAY_REVISION,tray,render,render_path),
                (sources.TRAY_REVISION,tray,peer,peer_path),
                (sources.PEER_REVISION,peer,tray,tray_path),
                (sources.PEER_REVISION,peer,removal,removal_path),
                (sources.REMOVAL_REVISION,removal,peer,peer_path),
                (sources.REMOVAL_REVISION,removal,drive,drive_path),
                (sources.DRIVE_REVISION,drive,removal,removal_path),
                (sources.DRIVE_REVISION,drive,confirm,confirm_path),
                (sources.CONFIRM_REVISION,confirm,drive,drive_path),
                (sources.CONFIRM_REVISION,confirm,retry,retry_path),
                (sources.RETRY_REVISION,retry,confirm,confirm_path),
                (sources.RETRY_REVISION,retry,credits,credits_path),
                (sources.CREDITS_REVISION,credits,retry,retry_path),
                (sources.CREDITS_REVISION,credits,portal,portal_path),
                (sources.PORTAL_REVISION,portal,credits,credits_path),
                (driver,old,new,new_path), (candidate,new,old,old_path),
                (sources.PORTAL_REVISION,portal,new,new_path), (candidate,new,portal,portal_path)):
            for pair in ((original["receiptSha256"], other["sha256"]), (other["receiptSha256"], original["sha256"])):
                with self.subTest(revision=revision,pair=pair), patch.dict(sources.PACKAGES, {revision:pair}):
                    with self.assertRaises(ValueError):
                        sources.package(revision)
            receipt = json.loads(other_path.with_name("build.json").read_bytes())
            with self.assertRaises(ValueError):
                sources.package_record(revision, receipt, other_path.stat().st_size)

    def test_fixed_signed_source_guards(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            blank = folder/"wrong.iso"
            blank.write_bytes(b"synthetic")
            with self.assertRaises(ValueError):
                sources.checked(blank, sources.ISO_SHA)
            link = folder/"link"
            link.symlink_to(blank)
            with self.assertRaises(ValueError):
                sources.checked(link, sources.sha(blank))
            with patch.object(sources,"AREA",folder), patch.object(sources,"ISO",blank.name), self.assertRaises(ValueError):
                sources.boot_files(folder)


if __name__ == "__main__":
    unittest.main()
