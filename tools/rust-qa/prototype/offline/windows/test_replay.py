import hashlib
import io
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import tarfile
import unittest
import zipfile

from replay import GNULLVM, HOST, TARGET, check_kit, check_toolset, compare_cross, cross, digest, unpack


class WindowsSourceKitTests(unittest.TestCase):
    def test_e9113400_kit_retains_the_original_guide_and_replay_as_new_candidates_are_added(self):
        kit = runpy.run_path(str(Path(__file__).with_name('kit.py')))
        recipe = kit['RECIPE_COMMITS'][kit['CLEANUP_ACCESS']]
        for name, expected in {
                'README.md': '16d1af999cbc1fabec8fa6f366725f26b6e1b139b307cab5de312ea132698704',
                'replay.py': 'a48aae8a758134621205967e4a9aea53aebfccc343b44fb1392ad00f4e204e9c',
        }.items():
            path = (kit['HERE'] / name).relative_to(kit['ROOT']).as_posix()
            self.assertEqual(hashlib.sha256(kit['git_blob'](recipe, path)).hexdigest(), expected)

    def test_projected_vendor_trees_must_change_together_even_when_locks_match(self):
        kit = runpy.run_path(str(Path(__file__).with_name('kit.py')))
        reviews = kit['zbus_removal']
        inputs = dict(revision='a' * 40, locks={'rust/desktop/Cargo.lock': reviews.DESKTOP_LOCK,
                                               'tools/rust-qa/gui/Cargo.lock': reviews.GUI_LOCK})
        vendor = kit['vendor_tars']
        previous = kit['WORKER_VENDOR_TARS'][kit['CLEANUP_ACCESS']]
        self.assertEqual(vendor(inputs, reviews.GUI_RECEIPT, 'old'), (reviews.VENDOR_TAR, previous))
        projected = dict(inputs, projectedArchives={'fixture.crate': 'a' * 64})
        new = kit['PROJECTED_WORKER_MANIFEST']
        self.assertEqual(vendor(projected, reviews.PROJECTED_RECEIPT, new),
                         (reviews.PROJECTED_TAR, kit['PROJECTED_WORKER_TAR']))
        for record, desktop, worker in [
                (inputs, reviews.PROJECTED_RECEIPT, new),
                (projected, reviews.GUI_RECEIPT, new),
                (projected, reviews.PROJECTED_RECEIPT, 'old')]:
            with self.subTest(desktop=desktop, worker=worker), self.assertRaisesRegex(ValueError, 'Mixed'):
                vendor(record, desktop, worker)
        selection = kit['kit_fixtures']
        current = dict(inputs, projectedArchives=selection.REDUCED)
        self.assertEqual(vendor(current, selection.RECEIPT, new),
                         (selection.VENDOR, kit['PROJECTED_WORKER_TAR']))
        for record, receipt, worker in [(projected, selection.RECEIPT, new),
                                        (current, reviews.PROJECTED_RECEIPT, new),
                                        (current, selection.RECEIPT, 'old')]:
            with self.assertRaisesRegex(ValueError, 'Mixed fixture'):
                vendor(record, receipt, worker)
        historical = {name: 'old' for name in inputs['locks']}
        for revision, expected in kit['WORKER_VENDOR_TARS'].items():
            self.assertEqual(vendor(dict(locks=historical, revision=revision), 'old', 'old'),
                             (kit['DESKTOP_VENDOR_TAR'], expected))

    def test_worker_embeds_the_same_extension_list_with_both_checkout_policies(self):
        project = Path(__file__).resolve().parents[5]
        name = 'rust/apps/immich-folder-watch/src/worker/default-extensions.txt'
        original = (project / name).read_bytes()
        self.assertIn(b'\n', original)
        self.assertNotIn(b'\r', original)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / name).parent.mkdir(parents=True)
            (root / name).write_bytes(original)
            (root / '.gitattributes').write_bytes((project / '.gitattributes').read_bytes())
            env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
            env.update(GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull, GIT_ATTR_NOSYSTEM='1')

            def git(*args):
                subprocess.run(['git', '-c', 'core.attributesFile=' + os.devnull, *args],
                               cwd=root, check=True, capture_output=True, env=env)

            git('init', '--quiet', '--template=')
            git('-c', 'core.autocrlf=false', 'add', '--', '.gitattributes', name)
            for mode in ('false', 'true'):
                with self.subTest(autocrlf=mode):
                    git('-c', 'core.autocrlf=' + mode, 'checkout-index', '--prefix=' + mode + '/', '--', name)
                    self.assertEqual((root / mode / name).read_bytes(), original)

    def test_altered_package_receipt_cannot_enter_the_new_kit(self):
        kit = runpy.run_path(str(Path(__file__).with_name('kit.py')))
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / 'different.json'
            source.write_text(json.dumps({'revision': kit['REPRODUCIBLE']}))
            destination = root / 'embedded.json'
            for revision in kit['PACKAGE_RECEIPTS']:
                with self.subTest(revision=revision), self.assertRaisesRegex(ValueError, 'receipt differs'):
                    kit['package_record'](source, destination, revision)
                self.assertFalse(destination.exists())

    def test_portable_package_receipt_checks_the_notice_archive_spdx_and_all_three_images(self):
        kit = runpy.run_path(str(Path(__file__).with_name('kit.py')))
        images = {name: hashlib.sha256(name.encode()).hexdigest() for name in kit['PROGRAMS'].values()}
        packages = [{'name': name, 'checksums': [{'algorithm': 'SHA256', 'checksumValue': value}]}
                    for name, value in images.items()]
        spdx = json.dumps({'packages': packages}).encode()
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'third-party-notices.zip'
            with zipfile.ZipFile(path, 'w') as notes:
                notes.writestr('portable.spdx.json', spdx)
            record = {'entries': {**images, path.name: digest(path)},
                      'inventory': {'sha256': hashlib.sha256(spdx).hexdigest(), 'boundPrograms': images.copy()}}
            verify = kit['verify_inventory']
            verify(path, record)
            for section, key, message in [('entries', path.name, 'notices differ'),
                                          ('inventory', 'sha256', 'SPDX differs'),
                                          ('entries', kit['PROGRAMS']['starter'], 'three packaged executables')]:
                changed = {**record, section: {**record[section], key: '0' * 64}}
                with self.subTest(key=key), self.assertRaisesRegex(ValueError, message):
                    verify(path, changed)

    def test_current_vm_receipt_requires_two_matching_assemblies_and_valid_entries(self):
        kit = runpy.run_path(str(Path(__file__).with_name('kit.py')))
        revision = 'a' * 40
        programs = kit['PROGRAMS'].values()
        entries = {name: name.encode() for name in programs}
        entries.update({name[:-4] + '-compiler.json': b'{}' for name in programs})
        entries.update({'LICENSE': b'test', 'README.md': b'test', 'REVISION.txt': (revision + '\n').encode()})
        spdx = {'packages': [{'name': name, 'checksums': [{'algorithm': 'SHA256',
                 'checksumValue': hashlib.sha256(entries[name]).hexdigest()}]} for name in programs]}
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            notices = root / 'third-party-notices.zip'
            with zipfile.ZipFile(notices, 'w') as archive:
                archive.writestr('portable.spdx.json', json.dumps(spdx))
            entries[notices.name] = notices.read_bytes()
            sums = ''.join(f'{hashlib.sha256(data).hexdigest()}  {name}\n' for name, data in entries.items())
            package, repeat = root / 'first.zip', root / 'repeat.zip'

            def assemble():
                with zipfile.ZipFile(package, 'w') as archive:
                    prefix = 'immich-folder-watch-windows-x64/'
                    for name, data in entries.items():
                        archive.writestr(prefix + name, data)
                    archive.writestr(prefix + 'SHA256SUMS', sums)
                repeat.write_bytes(package.read_bytes())
                return dict(package=digest(package), desktop='a'*64, worker='b'*64)

            archives = assemble()
            receipt = kit['candidate_receipt']
            result = receipt(package, repeat, revision, archives, root)
            self.assertEqual(result['repeatSha256'], digest(package))
            with self.assertRaisesRegex(ValueError, 'separate'):
                receipt(package, package, revision, archives, root)
            repeat.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'matching'):
                receipt(package, repeat, revision, archives, root)
            entries['README.md'] = b'changed'
            with self.assertRaisesRegex(ValueError, 'digest differs'):
                receipt(package, repeat, revision, assemble(), root)

    def test_selected_package_refuses_a_compiler_archive_from_another_revision(self):
        kit = runpy.run_path(str(Path(__file__).with_name('kit.py')))
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            package = root / 'selected.zip'
            package.write_bytes(b'qualified package')
            desktop, worker, previous = (root / f'{name}.zip' for name in ('desktop', 'worker', 'previous'))
            for archive in (desktop, worker, previous):
                archive.write_bytes(archive.name.encode())
            kit['ARCHIVES']['fixture'] = {
                'package': digest(package), 'desktop': digest(desktop), 'worker': digest(worker),
            }
            for name, gui, core in [('desktop', previous, worker), ('worker', desktop, previous)]:
                with self.subTest(name=name), self.assertRaisesRegex(ValueError, f'{name} archive differs'):
                    kit['reference'](root / 'reference', package, gui, core)
                self.assertFalse((root / 'reference').exists())

    def test_replay_checks_rust_lld_sdk_libraries_and_toolset_against_native_receipt(self):
        with tempfile.TemporaryDirectory() as temp:
            libs = Path(temp)
            lib = libs / 'kernel32.lib'
            lib.write_bytes(b'OS import library')
            observed = dict(linker='rust-lld.exe', linkerSha256='a' * 64, rustc=['rustc 1.100.0'],
                            windowsSdk='10.0.26100.0', vcToolsVersion='14.52.37025')
            reference = dict(codegen={**observed, 'coffTimestamp': 0, 'debugDirectoryBytes': 0},
                             linkerSha256=observed['linkerSha256'], rustc=observed['rustc'],
                             windowsSdk=observed['windowsSdk'], sdkImportLibrarySha256={lib.name: digest(lib)})
            check_toolset(reference, observed, libs)
            for key, value in [('linkerSha256', 'e' * 64), ('vcToolsVersion', '14.52.36815')]:
                with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'differs'):
                    check_toolset(reference, {**observed, key: value}, libs)
            lib.write_bytes(b'changed library')
            with self.assertRaisesRegex(ValueError, 'import libraries differ'):
                check_toolset(reference, observed, libs)

    def test_different_native_archive_is_refused_before_any_source_kit_is_written(self):
        create = runpy.run_path(str(Path(__file__).with_name('kit.py')))['create']
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            unrelated = root / 'different.zip'
            unrelated.write_bytes(b'different native compiler artifact')
            output = root / 'sources.tar'
            with self.assertRaisesRegex(ValueError, 'package archive differs'):
                create(output, unrelated, unrelated, unrelated)
            self.assertFalse(output.exists())

    def test_changed_omitted_and_extra_inputs_are_refused(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / 'original.crate'
            source.write_bytes(b'original')
            (root / 'kit.json').write_text(json.dumps({
                'target': TARGET, 'files': {source.name: hashlib.sha256(source.read_bytes()).hexdigest()}
            }))
            self.assertEqual(check_kit(root)['target'], TARGET)
            source.write_bytes(b'edited')
            with self.assertRaisesRegex(ValueError, 'differs'):
                check_kit(root)
            source.unlink()
            with self.assertRaisesRegex(ValueError, 'Missing'):
                check_kit(root)
            source.write_bytes(b'original')
            (root / 'unexpected.crate').touch()
            with self.assertRaisesRegex(ValueError, 'differs'):
                check_kit(root)

    def test_mixed_kit_requires_two_cross_compiled_images_the_native_starter_and_host_projection(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            records = root / 'reference'
            records.mkdir()
            revision = 'a' * 40
            recipe = dict(target=GNULLVM, starterTarget=TARGET, revision=revision)
            original = {role: dict(target=target, revision=revision) for role, target in [
                ('desktop', GNULLVM), ('worker', GNULLVM), ('starter', TARGET), ('worker-sources', HOST)]}

            def restore(manifest, rows):
                for name, row in rows.items():
                    (records / (name + '.json')).write_text(json.dumps(row))
                files = {'reference/' + path.name: digest(path) for path in records.iterdir()}
                (root / 'kit.json').write_text(json.dumps(dict(manifest, files=files)))
                return check_kit(root)

            self.assertEqual(restore(recipe, original)['target'], GNULLVM)
            for role, override in [('starter', dict(target=GNULLVM)), ('desktop', dict(target=TARGET)),
                                   ('worker', dict(target=TARGET)), ('worker', dict(revision='b' * 40)),
                                   ('worker-sources', dict(target=GNULLVM))]:
                with self.subTest(role=role, override=override), self.assertRaises(ValueError):
                    restore(recipe, {**original, role: {**original[role], **override}})
            for manifest in [dict(recipe, starterTarget=GNULLVM), dict(target=TARGET, revision=revision)]:
                with self.subTest(manifest=manifest), self.assertRaises(ValueError):
                    restore(manifest, original)
            with self.assertRaisesRegex(ValueError, 'Linux x64'):
                cross(root, root, dict(target=TARGET), root)

    def test_cross_build_accepts_path_dependent_rust_digests_but_checks_the_link_and_full_images(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            def prepare(program, filename, image, key):
                output = root / ('prototype-' + program)
                output.mkdir()
                executable = output / image
                executable.write_bytes(program.encode())
                sha = digest(executable)
                link = dict(replaySha256=sha, inputs={'libring.rlib': sha, 'libmsvcrt.a': sha, 'crt2.o': sha},
                            objects=[dict(library='libring.rlib', object='native.o', objectSha256=sha, mappedBytes=20),
                                     dict(library=None, object='crt2.o', objectSha256=sha, mappedBytes=22)],
                            imports={'kernel32.dll': ['ExitProcess']})
                row = dict(target=GNULLVM, compilerUnits=[program], gnullvm=link, **{key: sha})
                (root / (program + '.json')).write_text(json.dumps(row))
                current = output / filename
                current.write_text(json.dumps(row))
                return row, current, executable

            prepare('desktop', 'compiler.json', 'immich-folder-watch.exe', 'executableSha256')
            row, current, executable = prepare('worker', 'build.json', 'immich-folder-watch-worker.exe', 'sha256')
            link = row['gnullvm']
            link['inputs']['libring.rlib'] = '1' * 64
            link['objects'][0]['objectSha256'] = '2' * 64
            link['objects'].reverse()
            current.write_text(json.dumps(row))
            comparison = compare_cross(root, root)
            self.assertTrue(comparison['desktop']['identicalReceipt'])
            self.assertFalse(comparison['worker']['identicalReceipt'])
            self.assertTrue(comparison['worker']['identical'])
            for item, field, changed in [(row, 'compilerUnits', []), (link, 'replaySha256', '3' * 64),
                                         (link['objects'][0], 'mappedBytes', 21), (link, 'imports', {}),
                                         (link['objects'][0], 'objectSha256', '5' * 64),
                                         (link['inputs'], 'libmsvcrt.a', '4' * 64)]:
                previous, item[field] = item[field], changed
                current.write_text(json.dumps(row))
                with self.subTest(field=field), self.assertRaisesRegex(ValueError, 'worker'):
                    compare_cross(root, root)
                item[field] = previous
            current.write_text(json.dumps(row))
            executable.write_bytes(b'different')
            with self.assertRaisesRegex(ValueError, 'worker differs'):
                compare_cross(root, root)

    def test_vendor_extract_rejects_links_and_parent_paths(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for i, (name, kind) in enumerate([('crate/link', tarfile.SYMTYPE), ('../outside', tarfile.REGTYPE)]):
                with self.subTest(name=name):
                    archive = root / f'{i}.tar'
                    with tarfile.open(archive, 'w:') as tar:
                        entry = tarfile.TarInfo(name)
                        entry.type = kind
                        entry.linkname = 'target' if kind == tarfile.SYMTYPE else ''
                        tar.addfile(entry, io.BytesIO())
                    with self.assertRaises((ValueError, tarfile.FilterError)):
                        unpack(archive, root / f'tree{i}')
                    self.assertFalse((root / 'outside').exists())
