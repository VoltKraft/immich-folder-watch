"""Private Windows support and application delivery using only synthetic records and ZIPs."""
from io import BytesIO
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import candidate_binaries as binaries
from candidate_binaries import digest


REVISION = 'a' * 40


def encoded(value):
    return json.dumps(value).encode() + b'\r\n'


def archive(files):
    stream = BytesIO()
    with ZipFile(stream, 'w') as package:
        for name, content in files.items():
            package.writestr(name, content)
    return stream.getvalue()


class WindowsBinaries(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.source = dict(run=2, id=1, sha256='c'*64)
        self.records = {binaries.PROJECT: self.source}
        self.enterContext(patch.dict(os.environ, GITHUB_RUN_ID='2', SOURCE_ID='1', GITHUB_SHA=REVISION,
                                     SOURCE_DIGEST='sha256:' + self.source['sha256']))
        # Synthetic bytes stand in for the independently pinned Windows images.
        self.verify_tools = binaries.verify_tools
        self.workflow = self.enterContext(patch('candidate_receipt.workflow', return_value=b''))
        self.enterContext(patch.object(binaries, 'verify_tools'))
        self.git = self.enterContext(patch.object(binaries, 'git', return_value=b'license\n'))

    def write(self, name, contents):
        data = archive(contents)
        (self.home / name).write_bytes(data)
        self.records[name] = dict(archive=name, sha256=digest(data), run=2)

    def inputs(self, arch, *, wrong_target=False):
        root = self.home / arch
        target = ('x86_64' if arch == 'x64' else 'aarch64') + '-pc-windows-msvc'
        base = dict(revision=REVISION, target=target if not wrong_target else 'wrong')
        data = {binaries.MESSAGE: b'message', binaries.GUARD: b'guard', binaries.STARTER: b'starter',
                binaries.LAUNCH: encoded(dict(base, sha256=digest(b'starter'))),
                'message-resource/compiler.json': encoded(dict(base, dll=dict(sha256=digest(b'message')))),
                'process-guard/compiler.json': encoded(dict(base, architecture=arch, sha256=digest(b'guard'),
                                                           repeatedSha256=digest(b'guard')))}
        for path, content in data.items():
            (root / path).parent.mkdir(exist_ok=True, parents=True)
            (root / path).write_bytes(content)
        return root

    def compiler(self, arch, *, changed_text=False, wrong_identity=False, wrong_program=False):
        root = self.inputs(arch)
        binaries.stage('support', arch, root)
        binaries.stage('verify', arch, root)
        support = {path: (root / path).read_bytes() for path in binaries.SUPPORT}
        self.write('windows-support-' + arch, support)
        for name in binaries.COMPILER - binaries.SUPPORT - {binaries.NOTICES}:
            (root / name).parent.mkdir(exist_ok=True)
            (root / name).write_bytes(name.encode())
        portable = {'LICENSE': support['LICENSE'], 'REVISION.txt': (REVISION + '\n').encode(), 'README.md': b'help'}
        programs = {}
        for program, record in binaries.PROGRAMS.items():
            name = Path(program).name
            compiler = Path(program).stem + '-compiler.json'
            portable[name] = (root / program).read_bytes()
            portable[compiler] = (root / record).read_bytes()
            programs[name] = dict(sha256=digest(portable[name]), compilerReceipt=compiler,
                                  compilerReceiptSha256=digest(portable[compiler]))
        if wrong_program:
            programs[name]['compilerReceiptSha256'] = '0'*64
        prefix = 'immich-folder-watch-windows-' + arch
        manifest = dict(revision=REVISION, programs=programs, platform='wrong' if wrong_identity else 'windows-' + arch,
                        notices={'credit': digest(b'credit')})
        documents = {'manifest.json': encoded(manifest), 'credit': b'altered' if changed_text else b'credit',
                     'NOTICE.txt': f'{prefix} at {REVISION}\n\n'.encode(), 'portable.spdx.json': b'original'}
        portable[binaries.NOTICES] = archive(documents)
        portable['SHA256SUMS'] = ''.join(f'{digest(data)}  {name}\n' for name, data in sorted(portable.items())).encode()
        raw = archive({prefix+'/'+name: contents for name, contents in portable.items()})
        package = self.home / (prefix + '.zip')
        package.write_bytes(raw)
        binaries.stage('applications', arch, root, package)
        self.write('windows-compiler-' + arch, {name: (root / name).read_bytes() for name in binaries.COMPILER})
        payload = {package.name: raw} | {k: support[k] for k in binaries.RESOURCES}
        if arch == 'x64':
            payload['windows-package.json'] = b'{}'
        self.write('windows-payload-' + arch, payload)
        self.write('private-rust-msi-' + binaries.LABELS[arch], {
            'companion.zip': archive({'portable.spdx.json': b'original'}),
            'build.json': encoded(dict(files={name: digest(data) for name, data in portable.items()}))})
        return support

    def check(self):
        return binaries.check(self.home, self.records, REVISION)

    def test_linux_builds_name_the_actual_tools_and_distinguish_compatibility_records(self):
        root = self.inputs('arm64')
        for describe in (binaries.evidence, binaries.payload_evidence):
            def directions():
                return describe(REVISION, 'arm64', self.source, lambda path: (root / path).read_bytes())['SOURCE.txt']

            self.workflow.return_value = b'candidate_binaries.py payload'
            old = directions()
            self.assertIn(b'No SDK or runtime rights', old)
            self.workflow.return_value += b' tools/rust-qa/prototype/msi/linux_support.py'
            text = directions()
            self.assertIn(b'linux_support.py', text)
            self.assertIn(b'compatibility', text)
            self.assertNotIn(b'WiX', text)
            self.workflow.return_value = b'candidate_binaries.py payload'
            self.assertEqual(directions(), old)

    def test_loose_dll_directions_follow_the_candidate_workflow(self):
        self.workflow.return_value = b'candidate_binaries.py payload'
        for arch in binaries.LABELS:
            self.compiler(arch)
            key = 'windows-payload-' + arch
            root = self.home / ('payload-' + arch)
            with ZipFile(self.home / key) as package:
                package.extractall(root)
            original = {name: (root / name).read_bytes() for name in binaries.payload_files(arch)}
            binaries.stage('payload', arch, root)
            files = {path.relative_to(root).as_posix(): path.read_bytes() for path in root.rglob('*') if path.is_file()}
            self.assertEqual({name: files[name] for name in original}, original)
            self.assertEqual(files['LICENSE'], b'license\n')
            self.assertIn(b'actions/runs/2/artifacts/1', files['SOURCE.txt'])
            self.assertIn(self.source['sha256'].encode(), files['SOURCE.txt'])
            for name in binaries.RESOURCES:
                self.assertIn(f'{digest(original[name])}  {name}'.encode(), files['SOURCE.txt'])
            with self.assertRaisesRegex(ValueError, 'Unexpected'):
                binaries.stage('payload', arch, root)
            for name in binaries.ATTACHED:
                for altered in (files | {name: b'other'}, {k: v for k, v in files.items() if k != name}):
                    self.write(key, altered)
                    with self.subTest(arch=arch, name=name), self.assertRaisesRegex(ValueError, 'payload'):
                        binaries.check_compiler(self.home, self.records, REVISION, arch)
            self.write(key, files)
        rows = self.check()
        for arch in binaries.LABELS:
            self.assertEqual(set(rows[arch]['payloadTexts']), set(binaries.ATTACHED))
        self.workflow.return_value = b'candidate_binaries.py applications'
        with self.assertRaisesRegex(ValueError, 'payload members'):
            self.check()

    def test_exact_native_receipts_and_notice_archive_for_both_targets(self):
        for arch in binaries.LABELS:
            support = self.compiler(arch)
            self.assertIn(b'actions/runs/2/artifacts/1', support['SOURCE.txt'])
            self.assertIn(self.source['sha256'].encode(), support['SOURCE.txt'])
            self.assertEqual(support['LICENSE'], b'license\n')
        rows = self.check()
        for arch in binaries.LABELS:
            self.assertEqual(len(rows[arch]['files']), 11)
            self.assertEqual(set(rows[arch]['supportFiles']), binaries.SUPPORT)
            self.assertEqual(rows[arch]['noticesSha256'], digest((self.home / arch / binaries.NOTICES).read_bytes()))
        self.git.assert_called_with('cat-file', 'blob', REVISION + ':LICENSE')

    def test_x64_kit_checks_attachments_and_nested_programs_even_after_repacking(self):
        self.compiler('x64')
        root = self.home / 'x64'
        key = 'windows-x64-sources'
        kit = {k: (root / k).read_bytes() for k in (*binaries.ATTACHED, binaries.NOTICES)}
        kit['windows-x64-sources.tar'] = b'kit'
        programs = {}
        for role in ('desktop', 'worker'):
            prefix = 'prototype-' + role + '/'
            programs[role] = {k.removeprefix(prefix): (root / k).read_bytes()
                              for k in binaries.COMPILER if k.startswith(prefix)}
            kit[role + '.zip'] = archive(programs[role])
        payload = 'windows-payload-x64'
        with ZipFile(self.home / payload) as source:
            files = {path: source.read(path) for path in source.namelist()}

        def refresh():
            pins = {k: digest(kit[k]) for k in ('windows-x64-sources.tar', 'desktop.zip', 'worker.zip')}
            kit['SHA256SUMS'] = ''.join(f'{v}  {k}\n' for k, v in pins.items()).encode()
            self.write(key, kit)
            inputs = {k: dict(digest='sha256:' + pins[k + '.zip']) for k in programs}
            files['windows-package.json'] = encoded(dict(revision=REVISION, compilerInputs=inputs))
            self.write(payload, files)
            return pins

        def check():
            return binaries.check_kit(self.home, self.records, REVISION)

        expected = refresh()
        self.assertEqual(check(), expected)
        with patch.dict(self.records[key], run=4), self.assertRaisesRegex(ValueError, 'workflow run'):
            check()
        for name in (*binaries.ATTACHED, binaries.NOTICES):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'kit notices'):
                self.write(key, kit | {name: b'other'})
                check()
            with self.assertRaisesRegex(ValueError, 'kit members'):
                self.write(key, {k: v for k, v in kit.items() if k != name})
                check()
        self.write(key, kit | {'worker.zip': b'other'})
        with self.assertRaisesRegex(ValueError, 'checksums'):
            check()
        kit['worker.zip'] = archive(programs['worker'] | {'immich-folder-watch-worker.exe': b'other'})
        refresh()
        with self.assertRaisesRegex(ValueError, 'kit compiler file'):
            check()
        kit['desktop.zip'] = archive(programs['desktop'] | {'extra.exe': b'extra'})
        refresh()
        with self.assertRaisesRegex(ValueError, 'Unexpected x64 source kit compiler files'):
            check()

    def test_support_ignores_sibling_notebook_and_rejects_extras_in_the_upload(self):
        root = self.inputs('arm64')
        (root / 'desktop-consumer').mkdir()
        (root / 'desktop-consumer/unrelated').write_bytes(b'test')
        binaries.stage('support', 'arm64', root)
        with self.assertRaisesRegex(ValueError, 'fresh'):
            binaries.stage('support', 'arm64', root)
        with self.assertRaisesRegex(ValueError, 'Unexpected'):
            binaries.stage('verify', 'arm64', root)

    def test_old_sdk_launcher_cannot_claim_named_imports(self):
        with self.assertRaisesRegex(ValueError, 'named starter'):
            self.verify_tools('x64', {'sdkImportLibrarySha256': {}}, {}, {})

    def test_refuse_wrong_target_before_staging(self):
        root = self.inputs('x64', wrong_target=True)
        with self.assertRaisesRegex(ValueError, 'support program'):
            binaries.stage('support', 'x64', root)
        self.assertFalse((root / 'LICENSE').exists())

    def test_reject_changed_notice_even_in_consistent_portable(self):
        with self.assertRaisesRegex(ValueError, 'notice text'):
            self.compiler('x64', changed_text=True)
        with self.assertRaisesRegex(ValueError, 'notice text'):
            self.compiler('arm64', wrong_identity=True)

    def test_reject_foreign_receipt_in_notice_manifest(self):
        with self.assertRaisesRegex(ValueError, 'notice compiler'):
            self.compiler('arm64', wrong_program=True)

    def test_same_run_and_exact_source_references_required(self):
        self.compiler('x64')
        with patch.dict(self.source, run=5), self.assertRaisesRegex(ValueError, 'workflow run'):
            self.check()
        with patch.dict(self.source, id=6), self.assertRaisesRegex(ValueError, 'source directions'):
            self.check()

    def test_new_outer_digest_does_not_authorize_replacement(self):
        self.compiler('x64')
        for kind, name, change, error in [
                ('windows-support', 'LICENSE', b'other', 'support download'),
                ('windows-compiler', binaries.NOTICES, b'new notices', 'compiler notices'),
                ('windows-compiler', 'prototype-desktop/compiler.json', b'other', 'portable program'),
                ('windows-payload', binaries.MESSAGE, b'dll', 'payload resources'),
                ('private-rust-msi', 'build.json', encoded(dict(files={})), 'installed files'),
                ('private-rust-msi', 'companion.zip', archive({'portable.spdx.json': b'other'}), 'SPDX bytes')]:
            key = kind + '-x64'
            with ZipFile(self.home / key) as source:
                files = {path: source.read(path) for path in source.namelist()}
            self.write(key, files | {name: change})
            with self.subTest(kind=kind, name=name), self.assertRaisesRegex(ValueError, error):
                self.check()
            self.write(key, files)


if __name__ == '__main__':
    unittest.main()
