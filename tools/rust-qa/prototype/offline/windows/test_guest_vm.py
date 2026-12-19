"""Exercise the closed-disk readback independently of a running VM."""
import copy
from contextlib import redirect_stderr
import hashlib
import io
from dataclasses import replace
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import guest_vm as vm
import guest_checkout


# Original Actions inputs verified. Private DVD and manifest are still unmeasured.
PENDING_COMPILER_MEDIA = {'07e3a7efc245916cccf2236985b6cb91d56fd93c'}
PENDING_MSI_MEDIA = {'07e3a7efc245916cccf2236985b6cb91d56fd93c'}


class ReadbackTests(unittest.TestCase):
    def make_files(self, root, wrong_sums=False, build=vm.HISTORICAL, compiler_units=None):
        source=root/'synthetic'
        source.mkdir()
        entries={}
        comparison={}
        for role,name in vm.PROGRAMS.items():
            image=source/(role+'.exe')
            image.write_bytes(('image-'+role).encode())
            digest=vm.SHA(image)
            entries[name]=digest
            comparison[role]={'expected':digest,'actual':digest,'identical':True}
            metadata=source/(role+'.json')
            receipt = {'revision':build.revision,'sha256':digest,'codegen':{'linkerSha256':'linker'}}
            if compiler_units and role in compiler_units:
                receipt.update(target=guest_checkout.TARGET, compilerUnits=compiler_units[role])
            metadata.write_text(json.dumps(receipt))
            entries[name[:-4]+'-compiler.json']=vm.SHA(metadata)
        target=source/'portable.zip'
        folder='immich-folder-watch-windows-x64/'
        with zipfile.ZipFile(target,'x') as out:
            for role,name in vm.PROGRAMS.items():
                out.write(source/(role+'.exe'),folder+name)
                out.write(source/(role+'.json'),folder+name[:-4]+'-compiler.json')
            sums=''.join(f'{entries[name]}  {name}\n' for name in sorted(entries))
            out.writestr(folder+'SHA256SUMS', 'other' if wrong_sums else sums)
        ref=root/'reference.json'
        ref.write_text(json.dumps({'revision':build.revision,'entries':entries}))
        for name in ('stdout.log','stderr.log'): (source/name).write_text('test')
        (source/'pe.json').write_text(json.dumps(comparison))
        (source/'sources.json').write_text(json.dumps({'revision':build.revision,'target':guest_checkout.TARGET}))
        (source/'smoke.json').write_text(json.dumps({'compilerJobs':1}))
        digest=vm.SHA(target)
        data={'revision':build.revision,'sourcesSha256':vm.SHA(source/'sources.json'),'programs':comparison,
              'compilerJobs':1,'cpu':'AMD64','package':{'actual':digest,'identical':True,'sameUncompressedMembers':True}}
        (source/'result.json').write_text(json.dumps(data))
        return source,ref,digest

    def exercise(self, root, source, ref, digest, build=vm.HISTORICAL, extra_files=()):
        (source/'BOUND.ID').write_text('test-token')
        files = vm.GUEST_FILES | ({'coff.zip'} if (source/'coff.zip').exists() else set())
        files.update(extra_files)
        if (source/'checkout.json').exists():
            files.add('checkout.json')
        report={'actor':{'username':'ifw-ui'},'exitCode':0,'files':{n:vm.SHA(source/n) for n in files}}
        (source/'guest.json').write_text(json.dumps(report))
        out=root/'out'
        out.mkdir()
        # The real verifier uses mtools after shutdown; supply directory-backed
        # transport here so corruption assertions exercise its byte comparison.
        def mcopy(command, **_):
            command[-1].write_bytes((source/command[-2].removeprefix('::')).read_bytes())
        with patch.object(vm.subprocess,'run',side_effect=mcopy):
            return vm.readback(root,out,report,'test-token',ref,replace(build,portable=digest))

    def test_hashes_the_three_returned_programs_and_external_records(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name)
            source,ref,digest=self.make_files(root)
            result=self.exercise(root,source,ref,digest)
            self.assertTrue(result['nativeZipByteIdentical'])
            self.assertEqual(len(result['rawNativeImages']),3)

    def test_rejects_replaced_pe_even_if_guest_report_matches_the_replacement(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name)
            source,ref,digest=self.make_files(root)
            (source/'worker.exe').write_bytes(b'replacement')
            with self.assertRaisesRegex(ValueError, 'program or compiler receipt differs: worker'):
                self.exercise(root,source,ref,digest)

    def test_rejects_different_checksum_file_in_the_returned_zip(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name)
            source,ref,digest=self.make_files(root,wrong_sums=True)
            with self.assertRaisesRegex(ValueError, 'contents of the returned native portable ZIP differ'):
                self.exercise(root,source,ref,digest)

    def write_indexes(self, source, worker_digest=None):
        with zipfile.ZipFile(source/'coff.zip','x') as indexes:
            for role in ('worker','desktop'):
                actual = vm.SHA(source/(role+'.exe'))
                index = dict(imageSha256=worker_digest if role == 'worker' and worker_digest else actual,
                             linkerSha256='linker', captureSha256='capture', orderedResponse=['a.obj'],
                             rawResponseLines=['a.obj'], capturedFileOrder=['a.obj'], files={'a.obj':{'sha256':'a'*64}})
                indexes.writestr(role+'/index.json',json.dumps(index))

    def test_returns_captured_indexes_from_current_guest(self):
        build = vm.BUILDS[vm.CURRENT_REV]
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            source, ref, digest = self.make_files(root, build=build)
            self.write_indexes(source)
            result = self.exercise(root, source, ref, digest, build)
            self.assertEqual(result['files']['coff.zip'], vm.SHA(root/'out/returned/coff.zip'))
            self.assertEqual(result['revision'], build.revision)
            self.assertEqual(vm.read(root/'out/coff-indexes.json')['worker']['inputs'], 1)

    def test_rejects_an_index_from_another_worker(self):
        build = vm.BUILDS[vm.CURRENT_REV]
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            source, ref, digest = self.make_files(root, build=build)
            self.write_indexes(source, worker_digest='different worker')
            with self.assertRaisesRegex(ValueError, 'Unbound guest COFF index: worker'):
                self.exercise(root, source, ref, digest, build)

    def test_candidate_rejects_another_source_kit_even_with_matching_guest_hashes(self):
        for revision in vm.CANDIDATE_MEDIA:
            pins = vm.CANDIDATES[revision]
            for value in (pins['sources'], '0'*64):
                with self.subTest(revision=revision, digest=value), tempfile.TemporaryDirectory() as name:
                    root = Path(name)
                    build = vm.BUILDS[revision]
                    source, ref, digest = self.make_files(root, build=build)
                    build = replace(build, reference=vm.SHA(ref))
                    self.write_indexes(source)
                    proof = dict(HostedCheckoutTests.proof(), revision=revision)
                    (source/'checkout.json').write_text(json.dumps(proof))
                    (source/'smoke.json').write_text(json.dumps(dict(compilerJobs=1, sourceKit=value)))
                    if value == pins['sources']:
                        result = self.exercise(root, source, ref, digest, build)
                        self.assertTrue(result['nativeZipByteIdentical'])
                    else:
                        with self.assertRaisesRegex(ValueError, 'Restored Windows inputs differ'):
                            self.exercise(root, source, ref, digest, build)

    def test_incomplete_build_keeps_returned_images(self):
        build = vm.BUILDS[vm.CURRENT_REV]
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            source, ref, digest = self.make_files(root, build=build)
            with self.assertRaisesRegex(RuntimeError, 'before it could return every artifact'):
                self.exercise(root, source, ref, digest, build)
            self.assertEqual(vm.SHA(root/'out/returned/worker.exe'), vm.SHA(source/'worker.exe'))


