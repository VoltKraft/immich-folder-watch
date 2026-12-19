"""Exercise the hosted observer without invoking any compiler or product."""
import hashlib
from itertools import permutations, product
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import reference_link as link


class ReferenceLinkTests(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.root = Path(area.name)
        self.capture = self.root/'link.tar'

    def test_unapproved_or_wrong_checkout_fails_before_loading_compilers(self):
        for requested, on_disk in [('a'*40, 'a'*40), (link.CONTROL, link.CANDIDATE),
                                   (link.CANDIDATE, link.CONTROL)]:
            with self.subTest(requested=requested), patch.object(link, 'os', SimpleNamespace(name='nt')), \
                    patch.object(link.subprocess, 'check_output', return_value=on_disk+'\n'), \
                    self.assertRaisesRegex(ValueError, 'compiler checkout'):
                link.main('worker', self.root, Path('python.exe'), requested)

    def test_worker_calls_the_archived_compilers_with_their_own_target_options(self):
        for revision, options in [(link.CONTROL, []), (link.CANDIDATE, ['--target', link.TARGET])]:
            with self.subTest(revision=revision), patch.dict(os.environ, {}, clear=True), \
                    patch.object(link.subprocess, 'run') as run:
                root = self.root/revision
                directory, receipt = link.compile_worker(root, self.capture, revision)
                self.assertEqual(receipt, 'build.json')
                sources, launcher, worker = run.call_args_list
                self.assertEqual(launcher.args[0][3:], [directory, *options])
                self.assertEqual(worker.args[0][3:], ['--windows-worker', directory, '--revision', revision, *options])
                for early in (sources, launcher):
                    self.assertNotIn('LLD_REPRODUCE', early.kwargs['env'])
                self.assertEqual(worker.kwargs['env']['LLD_REPRODUCE'], str(self.capture))
                self.assertEqual(worker.kwargs['cwd'], root/'rust')

    def test_desktop_isolates_driver_arguments_and_restores_hook_even_on_error(self):
        for revision, options in [(link.CONTROL, []), (link.CANDIDATE, ['--target', link.TARGET])]:
            seen = {}

            def compile_desktop(package, binary, target, env, output, digest, commit):
                seen[binary] = env.copy()

            def main():
                self.assertEqual(sys.argv[1:], options)
                shared = {}
                for name in ('immich-folder-watch.exe', 'job-notebook.exe'):
                    driver.compile_desktop(None, name, link.TARGET, shared, None, None, revision)
                if revision == link.CANDIDATE:
                    raise ValueError('compiler failed')

            driver = SimpleNamespace(compile_desktop=compile_desktop, main=main)
            args = ['reference_link.py', 'desktop', 'output', '--index-python', 'index.exe']
            with self.subTest(revision=revision), patch.object(sys, 'argv', args), \
                    patch.dict(sys.modules, gui=SimpleNamespace(prototype_build=driver)):
                if revision == link.CANDIDATE:
                    with self.assertRaisesRegex(ValueError, 'compiler failed'):
                        link.compile_desktop(self.root, self.capture, revision)
                else:
                    self.assertEqual(link.compile_desktop(self.root, self.capture, revision)[1], 'compiler.json')
                self.assertIs(sys.argv, args)
                self.assertIs(driver.compile_desktop, compile_desktop)
                self.assertEqual(seen, {'immich-folder-watch.exe': {'LLD_REPRODUCE': str(self.capture)},
                                        'job-notebook.exe': {}})

    def test_receipt_must_describe_the_selected_product_and_pinned_linker(self):
        compiler = dict(linkerSha256=link.LINKER)
        units = dict(binary=link.BINARIES['worker'], target=link.TARGET)
        receipt = dict(revision=link.CANDIDATE, target=link.TARGET, compilerUnits=units, codegen=compiler)
        link.check_receipt(link.CANDIDATE, 'worker', compiler, receipt)
        for override in [dict(revision=link.CONTROL), dict(target='aarch64-pc-windows-msvc'),
                         dict(compilerUnits={**units, 'target': 'host'}),
                         dict(compilerUnits={**units, 'binary': link.BINARIES['desktop']}),
                         dict(codegen={'linkerSha256': '0'*64})]:
            with self.subTest(override=override), self.assertRaises(ValueError):
                link.check_receipt(link.CANDIDATE, 'worker', compiler, {**receipt, **override})
        with self.assertRaises(ValueError):
            link.check_receipt(link.CANDIDATE, 'worker', {'linkerSha256': '0'*64}, receipt)

    def test_nonempty_native_sections_need_a_unique_member_and_matching_map(self):
        raw = (b'00001000 00000010 16 main.obj:(.text)\n'
               b'00001010 00000002  1 MAIN.OBJ:(.text)\n'
               b'00002000 00000008  1 crt/other.obj:(.rdata)\n'
               b'00002008 00000004  1 unknown.o:(.data)\n'
               b'0000200c 00000000  1 zero.obj:(.bss)\n'
               b'00002010 00000001  1 rust.rcgu.o:(.data)\n')
        facts = dict(mapSha256=hashlib.sha256(raw).hexdigest(), files={
            'a.lib': dict(members=[dict(name=r'F:\crt\main.obj', sha256='a'*64), dict(name='other.obj')]),
            'b.lib': dict(members=[dict(name='other.obj')])})
        self.assertEqual(link.native_contributions(raw, facts), {
            'main.obj': dict(sections={'.text': 18}, candidates=1, archive='a.lib', memberSha256='a'*64),
            'other.obj': dict(sections={'.rdata': 8}, candidates=2),
            'unknown.o': dict(sections={'.data': 4}, candidates=0)})
        with self.assertRaisesRegex(ValueError, 'Different COFF'):
            link.native_contributions(raw + b' ', facts)
        with self.assertRaisesRegex(ValueError, 'No native'):
            link.native_contributions(b'', dict(facts, mapSha256=hashlib.sha256(b'').hexdigest()))

    def test_compiler_and_payload_archives_match_the_candidate_manifest(self):
        manifests = Path(__file__).resolve().parents[5]/'docs/rust'
        for revision, pins in link.SOURCE.items():
            lines = (manifests/f'candidate-{revision[:8]}.sha256').read_text().splitlines()
            for kind in ('compiler', 'payload'):
                with self.subTest(revision=revision, kind=kind):
                    name = f'windows-{kind}-x64-{revision}.zip'
                    self.assertEqual([line for line in lines if line.endswith('  '+name)],
                                     [pins[kind+'ArchiveSha256']+'  '+name])

    @patch('builtins.print')
    def test_exact_images_and_their_replayed_indexes(self, _):
        runs = {link.DISCONNECT: 50066321065, link.PREVIOUS: 50179344517, link.DIRECTORY_RECHECK: 50237958281,
                link.EXCLUDED_SHUTDOWN: 50349548914, link.CANDIDATE: 50489928554,
                link.SOURCE_BUILT: 50535361290}
        self.assertEqual(set(link.IMAGES), {link.CONTROL, *runs})
        for records in (link.SOURCE, link.RECEIPTS, link.RECEIPT_CONTENTS):
            self.assertEqual(records.keys(), runs.keys())
        for revision, pins in link.IMAGES.items():
            self.assertEqual(set(pins), {'worker', 'desktop'})
            for role, expected in pins.items():
                with self.subTest(revision=revision, role=role):
                    self.assertRegex(expected, r'^[0-9a-f]{64}$')
                    path = self.root/revision/role
                    field = 'sha256' if role == 'worker' else 'executableSha256'
                    index = json.dumps(dict(imageSha256=expected, linkerSha256=link.LINKER)).encode()
                    recorded = {field: expected}
                    if revision == link.CONTROL:
                        link.report(revision, role, path, {}, recorded, '0'*64, index)
                    else:
                        with patch.dict(link.RECEIPT_CONTENTS[revision], {role: link.receipt_contents(recorded)}):
                            link.report(revision, role, path, {}, recorded, link.RECEIPTS[revision][role], index)
                    result = json.loads((path/'comparison.json').read_bytes())
                    self.assertIs(result['matchesOriginal'], True)
                    if revision != link.CONTROL:
                        self.assertIs(result['matchesReceipt'], True)
                        self.assertIs(result['matchesReceiptBytes'], True)
                        self.assertEqual(result['source']['run'], runs[revision])
                    else:
                        self.assertNotIn('source', result)
                    self.assertEqual(result['indexSha256'], hashlib.sha256((path/'index.json').read_bytes()).hexdigest())
                    self.assertEqual((path/'index.json').read_bytes(), index)
                    self.assertEqual(set(p.name for p in path.iterdir()), {'index.json', 'comparison.json'})

    @patch('builtins.print')
    def test_each_worker_pe_needs_its_own_revision_receipt(self, _):
        for revision, other in permutations(link.SOURCE, 2):
            with self.subTest(revision=revision, other=other):
                image = link.IMAGES[other]['worker']
                same_image = {revision, other} <= {link.DISCONNECT, link.PREVIOUS, link.DIRECTORY_RECHECK}
                self.assertEqual(image == link.IMAGES[revision]['worker'], same_image)
                self.assertNotEqual(link.RECEIPTS[revision]['worker'], link.RECEIPTS[other]['worker'])
                index = json.dumps(dict(imageSha256=image, linkerSha256=link.LINKER)).encode()
                receipt = dict(sha256=image, revision=other)
                path = self.root/revision/other
                with patch.dict(link.RECEIPT_CONTENTS[other], worker=link.receipt_contents(receipt)), \
                        self.assertRaisesRegex(ValueError, 'pinned candidate'):
                    link.report(revision, 'worker', path, {}, receipt, link.RECEIPTS[other]['worker'], index)
                result = json.loads((path/'comparison.json').read_bytes())
                self.assertIs(result['matchesImage'], same_image)
                self.assertIs(result['matchesReceiptBytes'], False)
                self.assertIs(result['matchesReceipt'], False)
                self.assertIs(result['matchesOriginal'], False)

    @patch('builtins.print')
    def test_self_reproducing_but_changed_candidate_fails_and_keeps_diagnostics(self, _):
        index = json.dumps(dict(imageSha256='0'*64, linkerSha256=link.LINKER)).encode()
        recorded = dict(sha256='0'*64)
        link.report(link.CONTROL, 'worker', self.root/'control', {}, recorded, '0'*64, index)
        with patch.dict(link.RECEIPT_CONTENTS[link.CANDIDATE], worker=link.receipt_contents(recorded)), \
                self.assertRaisesRegex(ValueError, 'pinned candidate'):
            link.report(link.CANDIDATE, 'worker', self.root/'candidate', {}, recorded,
                        link.RECEIPTS[link.CANDIDATE]['worker'], index)
        for path in ('control', 'candidate'):
            result = json.loads((self.root/path/'comparison.json').read_bytes())
            self.assertIs(result['matchesOriginal'], False)
            self.assertEqual((self.root/path/'index.json').read_bytes(), index)

    @patch('builtins.print')
    def test_build_script_completion_order_retains_both_raw_and_content_comparisons(self, _):
        image = link.IMAGES[link.CANDIDATE]['worker']
        original = dict(sha256=image, nativeBuildDirectives={'ring': ['a', 'b'], 'sqlite': ['c']})
        reordered = dict(sha256=image, nativeBuildDirectives={'sqlite': ['c'], 'ring': ['a', 'b']})
        index = json.dumps(dict(imageSha256=image, linkerSha256=link.LINKER)).encode()
        with patch.dict(link.RECEIPT_CONTENTS[link.CANDIDATE], worker=link.receipt_contents(original)):
            link.report(link.CANDIDATE, 'worker', self.root/'order', {}, reordered, '0'*64, index)
            reordered['nativeBuildDirectives']['ring'].reverse()
            with self.assertRaisesRegex(ValueError, 'pinned candidate'):
                link.report(link.CANDIDATE, 'worker', self.root/'changed', {}, reordered, '0'*64, index)
        result = json.loads((self.root/'order'/'comparison.json').read_bytes())
        self.assertIs(result['matchesReceiptBytes'], False)
        self.assertIs(result['matchesReceipt'], True)
        self.assertIs(result['matchesOriginal'], True)

    @patch('builtins.print')
    def test_exact_image_and_foreign_receipt_do_not_qualify_the_candidate(self, _):
        image = link.IMAGES[link.CANDIDATE]['desktop']
        index = json.dumps(dict(imageSha256=image, linkerSha256=link.LINKER)).encode()
        with self.assertRaisesRegex(ValueError, 'pinned candidate'):
            link.report(link.CANDIDATE, 'desktop', self.root/'drift', {}, dict(executableSha256=image),
                        link.RECEIPTS[link.CANDIDATE]['worker'], index)
        result = json.loads((self.root/'drift'/'comparison.json').read_bytes())
        self.assertIs(result['matchesImage'], True)
        self.assertIs(result['matchesReceipt'], False)
        self.assertIs(result['matchesOriginal'], False)

    def test_foreign_replay_is_never_retained_as_a_sample(self):
        expected = link.IMAGES[link.CONTROL]['worker']
        for image, linker in [(expected, '0'*64), ('0'*64, link.LINKER)]:
            index = json.dumps(dict(imageSha256=image, linkerSha256=linker)).encode()
            with self.assertRaisesRegex(ValueError, 'different executables or linkers'):
                link.report(link.CONTROL, 'worker', self.root/'bad', {}, {'sha256': expected}, '0'*64, index)
            self.assertFalse((self.root/'bad').exists())


class RepeatedTargetTests(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.root = Path(area.name)
        self.target = self.root/link.TARGET/'release/build'
        self.target.mkdir(parents=True)
        self.units = {'units': []}
        self.messages = []
        self.index = {'files': {}}
        for version in ('1.0.0', '2.0.0'):
            filename = 'libdemo_hash-' + version[0]*16 + '.rlib'
            self.units['units'].append(dict(targetName='demo_hash', package='demo-hash v' + version,
                                            kinds=['lib'], compiledFor=[link.TARGET], features=['std']))
            artifact = self.target/'demo-hash'/(version[0]*16)/'out'/filename
            artifact.parent.mkdir(parents=True)
            artifact.write_bytes(version.encode())
            self.messages.append(dict(reason='compiler-artifact', profile=dict(test=False), fresh=True,
                                      package_id='registry+https://github.com/rust-lang/crates.io-index#demo-hash@' + version,
                                      target=dict(name='demo_hash', kind=['lib']), features=['std'],
                                      filenames=[str(artifact), str(artifact.with_suffix('.rmeta'))]))
        self.messages.append(dict(reason='build-finished', success=True))
        self.linked = 't/out/' + filename
        self.index['files'][self.linked] = dict(sha256=hashlib.sha256(version.encode()).hexdigest())

    def artifacts(self):
        return link.cargo_archives(self.messages, self.target, self.units)

    def test_only_exact_coff_member_is_bound_to_a_version(self):
        rows = link.link_archives(self.artifacts(), self.index, self.units)
        self.assertEqual([(r['package'], r['linkerInput']) for r in rows],
                         [('demo-hash v1.0.0', False), ('demo-hash v2.0.0', True)])
        self.assertNotIn(str(self.root), json.dumps(rows))

    def test_host_unit_cannot_fill_a_missing_target(self):
        self.messages[0]['filenames'] = [str(self.root/'libdemo_hash-1111111111111111.rlib')]
        with self.assertRaisesRegex(ValueError, 'Incomplete'):
            self.artifacts()

    def test_foreign_build_directory_or_archive_suffix(self):
        path = Path(self.messages[0]['filenames'][0])
        for package, suffix in [('other', '1'), ('demo-hash', '9')]:
            wrong = self.target/package/(suffix * 16)/'out'/path.name
            wrong.parent.mkdir(parents=True)
            wrong.write_bytes(path.read_bytes())
            self.messages[0]['filenames'] = [str(wrong)]
            with self.assertRaisesRegex(ValueError, 'Unexpected Cargo output'):
                self.artifacts()

    def test_target_features_freshness_identity_and_duplicates(self):
        cases = [dict(features=[]), dict(fresh=False), dict(profile=dict(test=True)),
                 dict(package_id='registry+https://example.invalid#demo-hash@1.0.0')]
        for override in cases:
            with self.subTest(override=override), self.assertRaises(ValueError):
                link.cargo_archives([{**self.messages[0], **override}, *self.messages[1:]], self.target, self.units)
        with self.assertRaises(ValueError):
            link.cargo_archives([self.messages[0], *self.messages], self.target, self.units)

    def test_changed_rlib_fails_even_with_identical_filename(self):
        Path(self.messages[1]['filenames'][0]).write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'COFF input differs'):
            link.link_archives(self.artifacts(), self.index, self.units)

    def test_different_name_in_coff_is_not_treated_as_an_absent_version(self):
        self.index['files'][self.linked.replace('2', '3')] = self.index['files'].pop(self.linked)
        with self.assertRaisesRegex(ValueError, 'Unmatched COFF'):
            link.link_archives(self.artifacts(), self.index, self.units)

    def test_incomplete_cargo_output(self):
        with self.assertRaisesRegex(ValueError, 'Missing successful'):
            link.cargo_archives(self.messages[:-1], self.target, self.units)

    def test_duplicate_library(self):
        self.messages[1]['filenames'] = self.messages[0]['filenames']
        with self.assertRaisesRegex(ValueError, 'same library'):
            link.link_archives(self.artifacts(), self.index, self.units)

    def test_only_the_two_product_compilers_are_observed(self):
        calls = []

        def compile_desktop(package, binary, target, env, output, digest, commit):
            calls.append(binary)

        def main():
            for binary in (link.BINARIES['desktop'], 'job-notebook.exe'):
                driver.compile_desktop(None, binary, link.TARGET, {}, self.root, None, link.CANDIDATE)

        def record(root, role, env, receipt, revision):
            self.assertEqual(revision, link.CANDIDATE)
            calls.append((role, receipt.name))
            return {role: True}

        driver = SimpleNamespace(compile_desktop=compile_desktop, main=main)
        with patch.dict(sys.modules, gui=SimpleNamespace(prototype_build=driver)), patch.object(link.subprocess, 'run'), \
                patch.object(link, 'read_artifacts', side_effect=record):
            for compile, role in [(link.compile_worker, 'worker'), (link.compile_desktop, 'desktop')]:
                evidence = {}
                compile(self.root, self.root/'link.tar', link.CANDIDATE, evidence)
                self.assertEqual(evidence, {role: True})
        self.assertEqual(calls, [('worker', 'build.json'), link.BINARIES['desktop'],
                                 ('desktop', 'compiler.json'), 'job-notebook.exe'])

    def test_cached_driver_reads_original_target_before_cleanup(self):
        receipt = self.root/'compiler.json'
        cargo = self.root/'cargo'
        cargo.mkdir()
        (cargo/'config.toml').write_text('[source.combined-review]\ndirectory = "vendor"\n')
        env = dict(CARGO_HOME=str(cargo), CARGO_TARGET_DIR=str(self.root), LLD_REPRODUCE='original.tar')
        output = '\n'.join(json.dumps(m) for m in self.messages).encode()
        prototype = SimpleNamespace(windows_codegen=SimpleNamespace(
            release=lambda e, **kw: (dict(e), None, None, None)))
        for revision, role in product(link.SOURCE, link.BINARIES):
            receipt.write_text(json.dumps(dict(revision=revision, compilerUnits=self.units)))
            with self.subTest(role=role, revision=revision), patch.dict(sys.modules, prototype=prototype), \
                    patch.object(link.subprocess, 'check_output', return_value=output) as query:
                self.assertEqual(link.read_artifacts(self.root, role, env, receipt, revision), self.artifacts())
                args, options = query.call_args
                self.assertIn('--frozen', args[0])
                self.assertIn('--message-format=json-render-diagnostics', args[0])
                self.assertNotIn('LLD_REPRODUCE', options['env'])
                self.assertEqual('IFW_BUILD_REVISION' in options['env'], role == 'desktop')
                if role == 'desktop':
                    self.assertEqual(options['env']['IFW_BUILD_REVISION'], revision)
                self.assertEqual(env['LLD_REPRODUCE'], 'original.tar')
                for other in link.SOURCE.keys() - {revision}:
                    receipt.write_text(json.dumps(dict(revision=other, compilerUnits=self.units)))
                    with self.assertRaisesRegex(ValueError, 'Wrong compiler receipt'):
                        link.read_artifacts(self.root, role, env, receipt, revision)
                query.assert_called_once()

    @patch('builtins.print')
    def test_original_index_bytes_and_fields_survive(self, _):
        image = link.IMAGES[link.CANDIDATE]['worker']
        self.index.update(imageSha256=image, linkerSha256=link.LINKER)
        raw = json.dumps(self.index).encode()
        receipt = dict(sha256=image, compilerUnits=self.units)
        with patch.dict(link.RECEIPT_CONTENTS[link.CANDIDATE], worker=link.receipt_contents(receipt)):
            for mode, items in [('prior', None), ('extended', self.artifacts())]:
                link.report(link.CANDIDATE, 'worker', self.root/mode, {}, receipt, link.RECEIPTS[link.CANDIDATE]['worker'], raw, items)
                self.assertEqual((self.root/mode/'index.json').read_bytes(), raw)
        previous = json.loads((self.root/'prior/comparison.json').read_bytes())
        extended = json.loads((self.root/'extended/comparison.json').read_bytes())
        self.assertEqual(extended.pop('repeatedTargetArchives'), link.link_archives(self.artifacts(), self.index, self.units))
        self.assertEqual(previous, extended)


if __name__ == '__main__':
    unittest.main()
