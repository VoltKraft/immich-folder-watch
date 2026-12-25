"""Portable checks of the SDK-independent support linker and its receipt bytes."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
if __name__ == '__main__':
    sys.path.insert(0, str(HERE))
import named_imports as named

GUARD = {
    'kernel32.dll': ['CloseHandle', 'CreateToolhelp32Snapshot', 'GetLastError', 'Process32FirstW', 'Process32NextW'],
    'msi.dll': ['MsiSetPropertyW'],
}
STARTER = {
    'kernel32.dll': ['CloseHandle', 'CreateProcessW', 'ExitProcess', 'GetCommandLineW', 'GetFileAttributesW',
                     'GetModuleFileNameW', 'GetUserDefaultUILanguage', 'lstrcpynW'],
    'user32.dll': ['MessageBoxW'],
}


class NamedImports(unittest.TestCase):
    def test_receipt_hashes_of_lf_definitions(self):
        self.assertEqual(named.definitions(GUARD)['msi.dll'], b'LIBRARY msi.dll\nEXPORTS\n MsiSetPropertyW\n')
        self.assertEqual(named.hashes(GUARD), {
            'kernel32.dll': 'c1d8938bd0d25552b90fc6658fa7f62ee4526ceb868617828b3f46ef9555011b',
            'msi.dll': '0604b3c73a69239a1e69189653edf28c4d3b3ccbf6af850587b0ddb415a7917f'})
        self.assertEqual(named.hashes(STARTER), {
            'kernel32.dll': '189701a5e2dd5c29b193f26f8a8e152f844b7589993773b25dc81c93fdff14f3',
            'user32.dll': 'f437f20460ebc96feffe7c88970fa2659f8b527708fbbbc0be2d9cf38079a434'})

    def test_reject_ordinals_aliases_duplicate_and_unknown_dll(self):
        for imports in [{}, {'../msi.dll': ['MsiSetPropertyW']}, {'shell32.dll': ['ShellExecuteW']},
                        {'msi.dll': ['#145']}, {'msi.dll': ['MsiSetPropertyW @145 NONAME']},
                        {'msi.dll': ['Name=Alias']}, {'msi.dll': ['Name', 'Name']},
                        {'msi.dll': ['Name\nExtra']}, {'msi.dll': []}]:
            with self.subTest(imports=imports), self.assertRaises(ValueError):
                named.hashes(imports)

    def test_changed_source_stops_before_link(self):
        with tempfile.TemporaryDirectory() as work, patch.object(named.subprocess, 'run') as run:
            source = Path(work) / 'changed.rs'
            text = (HERE / 'process_guard.rs').read_text(encoding='utf-8')
            for change in (text.replace('MsiSetPropertyW', 'MsiSetPropertyA'), text + text):
                source.write_text(change, encoding='utf-8')
                with self.assertRaisesRegex(ValueError, 'extern declarations'):
                    named.link('rust-lld', 'x64', Path(work) / 'guard.obj', Path(work) / named.GUARD,
                               source, GUARD, {})
            run.assert_not_called()

    def test_only_local_imports_and_failed_pin_preserves_destination(self):
        for program, source, table, arch in [
                (named.GUARD, HERE / 'process_guard.rs', GUARD, 'arm64'),
                (named.STARTER, HERE.parents[3] / 'rust/apps/windows-portable-start/main.rs', STARTER, 'x64')]:
            with self.subTest(program=program), tempfile.TemporaryDirectory() as work:
                image = Path(work) / program
                image.write_bytes(b'old')
                seen = []

                def run(cmd, *, cwd, env, check):
                    self.assertTrue(check)
                    self.assertEqual(env, {'PATH': 'tools'})
                    self.assertEqual(cmd[:3], ['rust-lld', '-flavor', 'link'])
                    self.assertIn('/machine:' + arch, cmd)
                    output = next(arg[5:] for arg in cmd if arg.startswith('/out:'))
                    if '/lib' in cmd:
                        dll = output.removesuffix('.lib')
                        self.assertIn('/def:' + dll + '.def', cmd)
                        self.assertEqual((Path(cwd) / (dll + '.def')).read_bytes(), named.definitions(table)[dll])
                        seen.append(output)
                    else:
                        self.assertIn('/nodefaultlib', cmd)
                        self.assertIn('/timestamp:0', cmd)
                        self.assertEqual(seen, [dll + '.lib' for dll in sorted(table)])
                        self.assertEqual([arg for arg in cmd if arg.endswith('.lib')], seen)
                        self.assertEqual(output, program)
                        (Path(cwd) / output).write_bytes(b'unreviewed')

                env = {'Lib': 'SDK', 'LIBPATH': 'SDK', 'LINK': 'flags', '_LINK_': 'flags', 'PATH': 'tools'}
                with patch.object(named.subprocess, 'run', run), self.assertRaisesRegex(ValueError, 'Linux build'):
                    named.link('rust-lld', arch, Path(work) / 'input.obj', image, source, table, env)
                self.assertEqual(image.read_bytes(), b'old')
                self.assertEqual(list(Path(work).iterdir()), [image])


def cross_link(rust_std, *, messages=False):
    """Optional Linux x64 build trial with both pinned target archives. Never run the outputs."""
    import json
    import runpy
    import subprocess
    from rebuild_imports import HOST, LLD, ROOT, TARGETS, checked, digest, metadata

    sys.path.insert(0, str(HERE.parent))
    sys.path.insert(0, str(ROOT / 'tools/rust-qa/windows-imports'))
    from formats import pe_imports
    from windows_codegen import MACHINES, arguments, verify_image

    tools = ROOT / 'artifacts/rust/toolchain'
    for path, pin in HOST.items():
        checked(tools / path, pin)
    pins = json.loads(checked(ROOT / 'rust/toolchain-inputs.json',
                              '942619e0b7dc58c2e5439d5dd5f8bf4d185a25f799ba3f9010e809de8243b51c'))
    if messages:
        event = runpy.run_path(str(ROOT / 'tools/rust-qa/platform-logs/build_message_dll.py'))
        source_bytes = (ROOT / event['SOURCE']).read_bytes()
    for arch, target in TARGETS.items():
        pin = pins['targets'][target]['rust-std']['sha256']
        with tempfile.TemporaryDirectory(prefix='named proof ') as work:
            metadata(checked(rust_std / (target + '.tar.xz'), pin), target, Path(work))
            for name, crate, kind, source, table in [
                    (named.STARTER, 'ifw_windows_portable_start', 'bin',
                     ROOT / 'rust/apps/windows-portable-start/main.rs', STARTER),
                    (named.GUARD, 'ifw_process_guard', 'lib', HERE / 'process_guard.rs', GUARD)]:
                for repeat in range(2):
                    folder = Path(work) / (crate + str(repeat))
                    folder.mkdir()
                    obj, image = folder / 'input.obj', folder / name
                    env = {'TMPDIR': str(folder)}
                    subprocess.run([tools / 'bin/rustc', '--sysroot', work, '--edition=2024', '--crate-name', crate,
                                    '--crate-type', kind, '--target', target, '--emit=obj', '-Cpanic=abort',
                                    '-Copt-level=2', *arguments(ROOT)[0], '-o', obj, source], cwd=ROOT, env=env, check=True)
                    receipt = named.link(tools / LLD, arch, obj, image, source, table, env)
                    verify_image(image, [work, str(ROOT)], target)
                    imports = pe_imports(image, MACHINES[target])
                    if ({key.lower(): sorted(value) for key, value in imports.items()} != table
                            or receipt != named.hashes(table)):
                        raise ValueError('Different PE imports or definition hashes')
                    print(arch, name, repeat + 1, digest(image.read_bytes()))
            if messages:
                for repeat in range(2):
                    folder = Path(work) / ('messages' + str(repeat))
                    folder.mkdir()
                    (folder / 'Messages.res').write_bytes(event['resource'](source_bytes))
                    subprocess.run([tools / LLD, *event['command'](target)[1:]], cwd=folder,
                                   env={'TMPDIR': str(folder)}, check=True)
                    data = (folder / event['DLL']).read_bytes()
                    event['inspect'](data, target)
                    if digest(data) != event['IMAGES'][arch]:
                        raise ValueError('Different linked message resource')
                    print(arch, event['DLL'], repeat + 1, digest(data))


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] in ('--cross-link', '--cross-link-support'):
        cross_link(Path(sys.argv[2]), messages=sys.argv[1] == '--cross-link-support')
    else:
        unittest.main()