class MsiReadbackTests(unittest.TestCase):
    def test_revision_specific_msi_media_cannot_alias_another_archived_control(self):
        for field in ('dvd', 'manifest', 'portable', 'reference', 'installer'):
            with self.subTest(field=field):
                pins = [getattr(build, field) for build in vm.MSI_BUILDS.values()]
                for pin in pins:
                    self.assertRegex(pin, '^[0-9a-f]{64}$')
                self.assertEqual(len(pins), len(set(pins)))

    def test_exact_msi_revisions_and_default_are_separate_from_compiler_mode(self):
        opts = ['--windows-iso', 'win.iso', '--compiler-iso', 'media.iso', '--python', 'python.zip',
                '--output', 'unused', '--prepare-only']
        self.assertEqual(vm.arguments(opts + ['--msi-only']).msi_only, vm.MSI_BUILD.revision)
        helper = runpy.run_path(str(vm.HERE.parents[1] / 'msi/offline_msi.py'))
        self.assertTrue(PENDING_MSI_MEDIA.isdisjoint(vm.MSI_BUILDS))
        self.assertEqual(vm.MSI_BUILDS.keys() | PENDING_MSI_MEDIA, helper['CONTROLS'].keys())
        for revision in PENDING_MSI_MEDIA:
            self.assertEqual(helper['CONTROLS'][revision].portable, vm.CANDIDATES[revision]['portable'])
            with self.subTest(revision=revision), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                vm.arguments(opts + ['--msi-only', revision])
        self.assertEqual(vm.MSI_BUILD.revision, helper['ORIGINAL'].revision)
        for revision, build in vm.MSI_BUILDS.items():
            self.assertEqual(vm.arguments(opts + ['--msi-only', revision]).msi_only, revision)
            control = helper['CONTROLS'][revision]
            self.assertEqual((build.installer, build.reference, build.portable, build.bootstrap),
                             (control.installer, control.receipt, control.portable, helper['BOOTSTRAP']))
            # A future frozen driver can still include the independent DLL comparison.
            legacy = (helper['ORIGINAL'].revision, helper['UPDATE_1965'].revision)
            self.assertEqual(bool(build.message_tools), revision not in legacy)
            if build.message_tools:
                self.assertEqual(set(dict(build.message_tools)), {'mc.exe', 'rc.exe', 'rust-lld.exe'})
                for _, digest in build.message_tools:
                    self.assertRegex(digest, '^[0-9a-f]{64}$')
            self.assertIn(revision, build.reference_path.parts)
        for extra in ([vm.MSI_BUILD.revision[:8]], [vm.CURRENT_REV], ['--hosted-checkout'],
                      ['--revision', vm.CURRENT_REV]):
            with self.subTest(extra=extra), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                vm.arguments(opts + ['--msi-only', *extra])

    def test_only_the_packaging_seed_selects_the_msi_bootstrap(self):
        builds = (*vm.MSI_BUILDS.values(), *vm.BUILDS.values(), vm.HOSTED_DIAGNOSTIC)
        self.assertEqual(len(builds), len({b.dvd for b in builds}))
        self.assertEqual(len(builds), len({b.manifest for b in builds}))
        for build in builds:
            with self.subTest(media=build.dvd):
                script = vm.session_script('test-token', build)
                self.assertIn("$token = 'test-token'", script)
                self.assertIn(f"$pin = '{build.manifest}'", script)
                bootstrap = build.bootstrap if isinstance(build, vm.MsiBuild) else ''
                self.assertIn(f"$bootstrap = '{bootstrap}'", script)
                self.assertTrue(script.isascii())

    def exercise(self, *, build=vm.MSI_BUILD, changed=None, missing=None, extra=None, status=0,
                 message_changes=None, repetitions=1, **actor_changes):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            source = root/'synthetic'
            source.mkdir()
            (source/'BOUND.ID').write_text('test-token')
            for item in ('stdout.log', 'stderr.log', 'prototype.msi'):
                (source/item).write_text(item)
            digest = vm.SHA(source/'prototype.msi')
            ref = root/'original.json'
            facts = dict(revision=build.revision, architecture='x64', sha256=digest, repeatedSha256=digest,
                         archiveSha256=build.portable)
            if build.message_tools:
                facts['eventMessages'] = dict(sha256='d'*64, compilerSha256='c'*64)
                observation = dict(revision=build.revision, dllSha256='d'*64, originalReceiptSha256='c'*64,
                                   rebuiltReceiptSha256='e'*64, toolSha256=dict(build.message_tools),
                                   matchedExceptToolPaths=True)
                observation.update(message_changes or {})
                record = 'IFW-MSI-MESSAGE ' + json.dumps(observation) + '\r\n'
                (source/'stdout.log').write_bytes(('build\r\n' + record*repetitions + 'done\r\n').encode())
            ref.write_text(json.dumps(facts))
            build = replace(build, installer=digest, reference=vm.SHA(ref))
            shutil.copyfile(ref, source/'build.json')
            if changed:
                (source/changed).write_bytes(b'replacement')
            files = {f.name:vm.SHA(f) for f in source.iterdir() if f.name not in ('BOUND.ID', missing)}
            if extra:
                files[extra] = digest
            actor = dict(mode='msi-only', inputsSha256=build.manifest, username='ifw-ui')
            actor.update(actor_changes)
            report = dict(actor=actor, exitCode=status, files=files)
            (source/'guest.json').write_text(json.dumps(report))

            def mcopy(command, **_):
                shutil.copyfile(source/command[-2].removeprefix('::'), command[-1])

            with patch.object(vm.subprocess, 'run', side_effect=mcopy):
                return vm.readback(root, root, report, 'test-token', ref, build)

    def test_accepts_the_exact_msi_and_receipt_as_a_separate_result(self):
        for build in vm.MSI_BUILDS.values():
            result = self.exercise(build=build)
            self.assertEqual(result['revision'], build.revision)
            self.assertTrue(result['nativeMsiByteIdentical'])
            self.assertNotIn('nativeZipByteIdentical', result)
            self.assertEqual(result['nativeMsiSha256'], result['files']['prototype.msi'])
            self.assertEqual(result['buildReceiptSha256'], result['files']['build.json'])
            if build.message_tools:
                self.assertIs(result['eventMessages']['matchedExceptToolPaths'], True)
            else:
                self.assertNotIn('eventMessages', result)
            for other in vm.MSI_BUILDS.values():
                if build != other:
                    with self.assertRaisesRegex(ValueError, 'packaging session'):
                        self.exercise(build=build, inputsSha256=other.manifest)

    def test_new_msi_requires_one_bound_native_message_comparison(self):
        for build in vm.MSI_BUILDS.values():
            if not build.message_tools:
                continue
            for count in (0, 2):
                with self.subTest(count=count), self.assertRaisesRegex(ValueError, 'MSI message'):
                    self.exercise(build=build, repetitions=count)
            for key, value in (('revision', 'a'*40), ('dllSha256', 'a'*64), ('originalReceiptSha256', 'b'*64),
                               ('rebuiltReceiptSha256', 'invalid'), ('toolSha256', {}), ('extra', True),
                               ('matchedExceptToolPaths', False), ('matchedExceptToolPaths', 1)):
                with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'MSI message'):
                    self.exercise(build=build, message_changes={key: value})

    def test_rejects_replaced_results_even_if_disk_and_serial_hashes_agree(self):
        for item in ('prototype.msi', 'build.json'):
            with self.subTest(item=item), self.assertRaisesRegex(ValueError, 'differs from the original'):
                self.exercise(changed=item)

    def test_requires_matching_session_and_only_the_expected_files(self):
        for options in (dict(status=1), dict(status=False), dict(mode='compiler'), dict(inputsSha256=vm.INPUT_SHA)):
            with self.subTest(options=options), self.assertRaisesRegex(ValueError, 'packaging session'):
                self.exercise(**options)
        with self.assertRaisesRegex(RuntimeError, 'before it could return every artifact'):
            self.exercise(missing='build.json')
        with self.assertRaisesRegex(ValueError, 'Guest report differs'):
            self.exercise(extra='worker.exe')


