"""Exercise the closed-disk readback independently of a running VM."""
import hashlib
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import guest_vm as vm


class ReadbackTests(unittest.TestCase):
    def make_files(self, root, wrong_sums=False, build=vm.HISTORICAL):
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
            metadata.write_text(json.dumps({'revision':build.revision,'sha256':digest,'codegen':{'linkerSha256':'linker'}}))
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
        ref.write_text(json.dumps({'entries':entries}))
        for name in ('stdout.log','stderr.log'): (source/name).write_text('test')
        (source/'pe.json').write_text(json.dumps(comparison))
        (source/'sources.json').write_text(json.dumps({'revision':build.revision}))
        (source/'smoke.json').write_text(json.dumps({'compilerJobs':1}))
        digest=vm.SHA(target)
        data={'revision':build.revision,'sourcesSha256':vm.SHA(source/'sources.json'),'programs':comparison,
              'compilerJobs':1,'cpu':'AMD64','package':{'actual':digest,'identical':True,'sameUncompressedMembers':True}}
        (source/'result.json').write_text(json.dumps(data))
        return source,ref,digest

    def exercise(self, root, source, ref, digest, build=vm.HISTORICAL):
        (source/'BOUND.ID').write_text('test-token')
        files = vm.GUEST_FILES | ({'coff.zip'} if (source/'coff.zip').exists() else set())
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
                             rawResponseLines=['a.obj'], capturedFileOrder=['a.obj'], files={'a.obj':{}})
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

    def test_incomplete_build_keeps_returned_images(self):
        build = vm.BUILDS[vm.CURRENT_REV]
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            source, ref, digest = self.make_files(root, build=build)
            with self.assertRaisesRegex(RuntimeError, 'before it could return every artifact'):
                self.exercise(root, source, ref, digest, build)
            self.assertEqual(vm.SHA(root/'out/returned/worker.exe'), vm.SHA(source/'worker.exe'))


if __name__=='__main__':
    unittest.main()
