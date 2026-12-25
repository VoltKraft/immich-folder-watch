"""Constrain the private offline build to the original archive and measured outputs."""
from pathlib import Path
import ast
import hashlib
import json
import platform
import re
import shutil
import subprocess
import tempfile
import textwrap
import unittest
from unittest.mock import Mock

if __package__:
    from .linux_replay_pins import ARCHIVED, INPUTS, OUTPUTS, checksum_block
else:
    from linux_replay_pins import ARCHIVED, INPUTS, OUTPUTS, checksum_block


ROOT = Path(__file__).resolve().parents[2]
FILE = '.github/workflows/rust-linux-archive-replay.yaml'
SOURCE = (ROOT/FILE).read_text()
SCRIPT = ROOT / 'tools/rust-qa/prototype/offline/rebuild_filtered.sh'
BUILD = SCRIPT.read_text()


class ArchivedLinuxBuildTests(unittest.TestCase):
    def test_native_tool_setup_uses_only_the_runner_ubuntu_sources(self):
        for kind in ('archive', 'link'):
            with self.subTest(kind=kind):
                workflow = ROOT / f'.github/workflows/rust-linux-{kind}-replay.yaml'
                setup = workflow.read_text().split('- name: Install native build tools\n', 1)[1]
                setup = textwrap.dedent(setup.split('        run: |\n', 1)[1].split('          /usr/bin/python3', 1)[0])
                self.assertIn('ubuntu_sources=/etc/apt/sources.list.d/ubuntu.sources\ntest -s "$ubuntu_sources"', setup)
                self.assertIn('ubuntu_only=(-o "Dir::Etc::sourcelist=$ubuntu_sources" -o Dir::Etc::sourceparts=-)', setup)
                self.assertEqual(re.findall(r'^sudo apt-get (\S+ \w+)', setup, re.M),
                                 ['"${ubuntu_only[@]}" update', '"${ubuntu_only[@]}" install'])

    def test_each_archived_revision_has_its_own_input_and_outputs(self):
        for revision, pin in INPUTS.items():
            with self.subTest(revision=revision):
                manifest = (ROOT/'docs/rust'/pin.manifest).read_text().splitlines()
                name = f'rust-linux-inputs-x86_64-{revision}.zip'
                self.assertEqual([line for line in manifest if line.endswith('  '+name)],
                                 [f'{pin.sha256}  {name}'])
                self.assertEqual(len(OUTPUTS[revision]), 3)
        self.assertEqual(len({p.artifact for p in INPUTS.values()}), len(INPUTS))
        self.assertEqual(len(set(OUTPUTS.values())), len(OUTPUTS))

    def test_only_the_pinned_private_input_is_downloaded(self):
        trigger, jobs = SOURCE.split('\njobs:\n')
        self.assertIn('branches: [rewrite/rust]', trigger)
        self.assertEqual(re.findall(r"^      - '([^']+)'$", trigger, re.M), [FILE])
        self.assertIn("if: github.ref == 'refs/heads/rewrite/rust'", jobs)
        self.assertIn('permissions:\n  actions: read\n', trigger)
        self.assertNotRegex(SOURCE, r': write|actions/(checkout|cache)|gh (release|workflow)|--fetch')
        self.assertEqual(jobs.count('github.token'), 1)
        self.assertEqual(jobs.count('gh api '), 3)
        self.assertEqual(re.findall(r'^ +REVISION: (.+)$', jobs, re.M), [ARCHIVED])
        pin = INPUTS[ARCHIVED]
        self.assertIn(f'Fetch the original x64 input archive from run {pin.run} and reviewed preparation and rebuild files\n', jobs)
        self.assertIn(f'gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/{pin.artifact}/zip" > inputs.zip\n'
                      f"          echo '{pin.sha256}  inputs.zip' | sha256sum --strict --check\n", jobs)
        self.assertLess(jobs.index(pin.sha256), jobs.index('unzip '))
        self.assertLess(jobs.index('git index-pack'), jobs.index('bash "$RUNNER_TEMP/rebuild_filtered.sh"'))

    def test_filter_and_reader_are_pinned_before_use_and_only_filtered_sources_enter_build(self):
        fetch, restore = SOURCE.split('      - name: Restore one Git commit')
        self.assertIn('observer=f6ce0b79d273bb1fb6c2184d42cec4617347fc8d', fetch)
        self.assertIn('offline/$name?ref=$observer', fetch)
        self.assertIn('for name in base64_projection.py base64-recipient.patch; do', fetch)
        self.assertIn('offline/$name?ref=$GITHUB_SHA', fetch)
        for name in ('base64_projection.py', 'base64-recipient.patch', SCRIPT.name):
            data = (ROOT / 'tools/rust-qa/prototype/offline' / name).read_bytes()
            self.assertIn(f'{hashlib.sha256(data).hexdigest()}  {name}\n', fetch)
        self.assertNotIn('github.token', restore)
        self.assertIn('cp tools/rust-qa/{kit_sources.py,kit-sources.json} "$helper/"', restore)
        self.assertNotIn('tar -xf', restore)
        self.assertIn('bash "$RUNNER_TEMP/rebuild_filtered.sh" "$RUNNER_TEMP/recipient" "$RUNNER_TEMP/rust.tar.xz"', restore)
        self.assertNotRegex(BUILD, r'GITHUB|RUNNER_TEMP|originals\.tar|inputs\.zip|gh api|curl |wget ')
        self.assertEqual(re.findall(r'tar -xf (.*)', BUILD), ['"$kit/projected.tar"'])
        self.assertLess(BUILD.index('ea33fe3cb60640bcd7306bb6c80e68868c318432c08007b9696402f51d90513e'),
                        BUILD.index('git index-pack'))
        self.assertIn('git apply "$kit/base64-recipient.patch"', BUILD)
        self.assertLess(BUILD.index('2f882cd974de201e9015dfef84513ac3eb3c240c377b983fb08dee23352d9a2b'),
                        BUILD.index('bwrap --unshare-all'))
        offline = BUILD.split("<<'OFFLINE'\n")[1].split('\nOFFLINE')[0]
        self.assertLess(offline.index('f98e315e204ba42c76f2cec6d4e75c76f8c10fdb506bcf678549ff72263464d2'),
                        offline.index('build_linux.py'))

    def test_reduced_archive_and_all_readers_are_pinned_before_use(self):
        fetch, restore = SOURCE.split('      - name: Restore one Git commit')
        for name in ('fixture_projection.py', 'windows/fixture_archives.py', 'windows/fixture-recipient.patch',
                     'windows/recipient_inventory.patch', 'linux-fixtures.patch'):
            digest = hashlib.sha256((SCRIPT.parent / name).read_bytes()).hexdigest()
            with self.subTest(name=name):
                self.assertIn(f'{digest}  {name}\n', fetch)
                if name.endswith('.patch'):
                    self.assertIn(f'{digest}  {Path(name).name}\n', BUILD.split('git init')[0])
                    self.assertIn(Path(name).name, restore)
        reduced = 'bd05c9b9f8aaf95576fc3deca72cd9af89f0216c3c742c225a97bfa39d92de4a'
        self.assertIn(reduced, BUILD.split('git init')[0])
        self.assertLess(restore.index('fixture_projection.py'), restore.index(reduced))
        self.assertLess(restore.index(reduced), restore.index('bash "$RUNNER_TEMP/rebuild_filtered.sh"'))
        self.assertNotIn('cp "$RUNNER_TEMP/projected.tar"', restore)
        block = BUILD.split("<<'OFFLINE'\n")[1].split('\nOFFLINE')[0]
        self.assertLess(block.index('recipient-trees.json'), block.index('build_linux.py'))
        for name in ('recipient-compiler.json', 'recipient-consumer-compiler.json'):
            self.assertLess(block.index(name), block.index('flatpak/build.py'))

    @unittest.skipUnless(shutil.which('git'), 'requires Git')
    def test_accessibility_notices_use_the_compiler_directory_even_when_the_digest_changed(self):
        # Apply the real change to the matching reader, then exercise only the notice lookup.
        path = Path('tools/rust-qa/prototype/portable_notices.py')
        with tempfile.TemporaryDirectory() as work:
            target = Path(work) / path
            target.parent.mkdir(parents=True)
            shutil.copyfile(ROOT / path, target)
            subprocess.run(['git', 'apply', '--include=' + path.as_posix(), SCRIPT.parent / 'linux-fixtures.patch'],
                           cwd=work, check=True)
            module = ast.parse(target.read_text(encoding='utf-8'))
        function, = [f for f in module.body if isinstance(f, ast.FunctionDef) and f.name == 'patched_inputs']
        vendor = Mock(CORRECTED_RECEIPT_SHA256='new', GUI_LOCK_RECEIPTS={'lock': 'new'})
        directory = Path('cache/gui-registry/original-path/registry/src/reviewed')
        vendor.compiler_directory.return_value = directory
        sbom = Mock()
        sbom.require.side_effect = self.assertTrue
        sbom.blob.return_value = b'{"archiveSha256":"crate","files":{}}'
        sbom.sha.return_value = 'lock'
        adapter = Mock()
        adapter.correction.return_value = adapter.atspi_correction.return_value = 'correction'
        # Neither accessibility crate has the libloading fixture exclusions.
        source_notices = Mock(spec=['fixture_exclusions'])
        source_notices.fixture_exclusions.return_value = None
        scope = dict(vendor=vendor, CACHE=Path('cache'), json=json, sbom=sbom, unix_adapter=adapter,
                     source_notices=source_notices)
        exec(compile(ast.Module(body=[function], type_ignores=[]), str(path), 'exec'), scope)
        for name in ('accesskit_unix', 'atspi-common'):
            row = dict(name=name, version='1', registryCorrection='correction', archiveSha256='crate',
                       supplementalNotices={}, notices={}, compilerTree={})
            scope['patched_inputs'](row, ARCHIVED, {}, {})
            vendor.compiler_directory.assert_called_with(Path('cache/assessment-cache/registry'))
            vendor.verify_sources.assert_called_with(directory, {(name, '1'): 'crate'}, {name + '-1': {}})
        vendor.compiler_directory.side_effect = ValueError('Different registry')
        with self.assertRaisesRegex(ValueError, 'Different registry'):
            scope['patched_inputs'](row, ARCHIVED, {}, {})

    def test_rebuild_uses_the_archived_sources_and_independent_output_pins(self):
        block = BUILD.split("<<'OFFLINE'\n", 1)[1].split('\nOFFLINE', 1)[0]
        self.assertIn('bwrap --unshare-all --clearenv', BUILD)
        self.assertIn('CARGO_NET_OFFLINE true', BUILD)
        for token in ('socket.if_nameindex()', 'workspace_sources.py', '"prepare_gui"](False)',
                      'native-notice-input.py cache', 'combined-profile/run.py', 'build_linux.py', 'flatpak/build.py'):
            self.assertIn(token, block)
        self.assertEqual(SOURCE.count("sha256sum --strict --check - <<'SUMS'"), 1)
        self.assertIn(textwrap.indent(checksum_block(ARCHIVED), '          ')+'\n', SOURCE)
        self.assertIn('sha256sum --strict --check SHA256SUMS', SOURCE)
        self.assertNotIn('upload-artifact', SOURCE)
        self.assertNotIn('uses:', SOURCE)
        self.assertIn('cmp -s "$kit/native-x86_64.txt" native-observed.txt', BUILD)
        notebook = ('2424ccc7cbca2e97e16aad626c22692d3332252a89ae90c87a888192464d32f8  portable/job-notebook\n'
                    'a4dad3b5de690db55522f2220e761a4d03f5fcc96188260cc2af5835c6e226d6  portable/consumer-compiler.json')
        self.assertIn(checksum_block(ARCHIVED).replace('\nSUMS', '\n' + notebook + '\nSUMS'), BUILD)
        self.assertIn('REVISION=' + ARCHIVED, BUILD)
        rust = json.loads((ROOT / 'rust/toolchain-inputs.json').read_bytes())['targets']['x86_64-unknown-linux-gnu']['rust']
        self.assertIn(rust['url'], SOURCE)
        self.assertLess(BUILD.index(rust['sha256']), BUILD.index('git init'))
        self.assertIn('cp "$rust" artifacts/rust/toolchain-inputs/' + rust['url'].split('/')[-1], BUILD)

    def test_relink_writes_only_to_a_disposable_target_and_keeps_a_receipt(self):
        baseline, remainder = BUILD.split('\nOFFLINE\n')
        sandbox = remainder
        self.assertIn('flatpak/build.py', baseline)
        self.assertIn('cp -a --reflink=auto artifacts/rust/prototype-release-target/desktop "$scratch/desktop"', sandbox)
        self.assertIn('bwrap --unshare-all --clearenv', sandbox)
        self.assertIn('--ro-bind "$PWD" "$workspace" --bind "$scratch/desktop" "$targets"', sandbox)
        self.assertEqual(sandbox.count('--bind '), 1)
        self.assertIn('--setenv CARGO_NET_OFFLINE true', sandbox)
        self.assertIn('rm -rf -- "$scratch"', sandbox)
        kept = sandbox.split('\nRELINK\n')[1]
        self.assertIn('5421c93d3399ffe116ad2da2192cfff47cbb4079604f5e18aa0a6fadb1891298  relink.json', kept)
        for token in ('relinkedDesktopSha256', 'modifiedXml', '== receipt[field]'):
            self.assertIn(token, kept)
        compile(kept.split("<<'VERIFY'\n")[1].split('\nVERIFY')[0], SCRIPT.name, 'exec')
        self.assertNotIn('cat "$OUT/relink.json"', sandbox)

    def test_relink_checks_the_patched_source_and_both_original_binaries(self):
        block = textwrap.dedent(BUILD.split("<<'RELINK'\n", 1)[1].split('\nRELINK', 1)[0])
        compile(block, FILE, 'exec')
        for token in ('socket.if_nameindex()', 'package.extractfile(', 'receipt[\'gitArchiveSha256\']',
                      'vendor.compiler_directory(', 'request name=', 'patch.crates-io.',
                      "'metadata', '--offline'", 'assert relink.lock(lock) == expected',
                      "'build', '--frozen'", "units == receipt['compilerUnits'][editor]",
                      'relink.source_tree(changed) == tree', 'digest(crate / relink.XML) == before',
                      'marker not in (base / name).read_bytes() for name in NAMES',
                      "linux_image(raw, 'linux-x64') and marker in raw and digest(image) != original[editor]",
                      'all(digest(base / n) == original[n] for n in NAMES)', 'markerOffset=raw.index(marker)'):
            self.assertIn(token, block)

    @unittest.skipUnless(shutil.which('bash'), 'requires Bash')
    def test_stops_before_restore_on_wrong_inputs_or_nonempty_directory(self):
        if (platform.system(), platform.machine()) != ('Linux', 'x86_64'):
            self.skipTest('requires Linux x64')
        if not shutil.which('sha256sum') or not shutil.which('realpath'):
            self.skipTest('requires GNU coreutils')
        with tempfile.TemporaryDirectory() as work:
            kit = Path(work)
            build = kit / 'build'
            build.mkdir()
            for name in ('project.pack', 'base64-recipient.patch', 'projected.tar', 'native-x86_64.txt', 'LICENSE', 'rust'):
                (kit / name).write_bytes(b'invalid')
            for entry in (None, '.hidden'):
                if entry:
                    (build / entry).touch()
                result = subprocess.run(['bash', SCRIPT, kit, kit / 'rust'], cwd=build, capture_output=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(b'project.pack' in result.stdout, entry is None)
                self.assertFalse((build / '.git').exists())

    @unittest.skipUnless(shutil.which('bash'), 'requires Bash')
    def test_shell_blocks_parse(self):
        subprocess.run(['bash', '-n', SCRIPT], check=True)
        steps = re.findall(r'^        run: \|\n((?:          .*\n|\n)+)', SOURCE, re.M)
        self.assertEqual(len(steps), 5)
        for step in steps:
            subprocess.run(['bash', '-n'], text=True, input=textwrap.dedent(step), check=True)
