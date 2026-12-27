import hashlib
import io
import json
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest

from native_link import PROGRAMS, original
from rebuild import ARCHIVE, TARGET, digest
from native_link_map import (OUTPUTS, analyze, archive_member, extraction_records, hash_members,
                             index_hosted, member_names, retained_sections, target_rlibs)


class LinkEvidenceTests(unittest.TestCase):
    def test_target_archives_distinguish_absent_unused_discarded_and_retained_members(self):
        prefix = 'build/' + TARGET + '/release/deps/'
        package = 'registry+https://github.com/rust-lang/crates.io-index#zbus-lockstep@0.5.2'
        names = [prefix + f'libdemo-{n}.rlib' for n in range(4)]
        artifacts = {name: package for name in names}
        artifacts[names[0]] = 'path+file:///private/project#demo@1.2.3'
        artifacts['build/release/deps/libhost.rlib'] = package
        artifacts[prefix + 'libdemo.rmeta'] = package
        entries = {name: dict(kind='cargo-artifact', packageId=package, sha256='a'*64,
                              archiveMemberCount=3, extracted={}) for name in names[1:]}
        entries[names[2]]['extracted']['discarded'] = dict(retained={})
        entries[names[3]]['extracted'] = {
            'code': dict(retained=dict(sections=2, textSections=1, textBytes=6)),
            'data': dict(retained=dict(sections=1))}
        rows = target_rlibs(artifacts, entries, Path('/build'))
        self.assertEqual(len(rows), 4)
        self.assertNotIn('private', json.dumps(rows))
        self.assertNotIn('extracted', rows[0])
        self.assertFalse(rows[0]['linkerInput'])
        self.assertEqual(rows[1]['registryPackage'], 'zbus-lockstep@0.5.2')
        self.assertEqual([(r['extracted'], r['retained'], r['sections'], r['textBytes']) for r in rows[1:]],
                         [(0, 0, 0, 0), (1, 0, 0, 0), (2, 2, 3, 6)])
        del entries[names[1]]['extracted']
        with self.assertRaisesRegex(ValueError, 'Missing Cargo archive statistics'):
            target_rlibs(artifacts, entries, Path('/build'))

    def test_receipt_and_program_bytes_are_checked_inside_the_selected_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            kit, build = root / 'kit', root / 'build'
            package = build / 'linux-x64'
            kit.mkdir()
            package.mkdir(parents=True)
            revision = 'test'
            (package / 'compiler.json').write_text(json.dumps({'revision': revision}))
            for _, name in PROGRAMS.values():
                (package / name).write_bytes(name.encode())
            hashes = {}
            with tarfile.open(package / ARCHIVE, 'w:gz') as archive:
                for file in sorted(package.iterdir()):
                    if file.name == ARCHIVE:
                        continue
                    hashes[file.name] = digest(file)
                    archive.add(file, arcname=ARCHIVE.removesuffix('.tar.gz') + '/' + file.name)
            sha = digest(package / ARCHIVE)
            verified = dict(revision=revision, changedMembers=[], archiveSha256=sha)
            manifest = dict(revision=revision, linuxArchiveSha256=sha, target=TARGET, packageMembers=hashes)
            (build / 'result.json').write_text(json.dumps(verified))
            (kit / 'kit.json').write_text(json.dumps(manifest))
            self.assertEqual(original(build, kit, sha)[0], manifest)
            name = PROGRAMS['worker'][1]
            (package / name).write_bytes(b'another ELF')
            hashes[name] = digest(package / name)
            (kit / 'kit.json').write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError, 'Different portable program'):
                original(build, kit, sha)

    def test_map_counts_retained_input_sections_and_text_bytes(self):
        rows = ['VMA LMA Size Align Out In Symbol',
                '10 10 5 1 .text',
                '10 10 5 1         a.rlib(start.o):(.text.foo)',
                '10 10 5 1                 foo',
                '15 15 1 1 .data',
                '15 15 1 1         a.rlib(start.o):(.data.store)',
                '16 16 1 1         <internal>:(.data)']
        values = retained_sections(iter(rows))
        self.assertEqual(values['a.rlib(start.o)'], dict(sections=2, textSections=1, textBytes=5))
        self.assertEqual(values['<internal>'], dict(sections=1))
        with self.assertRaises(ValueError):
            retained_sections(iter([rows[0], '10 10 5 1         a.rlib(start.o):(.text.foo)']))

    def test_extractions_include_unused_archives_and_require_consistent_stats(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'why-extract.tsv').write_text('reference\textracted\tsymbol\nmain.o\t/usr/lib/x.a(foo.o)\tfoo\n')
            stats = root / 'archive-stats.tsv'
            stats.write_text('members\textracted\tarchive\n2\t1\tusr/lib/x.a\n0\t0\tunused.a\n0\t0\tunused.a\n')
            sizes, selected = extraction_records(root)
            self.assertEqual(sizes, {'usr/lib/x.a': 2, 'unused.a': 0})
            self.assertEqual(selected, {'usr/lib/x.a': {'foo.o'}, 'unused.a': set()})
            stats.write_text('members\textracted\tarchive\n2\t0\tusr/lib/x.a\n')
            with self.assertRaises(ValueError):
                extraction_records(root)
        with self.assertRaises(ValueError):
            archive_member('standalone.o')

    def test_hash_exact_archive_member_and_reject_duplicate_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / 'member.o').write_bytes(b'actual archive input')
            archive = path / 'test.a'
            subprocess.run(['ar', 'rc', archive, 'member.o'], cwd=path, check=True)
            selected = {'member.o'}
            expected = hashlib.sha256(b'actual archive input').hexdigest()
            self.assertEqual(hash_members(archive, member_names(archive), selected), {'member.o': expected})
            subprocess.run(['ar', 'q', archive, 'member.o'], cwd=path, check=True)
            with self.assertRaises(ValueError):
                hash_members(archive, member_names(archive), selected)


