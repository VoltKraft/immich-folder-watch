"""Portable controls for prebuilt x64 Rust installers. Never run a guest."""
from copy import deepcopy
import unittest

import prototype_msi_disc as disc


def receipt(revision):
    target = 'x86_64-pc-windows-msvc'
    start = 'Start-Immich-Folder-Watch'
    files = {str(i): 'file' for i in range(9)}
    files.update({start + '.exe': 'starter', start + '-compiler.json': 'launcher'})
    support = {
        'process-guard/process-guard.dll': disc.NAMED_GUARD,
        'process-guard/compiler.json': 'guard',
        'message-resource/' + disc.EVENT_DLL: 'event',
        'message-resource/compiler.json': 'resource',
        'prototype-worker/' + start + '.exe': 'starter',
        'prototype-worker/launcher-compiler.json': 'launcher',
    }
    guard = dict(revision=revision, target=target, sha256=disc.NAMED_GUARD, repeatedSha256=disc.NAMED_GUARD,
                 generatedImportSha256=disc.NAMED_IMPORTS, importBuilderSha256=disc.IMPORT_BUILDER,
                 imports={'msi.dll': ['MsiSetPropertyW']})
    return dict(revision=revision, architecture='x64', experimental=False, target=target,
                applicationTarget='x86_64-pc-windows-gnullvm', distributionApproved=False, nativeTested=False,
                files=files, processGuard=guard,
                eventMessages=dict(name=disc.EVENT_DLL, sha256='event', compilerSha256='resource'),
                linuxSupport=dict(revision=revision, target=target, linuxStarterLinks=2, linuxMessageLinks=2,
                                  linuxGuardLinks=2, reconstructedNativeReceipts=True, nativeBuilt=False,
                                  compilerFiles=support),
                builderSha256='driver', writerSha256='1' * 64, version='version', productCode='code',
                packageCode='package', command=['ifw-msi', 'x64', 'version', 'code', 'package', 'STAGE', 'prototype.msi'],
                writerSources={'tools/rust-qa/prototype/msi/linux.py': 'driver',
                               'tools/rust-msi/Cargo.lock': 'c99b2d110921ba0d25fb20e1a442d90e8a5b0a1d12c7db7c6f0ea7c8a1c50d30'},
                readback=dict(databaseSha256=disc.RUST_DATABASES[revision], guardSha256=disc.NAMED_GUARD,
                              installed={**files, disc.EVENT_DLL: 'event'}, tables=20, columns=104, streams=27))


class LinuxWriter(unittest.TestCase):
    def test_advertisement_identifies_the_actual_successor(self):
        build = dict(version='0.2.2862', productCode='product', sha256='ab'*32)
        row = dict(productCode='product', language=1033, version=2*65536 + 2862,
                   productName='Immich Folder Watch Rust Prototype (x64)', package='prototype.msi',
                   scriptBytes=500, scriptSha256='cd'*32, msiSha256=build['sha256'])
        disc.verify_advertisement(row, build)
        for key, wrong in [('productCode', 'other'), ('language', 0), ('version', 2862),
                           ('productName', 'other'), ('package', 'old.msi'), ('scriptBytes', 0),
                           ('scriptSha256', 'short'), ('msiSha256', 'ef'*32)]:
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'advertisement'):
                disc.verify_advertisement({**row, key: wrong}, build)

    def test_require_the_independently_pinned_observation_for_each_generation(self):
        for revision in disc.RUST_DATABASES:
            original = receipt(revision)
            disc.verify_sdk(original)
            for key, wrong in [('architecture', 'arm64'), ('applicationTarget', original['target']),
                               ('sdkSha256', 'other'), ('sourceBinder', {}), ('command', []),
                               ('nativeTested', True), ('distributionApproved', True),
                               ('linuxSupport.nativeBuilt', True), ('linuxSupport.linuxGuardLinks', 1),
                               ('linuxSupport.reconstructedNativeReceipts', False),
                               ('processGuard.sdkImportLibrarySha256', 'old'),
                               ('processGuard.generatedImportSha256', {}),
                               ('readback.databaseSha256', 'other'), ('readback.guardSha256', 'changed'),
                               ('readback.installed', {}), ('writerSources.tools/rust-msi/Cargo.lock', 'other')]:
                changed = deepcopy(original)
                parent, sep, child = key.partition('.')
                if sep:
                    changed[parent][child] = wrong
                else:
                    changed[parent] = wrong
                with self.subTest(revision=revision, key=key), self.assertRaises(ValueError):
                    disc.verify_sdk(changed)

    def test_unknown_revision_cannot_select_the_linux_recipe(self):
        candidate = receipt(next(iter(disc.RUST_DATABASES)))
        with self.assertRaises(ValueError):
            disc.verify_sdk(dict(candidate, revision='0' * 40))


if __name__ == '__main__':
    unittest.main()
