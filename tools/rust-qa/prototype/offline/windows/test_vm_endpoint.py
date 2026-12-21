"""Portable controls for the optional marked x64 guest. No real processes are launched."""
import json
from pathlib import Path
from queue import Queue
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

import vm_endpoint as endpoint


class SyntheticChild:
    def __init__(self, command, cwd, env):
        self.proc = SimpleNamespace(pid=19, returncode=0)
        self.events = Queue()
        assert Path(env['LOCALAPPDATA']) == cwd / 'local'
        assert (cwd / endpoint.PROFILE / 'config.yaml').read_bytes() == endpoint.CONFIG
        if len(command) == 1:
            self.events.put('SESSION_MUTEX session=7 created=true')
            self.events.put('RUST_PRIMARY')
            self.last = 'RUST_RELEASED'
        else:
            assert command[1:] == ['--hold-synthetic-config']
            self.events.put('CONFIG_HELD volume=11 id=42')
            self.last = 'CONFIG_RELEASED'

    def __enter__(self):
        return self

    def send(self, command):
        assert command == 'RELEASE'
        self.events.put(self.last)
        self.events.put(None)

    def expect(self, value):
        assert self.events.get_nowait() == value

    def success(self):
        assert self.proc.returncode == 0

    def __exit__(self, *_):
        pass


class VmEndpointTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.folder = self.root / 'endpoint'
        self.path = self.folder / 'result.json'
        self.image = self.root / endpoint.NAME
        self.launch = self.enterContext(patch.object(endpoint.subprocess, 'run', return_value=SimpleNamespace(
            stdout=b'SESSION_MUTEX session=7 created=false\r\n', stderr=b'existing session primary', returncode=1)))

    def simulate(self):
        identity = dict(volume=11, id=42, raw='0b' + '00' * 7 + '2a' + '00' * 15)
        tools = dict(instance=SimpleNamespace(Child=SyntheticChild),
                     ordinary=lambda *args: dict(pid=19), unchanged=lambda *args: True,
                     file_id=lambda path: identity, sharing_violation=lambda path, access: 32)
        with patch.object(endpoint, 'guest', return_value=(tools, None, 'synthetic', dict(sessionId=7))):
            return endpoint.run(self.image, self.folder)

    def test_only_one_guest_session_is_claimed(self):
        result = self.simulate()
        self.assertEqual(endpoint.verify(endpoint.ENDPOINT, self.folder), result)
        self.assertFalse(result['crossSessionTested'])
        self.assertFalse(result['installedMsiTested'])
        self.launch.assert_called_once()
        self.assertEqual(self.launch.call_args.args[0], [self.image])

    def test_wrong_identity_events_sharing_or_exit_rejected(self):
        self.simulate()
        data = json.loads(self.path.read_bytes())
        for changes in (dict(session=0), dict(primary=[]), dict(duplicateExit=0), dict(duplicateExit=True),
                        dict(duplicate=['SESSION_MUTEX session=8 created=false']), dict(guardExit=1),
                        dict(guard=['CONFIG_HELD volume=11 id=43', 'CONFIG_RELEASED']),
                        dict(guard=['CONFIG_HELD volume=11 id=42']), dict(readError=5), dict(writeError=0),
                        dict(before=dict(data['before'], raw='00')), dict(after=dict(data['before'], id=43)),
                        dict(support={}), dict(endpointSha256='0'*64)):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.path.write_text(json.dumps(data | changes))
                endpoint.verify(endpoint.ENDPOINT, self.folder)

    def test_profile_bytes_and_marker_are_required(self):
        self.simulate()
        with self.assertRaisesRegex(ValueError, 'digest'):
            endpoint.verify('0'*64, self.folder)
        for name in ('config.yaml', '.ifw-instance-fixture'):
            path = self.folder / endpoint.PROFILE / name
            raw = path.read_bytes()
            path.write_bytes(raw + b'!')
            with self.assertRaisesRegex(ValueError, 'profile'):
                endpoint.verify(endpoint.ENDPOINT, self.folder)
            path.write_bytes(raw)

    def test_ordinary_failure_is_not_a_mutex_refusal(self):
        self.launch.return_value.stderr = b'not a marked VM'
        with self.assertRaisesRegex(ValueError, 'second launch'):
            self.simulate()
        self.assertFalse(self.path.exists())

    def test_existing_directory_refused_before_any_launch(self):
        self.folder.mkdir()
        with self.assertRaises(FileExistsError):
            self.simulate()
        self.launch.assert_not_called()

    def test_non_guest_rejected_before_output_or_launch(self):
        with patch.object(endpoint.sys, 'platform', 'linux'):
            with self.assertRaisesRegex(ValueError, 'Server'):
                endpoint.run(self.image, self.folder)
        self.launch.assert_not_called()
        self.assertFalse(self.folder.exists())


if __name__ == '__main__':
    unittest.main()
