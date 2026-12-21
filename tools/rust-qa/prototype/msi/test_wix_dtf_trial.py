"""Offline controls for the managed DTF experiment. No SDK or upstream files required."""
import json
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import wix_dtf_trial as trial


class DtfTrial(unittest.TestCase):
    def test_original_text_scope(self):
        for name in [trial.source.CONFIG, trial.source.PROPS, trial.source.GENERATOR,
                     'LICENSE.TXT', 'OSMFEULA.txt', trial.cli.MANIFEST]:
            self.assertTrue(trial.selected(name))
        for name in [trial.source.ERRORS + suffix for suffix in ('.txt', '.resources')] + [
                'adapted/' + trial.source.GENERATOR, trial.source.ICON, 'src/test/burn.exe',
                'src/' + trial.sdk.SDK + '/sdk.dll', 'src/wix/wixnative/helper.cpp']:
            self.assertFalse(trial.selected(name))

    def test_empty_table_is_a_resource_with_zero_entries(self):
        count, data = trial.source.error_table(b'')
        self.assertEqual((count, len(data), trial.sha(data)), (0, 180, trial.EMPTY))
        self.assertEqual(struct.unpack_from('<III', data, 157), (2, 0, 0))
        self.assertEqual(struct.unpack_from('<I', data, 176), (len(data),))

    def test_restoration_requires_original_source_and_exact_table(self):
        with patch.object(trial.source, 'error_table') as encode:
            with self.assertRaisesRegex(ValueError, 'message source'):
                trial.restored_table(b'changed')
            encode.assert_not_called()
            with patch.object(trial, 'MESSAGES', trial.sha(b'fixture')), patch.object(trial, 'RESTORED', trial.sha(b'table')):
                for result in [(395, b'table'), (396, b'changed')]:
                    encode.return_value = result
                    with self.assertRaisesRegex(ValueError, 'regenerated DTF table'):
                        trial.restored_table(b'fixture')
                encode.return_value = (396, b'table')
                self.assertEqual(trial.restored_table(b'fixture'), b'table')

    def test_regenerated_table_cannot_enter_guest_trial(self):
        with self.assertRaisesRegex(ValueError, 'offline comparison only'):
            trial.managed_trial(None, None, None, None, None, ('shell',), messages=Path('Errors.txt'))

    def test_regenerated_and_empty_assembly_pins_are_separate(self):
        for value, restored in [(trial.ASSEMBLY, True), (trial.RESTORED_ASSEMBLY, False)]:
            data = {'assemblies': {'standard/' + trial.DTF: {'sha256': value}}}
            with self.assertRaisesRegex(ValueError, 'Different DTF assembly'):
                trial.compare(data, {}, restored=restored)

    def test_guest_refuses_non_windows_host(self):
        with patch.object(trial.sys, 'platform', 'linux'), self.assertRaisesRegex(ValueError, 'VM'):
            trial.guest(None, None, None, None, None)

    def test_changed_zip_rejected_before_read(self):
        with TemporaryDirectory() as folder, patch.object(trial, 'ZipFile') as reader:
            root = Path(folder)
            path = root / 'input.zip'
            path.write_bytes(b'other')
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                trial.stage(path, root)
            reader.assert_not_called()

    def test_only_request_managed_texts_after_checking_mit_and_destination(self):
        with TemporaryDirectory() as folder, patch('wix_git_texts.acquire') as fetch:
            root = Path(folder)
            mit = root / 'license'
            mit.write_bytes(b'Permission is hereby granted\n')
            output = root / 'managed.zip'
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                trial.acquire(mit, output)
            output.touch()
            with self.assertRaisesRegex(ValueError, 'new private ZIP'):
                trial.acquire(mit, output)
            fetch.assert_not_called()
            fetch.return_value = {trial.upstream.SIMPLE: b'// VERSION:'}
            with patch.object(trial.upstream, 'MIT', trial.sha(mit.read_bytes())):
                with self.assertRaisesRegex(ValueError, 'SimpleJson attribution'):
                    trial.acquire(mit, root / 'new.zip')
            self.assertEqual(fetch.call_args.args[1], 'managed')
            self.assertFalse((root / 'new.zip').exists())
            self.assertFalse((root / 'SimpleJson.txt').exists())

    def test_notice_required_before_staging(self):
        with (TemporaryDirectory() as folder, patch.object(trial, 'ZipFile'),
              patch.object(trial.source, 'check_texts') as check):
            root = Path(folder)
            archive = root / 'managed.zip'
            archive.write_bytes(b'fixture')
            with patch.object(trial, 'ORIGINALS', trial.sha(b'fixture')):
                with self.assertRaisesRegex(ValueError, 'SimpleJson'):
                    trial.stage(archive, root)
                (root / 'SimpleJson.txt').write_bytes(b'truncated')
                with self.assertRaisesRegex(ValueError, 'SimpleJson'):
                    trial.stage(archive, root)
            check.assert_not_called()

    def test_reuse_only_complete_existing_notice(self):
        data = b'complete notice'
        with TemporaryDirectory() as folder, patch.object(trial, 'NOTICE', trial.sha(data)):
            root = Path(folder)
            archive = root / 'managed.zip'
            notice = root / 'SimpleJson.txt'
            with self.assertRaisesRegex(ValueError, 'SimpleJson'):
                trial.attach_notice(root / 'bad', archive, data[:-1])
            self.assertFalse(notice.exists())
            trial.attach_notice(root / 'first', archive, data)
            trial.check_notice(archive)
            trial.attach_notice(root / 'again', archive, data)
            notice.write_bytes(b'unrelated')
            with self.assertRaisesRegex(ValueError, 'SimpleJson'):
                trial.attach_notice(root / 'third', archive, data)
            self.assertEqual(notice.read_bytes(), b'unrelated')

    def test_full_archive_rejected_in_support_directory(self):
        with TemporaryDirectory() as folder, patch.object(trial.sdk, 'notices') as read:
            root = Path(folder)
            for _, name, _ in trial.offline.packages(trial.sdk):
                (root / name).touch()
            for version in trial.sdk.SDK_TEXTS:
                (root / (version + '.range')).touch()
            (root / 'wix.tar.gz').touch()
            with self.assertRaisesRegex(ValueError, 'eight'):
                trial.sdk_notices(root, root)
            read.assert_not_called()

    def test_only_two_identical_dtf_copies_can_change(self):
        assemblies = {str(i): i for i in range(25)}
        files = {str(i): i for i in range(159)}
        with (patch.object(trial, 'ASSEMBLIES', trial.canonical(assemblies)),
              patch.object(trial, 'LAYOUT', trial.canonical(files)),
              patch.object(trial.offline, 'CROSS_REFERENCES', trial.canonical({})),
              patch.object(trial.offline, 'BINDINGS', trial.canonical({}))):
            assemblies['standard/' + trial.DTF] = dict(sha256=trial.ASSEMBLY)
            report = dict(assemblies=assemblies, references={}, bindings={})
            for target in ('net472', 'net6.0'):
                files['tools/' + target + '/' + trial.DTF] = trial.ASSEMBLY
            self.assertEqual(trial.compare(report, files, trial.canonical({})), trial.ASSEMBLY)
            for key in ['tools/net472/' + trial.DTF, 'tools/net6.0/' + trial.DTF, '0']:
                with self.assertRaises(ValueError):
                    trial.compare(report, {**files, key: 'different'}, trial.canonical({}))
            assemblies['0'] = 'different'
            with self.assertRaisesRegex(ValueError, 'Other managed'):
                trial.compare(report, files, trial.canonical({}))

    def test_direct_comparison_excludes_only_native_helper(self):
        with TemporaryDirectory() as folder:
            direct = Path(folder) / 'direct.json'
            managed = Path(folder) / 'managed.json'
            files = {str(k): str(k) for k in range(33)}
            direct.write_text(json.dumps(dict(cliFiles={**files, 'wixnative.exe': 'native'})))
            managed.write_text(json.dumps(dict(cliFiles=files)))
            with patch.object(trial, 'DIRECT', trial.sha(direct.read_bytes())):
                with patch.object(trial, 'MANAGED', trial.sha(managed.read_bytes())):
                    self.assertEqual(trial.compare_direct(managed, direct)['matched'], 33)
                files['0'] = 'wrong'
                managed.write_text(json.dumps(dict(cliFiles=files)))
                with patch.object(trial, 'MANAGED', trial.sha(managed.read_bytes())):
                    with self.assertRaisesRegex(ValueError, 'CLI files differ'):
                        trial.compare_direct(managed, direct)

    def test_metadata_reader_uses_compiler_host_and_matching_references(self):
        class Checked(Exception):
            pass

        with (patch.object(trial, 'stage'), patch.object(trial, 'sdk_notices'),
              patch.object(trial.offline, 'default_manifest', return_value=b'manifest'),
              patch.object(trial.sdk, 'compile_managed'), patch.object(trial, 'compare') as compare,
              patch.object(trial, 'check_resources', side_effect=Checked) as read):
            for shells, references in [((), trial.offline.CROSS_REFERENCES),
                                       (('desktop', 'pwsh'), trial.WINDOWS_REFS)]:
                with self.assertRaises(Checked):
                    trial.managed_trial(None, None, Path('support'), Path('host'), None, shells)
                self.assertEqual(read.call_args.args[1], Path('host'))
                self.assertEqual(compare.call_args.args[2], references)

    def test_linux_sdk_reference_pair_is_checked_and_scoped(self):
        import wix_sdk_selected as selected

        old = trial.offline.FRAMEWORK, trial.offline.CROSS_REFERENCES
        with (TemporaryDirectory() as tmp, patch.object(trial.sys, 'platform', 'linux'),
              patch.object(trial, 'managed_trial') as run, patch.object(trial.sys, 'stderr')):
            root = Path(tmp)
            refs = root / 'sdk/10.0.401/ref'
            refs.mkdir(parents=True)
            names = tuple(selected.LINUX_REFS)
            for name in names:
                (refs / name).write_bytes(name.encode())
            pins = {name: trial.sha(name.encode()) for name in names}
            pins[names[1]] = trial.sha(b'other')
            with patch.object(selected, 'LINUX_REFS', pins):
                with self.assertRaisesRegex(ValueError, 'framework reference'):
                    trial.build_sdk(None, None, None, root)
                run.assert_not_called()
                self.assertEqual((trial.offline.FRAMEWORK, trial.offline.CROSS_REFERENCES), old)
                (refs / names[1]).write_bytes(b'other')
                run.side_effect = lambda *args, **kwargs: trial.offline.CROSS_REFERENCES
                self.assertEqual(trial.build_sdk(None, None, None, root), selected.LINUX_REFERENCE_MAP)
                self.assertEqual(run.call_args.args[-1], refs)
                self.assertIsNone(run.call_args.kwargs['messages'])
                trial.restore_sdk(None, None, None, root, Path('Errors.txt'))
                self.assertEqual(run.call_args.kwargs['messages'], Path('Errors.txt'))
                self.assertEqual((trial.offline.FRAMEWORK, trial.offline.CROSS_REFERENCES), old)

    def test_corrected_cli_rejects_different_manifest(self):
        with self.assertRaisesRegex(ValueError, 'corrected managed layout'):
            trial.check_direct({'tools/net472/x64/extra.dll': 'unexpected'})


if __name__ == '__main__':
    unittest.main()
