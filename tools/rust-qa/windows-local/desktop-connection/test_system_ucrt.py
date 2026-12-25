"""Portable x64 staging and evidence checks using synthetic files and no guest."""
import hashlib
import json
from pathlib import Path, PureWindowsPath
import runpy
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import install
import runtime_disc as disc


runtime = runpy.run_path(str(install.QA/'shipping-handover/windows/portable_runtime.py'))
GNULLVM = 'x86_64-pc-windows-gnullvm'
MSVC = 'x86_64-pc-windows-msvc'
UCRT = 'api-ms-win-crt-runtime-l1-1-0.dll'


class PortableRuntime(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.root = Path(area.name)
        self.package = self.root/'portable.zip'
        self.receipt = self.root/'windows-package.json'

    def archive(self, editor=GNULLVM, worker=GNULLVM, *, prompt=False, mismatched=False, revision='a'*40):
        members = {name: name.encode() for name in ('README.md', 'LICENSE', 'third-party-notices.zip')}
        members['REVISION.txt'] = revision.encode()
        for name, target in zip((*disc.PAIR, disc.START), (editor, worker, MSVC), strict=True):
            members[name] = ('synthetic ' + name).encode()
            field = 'executableSha256' if name == disc.PAIR[0] else 'sha256'
            record = {'target': target, 'revision': revision, field: hashlib.sha256(members[name]).hexdigest()}
            if name == disc.START:
                record['imports'] = {'kernel32.dll': [], 'user32.dll': []}
                if prompt:
                    record['imports']['shell32.dll'] = ['ShellExecuteW']
                if mismatched:
                    record['sha256'] = '0'*64
            members[Path(name).stem + '-compiler.json'] = json.dumps(record).encode()
        entries = {name: hashlib.sha256(data).hexdigest() for name, data in members.items()}
        members['SHA256SUMS'] = ''.join(f'{digest}  {name}\n' for name, digest in entries.items()).encode()
        with zipfile.ZipFile(self.package, 'w') as archive:
            for name, data in members.items():
                archive.writestr('immich-folder-watch-windows-x64/' + name, data)
        digest = disc.sha(self.package)
        receipt = dict(entries=entries, revision=revision, packageSha256=digest, repeatSha256=digest)
        self.receipt.write_text(json.dumps(receipt))
        return receipt

    def test_prepare_whole_archive_without_redist_or_control(self):
        receipt = self.archive()
        iso, python = self.root/'fixture.iso', self.root/'python.zip'
        iso.write_bytes(b'iso')
        python.write_bytes(b'python')
        (self.root/'OVMF_VARS_4M.qcow2').write_bytes(b'firmware')
        media = {}
        def dvd(path, label, directory):
            media[label] = {child.name for child in directory.iterdir()}
        with (patch.multiple(install.bootstrap, FIRMWARE=self.root, ISO_SHA=disc.sha(iso), PYTHON_SHA=disc.sha(python)),
              patch.object(install, 'make_dvd', dvd),
              patch.object(install.subprocess, 'check_output', return_value='DLL Name: '+UCRT)):
            inputs = install.prepare(self.root, iso, python, self.package, self.receipt,
                                     'encrypted-local', 'three-folders', self.root, system_ucrt=True)
        self.assertTrue(media['IFWGUISEED'].isdisjoint({'VC_redist.x64.exe', 'install_vc_runtime.ps1'}))
        self.assertFalse((self.root/'job/runtime-control').exists())
        self.assertEqual(inputs['runtimeControl'], dict(systemUcrt=True, launcherSha256=receipt['entries'][disc.START]))
        self.assertEqual(set(inputs['files']), {'app/' + name for name in {*receipt['entries'], 'SHA256SUMS'}})
        manifest = install.manifest(inputs, inputs['files'])
        self.assertEqual(manifest['runtimeControl'], inputs['runtimeControl'])
        self.assertEqual(set(manifest['packageExecutables']), set(disc.PAIR))

    def test_msi_manifest_and_seed_distinguish_legacy_from_ucrt_pair(self):
        receipt = self.archive()
        iso, python = self.root/'fixture.iso', self.root/'python.zip'
        iso.write_bytes(b'iso')
        python.write_bytes(b'python')
        (self.root/'OVMF_VARS_4M.qcow2').write_bytes(b'firmware')
        media = {}
        def dvd(path, label, directory):
            media[label] = {child.name for child in directory.iterdir()}
        labels = dict.fromkeys(('old', 'new'), dict(files=receipt['entries']))
        def stage(root, seed, package, *files, system_ucrt):
            self.assertEqual(len(files), 4)
            self.assertEqual(system_ucrt, clean)
            return {'candidate_msi_pair.py': 'fixture'}
        def redist(seed, source):
            (seed/'VC_redist.x64.exe').touch()
            (seed/'install_vc_runtime.ps1').touch()
        for clean in (True, False):
            root = self.root/str(clean)
            root.mkdir()
            with (patch.multiple(install.bootstrap, FIRMWARE=self.root, ISO_SHA=disc.sha(iso), PYTHON_SHA=disc.sha(python)),
                  patch.object(install, 'make_dvd', dvd),
                  patch.object(install.runpy, 'run_path', return_value=dict(
                      stage_candidate=stage, verify_pair=lambda _: labels, stage_seed=redist)),
                  patch.object(install.subprocess, 'check_output', return_value='DLL Name: '+UCRT)):
                inputs = install.prepare(root, iso, python, self.package, self.receipt,
                                         'encrypted-local', 'prototype-msi', root,
                                         prototype_candidate=[self.package]*(4 if clean else 5))
            for filename in ('VC_redist.x64.exe', 'install_vc_runtime.ps1'):
                self.assertEqual(filename in media['IFWGUISEED'], not clean)
            manifest = install.manifest(inputs, inputs['files'])
            self.assertIs(manifest.get('msiSystemUcrt', False), clean)

    def test_wrong_abi_prior_starter_and_runtime_imports(self):
        imports = {name: [UCRT] for name in disc.PAIR}
        for options in (dict(worker=MSVC), dict(editor=MSVC, worker=MSVC), dict(prompt=True), dict(mismatched=True)):
            with self.subTest(options=options), self.assertRaises(ValueError):
                disc.stage_ucrt(self.root, self.package, self.archive(**options), {}, imports)
        for dlls in ([], [UCRT, 'VCRUNTIME140.dll'], [UCRT, 'libunwind.dll']):
            with self.subTest(dlls=dlls), self.assertRaisesRegex(ValueError, 'runtime imports'):
                disc.stage_ucrt(self.root, self.package, self.archive(), {}, {**imports, disc.PAIR[1]: dlls})

    def test_archived_donor_uses_vc_only_for_the_original_session(self):
        old = self.archive(MSVC, MSVC, prompt=True, revision='b'*40)
        previous = self.package.rename(self.root/'old.zip')
        proof = self.receipt.rename(self.root/'old.json')
        with (patch.dict(disc.UPDATE_CONTROLS, {old['revision']: disc.sha(previous)}),
              patch.dict(disc.UPDATE_RECEIPTS, {old['revision']: disc.sha(proof)})):
            control = (previous, proof, None)
            imports = {name: [UCRT] for name in disc.PAIR}
            for target in (MSVC, GNULLVM):
                candidate = self.archive(target, target, prompt=target == MSVC)
                stage = disc.stage_packages(self.root, control, self.package, candidate, {}, imports, update=True)
                self.assertEqual(stage.get('systemUcrt', False), target == GNULLVM)
                self.assertEqual(stage['redistributableSha256'], disc.REDIST)
            proof.write_bytes(proof.read_bytes() + b'\n')
            with self.assertRaisesRegex(ValueError, 'different build receipt'):
                disc.stage_packages(self.root, control, self.package, candidate, {}, imports, update=True)

    def test_guest_rejects_qa_path_and_installer_intervention(self):
        receipt = self.archive()
        disc.unpack(self.package, receipt, self.root/'app', {}, launcher=True)
        editor = self.root/'app'/disc.PAIR[0]
        spec = dict(packageExecutables={n: receipt['entries'][n] for n in disc.PAIR},
                    runtimeControl=dict(launcherSha256=receipt['entries'][disc.START]))
        system = self.root/'System32'
        system.mkdir()
        (system/'ucrtbase.dll').write_bytes(b'fixture')
        qa = self.root/'isolated-python'
        qa.mkdir()
        (qa/'vcruntime140.dll').write_bytes(b'fixture')
        observe = runtime['observe_ucrt']
        with (patch.dict(observe.__globals__, QA=qa, AREA=self.root, registry_runtime=lambda: {'64': None, '32': None}),
              patch.dict('os.environ', PATH=str(system), SystemRoot=str(self.root))):
            self.assertFalse(observe(editor, spec)['vcInstalled'])
            with patch.dict('os.environ', PATH=str(qa)), self.assertRaises(AssertionError):
                observe(editor, spec)
            for path in (qa/'VC_redist.x64.exe', self.root/'install-vc-runtime.request',
                         system/'vcruntime140.dll', editor.with_name('ucrtbase.dll')):
                path.touch()
                with self.subTest(path=path), self.assertRaises(AssertionError):
                    observe(editor, spec)
                path.unlink()

    def test_evidence_binds_system_dll_to_each_editor_and_watcher(self):
        editor = PureWindowsPath(r'C:\ifw-ui\Portable application')/disc.PAIR[0]
        dll = r'C:\Windows\System32\ucrtbase.dll'
        def session(pid, workers):
            launch = dict(pid=pid-1, editor=str(editor), exit=0, explicitProfile=len(workers) == 2)
            images = [dict(pid=pid, exe=str(editor), runtime=dll)]
            images.extend(dict(pid=p, exe=str(editor.with_name(disc.PAIR[1])), runtime=dll) for p in workers)
            return dict(editorPid=pid, workerPids=workers, portableLaunch=launch, runtimeImages=images)
        inputs = dict(runtimeControl=dict(systemUcrt=True, launcherSha256='f'*64))
        check = dict(systemDll=dll, dllSha256='a'*64, launcherSha256='f'*64, vcInstalled=False,
                     registry={'64': None, '32': None})
        report = dict(sessions=[session(10, [11, 12]), session(20, [21])],
                      runtimePrerequisite=dict(before=check, after=dict(check)))
        verify = runtime['verify']
        verify(inputs, report)
        for change in (dict(pid=11), dict(exe=str(editor)), dict(runtime=r'C:\ifw-runtime\ucrtbase.dll')):
            with patch.dict(report['sessions'][1]['runtimeImages'][1], change), self.assertRaises(AssertionError):
                verify(inputs, report)
        with patch.dict(report['runtimePrerequisite']['after'], vcInstalled=True), self.assertRaises(AssertionError):
            verify(inputs, report)
        report['sessions'][0]['runtimeImages'].pop()
        with self.assertRaises(ValueError):
            verify(inputs, report)
