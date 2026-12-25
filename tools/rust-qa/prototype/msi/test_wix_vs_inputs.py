"""Synthetic tool settings and ordinary files only. Never invoke a developer command prompt."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import wix_sdk_offline as original
import wix_vs_inputs as trial


class VisualStudioInputs(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.vs = self.root / 'Program Files' / 'VS'
        self.vc = self.vs / 'VC'
        self.sdk = self.root / 'Windows Kits'
        self.native = {}
        for arch in trial.ARCHES:
            tools = {}
            for name in ('cl', 'lib', 'link', 'mc', 'rc'):
                directory = self.vc / 'bin/Hostx64' / arch if name in ('cl', 'lib', 'link') else self.sdk / 'bin/1/x64'
                path = directory / (name + '.exe')
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(path.relative_to(self.root).as_posix().encode())
                tools[name] = trial.digest(path)
            versions = dict(VSCMD_ARG_HOST_ARCH='x64', VSCMD_ARG_TGT_ARCH=arch, VCTOOLSVERSION='2',
                            WINDOWSSDKVERSION='1', UCRTVERSION='1')
            self.native[arch] = dict(tools=tools, versions=versions)

    def env(self, arch):
        return dict(self.native[arch]['versions'], VCTOOLSINSTALLDIR=str(self.vc), WINDOWSSDKDIR=str(self.sdk),
                    WINDOWSSDKVERSION='1\\')

    def test_pins_agree_with_offline_build(self):
        self.assertEqual((trial.NATIVE, trial.MANAGED), (original.NATIVE, original.MANAGED))

    def test_all_targets_and_msbuild_match_record_without_host_paths(self):
        refs = {}
        for name in trial.MSBUILD:
            path = self.vs / 'MSBuild/Current/Bin' / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(name.encode())
            refs[name] = trial.digest(path)
        record = self.root / 'sdk.json'
        managed = dict(references=dict(net472=refs))
        record.write_text(json.dumps(dict(native=self.native, managed=managed)))
        with patch.multiple(trial, NATIVE=trial.canonical(self.native), MSBUILD=refs, MANAGED=trial.canonical(managed)), \
                patch.object(trial.sys, 'platform', 'win32'), patch.dict(trial.os.environ, PROCESSOR_ARCHITECTURE='AMD64'), \
                patch.object(trial, 'defaults', side_effect=lambda vs, arch: self.env(arch)) as prompts:
            observed = trial.installed(self.vs)
            self.assertEqual([call.args for call in prompts.call_args_list], [(self.vs, a) for a in trial.ARCHES])
            self.assertEqual(observed, trial.receipt(record))
            self.assertNotIn(str(self.root), str(observed))
            self.assertFalse(observed['entitlementVerified'] or observed['sdkBuilt'])
            path.write_bytes(b'other')
            with self.assertRaisesRegex(ValueError, 'reference'):
                trial.installed(self.vs)
            record.write_text(json.dumps(dict(native=self.native, managed={})))
            with self.assertRaisesRegex(ValueError, 'historical'):
                trial.receipt(record)

    def test_prompt_filters_output_and_requests_default_versions(self):
        settings = self.env('x86')

        def run(command, **options):
            self.assertEqual(command, ['cmd.exe', '/d', '/c', 'developer.cmd'])
            self.assertEqual(options['env']['VSROOT'], str(self.vs))
            batch = (Path(options['cwd']) / command[-1]).read_text()
            self.assertIn('VsDevCmd.bat" -no_logo -host_arch=x64 -arch=x86 >nul', batch)
            self.assertEqual([line[4:] for line in batch.splitlines() if line.startswith('set ')], list(trial.KEYS))
            raw = ''.join(key.lower() + '=' + value + '\n' for key, value in settings.items())
            return trial.subprocess.CompletedProcess(command, 0, raw + 'VCToolsVersionExtra=omit\n')

        with patch.dict(trial.os.environ, COMSPEC='cmd.exe'), patch.object(trial.subprocess, 'run', side_effect=run):
            self.assertEqual(trial.defaults(self.vs, 'x86'), settings)

    def test_reject_wrong_host_or_target(self):
        for field in ('VSCMD_ARG_HOST_ARCH', 'VSCMD_ARG_TGT_ARCH'):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, 'architecture'):
                trial.tool_map(self.vs, 'x64', self.env('x64') | {field: 'x86'})

    def test_different_versions_or_tools_fail_before_comparison_is_reported(self):
        with patch.object(trial, 'NATIVE', trial.canonical(self.native)):
            for field, value in (('versions', 'VCTOOLSVERSION'), ('tools', 'mc'), ('tools', 'link')):
                with self.subTest(value=value), patch.dict(self.native['arm64'][field], {value: 'changed'}), \
                        self.assertRaisesRegex(ValueError, 'tools'):
                    trial.compare(self.native, trial.MSBUILD)

    def test_unsupported_host_never_starts_a_prompt(self):
        with patch.object(trial.sys, 'platform', 'linux'), patch.object(trial, 'defaults') as prompt:
            with self.assertRaisesRegex(ValueError, 'Windows'):
                trial.installed(self.vs)
            prompt.assert_not_called()