class HostedCheckoutTests(unittest.TestCase):
    @staticmethod
    def proof():
        packages = {}
        for role, expected in guest_checkout.ROOTS.items():
            rows = {}
            for name, relative in expected.items():
                root = guest_checkout.HOSTED / relative
                rows[name] = dict(id='path+file:///' + root.as_posix() + '#' + name + '@0.0.0',
                                  manifest=str(root / 'Cargo.toml'))
            packages[role] = rows
        return dict(revision=vm.CURRENT_REV, checkout=str(guest_checkout.HOSTED), packages=packages,
                    mount=dict(disk=0, osPartition=3, checkoutPartition=4, letter='D', fileSystem='NTFS',
                               volumeLabel='IFWCHECKOUT', differentPhysicalVolumes=True),
                    volume=dict(label='IFWCHECKOUT', filesystem='NTFS', serial=123,
                                device=r'\Device\HarddiskVolume4'))

    def test_requires_physical_volume_and_all_original_local_package_ids(self):
        good = self.proof()
        guest_checkout.verify(good)
        self.assertEqual([len(good['packages'][r]) for r in ('worker', 'desktop')], [10, 7])
        invalid = [
            ('volume', 'device', r'\??\C:\aliased'),
            ('volume', 'filesystem', 'FAT'),
            ('mount', 'checkoutPartition', 3),
            ('mount', 'differentPhysicalVolumes', False),
        ]
        for group, field, value in invalid:
            row = copy.deepcopy(good)
            row[group][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                guest_checkout.verify(row)
        for role, name in [('worker','hyper-util'), ('desktop','egui'), ('desktop','safe-fs')]:
            row = copy.deepcopy(good)
            row['packages'][role][name]['id'] = row['packages'][role][name]['id'].replace('/D:/','/C:/')
            with self.subTest(role=role, name=name), self.assertRaises(ValueError):
                guest_checkout.verify(row)
            del row['packages'][role][name]
            with self.assertRaises(ValueError):
                guest_checkout.verify(row)

    def test_update_requires_its_own_checkout_even_when_paths_match(self):
        old = self.proof()
        build = vm.BUILDS[vm.UPDATE_REV]
        self.assertTrue(build.hosted_checkout)
        self.assertTrue(build.capture_coff)
        new = dict(old, revision=build.revision)
        guest_checkout.verify(new, build.revision)
        for proof, revision in [(old, build.revision), (new, vm.CURRENT_REV), (dict(new, revision=vm.REV), vm.REV)]:
            with self.subTest(revision=revision), self.assertRaises(ValueError):
                guest_checkout.verify(proof, revision)

    def test_pending_media_are_never_admitted_for_guest_preparation(self):
        opts = ['--windows-iso', 'win.iso', '--compiler-iso', 'media.iso', '--python', 'python.zip',
                '--output', 'unused', '--prepare-only']
        for revision in PENDING_COMPILER_MEDIA:
            guest_checkout.verify(dict(self.proof(), revision=revision), revision)
            with self.subTest(revision=revision), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                vm.arguments(opts + ['--revision', revision])

    def test_candidate_requires_its_own_disc_and_physical_checkout(self):
        self.assertTrue(PENDING_COMPILER_MEDIA.isdisjoint(vm.CANDIDATE_MEDIA))
        self.assertEqual(set(vm.CANDIDATE_MEDIA) | PENDING_COMPILER_MEDIA, set(vm.CANDIDATES))
        for revision in vm.CANDIDATE_MEDIA:
            pins = vm.CANDIDATES[revision]
            build = vm.BUILDS[revision]
            self.assertTrue(build.hosted_checkout and build.capture_coff)
            self.assertEqual(build.portable, pins['portable'])
            self.assertEqual(build.reference, pins['reference'])
            self.assertEqual(build.reference_path, build.base/build.isolated/'kit/reference/portable-package.json')
            good = dict(self.proof(), revision=revision)
            guest_checkout.verify(good, revision)
            for other in vm.BUILDS.values():
                if build == other:
                    continue
                self.assertNotEqual(build.dvd, other.dvd)
                self.assertNotEqual(build.manifest, other.manifest)
                with self.assertRaises(ValueError):
                    guest_checkout.verify(good, other.revision)

    def test_separate_partition_is_in_existing_empty_os_disk(self):
        with tempfile.TemporaryDirectory() as name:
            path = Path(name)
            vm.DESKTOP['answer'](path, True)
            answer = path/'Autounattend.xml'
            vm.partition_answer(answer)
            xml = vm.ET.parse(answer)
            item = lambda name: xml.find('.//{*}'+name)
            self.assertEqual([(p.findtext('{*}Order'),p.findtext('{*}Size'),p.findtext('{*}Extend'))
                              for p in item('CreatePartitions')],
                             [('1','260',None),('2','16',None),('3','32768',None),('4','8192',None),('5',None,'true')])
            self.assertEqual(item('InstallTo').findtext('{*}PartitionID'), '3')
            self.assertEqual(item('ModifyPartitions')[-2].findtext('{*}Label'), 'IFWCHECKOUT')
            self.assertEqual(item('ModifyPartitions')[-2].findtext('{*}Letter'), 'W')
            self.assertEqual(item('ModifyPartitions')[-1].findtext('{*}TypeID'), 'de94bba4-06d1-4d40-a16a-bfd50179d6ac')
            self.assertIsNone(item('ModifyPartitions')[-1].find('{*}Letter'))
            with self.assertRaises(ValueError):
                vm.partition_answer(answer)

    @unittest.skipUnless(sys.platform.startswith('linux'), 'The simulated volume test runs only on the Linux host')
    def test_bound_return_moves_only_its_own_volume_and_rechecks_afterward(self):
        pwsh = shutil.which('pwsh') or vm.HERE.parents[4]/'artifacts/rust/qa-powershell/7.7.0/pwsh'
        if not Path(pwsh).is_file():
            self.skipTest('PowerShell is optional for the local provisioning simulation')
        subprocess.run([pwsh, '-NoProfile', '-NonInteractive', '-File', vm.HERE/'test_checkout_layout.ps1'],
                       cwd=vm.HERE, check=True, timeout=25)

    def test_media_modes_keep_independent_pins(self):
        original = vm.BUILDS[vm.CURRENT_REV]
        diagnostic = vm.HOSTED_DIAGNOSTIC
        self.assertFalse(original.hosted_checkout)
        self.assertTrue(diagnostic.hosted_checkout)
        self.assertNotEqual(original.manifest, diagnostic.manifest)
        self.assertNotEqual(original.dvd, diagnostic.dvd)
        self.assertEqual(original.reference, diagnostic.reference)
        self.assertEqual(original.portable, diagnostic.portable)


if __name__=='__main__':
    unittest.main()
