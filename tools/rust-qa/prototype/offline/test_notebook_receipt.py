"""Use inert x64 file headers and independent Notebook ZIPs. Never launch either payload."""
from hashlib import sha256
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import notebook_receipt as receipt
import notebook_sources
import notebook_windows as windows


REVISION = 'a' * 40
LOCK = 'b' * 64
FONT = b'test-font'
LOCAL = {name: {root + '/src/main.rs': 'c' * 64} for name, root in receipt.FIRST_PARTY.items()}
TOOLCHAIN = {'commit': 'd' * 40, 'targets': {receipt.TARGETS['windows'][0]: {'rust': {'sha256': 'e' * 64}}}}
IMPORTS = {'VCRUNTIME140.dll': ['memcpy', 'memset'], 'api-ms-win-crt-math-l1-1-0.dll': ['cos'],
           'KERNEL32.dll': ['CloseHandle'], 'kernel32.dll': ['Sleep']}


def windows_image(entries, delay=(0, 0)):
    """Inert PE32+ header with one section and a small import directory."""
    data = bytearray(1536)
    data[:2] = b'MZ'
    struct.pack_into('<I', data, 60, 64)
    struct.pack_into('<4sHH', data, 64, b'PE\0\0', 0x8664, 1)
    struct.pack_into('<H', data, 84, 240)
    struct.pack_into('<H', data, 88, 0x20b)
    struct.pack_into('<I', data, 196, 16)
    struct.pack_into('<II', data, 208, 4096, 20 * (len(entries) + 1))
    struct.pack_into('<II', data, 304, *delay)
    struct.pack_into('<IIII', data, 336, 1024, 4096, 1024, 512)
    for i, (dll, names) in enumerate(entries):
        thunk = 640 + 32 * i
        name = 816 + 128 * i
        struct.pack_into('<5I', data, 512 + 20 * i, thunk + 3584, 0, 0, name + 3584, 0)
        data[name:name+len(dll)] = dll.encode()
        for j, symbol in enumerate(names):
            slot = name + 48 + 32 * j
            struct.pack_into('<Q', data, thunk + 8 * j, slot + 3584)
            data[slot+2:slot+2+len(symbol)] = symbol.encode()
    return bytes(data) + FONT


