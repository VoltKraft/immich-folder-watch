"""Constrain the private offline build to the original archive and measured outputs."""
from pathlib import Path
import hashlib
import re
import shutil
import subprocess
import textwrap
import unittest

if __package__:
    from .linux_replay_pins import ARCHIVED, INPUTS, OUTPUTS, checksum_block
else:
    from linux_replay_pins import ARCHIVED, INPUTS, OUTPUTS, checksum_block


ROOT = Path(__file__).resolve().parents[2]
FILE = '.github/workflows/rust-linux-archive-replay.yaml'
SOURCE = (ROOT/FILE).read_text()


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
        self.assertEqual(jobs.count('gh api '), 2)
        self.assertEqual(re.findall(r'^ +REVISION: (.+)$', jobs, re.M), [ARCHIVED])
        pin = INPUTS[ARCHIVED]
        self.assertIn(f'Fetch the original x64 input archive from run {pin.run} and two reviewed filter files\n', jobs)
        self.assertIn(f'gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/{pin.artifact}/zip" > inputs.zip\n'
                      f"          echo '{pin.sha256}  inputs.zip' | sha256sum --strict --check\n", jobs)
        self.assertLess(jobs.index(pin.sha256), jobs.index('unzip '))
        self.assertLess(jobs.index('git index-pack'), jobs.index('bash tools/rust-qa/install-toolchain.sh'))

    def test_filter_and_reader_are_pinned_before_use_and_only_filtered_sources_enter_build(self):
        fetch, restore = SOURCE.split('      - name: Restore one Git commit')
        self.assertIn('observer=f6ce0b79d273bb1fb6c2184d42cec4617347fc8d', fetch)
        self.assertIn('offline/$name?ref=$observer', fetch)
        self.assertIn('for name in base64_projection.py base64-recipient.patch; do', fetch)
        for name in ('base64_projection.py', 'base64-recipient.patch'):
            data = (ROOT / 'tools/rust-qa/prototype/offline' / name).read_bytes()
            self.assertIn(f'{hashlib.sha256(data).hexdigest()}  {name}\n', fetch)
        self.assertNotIn('github.token', restore)
        self.assertIn('cp tools/rust-qa/{kit_sources.py,kit-sources.json} "$helper/"', restore)
        self.assertEqual(re.findall(r'tar -xf (.*)', restore), ['"$RUNNER_TEMP/projected.tar"'])
        self.assertLess(restore.index('ea33fe3cb60640bcd7306bb6c80e68868c318432c08007b9696402f51d90513e'),
                        restore.index('tar -xf'))
        self.assertIn('git apply "$RUNNER_TEMP/base64-recipient.patch"', restore)
        self.assertLess(restore.index('2f882cd974de201e9015dfef84513ac3eb3c240c377b983fb08dee23352d9a2b'),
                        restore.index('bwrap --unshare-all'))
        offline = restore.split("<<'OFFLINE'\n")[1].split('\n          OFFLINE')[0]
        self.assertNotIn('RUNNER_TEMP', offline)
        self.assertLess(offline.index('f98e315e204ba42c76f2cec6d4e75c76f8c10fdb506bcf678549ff72263464d2'),
                        offline.index('build_linux.py'))

    def test_rebuild_uses_the_archived_sources_and_independent_output_pins(self):
        block = SOURCE.split("<<'OFFLINE'\n", 1)[1].split('\n          OFFLINE', 1)[0]
        self.assertIn('bwrap --unshare-all --clearenv', SOURCE)
        self.assertIn('CARGO_NET_OFFLINE true', SOURCE)
        for token in ('socket.if_nameindex()', 'workspace_sources.py', '"prepare_gui"](False)',
                      'native-notice-input.py cache', 'combined-profile/run.py', 'build_linux.py', 'flatpak/build.py'):
            self.assertIn(token, block)
        self.assertEqual(SOURCE.count("sha256sum --strict --check - <<'SUMS'"), 1)
        self.assertIn(textwrap.indent(checksum_block(ARCHIVED), '          ')+'\n', SOURCE)
        self.assertIn('sha256sum --strict --check SHA256SUMS', SOURCE)
        self.assertNotIn('upload-artifact', SOURCE)
        self.assertNotIn('uses:', SOURCE)
        self.assertIn('cmp -s native-packages.txt replay-packages.txt', SOURCE)

    def test_relink_writes_only_to_a_disposable_target_and_keeps_a_receipt(self):
        baseline, remainder = SOURCE.split('\n          OFFLINE\n')
        sandbox = remainder
        self.assertIn('flatpak/build.py', baseline)
        self.assertIn('cp -a --reflink=auto "$targets" "$scratch/desktop"', sandbox)
        self.assertIn('bwrap --unshare-all --clearenv', sandbox)
        self.assertIn('--ro-bind "$PWD" "$PWD" --bind "$scratch/desktop" "$targets"', sandbox)
        self.assertEqual(sandbox.count('--bind '), 1)
        self.assertIn('--setenv CARGO_NET_OFFLINE true', sandbox)
        self.assertIn('rm -rf -- "$scratch"', sandbox)
        self.assertIn('sha256sum --strict --check SHA256SUMS', sandbox.split('\n          RELINK\n')[1])
        self.assertIn('sha256sum "$OUT/relink.json"', sandbox)
        self.assertNotIn('cat "$OUT/relink.json"', sandbox)

    def test_relink_checks_the_patched_source_and_both_original_binaries(self):
        block = textwrap.dedent(SOURCE.split("<<'RELINK'\n", 1)[1].split('\n          RELINK', 1)[0])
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
    def test_shell_blocks_parse(self):
        steps = re.findall(r'^        run: \|\n((?:          .*\n|\n)+)', SOURCE, re.M)
        self.assertEqual(len(steps), 5)
        for step in steps:
            subprocess.run(['bash', '-n'], text=True, input=textwrap.dedent(step), check=True)
