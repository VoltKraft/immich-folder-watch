"""Private regression against the four authenticated pre-supplement notice archives."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import portable_sbom as portable
from package import TARGETS, application_target

REVISION = '07e3a7efc245916cccf2236985b6cb91d56fd93c'
INVENTORY = Path(os.environ.get('IFW_CREDIT_INVENTORY',
                 portable.ROOT / 'artifacts/rust/combined-profile/runs/candidate/inventory.json'))


def replay_targets():
    return {platform: application_target(platform, REVISION) for platform in sorted(TARGETS)}


class ReplayTargetTests(unittest.TestCase):
    def test_pre_gnullvm_receipts_keep_both_original_msvc_targets(self):
        with patch('package.subprocess.check_output', return_value=b''):
            self.assertEqual(replay_targets(), {
                'linux-arm64': 'aarch64-unknown-linux-gnu',
                'linux-x64': 'x86_64-unknown-linux-gnu',
                'windows-arm64': 'aarch64-pc-windows-msvc',
                'windows-x64': 'x86_64-pc-windows-msvc',
            })


@unittest.skipUnless(os.environ.get('IFW_CREDIT_REPLAY'), 'Requires authenticated 07e3a7ef packages')
class ReplayCredits(unittest.TestCase):
    def test_notice_archives(self):
        with patch.object(sys, 'path', [str(Path(__file__).parent / 'offline'), *sys.path]):
            import cargo_link_evidence as links
            import notice_inventory as inventory

        archive, _ = inventory.originals(Path(os.environ['IFW_CREDIT_REPLAY']) / 'verified.json', REVISION)
        for platform, target in replay_targets().items():
            with self.subTest(platform=platform), tempfile.TemporaryDirectory() as work:
                _, files = links.portable(archive, platform, REVISION)
                self.check_getrandom_units(platform, target, files)
                original = files.pop(inventory.NOTICE)
                stage = Path(work)
                for name, data in files.items():
                    self.assertEqual(Path(name).name, name)
                    (stage / name).write_bytes(data)
                historical = stage / inventory.NOTICE
                portable.create(stage, platform, REVISION, INVENTORY, historical)
                self.assertEqual(portable.sbom.sha(historical.read_bytes()), portable.sbom.sha(original))
                # Simulate only the updated notice inputs. Never replace candidate evidence.
                blob = portable.sbom.blob

                def overlay(revision, filename):
                    if filename in (portable.FORMAT_SOURCE, portable.CREDIT_FILE, portable.RUNTIME_FILE, portable.DIVISION_FILE, *portable.SUPPLEMENTS, *portable.FOLLOWUP_CREDITS, *portable.RESOLUTION_CREDITS, *portable.REVIEW_17_CREDITS):
                        return (portable.ROOT / filename).read_bytes()
                    return blob(revision, filename)

                simulated = stage / 'simulation.zip'
                with patch.object(portable.sbom, 'blob', side_effect=overlay):
                    portable.create(stage, platform, REVISION, INVENTORY, simulated)
                self.compare(inventory.members(original), inventory.members(simulated.read_bytes()), platform)
                if platform == 'linux-x64' and os.environ.get('IFW_FLATPAK_CREDIT_REPLAY') == '1':
                    runtime = stage / 'runtime'
                    runtime.mkdir(mode=0o700)
                    isolated = dict(HOME=str(stage), XDG_RUNTIME_DIR=str(runtime), TMPDIR=str(stage),
                                    XDG_CACHE_HOME=str(stage / 'cache'), XDG_CONFIG_HOME=str(stage / 'config'),
                                    XDG_DATA_HOME=str(stage / 'data'), FLATPAK_USER_DIR=str(stage / 'flatpak'))
                    with patch.dict(os.environ, isolated):
                        self.check_flatpak(stage, {**files, inventory.NOTICE: simulated.read_bytes()})

    def check_getrandom_units(self, platform, target, files):
        """Check the ten library records independently of the source license selection."""
        windows = platform.startswith('windows')
        for role in ('desktop', 'worker'):
            stem = 'immich-folder-watch' + ('-worker' if role == 'worker' else '')
            name = stem + '-compiler.json' if windows else 'compiler.json'
            receipt = json.loads(files[name])
            units = receipt['compilerUnits']
            if not windows:
                units = units[stem]
            self.assertEqual((receipt['revision'], receipt['target'], units['target'], units['binary']),
                             (REVISION, target, target, stem + ('.exe' if windows else '')))
            libraries = [(r['package'], r['features'], r['compiledFor']) for r in units['units']
                         if r['package'].startswith('getrandom ') and r['kinds'] == ['lib']]
            if role == 'worker':
                expected = [('getrandom v0.2.17', [], [target]),
                            ('getrandom v0.4.3', ['std', 'sys_rng'], [target])]
            else:
                expected = [] if windows else [('getrandom v0.3.4', [], [target])]
            self.assertCountEqual(libraries, expected)

    def check_flatpak(self, stage, files):
        from flatpak import build, verify_inventory as audit

        def run(*cmd):
            return subprocess.check_output(cmd, cwd=stage, timeout=120)

        # Exercise only staging and reimport. Never install or publish this mixed-input fixture.
        app = stage / 'flatpak-test'
        assets = build.stage(app, REVISION, files, 'x86_64')
        expected = audit.expected_files(files, lambda p: portable.sbom.blob(REVISION, p))
        self.assertEqual(len(expected), 16)
        self.assertEqual({k[7:]: v for k, v in expected.items() if k.startswith('/files/')}, assets)
        run('flatpak', 'build-export', '--arch=x86_64', 'repo', app, build.BRANCH)
        run('flatpak', 'build-bundle', '--arch=x86_64', 'repo', 'fixture.flatpak', build.APP, build.BRANCH)
        run('ostree', '--repo=check', 'init', '--mode=archive')
        run('flatpak', 'build-import-bundle', '--no-update-summary', 'check', 'fixture.flatpak')
        listing = run('ostree', '--repo=check', 'ls', '-R', '-X', build.REF).decode()
        audit.check_tree(listing, lambda p: run('ostree', '--repo=check', 'cat', build.REF, p), expected)

    def compare(self, old, new, platform):
        linux = platform.startswith('linux-')
        self.assertNotIn(b'Copyright (c) 2017 Sean McArthur', b''.join(old.values()))
        self.assertNotIn(portable.CREDIT_PATH, old)
        self.assertEqual(new.pop(portable.CREDIT_PATH), (portable.ROOT / portable.CREDIT_FILE).read_bytes())
        guide = new.pop('NOTICE.txt')
        self.assertIn(portable.CREDIT_PATH.encode(), guide)
        self.assertEqual(portable.LGPL_PATH.encode() in guide, linux)
        self.assertNotIn(b'KWin blur', old.pop('NOTICE.txt'))
        manifest = json.loads(new.pop('manifest.json'))
        selection = portable.SUPPLEMENTS | portable.FOLLOWUP_CREDITS | portable.RESOLUTION_CREDITS | portable.REVIEW_17_CREDITS
        if not linux:
            selection[portable.RUNTIME_FILE] = portable.RUNTIME_SHA
        if platform == 'windows-x64':
            selection[portable.DIVISION_FILE] = portable.DIVISION_SHA
        for path, digest in selection.items():
            name = 'repository/' + path
            self.assertIn(name.encode(), guide)
            self.assertEqual(portable.sbom.sha(new.pop(name)), digest)
            self.assertEqual(manifest['notices'].pop(name), digest)
        sections = manifest.pop('additionalSourceCredits')
        self.assertEqual(sections['path'], portable.CREDIT_PATH)
        self.assertEqual(len(sections['sections']), 40 if linux else 31)
        self.assertEqual(manifest['notices'].pop(portable.CREDIT_PATH), portable.CREDIT_SHA)
        self.assertEqual(manifest, json.loads(old.pop('manifest.json')))
        current = json.loads(new.pop('portable.spdx.json'))
        prior = json.loads(old.pop('portable.spdx.json'))
        self.assertNotEqual(current.pop('documentNamespace'), prior.pop('documentNamespace'))
        tool = 'Tool: immich-folder-watch-portable-sbom'
        self.assertEqual(current['creationInfo'].pop('creators'), [tool + '-' + REVISION])
        self.assertEqual(prior['creationInfo'].pop('creators'), [tool])
        expected = {portable.sbom.ident('Cargo', key): section for key, section in sections['sections'].items()}
        for entry in current['packages']:
            if entry['SPDXID'] in expected:
                section = expected.pop(entry['SPDXID'])
                self.assertIn(portable.CREDIT_PATH + ', section ' + section, entry.pop('licenseComments'))
        self.assertFalse(expected)
        self.assertEqual(current, prior)
        self.assertEqual(new, old)
