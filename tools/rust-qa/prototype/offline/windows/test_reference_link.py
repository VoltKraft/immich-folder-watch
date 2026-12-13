"""Exercise the hosted observer without invoking any compiler or product."""
import hashlib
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

    @patch('builtins.print')
    def test_exact_images_and_their_replayed_indexes(self, _):
        self.assertEqual(set(link.IMAGES), {link.CONTROL, link.CANDIDATE})
        for revision, pins in link.IMAGES.items():
            self.assertEqual(set(pins), {'worker', 'desktop'})
            for role, expected in pins.items():
                with self.subTest(revision=revision, role=role):
                    self.assertRegex(expected, r'^[0-9a-f]{64}$')
                    path = self.root/revision/role
                    field = 'sha256' if role == 'worker' else 'executableSha256'
                    index = json.dumps(dict(imageSha256=expected, linkerSha256=link.LINKER)).encode()
                    recorded = {field: expected}
                    with patch.dict(link.RECEIPT_CONTENTS, {role: link.receipt_contents(recorded)}):
                        link.report(revision, role, path, {}, recorded, link.RECEIPTS[role], index)
                    result = json.loads((path/'comparison.json').read_bytes())
                    self.assertIs(result['matchesOriginal'], True)
                    if revision == link.CANDIDATE:
                        self.assertIs(result['matchesReceipt'], True)
                        self.assertEqual(result['source']['run'], 49165586120)
                    else:
                        self.assertNotIn('source', result)
                    self.assertEqual(result['indexSha256'], hashlib.sha256((path/'index.json').read_bytes()).hexdigest())
                    self.assertEqual((path/'index.json').read_bytes(), index)
                    self.assertEqual(set(p.name for p in path.iterdir()), {'index.json', 'comparison.json'})

    @patch('builtins.print')
    def test_self_reproducing_but_changed_candidate_fails_and_keeps_diagnostics(self, _):
        index = json.dumps(dict(imageSha256='0'*64, linkerSha256=link.LINKER)).encode()
        recorded = dict(sha256='0'*64)
        link.report(link.CONTROL, 'worker', self.root/'control', {}, recorded, '0'*64, index)
        with patch.dict(link.RECEIPT_CONTENTS, worker=link.receipt_contents(recorded)), \
                self.assertRaisesRegex(ValueError, 'pinned candidate'):
            link.report(link.CANDIDATE, 'worker', self.root/'candidate', {}, recorded, link.RECEIPTS['worker'], index)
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
        with patch.dict(link.RECEIPT_CONTENTS, worker=link.receipt_contents(original)):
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
                        link.RECEIPTS['worker'], index)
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


if __name__ == '__main__':
    unittest.main()
