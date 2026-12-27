"""Cross-check small inert build records in real ZIP, TAR and Git formats."""
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import candidate_packs as audit
import candidate_project as project
import candidate_receipt as receipt


class CandidatePacks(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.git = self.home / 'repo'
        subprocess.run(['git', 'init', '-q', '--template=', self.git], check=True)
        for path in ('LICENSE', project.GUIDE, '.github/workflows/rust-candidate-windows.yaml'):
            dest = self.git / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text('name: windows-project-sources-' if path.endswith('yaml') else path)
        self.linux_workflow = self.git / '.github/workflows/rust-candidate-linux.yaml'
        pin = project.digest(self.originals())
        self.linux_workflow.write_text(f'    if kit.digest(out / "originals.tar") != "{pin}":\n')
        subprocess.run(['git', 'add', '.'], cwd=self.git, check=True)
        subprocess.run(['git', '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid',
                        '-c', 'commit.gpgsign=false', 'commit', '-qm', 'candidate'], cwd=self.git, check=True)
        for module in (project.kit, project.input_set, receipt):
            self.enterContext(patch.object(module, 'ROOT', self.git))
        self.revision = project.head()
        self.assertEqual(len(receipt.expected_names(self.revision)), 23)
        stage = self.home / 'stage'
        stage.mkdir()
        project.kit.git_objects(stage, self.revision)
        self.pack = (stage / 'project.pack').read_bytes()
        (stage / 'REVISION.txt').write_text(self.revision + '\n')
        (stage / 'LICENSE').write_text('LICENSE')
        (stage / 'README.md').write_text(project.GUIDE)
        (stage / 'inputs.json').write_bytes(b'{}')
        self.enterContext(patch.object(project, 'PLAN', project.digest(b'{}')))
        (stage / 'SHA256SUMS').write_bytes(project.sums(stage))
        self.records = {}
        self.write(receipt.PROJECT, {f.name: f.read_bytes() for f in stage.iterdir()})
        self.windows(1)
        self.linux('x86_64')
        self.linux('aarch64-experimental')

    def write(self, kind, contents):
        path = self.home / f'{kind}-{self.revision}.zip'
        with ZipFile(path, 'w') as archive:
            for name, value in contents.items():
                archive.writestr(name, value)
        self.records[kind] = dict(archive=path.name, run=1, id=len(self.records) + 1,
                                  sha256=project.digest(path.read_bytes()), bytes=path.stat().st_size)

    @staticmethod
    def add(archive, name, data):
        entry = tarfile.TarInfo(name)
        entry.size = len(data)
        archive.addfile(entry, io.BytesIO(data))

    def windows(self, copies):
        output = io.BytesIO()
        with tarfile.open(fileobj=output, mode='w') as archive:
            self.add(archive, 'inputs/artifacts/windows/example.crate', b'input')
            for _ in range(copies):
                self.add(archive, 'project.pack', self.pack)
        self.write('windows-x64-sources', {'windows-x64-sources.tar': output.getvalue()})

    @staticmethod
    def originals(dependency=b'input', folder='cache', mtime=0):
        output = io.BytesIO()
        with tarfile.open(fileobj=output, mode='w') as archive:
            entry = tarfile.TarInfo(f'artifacts/{folder}/example.crate')
            entry.size = len(dependency)
            entry.mtime = mtime
            archive.addfile(entry, io.BytesIO(dependency))
        return output.getvalue()

    def linux(self, arch, *, different=False, wrong_revision=False, bad_notebook=False,
              dependency=b'input', folder='cache', mtime=0):
        experimental = arch != 'x86_64'
        label = 'arm64' if experimental else 'x64'
        portable = f'immich-folder-watch-linux-{label}.tar.gz'
        bundle = 'immich-folder-watch.flatpak'
        tar, flatpak = label.encode(), arch.encode()
        build = dict(revision='0'*40 if wrong_revision else self.revision, experimental=experimental,
                     portableSha256=project.digest(tar), bundleSha256=project.digest(flatpak))
        raw = json.dumps(build).encode()
        files = {'originals.tar': self.originals(dependency, folder, mtime),
                 'native-packages.txt': b'packages', 'project.pack': self.pack}
        sums = {**files, 'portable/' + portable: tar, 'flatpak/' + bundle: flatpak, 'flatpak/build.json': raw}
        files['SHA256SUMS'] = ''.join(f'{project.digest(data)}  {key}\n' for key, data in sums.items()).encode()
        if different:
            files['originals.tar'] = b'changed'
        self.write('rust-linux-inputs-' + arch, {'candidate/' + name: data for name, data in files.items()})
        self.write('rust-portable-' + arch, {portable: tar})
        self.write('rust-flatpak-' + arch, {bundle: flatpak, 'build.json': raw})
        if not experimental:
            notebook = dict(revision=self.revision, target='x86_64-unknown-linux-gnu',
                            executableSha256=project.digest(b'notebook'))
            self.write('desktop-consumer-linux-x64', {'job-notebook': b'changed' if bad_notebook else b'notebook',
                                                      'consumer-compiler.json': json.dumps(notebook)})

    def check(self):
        return audit.audit(self.revision, self.home, self.records)

    def command(self):
        listing = self.git / 'docs/rust' / f'candidate-{self.revision[:8]}.sha256'
        listing.parent.mkdir(parents=True)
        lines, paths = [], []
        for run, kinds in enumerate((receipt.WINDOWS, receipt.LINUX), 1):
            entries = []
            for kind in sorted(kinds):
                if kind not in self.records:
                    self.write(kind, {'synthetic': kind})
                record = self.records[kind]
                source = kind == receipt.PROJECT or kind.startswith('rust-linux-inputs-')
                entries.append(dict(name=record['archive'][:-4], id=len(lines) + 1, expired=False,
                                    workflow_run=dict(id=run, head_branch='rewrite/rust', head_sha=self.revision,
                                                      repository_id=receipt.REPOSITORY,
                                                      head_repository_id=receipt.REPOSITORY),
                                    created_at='2026-12-01T10:00:00Z',
                                    expires_at='2026-12-15T10:00:00Z' if source else '2026-12-14T10:00:00Z',
                                    digest='sha256:' + record['sha256'], size_in_bytes=record['bytes']))
                lines.append(record['sha256'] + '  ' + record['archive'])
            paths.append(str(self.home / f'run-{run}.json'))
            Path(paths[-1]).write_text(json.dumps(dict(total_count=len(entries), artifacts=entries)))
        listing.write_text('\n'.join(lines) + '\n')
        report = self.home / 'report.json'
        return ['receipt', self.revision, str(self.home), *paths, '--require-unexpired'], listing, report

    def test_command_binds_all_23_archives_before_printing_the_receipt(self):
        args, _, report = self.command()
        command = [*args, '--project-report', str(report)]
        with patch.object(sys, 'argv', command), patch.object(sys, 'stdout', io.StringIO()) as output:
            receipt.main()
            self.assertEqual(set(json.loads(output.getvalue())), receipt.WINDOWS | receipt.LINUX)
        self.assertEqual(len(json.loads(report.read_bytes())['sources']), 4)
        # A modern pair must fail before emitting even a basic receipt if a supplement is absent.
        with patch.object(receipt, 'workflow', return_value=b'name: windows-project-sources- notebook_sources.py windows --windows-cache dir'), \
                patch.object(sys, 'argv', command[:-2]), patch.object(sys, 'stdout', io.StringIO()) as output, \
                patch('notebook_receipt.check', side_effect=ValueError('bad supplement')) as check:
            with self.assertRaisesRegex(ValueError, 'bad supplement'):
                receipt.main()
            self.assertTrue(check.call_args.args[-1])
            self.assertTrue(check.call_args.kwargs['windows_notices'])
            self.assertEqual(output.getvalue(), '')
        with patch.object(sys, 'argv', command[:-2]), patch.object(audit, 'audit', side_effect=ValueError('bad pack')), \
                patch.object(sys, 'stdout', io.StringIO()) as output:
            with self.assertRaisesRegex(ValueError, 'bad pack'):
                receipt.main()
            self.assertEqual(output.getvalue(), '')

    def test_match_notebook_supplement_to_the_same_linux_source_run(self):
        args, _, report = self.command()
        command = args + ['--project-report', str(report), '--notebook-report', str(self.home / 'notebooks.json')]
        row = dict(run=2, executableSha256=project.digest(b'notebook'), compilerSha256='a'*64)
        with patch.object(sys, 'argv', command), patch.object(sys, 'stdout', io.StringIO()), \
                patch('notebook_receipt.check', return_value={'linux': row}):
            for bad in (dict(run=1), dict(executableSha256='b'*64)):
                with patch.dict(row, bad), self.assertRaisesRegex(ValueError, 'Different Linux Notebook'):
                    receipt.main()
                self.assertFalse(report.exists())
            receipt.main()
        hashes = json.loads(report.read_bytes())['sources']['rust-linux-inputs-x86_64']['sha256']
        self.assertEqual(hashes['consumer-compiler.json'], row['compilerSha256'])

    def test_new_workflow_checks_installer_directions_even_without_output_options(self):
        args, _, report = self.command()
        marker = b'name: windows-project-sources- candidate_msi_source.py stage\n' + self.linux_workflow.read_bytes()
        with patch.object(receipt, 'workflow', return_value=marker), \
                patch('candidate_msi_source.check', side_effect=ValueError('bad MSI')), \
                patch.object(sys, 'argv', args), patch.object(sys, 'stdout', io.StringIO()) as output:
            with self.assertRaisesRegex(ValueError, 'bad MSI'):
                receipt.main()
            self.assertEqual(output.getvalue(), '')
        rows = {arch: {'version': '0.2.1'} for arch in ('x64', 'arm64')}
        with patch.object(receipt, 'workflow', return_value=marker), \
                patch('candidate_msi_source.check', return_value=rows), \
                patch.object(sys, 'argv', args + ['--project-report', str(report)]), \
                patch.object(sys, 'stdout', io.StringIO()) as output:
            receipt.main()
            verified = json.loads(output.getvalue())
        data = json.loads(report.read_bytes())
        for arch in rows:
            self.assertEqual(data['installers'][arch]['payloadSha256'], verified['windows-payload-' + arch]['sha256'])

    def test_compiler_supplements_are_mandatory_even_without_project_report(self):
        args, _, _ = self.command()
        marker = b'name: windows-project-sources- candidate_binaries.py applications\n' + self.linux_workflow.read_bytes()
        with patch.object(receipt, 'workflow', return_value=marker), \
                patch('candidate_binaries.check', side_effect=ValueError('bad notices')), \
                patch.object(sys, 'argv', args), patch.object(sys, 'stdout', io.StringIO()) as output:
            with self.assertRaisesRegex(ValueError, 'bad notices'):
                receipt.main()
            self.assertEqual(output.getvalue(), '')

    def test_rust_workflow_authenticates_both_msi_stages_before_the_mixed_kit(self):
        args, _, report = self.command()
        workflow = (Path(__file__).resolve().parents[4] / '.github/workflows/rust-candidate-windows.yaml').read_bytes()
        row = dict(run=2, executableSha256=project.digest(b'notebook'), compilerSha256='a'*64)
        installers = {arch: {'portableSha256': arch} for arch in ('x64', 'arm64')}
        linux = self.linux_workflow.read_bytes()

        def verify_kit(directory, records, data):
            self.assertEqual(data['installers']['x64']['portableSha256'], 'x64')
            for arch, info in data['installers'].items():
                self.assertEqual(info['payloadSha256'], records['windows-payload-' + arch]['sha256'])
            return {'checked': True}

        with patch.object(receipt, 'workflow', side_effect=lambda *a, **k: linux if k.get('linux') else workflow), \
                patch('notebook_receipt.check', return_value={'linux': row}), \
                patch('candidate_msi_source.check', side_effect=AssertionError('unexpected WiX reader')), \
                patch('candidate_binaries.check', return_value={}), patch('candidate_binaries.check_kit', return_value={}), \
                patch('candidate_rust_msi.check', side_effect=[ValueError('bad Rust MSI'), installers]) as check, \
                patch('candidate_windows_kit.check', side_effect=verify_kit) as kit, \
                patch.object(sys, 'stdout', io.StringIO()) as output:
            with patch.object(sys, 'argv', args), self.assertRaisesRegex(ValueError, 'bad Rust MSI'):
                receipt.main()
            self.assertEqual(output.getvalue(), '')
            kit.assert_not_called()
            with patch.object(sys, 'argv', args + ['--project-report', str(report)]):
                receipt.main()
            self.assertEqual(check.call_count, 2)
            kit.assert_called_once()
            self.assertEqual(json.loads(report.read_bytes())['windowsKitContents'], {'checked': True})
            workflow += b'\ncandidate_msi_source.py stage\n'
            with patch.object(sys, 'argv', args), self.assertRaisesRegex(ValueError, 'Conflicting Windows'):
                receipt.main()

    def test_source_checks_are_required_before_printing_even_without_project_report(self):
        args, _, _ = self.command()
        for marker, module in [(b'candidate_linux_source.py stage', 'candidate_linux_source'),
                               (b'candidate_binaries.py applications artifacts/compiled/third-party-notices.zip',
                                'candidate_windows_kit')]:
            workflow = b'name: windows-project-sources- ' + marker + b'\n' + self.linux_workflow.read_bytes()
            with self.subTest(module=module), patch.object(receipt, 'workflow', return_value=workflow), \
                    patch('candidate_binaries.check', return_value={}), patch('candidate_binaries.check_kit'), \
                    patch(module + '.check', side_effect=ValueError('bad sources')), \
                    patch.object(sys, 'argv', args), patch.object(sys, 'stdout', io.StringIO()) as output:
                with self.assertRaisesRegex(ValueError, 'bad sources'):
                    receipt.main()
                self.assertEqual(output.getvalue(), '')

    def test_first_private_manifest_needs_a_separate_digest_and_cannot_replace_the_repository_copy(self):
        command, listing, report = self.command()
        external = self.home / 'independent.sha256'
        digest = project.digest(listing.read_bytes())
        options = ['--manifest', str(external), '--manifest-sha256', digest]
        external.write_bytes(listing.read_bytes())
        with patch.object(sys, 'argv', command + options), self.assertRaisesRegex(ValueError, 'repository manifest'):
            receipt.main()
        listing.unlink()
        for flags in (options[:2], options[2:], options[:-1] + ['0' * 64]):
            with self.subTest(flags=flags), patch.object(sys, 'argv', command + flags), \
                    patch.object(sys, 'stdout', io.StringIO()) as output:
                with self.assertRaisesRegex(ValueError, 'manifest'):
                    receipt.main()
                self.assertEqual(output.getvalue(), '')
        with patch.object(sys, 'argv', command + options + ['--project-report', str(report)]), \
                patch.object(sys, 'stdout', io.StringIO()) as output:
            receipt.main()
            self.assertEqual(set(json.loads(output.getvalue())), receipt.WINDOWS | receipt.LINUX)
        self.assertEqual(len(json.loads(report.read_bytes())['sources']), 4)

    def test_each_modern_tar_must_match_the_product_commit_even_if_its_files_agree(self):
        # A local edit and a fresh internal SHA256SUMS cannot authorize a different TAR.
        edited = project.digest(self.originals(mtime=1))
        self.linux_workflow.write_text(f'    if kit.digest(out / "originals.tar") != "{edited}":\n')
        self.check()
        for arch in ('x86_64', 'aarch64-experimental'):
            self.linux(arch, mtime=1)
            with self.subTest(arch=arch), self.assertRaisesRegex(ValueError, 'originals.tar'):
                self.check()
            self.linux(arch)
        self.records.pop(receipt.PROJECT)
        self.linux('aarch64-experimental', mtime=1)
        self.check()

    def test_missing_or_ambiguous_linux_pin_requires_review(self):
        line = self.linux_workflow.read_bytes()
        for definition in (b'', b'# ' + line, line + line):
            with self.subTest(definition=definition), patch.object(receipt, 'workflow', return_value=definition):
                with self.assertRaisesRegex(ValueError, 'originals.tar'):
                    self.check()

    def test_selected_workflow_pin_requires_the_corresponding_delivery_layout(self):
        for generation in (project.inputs.base, audit.kit_fixtures):
            with (self.subTest(generation=generation),
                  patch.object(generation, 'STAGED', project.digest(self.originals())),
                  patch.object(audit, 'delivery_paths', return_value={'windows': 'wrong'}) as delivery):
                with self.assertRaisesRegex(ValueError, 'Different regular source archive'):
                    self.check()
                delivery.assert_called_once_with({}, filtered_fixtures=generation is audit.kit_fixtures)

    def test_all_four_project_downloads_restore_the_same_tree(self):
        report = self.check()
        self.assertEqual(len(report['sources']), 4)
        self.assertEqual(report['tree'], project.kit.git('rev-parse', 'HEAD^{tree}').decode().strip())
        self.records.pop(receipt.PROJECT)
        self.assertEqual(len(self.check()['sources']), 3)

    def test_only_one_windows_pack_is_allowed(self):
        for copies in (0, 2):
            self.windows(copies)
            with self.assertRaisesRegex(ValueError, 'Windows project'):
                self.check()

    def test_even_freshly_digested_zips_must_agree_with_their_sources(self):
        self.linux('aarch64-experimental', different=True)
        with self.assertRaisesRegex(ValueError, 'Linux inputs'):
            self.check()
        self.linux('aarch64-experimental', wrong_revision=True)
        with self.assertRaisesRegex(ValueError, 'Flatpak'):
            self.check()
        self.linux('x86_64', bad_notebook=True)
        with self.assertRaisesRegex(ValueError, 'Notebook'):
            self.check()

    def test_consistent_local_manifest_cannot_override_the_other_architecture(self):
        self.records.pop(receipt.PROJECT)  # Previous layouts compared paths and contents without a fixed TAR.
        self.linux('aarch64-experimental', dependency=b'changed')
        with self.assertRaisesRegex(ValueError, 'Different dependency'):
            self.check()
        self.linux('aarch64-experimental', folder='other')
        with self.assertRaisesRegex(ValueError, 'Different Linux input paths'):
            self.check()

    def test_duplicate_cache_copies_must_be_identical_at_distinct_paths(self):
        for folder, data in [('other', b'a'), ('other', b'b'), ('cache', b'a')]:
            source = io.BytesIO()
            with tarfile.open(fileobj=source, mode='w') as archive:
                self.add(archive, 'artifacts/cache/archive', b'a')
                self.add(archive, f'artifacts/{folder}/archive', data)
            source.seek(0)
            if folder == 'other' and data == b'a':
                result = audit.inputs(source)
                self.assertEqual((result['paths'], result['names']), (2, 1))
            else:
                with self.assertRaises(ValueError):
                    audit.inputs(source)

    def test_new_kits_require_the_reviewed_archives_under_exact_cache_paths(self):
        cache = project.inputs.REGISTRY
        base = project.input_set.kit_base64
        sources = project.input_set.kit_sources
        lock = {**sources.PINS, base.NAME: base.ORIGINAL}
        changed = {**sources.DERIVED, base.NAME: base.FILTERED}
        plan = {(cache / (k + '.crate')).as_posix(): ['unused', v] for k, v in lock.items()}
        other = 'artifacts/rust/gui-source-inputs/font.otf'
        plan[other] = ['unused', 'e' * 64]
        expected = audit.delivery_paths(plan)
        for platform, directory, prefix in [('linux', cache, ''), ('windows', project.input_set.REGISTRY, 'inputs/')]:
            paths = {prefix + (directory / (k + '.crate')).as_posix(): v for k, v in changed.items()}
            paths[prefix + other] = 'e' * 64
            self.assertEqual(expected[platform], project.digest(project.encoded(paths)))
            paths[prefix + (directory / base.FILE).as_posix()] = base.ORIGINAL
            self.assertNotEqual(expected[platform], project.digest(project.encoded(paths)))
        plan[(cache / base.FILE).as_posix()][1] = base.FILTERED
        with self.assertRaisesRegex(ValueError, 'original source plan'):
            audit.delivery_paths(plan)

    def test_fixture_crates_are_checked_at_both_cache_paths_in_current_generation(self):
        cache = project.inputs.REGISTRY
        sources = project.input_set.kit_sources
        base = project.input_set.kit_base64
        fixtures = audit.kit_fixtures
        originals = {k + '.crate': v for k, v in sources.PINS.items()}
        changes = {k + '.crate': v for k, v in sources.DERIVED.items()}
        originals[base.FILE] = base.ORIGINAL
        changes[base.FILE] = base.FILTERED
        originals.update(fixtures.ORIGINALS)
        plan = {(cache / k).as_posix(): ['unused', v] for k, v in originals.items()}
        for filtered, variants in [(False, fixtures.ORIGINALS), (True, fixtures.REDUCED)]:
            expected = audit.delivery_paths(plan, filtered_fixtures=filtered)
            for platform, root, prefix in [('linux', cache, ''), ('windows', project.input_set.REGISTRY, 'inputs/')]:
                paths = {prefix + (root / k).as_posix(): v for k, v in {**changes, **variants}.items()}
                self.assertEqual(expected[platform], project.digest(project.encoded(paths)))
        for name, digest in fixtures.REDUCED.items():
            path = (cache / name).as_posix()
            with patch.dict(plan, {path: ['unused', digest]}), self.assertRaisesRegex(ValueError, 'original source'):
                audit.delivery_paths(plan, filtered_fixtures=True)

    def test_linux_input_scan_rejects_unaccounted_members(self):
        for name in ('unexpected', 'artifacts/../extra', 'artifacts//extra', 'artifacts/cache\\extra'):
            source = io.BytesIO()
            with tarfile.open(fileobj=source, mode='w') as archive:
                self.add(archive, 'artifacts/cache/archive', b'a')
                self.add(archive, name, b'new')
            source.seek(0)
            with self.subTest(name=name), self.assertRaises(ValueError):
                audit.inputs(source)

    def test_archive_replaced_after_receipt(self):
        self.records['windows-x64-sources']['sha256'] = 'f' * 64
        with self.assertRaisesRegex(ValueError, 'Different source ZIP'):
            self.check()