class NotebookReceipt(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(receipt, 'sources', return_value=(LOCK, LOCAL, FONT, TOOLCHAIN)))
        pin = sha256(json.dumps(IMPORTS, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
        self.enterContext(patch.object(receipt, 'WINDOWS_IMPORTS', pin))
        self.filtered = self.enterContext(patch.object(receipt, 'fixture_filter', return_value=True))
        self.enterContext(patch.object(notebook_sources, 'blob', side_effect=lambda rev, path: path.encode()))
        self.enterContext(patch.object(notebook_sources, 'linux_notices', side_effect=self.notices))
        self.records, self.files, self.compilers = {}, {}, {}
        self.write('rust-portable-x86_64', {'immich-folder-watch-linux-x64.tar.gz': b'portable'})
        for platform, (target, _, binary, source) in receipt.TARGETS.items():
            origin = self.records[source] = dict(id=len(self.records) + 1, run=12, sha256='f' * 64)
            self.files[platform] = notebook_sources.files(REVISION, platform, origin['id'], origin['sha256'], 12)
            external = {f'lib{i}@1': ['std'] for i in range(receipt.COMPILED[platform] - len(LOCAL))}
            digest = sha256(json.dumps(external, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
            if platform == 'linux':
                self.enterContext(patch.dict(receipt.LINUX_FEATURES, {LOCK: digest}))
            else:
                self.enterContext(patch.object(receipt, 'WINDOWS_FEATURES', digest))
            graph = dict(root='job-notebook', target=target, firstParty=LOCAL, packages=len(LOCAL) + len(external),
                         reviewedExternalFeatures=external)
            units = [dict(package='job-notebook v0.0.0', targetName='job-notebook', kinds=['bin'],
                          compiledFor=[target], features=[])]
            for name in [*list(LOCAL)[1:], *(n.split('@')[0] for n in external)]:
                units.append(dict(package=name + (' v0.0.0' if name in LOCAL else ' v1'), targetName=name,
                                  kinds=['lib'], compiledFor=[target], features=[]))
            units.append(dict(package='lib0 v1', targetName='build', kinds=['custom-build'],
                              compiledFor=['host'], features=['std']))
            build = dict(binary=binary, target=target, rootPackage=units[0]['package'], units=units,
                         nativeBuildDirectives={})
            compiler = self.compilers[platform] = dict(revision=REVISION, target=target, dependencies=graph,
                                                        lockSha256=LOCK, compilerUnits=build)
            version = ['host: ' + target, 'commit-hash: ' + TOOLCHAIN['commit']]
            if platform == 'linux':
                image = b'\x7fELF\x02\x01' + bytes(12) + b'\x3e\0org_kde_kwin_blur' + FONT
                compiler['compiler'] = '\n'.join(version)
                self.files[platform]['NOTEBOOK-NOTICE.txt'] = b'notice'
            else:
                image = windows_image(list(IMPORTS.items()))
                compiler['sourceSha256'] = {'src/main.rs': 'c' * 64}
                compiler['codegen'] = dict(linker='rust-lld.exe', coffTimestamp=0, debugDirectoryBytes=0,
                                           rustDistributionSha256='e' * 64, rustc=version, debugInfo=0,
                                           linkerFlavor='lld-link', linkFlags=['/timestamp:0', '/debug:none'],
                                           windowsSdk='10.0.26100.0', vcToolsVersion='14.44.35207',
                                           linkerSha256='9f3aa9de13df67e33628e552f0560d72923b45d7c9f81f9f3cd2b8191f3c8e62')
            compiler['executableSha256'] = sha256(image).hexdigest()
            self.files[platform][binary] = image

    def notices(self, stream, revision, compiler):
        self.assertEqual(stream.read(), b'portable')
        self.assertEqual(revision, REVISION)
        self.assertEqual(compiler, self.compilers['linux'])
        return {'NOTEBOOK-NOTICE.txt': b'notice'}

    def write(self, name, files):
        path = self.home / (name + '.zip')
        with ZipFile(path, 'w') as archive:
            for filename, data in files.items():
                archive.writestr(filename, data)
        self.records[name] = dict(id=len(self.records) + 1, run=12, archive=path.name,
                                  sha256=sha256(path.read_bytes()).hexdigest(), bytes=path.stat().st_size)

    def verify(self, modern=True, *, notices=False):
        # Recompute the outer hashes even after mutation, to exercise the internal checks.
        for platform, (_, name, _, _) in receipt.TARGETS.items():
            files = {**self.files[platform], name: json.dumps(self.compilers[platform])}
            self.write(f'desktop-consumer-{platform}-x64', files)
        return receipt.check(self.home, self.records, REVISION, modern, windows_notices=notices)

    def test_msvc_notices_bound_to_program_sources_and_covered_packages(self):
        compiler = self.compilers['windows']
        compiler['registryReceiptSha256'] = windows.REGISTRY
        units = compiler['compilerUnits']['units']
        packages = sorted({u['package'] for u in units})
        pin = sha256(json.dumps(packages, separators=(',', ':')).encode()).hexdigest()
        bundle = b'checked third-party archive'
        self.enterContext(patch.multiple(windows, LOCK=LOCK, PACKAGES=pin, BUNDLE=sha256(bundle).hexdigest()))
        with self.assertRaisesRegex(ValueError, 'Missing Windows'):
            self.verify(notices=True)
        files = self.files['windows']
        files.update(windows.supplements(compiler, bundle))
        self.assertEqual(self.verify(notices=True)['windows']['sourceFiles'][windows.ARCHIVE], windows.BUNDLE)
        with self.assertRaises(ValueError):
            self.verify()  # A previous workflow must reject later additions.
        for change in ({'NOTEBOOK-NOTICE.txt': b'other revision'}, {windows.ARCHIVE: bundle + b'changed'}):
            with patch.dict(files, change), self.assertRaises(ValueError):
                self.verify(notices=True)
        with patch.dict(compiler, registryReceiptSha256='0' * 64), self.assertRaisesRegex(ValueError, 'coverage'):
            self.verify(notices=True)
        with patch.dict(windows.__dict__, PACKAGES='0' * 64), self.assertRaisesRegex(ValueError, 'coverage'):
            self.verify(notices=True)

        self.filtered.return_value = False
        with self.assertRaisesRegex(ValueError, 'coverage'):
            self.verify(notices=True)
        compiler['registryReceiptSha256'] = windows.PRE_FIXTURES_REGISTRY
        with self.assertRaisesRegex(ValueError, 'notice archive'):
            self.verify(notices=True)
        historical = b'earlier third-party archive'
        digest = sha256(historical).hexdigest()
        with patch.object(windows, 'PRE_FIXTURES_BUNDLE', digest):
            files.update(windows.supplements(compiler, historical, historical=True))
            self.assertEqual(self.verify(notices=True)['windows']['sourceFiles'][windows.ARCHIVE], digest)
            self.filtered.assert_called_with(REVISION)
            self.filtered.return_value = True
            with self.assertRaisesRegex(ValueError, 'coverage'):
                self.verify(notices=True)
            compiler['registryReceiptSha256'] = windows.REGISTRY
            with self.assertRaisesRegex(ValueError, 'notice archive'):
                self.verify(notices=True)

    def test_both_recipient_archives(self):
        result = self.verify()
        for platform, count in receipt.COMPILED.items():
            self.assertEqual(result[platform]['compiledPackages'], count)
            self.assertEqual(result[platform]['compiledUnits'], count + 1)
            self.assertEqual(result[platform]['firstPartyFiles'], len(LOCAL))
            self.assertIn('SOURCE.txt', result[platform]['sourceFiles'])
        self.assertIn('NOTEBOOK-NOTICE.txt', result['linux']['sourceFiles'])
        self.assertNotIn('imports', result['linux'])
        self.assertEqual(result['windows']['tools']['windowsSdk'], '10.0.26100.0')
        self.assertEqual(result['windows']['imports'], IMPORTS)
        self.assertEqual(result['windows']['runtimeReview'],
                         dict(importsSha256=receipt.WINDOWS_IMPORTS, directImports=5, vcImports=2,
                              ucrtImports=1, delayImports=False, staticStartupRights='unverified'))

    def test_windows_imports_preserve_case_pairs_and_detect_replaced_or_hidden_rows(self):
        def verify_image(entries, delay=(0, 0)):
            image = windows_image(entries, delay)
            self.files['windows']['job-notebook.exe'] = image
            self.compilers['windows']['executableSha256'] = sha256(image).hexdigest()
            return self.verify()['windows']

        rows = list(IMPORTS.items())
        reordered = [(dll, names[::-1]) for dll, names in reversed(rows)]
        self.assertEqual(verify_image(reordered)['imports'], dict(reordered))
        for delay in ((1, 0), (0, 1)):
            with self.assertRaisesRegex(ValueError, 'delay imports'):
                verify_image(rows, delay)
        with self.assertRaisesRegex(ValueError, 'descriptor count'):
            verify_image([('VCRUNTIME140.dll', ['Hidden'])] + rows)
        for dll, names in [('VCRUNTIME140.dll', ['memcpy', 'memcmp']), ('other.dll', rows[0][1])]:
            with self.assertRaisesRegex(ValueError, 'DLLs and symbols'):
                verify_image([(dll, names)] + rows[1:])

    def test_historical_pair_has_no_supplements_or_native_windows_receipt(self):
        self.compilers['windows'].pop('codegen')
        for platform, (_, _, binary, _) in receipt.TARGETS.items():
            self.compilers[platform].pop('compilerUnits')
            self.files[platform] = {binary: self.files[platform][binary]}
        for report in self.verify(False).values():
            self.assertIsNone(report['compiledUnits'])
            self.assertEqual(report['sourceFiles'], {})
            self.assertNotIn('runtimeReview', report)
        with self.assertRaises(ValueError):
            self.verify()

    def test_build_and_source_bindings(self):
        linux, windows = self.compilers['linux'], self.compilers['windows']
        for field in ('revision', 'target', 'lockSha256', 'executableSha256', 'compiler'):
            with self.subTest(field), patch.dict(linux, {field: 'wrong'}), self.assertRaises(ValueError):
                self.verify()
        for obj, change in [(windows, {'sourceSha256': {}}), (windows['codegen'], {'rustc': []}),
                            (windows['codegen'], {'windowsSdk': ''}), (windows['codegen'], {'vcToolsVersion': 'unknown'}),
                            (windows['codegen'], {'linkerSha256': '0' * 64}), (windows['codegen'], {'linkFlags': []}),
                            (windows['codegen'], {'coffTimestamp': 1}), (linux['dependencies'], {'firstParty': {}}),
                            (windows['dependencies']['reviewedExternalFeatures'], {'lib0@1': []}),
                            (self.records['windows-project-sources'], {'id': 42}),
                            (self.records['rust-linux-inputs-x86_64'], {'run': 15}),
                            (self.files['linux'], {'NOTEBOOK-NOTICE.txt': b'changed'}),
                            (self.files['windows'], {'job-notebook.exe': b'changed'}),
                            (self.files['linux'], {'extra': b'unexpected'})]:
            with self.subTest(change), patch.dict(obj, change), self.assertRaises(ValueError):
                self.verify()
        del self.files['windows']['LICENSE']
        with self.assertRaises(ValueError):
            self.verify()

    def test_units_must_describe_the_reviewed_build(self):
        for platform, compiler in self.compilers.items():
            build = compiler['compilerUnits']
            units = build['units']
            for obj, key, value in [(build, 'binary', 'worker'), (build, 'rootPackage', 'other'),
                                    (build, 'target', 'other'), (build, 'units', units[:1]),
                                    (units[0], 'compiledFor', ['host']), (units[0], 'kinds', ['lib']),
                                    (units[2], 'package', 'unknown v1'), (units[-1], 'features', ['unreviewed'])]:
                with self.subTest(platform, key=key), patch.dict(obj, {key: value}), self.assertRaises(ValueError):
                    self.verify()


if __name__ == '__main__':
    unittest.main()
