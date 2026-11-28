"""Portable controls for the optional read-only observation and detached history replay."""
import ctypes as c
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from test_toast_history import trial
import notification_host
import toast_history
import toast_token_context as context


def observation(pid=481, session=2):
    return dict(status="observed", sameUser=True, sender=dict(pid=pid, session=session, integrity="high"),
                explorer=dict(pid=765, session=session, integrity="medium"))


class TokenContext(unittest.TestCase):
    def test_integrity_class_uses_mandatory_authority_and_ranges(self):
        prefix = bytes((1, 1, 0, 0, 0, 0, 0, 16))
        for rid, expected in ((0, "untrusted"), (0x1001, "low"), (0x2000, "medium"), (0x2100, "medium-plus"),
                              (0x2fff, "medium-plus"), (0x3000, "high"), (0x4000, "system"),
                              (0x5000, "protected-process"), (0x6000, "other")):
            self.assertEqual(context.integrity_class(prefix + rid.to_bytes(4, "little")), expected)
        with self.assertRaises(ValueError):
            context.integrity_class(bytes(12))

    def test_sid_must_fit_within_returned_token_data(self):
        size = 40
        buf = c.create_string_buffer(size)
        start = c.addressof(buf)
        c.c_void_p.from_buffer(buf).value = start + 16
        sid = bytes((1, 1, 0, 0, 0, 0, 0, 16, 0, 32, 0, 0))
        c.memmove(start + 16, sid, len(sid))
        self.assertEqual(context.sid_bytes(buf, 28), sid)
        for used, offset in ((27, 16), (100, 16), (28, 3), (28, 20), (28, 41)):
            c.c_void_p.from_buffer(buf).value = start + offset
            with self.assertRaises(ValueError):
                context.sid_bytes(buf, used)

    def test_another_accounts_integrity_is_never_requested(self):
        reader = context.TokenReader.__new__(context.TokenReader)
        reader.token = Mock(side_effect=(71, 72))
        reader.equal = Mock(return_value=False)
        label = bytes((1, 1, 0, 0, 0, 0, 0, 16, 0, 48, 0, 0))
        reader.sid = Mock(side_effect=(b"first", b"second", label))
        self.assertEqual(reader.compare(None, None, 50, 51), (False, "high", None))
        self.assertEqual([args.args for args in reader.sid.call_args_list], [(71, 1), (72, 1), (71, 25)])

    def test_held_shell_must_remain_the_original_and_sender_must_match(self):
        api, desktop, proc = Mock(), Mock(), Mock(pid=481, _handle=491)
        api.process_id.return_value = proc.pid
        desktop.pid_session.return_value = 2
        before = dict.fromkeys(notification_host.HOST_FIELDS, 71)
        before.update(verified=True, taskbar_session=2, taskbar_pid=765, shell_pid=765)
        with patch.dict("os.environ", SystemRoot="C:\\Windows"), patch.object(notification_host, "ShellWitness") as ctor, \
                patch.object(context, "TokenReader") as reader:
            shell = ctor.return_value
            shell.pid, shell.handle = 765, 710
            reader.return_value.compare.return_value = True, "high", "medium"
            shell.sample.side_effect = [before, before]
            self.assertEqual(context.observe(api, desktop, 2, proc), observation())
            shell.sample.side_effect = [before, {**before, "taskbar_hwnd": 666}]
            self.assertEqual(context.observe(api, desktop, 2, proc)["reason"], "shell-changed")
            shell.sample.side_effect = [before]
            reader.return_value.compare.side_effect = PermissionError()
            self.assertEqual(context.observe(api, desktop, 2, proc), {"status": "unavailable", "reason": "query-unavailable"})
            for pid, sample in ((481, {**before, "verified": False}), (480, before)):
                reader.reset_mock()
                shell.sample.side_effect = [sample]
                api.process_id.return_value = pid
                self.assertEqual(context.observe(api, desktop, 2, proc)["reason"], "process-or-shell-unverified")
                reader.assert_not_called()

    def test_detached_history_rejects_misbound_or_private_fields(self):
        with TemporaryDirectory() as temporary:
            directory = Path(temporary)
            run, result = trial(directory=directory)
            run()
            result["normalTokenContext"] = True
            result["target"], machine = toast_history.TARGET["ARM64"]
            build_path = directory / "native-build.json"
            build = json.loads(build_path.read_bytes())
            build["sourceFiles"][context.SOURCE] = "7" * 64
            build["target"] = result["target"]
            toast_history.write(build_path, build)
            result.update(observerInputs=build["sourceFiles"], earlyResultSha256=toast_history.sha(build_path))
            for index, proc in enumerate(result["processes"]):
                proc["machine"] = (machine, machine)
                if proc["operation"] == "post-normal":
                    path = directory / f"{index:03}-normal-token.json"
                    sample = observation(proc["pid"])
            for fault in (None, "pid", "session", "sid", "uncertain-account", "integrity"):
                row = deepcopy(sample)
                if fault == "uncertain-account":
                    row["sameUser"] = False
                elif fault is not None:
                    row["sender"][fault] = "unexpected"
                toast_history.write(path, row)
                result["evidenceFiles"] = toast_history.evidence_files(directory)
                if fault is None:
                    self.assertEqual(toast_history.replay(directory, result)["normalTokenContext"], [sample])
                else:
                    with self.subTest(fault=fault), self.assertRaises(ValueError):
                        toast_history.replay(directory, result)
            denied = {"status": "unavailable", "reason": "query-unavailable"}
            toast_history.write(path, denied)
            result["evidenceFiles"] = toast_history.evidence_files(directory)
            self.assertEqual(toast_history.replay(directory, result)["normalTokenContext"], [denied])
            for key in ("finallyEmpty", "profileRemoved", "ownedFolderRemoved"):
                with self.subTest(missing=key), self.assertRaises(ValueError):
                    toast_history.replay(directory, {**result, key: False})


if __name__ == "__main__":
    unittest.main()