class HostedLinkTests(unittest.TestCase):
    """Tiny synthetic Cargo captures, with a real self-contained ar and one selected member."""

    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        work = self.home/'home/runner/work/project/artifacts/rust'
        self.targets, self.toolchain = work/'prototype-release-target', work/'toolchain'
        self.package, self.evidence = self.home/'portable', self.home/'capture'
        self.linker = self.toolchain/'lib/rustlib'/TARGET/'bin/rust-lld'
        self.linker.parent.mkdir(parents=True)
        self.linker.write_bytes(b'synthetic linker')
        self.package.mkdir()
        self.evidence.mkdir()
        self.rows, self.native, self.rlibs = {}, {}, {}
        self.result = dict(target=TARGET, revision='a'*40, programs={})
        for role, (_, program) in PROGRAMS.items():
            self.result['programs'][program] = self.make_capture(role)
        compiler = dict(target=TARGET, revision=self.result['revision'],
                        executables={name: dict(sha256=proof['shippedSha256'])
                                     for name, proof in self.result['programs'].items()})
        receipt = self.package/'compiler.json'
        receipt.write_text(json.dumps(compiler))
        with tarfile.open(self.package/ARCHIVE, 'w:gz') as archive:
            for name in ['compiler.json', *self.result['programs']]:
                archive.add(self.package/name, arcname=ARCHIVE.removesuffix('.tar.gz')+'/'+name)
        self.result.update(archiveSha256=digest(self.package/ARCHIVE), compilerReceiptSha256=digest(receipt))

    def make_capture(self, role, hosted=True):
        package, name = PROGRAMS[role]
        folder = self.evidence/name
        folder.mkdir(exist_ok=True)
        actual = self.targets/role
        target = actual if hosted else Path('/build')
        rust = self.toolchain if hosted else Path('/toolchain')
        release = Path(TARGET)/'release'
        out = release/'build/demo/1234/out'
        (actual/out).mkdir(parents=True, exist_ok=True)
        image = actual/release/name
        image.write_bytes(b'pre-strip '+name.encode())
        (self.package/name).write_bytes(b'shipped '+name.encode())
        member = actual/out/'native.o'
        member.write_bytes(b'linked native bytes')
        native = self.native[role] = actual/out/'libdemo.a'
        subprocess.run(['ar', 'rc', native, member], check=True)
        rlib = out/'libdemo.rlib'
        self.rlibs[role] = actual/rlib
        (actual/rlib).write_bytes(native.read_bytes())
        lib = str(target/rlib)
        exe = str(target/release/name)
        self.rows[role] = [
            dict(reason='build-script-executed', package_id='demo', linked_libs=['static=demo'],
                 out_dir=str(target/out), linked_paths=['native='+str(target/out)]),
            dict(reason='compiler-artifact', package_id='demo', filenames=[lib]),
            dict(reason='compiler-artifact', package_id=package, filenames=[exe], executable=exe,
                 target=dict(name=name, kind=['bin'])),
            dict(reason='build-finished', success=True)]
        (folder/'cargo.jsonl').write_text(''.join(json.dumps(row)+'\n' for row in self.rows[role]))
        (folder/'archive-stats.tsv').write_text(f'members\textracted\tarchive\n1\t1\t{lib}\n')
        (folder/'why-extract.tsv').write_text(f'reference\textracted\tsymbol\nmain.o\t{lib}(native.o)\tfoo\n')
        obj = str(target/release/'build'/package/'abcd/out/main.rcgu.o')
        (folder/'link.map').write_text('VMA LMA Size Align Out In Symbol\n10 10 5 1 .text\n'
                                       f'10 10 5 1         {lib}(native.o):(.text.foo)\n'
                                       f'15 15 1 1         {obj}:(.text.bar)\n')
        controls = {'response.txt': b'arguments', 'version.txt': b'LLD'}
        for control, data in controls.items():
            (folder/control).write_bytes(data)
        sysroot = str(rust/'lib/rustlib'/TARGET/'lib/stdlib.o')
        with tarfile.open(folder/'final-link.tar', 'w') as archive:
            for key, data in {**controls, obj: b'root', lib: native.read_bytes(), sysroot: b'std'}.items():
                item = tarfile.TarInfo('final-link/'+key.lstrip('/'))
                item.size = len(data)
                archive.addfile(item, io.BytesIO(data))
        return dict(outputs={key: digest(folder/key) for key in OUTPUTS},
                    preStripSha256=digest(image), shippedSha256=digest(self.package/name),
                    linkerSha256=digest(self.linker))

    def index(self):
        (self.evidence/'result.json').write_text(json.dumps(self.result))
        return index_hosted(self.evidence, self.targets, self.toolchain, self.package)

    def test_both_hosted_indices_bind_member_bytes_and_role_relative_providers(self):
        summary = self.index()
        self.assertEqual(summary, json.loads((self.evidence/'object-index.json').read_bytes()))
        self.assertEqual(summary['captureSha256'], digest(self.evidence/'result.json'))
        for role, (_, name) in PROGRAMS.items():
            index = self.evidence/name/'object-index.json'
            row = summary['programs'][name]
            self.assertEqual(row['objectIndexSha256'], digest(index))
            self.assertEqual(row['objectTextSections'], 2)
            info = json.loads(index.read_bytes())
            provider, = info['nativeBuildScripts']
            self.assertEqual(provider['path'], self.native[role].relative_to(self.targets/role).as_posix())
            linked = info['inputs'][str(self.rlibs[role]).lstrip('/')]
            rlib, = row['targetRlibs']
            self.assertEqual(rlib['sha256'], linked['sha256'])
            self.assertEqual((rlib['extracted'], rlib['retained'], rlib['textSections']), (1, 1, 1))
            self.assertEqual(linked['extracted'], provider['matchedExtractions'])
            self.assertEqual(linked['extracted']['native.o']['sha256'], digest(self.native[role].with_name('native.o')))

    def test_build_mount_remains_supported(self):
        proof = self.make_capture('worker', hosted=False)
        name = PROGRAMS['worker'][1]
        index = analyze(self.evidence/name, self.targets/'worker', name, 'worker', proof)
        self.assertIn(f'build/{TARGET}/release/build/demo/1234/out/libdemo.rlib', index['inputs'])
        self.assertEqual(index['nativeBuildScripts'][0]['path'], f'{TARGET}/release/build/demo/1234/out/libdemo.a')

    def test_cargo_cannot_supply_a_different_root_or_escape_the_selected_target(self):
        name = PROGRAMS['worker'][1]
        log = self.evidence/name/'cargo.jsonl'
        script, lib, exe, end = self.rows['worker']
        for path in [str(self.targets/'desktop'/TARGET/'release/build/demo/1234/out'),
                     str(self.targets/'worker'/TARGET/'release/build/../../outside/out'), '/build/out',
                     str(self.targets/'worker-suffix'/TARGET/'release/build/demo/1234/out')]:
            with self.subTest(path=path), self.assertRaises(ValueError):
                bad = dict(script, out_dir=path, linked_paths=['native='+path])
                log.write_text('\n'.join(map(json.dumps, [bad, lib, exe, end])))
                self.result['programs'][name]['outputs']['cargo.jsonl'] = digest(log)
                self.index()

    def test_symlink_and_thin_archive_cannot_load_external_member_bytes(self):
        path = self.native['worker']
        saved = self.home/'outside'
        path.rename(saved)
        path.symlink_to(saved)
        with self.assertRaisesRegex(ValueError, 'symlink'):
            self.index()
        path.unlink()
        path.write_bytes(b'!<thin>\n')
        with self.assertRaisesRegex(ValueError, 'self-contained archive'):
            self.index()
        path.unlink()
        saved.rename(path)
        path.parent.rename(self.home/'external-directory')
        path.parent.symlink_to(self.home/'external-directory')
        with self.assertRaisesRegex(ValueError, 'symlink'):
            self.index()

    def test_modified_evidence_or_prestrip_image_is_rejected(self):
        name = PROGRAMS['worker'][1]
        self.result['programs'][name]['outputs']['../../unrelated'] = '0'*64
        with self.assertRaisesRegex(ValueError, 'unexpected link evidence'):
            self.index()
        del self.result['programs'][name]['outputs']['../../unrelated']
        (self.targets/'worker'/TARGET/'release'/name).write_bytes(b'other image')
        with self.assertRaisesRegex(ValueError, 'pre-strip executable'):
            self.index()

    def test_external_package_files_cannot_replace_the_archived_compiler_receipt(self):
        receipt = self.package/'compiler.json'
        receipt.write_bytes(receipt.read_bytes() + b'\n')
        self.result['compilerReceiptSha256'] = digest(receipt)
        with self.assertRaisesRegex(ValueError, 'inside the package'):
            self.index()

    def test_changed_linker_fails_before_publication(self):
        self.linker.write_bytes(b'different linker')
        with self.assertRaisesRegex(ValueError, 'Unexpected linker'):
            self.index()
        self.assertFalse((self.evidence/'object-index.json').exists())

    def test_modified_local_rlib_and_different_native_member_are_rejected(self):
        rlib = self.rlibs['worker']
        rlib.write_bytes(b'replacement')
        with self.assertRaisesRegex(ValueError, 'Different Cargo artifact'):
            self.index()
        native = self.native['worker']
        rlib.write_bytes(native.read_bytes())
        member = native.with_name('native.o')
        member.write_bytes(b'not the linked bytes')
        subprocess.run(['ar', 'rc', native, member], check=True)
        with self.assertRaisesRegex(ValueError, 'Different native build-script object'):
            self.index()


if __name__ == '__main__':
    unittest.main()
