"""Synthetic controls for the disconnected Windows workspace ZIP producer."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZIP_STORED, ZipFile

import workspace_kit as kit


def digest(value):
    return hashlib.sha256(kit.encode(value)).hexdigest()


class WorkspaceKitTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.sample = self.root / 'sample'
        self.sample.write_bytes(b'synthetic input')
        self.image = dict(name='peer.exe', sha256=kit.sha(self.sample))
        self.output = self.root / 'output.zip'

    def test_graphs_must_come_from_the_target_resolution(self):
        reader = 'tools/rust-qa/yaml/prepare.py'
        original = 'aba4b8c3fddacddd901518877a419e403be8a5b1718be5ecc4f79f3a088eb263'
        derived = '39eafa9ff05a4508bfe3bd7ce103b8c7dbe563e24e98b0629c28f52652942733'
        windows = dict(target=kit.MSVC, graph=['windows'], normalBuildGraph=['app'], realtimeGraph={'unit': 1},
                       yamlInputs={reader: original}, lockSha256='pinned')
        host = dict(windows, target=kit.HOST, graph=['host'], normalBuildGraph=[], realtimeGraph={},
                    yamlInputs={reader: derived})
        graphs = dict(ordinary=dict(metadata=['windows'], normalBuild=['app']), realtime={'unit': 1})
        kit.compare_sources(host, windows, graphs)
        for change in (dict(graphs, realtime={}), dict(graphs, ordinary=dict(metadata=['host'], normalBuild=['app']))):
            with self.assertRaisesRegex(ValueError, 'source review'):
                kit.compare_sources(host, windows, change)
        for change in (dict(host, target=kit.TARGET), dict(host, yamlInputs={reader: original}),
                       dict(host, lockSha256='new')):
            with self.assertRaises(ValueError):
                kit.compare_sources(change, windows, graphs)

    def test_peer_must_bind_the_application_manifest_entry_point_and_actual_sources(self):
        package = kit.PROJECT / 'rust/apps/immich-folder-watch'
        program = dict(self.image, target='native_http', profile='debug', kind=('test',), originalName='msvc.exe')
        reference = dict(program='msvc.exe', sources={'sample': self.image['sha256']})
        target = dict(name='native_http', kind=['test'], src_path=str(package / 'tests/native_http.rs'))
        message = dict(reason='compiler-artifact', executable='/scratch/peer.exe', profile={'test': True},
                       target=target, manifest_path=str(package / 'Cargo.toml'))
        checked = kit.peer([program], reference, json.dumps(message), self.root)
        self.assertEqual(checked, dict(reference, program='peer.exe'))
        for change in (dict(message, target=dict(target, src_path='other')), dict(message, manifest_path='other'),
                       dict(message, target=dict(target, kind=['bin'])), dict(message, executable='other.exe')):
            with self.assertRaisesRegex(ValueError, 'TLS peer'):
                kit.peer([program], reference, json.dumps(change), self.root)
        self.sample.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'Different input'):
            kit.peer([program], reference, json.dumps(message), self.root)

    def test_zip_bytes_are_sorted_and_have_fixed_metadata(self):
        other = self.root / 'second.zip'
        data = dict(programs=[self.image, dict(self.image, name='a.exe')])
        paths = {p['name']: self.sample for p in data['programs']}
        kit.write_zip(self.output, data, {}, paths)
        kit.write_zip(other, data, {}, dict(reversed(list(paths.items()))))
        self.assertEqual(self.output.read_bytes(), other.read_bytes())
        with ZipFile(self.output) as z:
            self.assertEqual(z.namelist(), ['a.exe', 'peer.exe', 'source.json', 'workspace.json'])
            self.assertEqual(z.read('workspace.json'), kit.encode(data))
            for info in z.infolist():
                self.assertEqual((info.compress_type, info.date_time), (ZIP_STORED, (1980, 1, 1, 0, 0, 0)))
                self.assertEqual((info.create_system, info.external_attr), (3, 0o100600 << 16))

    def test_reject_ambiguous_names_locations_or_missing_images(self):
        for names in (['a.exe', 'A.exe'], ['a.exe', 'a.exe'], ['dir/file.exe'], ['../x.exe'], ['x.dll']):
            reports = dict(programs=[dict(self.image, name=name) for name in names])
            with self.assertRaisesRegex(ValueError, 'program names'):
                kit.write_zip(self.output, reports, {}, {name: self.sample for name in names})
        with self.assertRaisesRegex(ValueError, 'program names'):
            kit.write_zip(self.output, dict(programs=[self.image]), {}, {})

    def test_no_final_output_if_either_build_or_receipt_differs(self):
        workspace = dict(programs=[dict(self.image, name=f'p{i}.exe') for i in range(44)])
        paths = {r['name']: self.sample for r in workspace['programs']}
        broken = self.root / 'different'
        broken.write_bytes(b'different')
        with patch.multiple(kit, WORKSPACE=digest(workspace), SOURCE=digest({})):
            with self.assertRaisesRegex(ValueError, 'Unpinned'):
                kit.produce(self.output, workspace, {'changed': True}, paths, paths)
            with self.assertRaisesRegex(ValueError, 'selected bytes'):
                kit.produce(self.output, workspace, {}, paths, {**paths, 'p0.exe': broken})
            with self.assertRaisesRegex(ValueError, 'internal ZIP'):
                kit.produce(self.output, workspace, {}, paths, paths)
        self.assertFalse(self.output.exists())

    def test_same_build_cannot_supply_both_observations(self):
        with self.assertRaisesRegex(ValueError, 'two build directories'):
            kit.receipt(None, None, self.root, self.root, None, None, None, None)

    def test_existing_destination_is_never_replaced(self):
        workspace = dict(programs=[dict(self.image, name=f'p{i}.exe') for i in range(44)])
        paths = {r['name']: self.sample for r in workspace['programs']}
        kit.write_zip(self.output, workspace, {}, paths)
        expected = kit.sha(self.output)
        self.output.write_bytes(b'keep')
        with patch.multiple(kit, WORKSPACE=digest(workspace), SOURCE=digest({}), ARCHIVE=expected):
            with self.assertRaises(FileExistsError):
                kit.produce(self.output, workspace, {}, paths, paths)
        self.assertEqual(self.output.read_bytes(), b'keep')
