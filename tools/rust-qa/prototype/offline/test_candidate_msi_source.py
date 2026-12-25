"""Exercise the two installer uploads with inert files and a disposable Git history."""
from io import BytesIO
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo

import candidate_msi_source as msi


def encoded(data):
    return (json.dumps(data, sort_keys=True) + '\n').encode()


def companion_zip(files):
    output = BytesIO()
    with ZipFile(output, 'w') as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return output.getvalue()


class CompilerEvidence(unittest.TestCase):
    def test_companion_rechecks_the_portable_starter_and_rejects_sdk_event_metadata(self):
        starter = dict(revision='a'*40, target='x86_64-pc-windows-msvc')
        facts = dict(starter, architecture='x64', processGuard={'guard': True})
        filename = 'immich-folder-watch-windows-x64/Start-Immich-Folder-Watch-compiler.json'
        image = BytesIO(companion_zip({filename: encoded(starter)}))
        with patch('candidate_binaries.verify_tools') as verify:
            msi.check_compilers(image, facts, {})
            verify.assert_called_once_with('x64', starter, {}, facts['processGuard'])
            for field in ('vcToolsVersion', 'windowsSdkVersion'):
                with self.subTest(field=field), self.assertRaisesRegex(ValueError, 'compiler inputs'):
                    msi.check_compilers(image, facts, {field: 'other'})
            with self.assertRaisesRegex(ValueError, 'compiler inputs'):
                msi.check_compilers(image, dict(facts, revision='b'*40), {})
            self.assertEqual(verify.call_count, 1)

    def test_select_directions_only_from_the_committed_producer(self):
        revision = 'a'*40
        previous = b'previous producer'
        with patch.object(msi, 'git', return_value=previous) as git, \
                patch.object(msi, 'EARLIER_STAGERS', {msi.digest(previous)}):
            self.assertEqual(msi.source_format(revision), 1)
            git.assert_called_once_with('cat-file', 'blob', revision + ':tools/rust-qa/prototype/offline/candidate_msi_source.py')
            git.return_value = Path(msi.__file__).read_bytes()
            self.assertEqual(msi.source_format(revision), 3)
            with patch.object(msi, 'digest', return_value='72b1c5db7ec267732fef1cf58ca32b948e46539faae1951f425deb313d533cd0'):
                self.assertEqual(msi.source_format(revision), 2)
            git.return_value = b'DIRECTIONS_FORMAT = 20\n'
            with self.assertRaisesRegex(ValueError, 'directions format'):
                msi.source_format(revision)

    def test_require_the_reviewed_layout_even_with_the_expected_sdk_digest(self):
        checks, _ = msi.sdk_checks()
        record = dict(generatorSha256=checks.sdk.text.MODIFIED,
                      package=dict(sha256=checks.candidate.PRIVATE_SDK, files={}))
        with self.assertRaisesRegex(ValueError, '179-file SDK layout'):
            msi.check_sdk({}, encoded(record), encoded(checks.HOST))
        with self.assertRaisesRegex(ValueError, 'Malformed'):
            msi.check_sdk({}, b'{}', encoded(checks.HOST))
        with self.assertRaisesRegex(ValueError, 'Repeated'):
            msi.check_sdk({}, b'{"package":{},"package":{}}', encoded(checks.HOST))


    def test_only_two_raw_pack_hashes_can_vary(self):
        for packs in (['a'*64], ['a'*64, 'B'*64], '01', [True, 'a'*64]):
            with self.subTest(packs=packs), self.assertRaisesRegex(ValueError, 'pack hashes'):
                msi.verify_sdk_record(dict(package=dict(rawPackSha256=packs)))
        with self.assertRaisesRegex(ValueError, 'SDK compilation'):
            msi.verify_sdk_record(dict(package=dict(rawPackSha256=['a'*64, 'b'*64]), unreviewed=True))


class InstallerDirections(unittest.TestCase):
    def setUp(self):
        self.workflow = self.enterContext(patch('candidate_receipt.workflow', return_value=b''))
        self.format = self.enterContext(patch.object(msi, 'source_format', return_value=1))
        checks, offline = msi.sdk_checks()
        self.terms, self.generator = self.enterContext(msi.spdx_modules())
        self.enterContext(patch.object(self.generator, 'project_evidence', side_effect=self.evidence))
        import application_licenses
        # The inert fixtures contain neither executable programs nor a compound database.
        self.compilers = self.enterContext(patch.object(msi, 'check_compilers'))
        self.readback = self.enterContext(patch.object(msi, 'readback', return_value={'fixture': True}))
        self.originals = {}
        self.enterContext(patch.object(self.generator, 'portable_members',
                                       side_effect=lambda image, facts: ({}, self.originals[image.read_bytes()][0])))
        self.enterContext(patch.object(application_licenses, 'inspect',
                                       side_effect=lambda image, *_: self.originals[image.read_bytes()][1]))
        self.sdk = checks.candidate.PRIVATE_SDK
        self.binder = dict(host='x64', compilerSha256=checks.sdk.binding.BINDER,
                           sourceSha256=checks.sdk.WIX_SOURCE, creator=checks.sdk.binding.CREATOR,
                           generatorSha256=checks.sdk.text.MODIFIED)
        self.host = checks.HOST | dict(imageVersion='20270102.123.4')
        # No private SDK download is required for the synthetic upload tests.
        self.enterContext(patch.object(msi, 'verify_sdk_record'))
        self.verify_sdk = self.enterContext(patch.object(offline, 'verify_build', return_value={'tool': 'e'*64}))
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(msi, 'ROOT', self.root))
        subprocess.run(['git', 'init', '-q', '--template=', self.root], check=True)
        license_file = self.root / 'LICENSE'
        license_file.write_bytes(b'project terms\n')
        base = self.root / 'tools/rust-qa'
        msi_dir = base / 'prototype/msi'
        msi_dir.mkdir(parents=True)
        for name, data in [('candidate.py', b'candidate'), ('build.py', b'base'), ('named_imports.py', b'imports'),
                           ('process_guard.py', b'builder'), ('process_guard.rs', b'source')]:
            (msi_dir / name).write_bytes(data)
        (base / 'platform-logs').mkdir()
        (base / 'platform-logs/Messages.mc').write_bytes(b'messages')
        subprocess.run(['git', '-c', 'core.autocrlf=false', 'add', 'LICENSE', 'tools'], cwd=self.root, check=True)
        for subject in ('first', 'product'):
            subprocess.run(['git', '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid',
                            '-c', 'commit.gpgsign=false', 'commit', '--allow-empty', '-qm', subject],
                           cwd=self.root, check=True)
        self.revision = msi.git('rev-parse', 'HEAD').decode().strip()
        self.records = {}
        self.package(msi.PROJECT, {'LICENSE': license_file.read_bytes()})
        license_file.write_bytes(b'project terms\r\n')
        source = self.records[msi.PROJECT]
        self.enterContext(patch.dict(os.environ, GITHUB_SHA=self.revision, SOURCE_DIGEST='sha256:' + source['sha256'],
                                     SOURCE_ID=str(source['id']), GITHUB_RUN_ID=str(source['run'])))

    def package(self, name, members, link=None):
        path = self.root / f'{name}-{self.revision}.zip'
        with ZipFile(path, 'w') as archive:
            for key, data in members.items():
                info = ZipInfo(key)
                if key == link:
                    info.external_attr = (stat.S_IFLNK | 0o777) << 16
                archive.writestr(info, data)
        self.records[name] = dict(archive=path.name, run=789, id=321 + len(self.records),
                                  sha256=msi.digest(path.read_bytes()), bytes=path.stat().st_size)

    def inputs(self, arch, *, parent=None, **change):
        directory = (parent or self.root) / arch
        directory.mkdir(exist_ok=True)
        image = b'inert ' + arch.encode()
        build = dict(revision=self.revision, architecture=arch, experimental=arch == 'arm64', version='0.2.2',
                     sdkSha256=self.sdk, sourceBinder=self.binder, files={},
                     processGuard=dict(sha256='a'*64), eventMessages=dict(sha256='b'*64),
                     sha256=msi.digest(image), repeatedSha256=msi.digest(image))
        (directory / 'prototype.msi').write_bytes(image)
        (directory / 'build.json').write_bytes(json.dumps(build | change).encode() + b'\r\n')
        sdk = dict(sourceSha256=self.binder['sourceSha256'], generatorSha256=self.binder['generatorSha256'],
                   package=dict(sha256=self.sdk, rawPackSha256=['c'*64, 'd'*64]),
                   binding=dict(compilerSha256=self.binder['compilerSha256'],
                                targets={target: dict(sha256='f'*64) for target in msi.LABELS}))
        (directory / 'sdk.json').write_bytes(encoded(sdk))
        (directory / 'host.json').write_bytes(encoded(self.host))
        return directory

    def evidence(self, facts, files, event):
        return dict(revision=facts['revision'], messageSourceSha256=event['source']['sha256'],
                    messageDllSha256=event['dll']['sha256'], reviewedResource=True, reviewedSource=True,
                    documentCopyright='synthetic', documentGrant='test permission',
                    documentSha256={n: files[n]['sha256'] for n in self.generator.DOCUMENT_LICENSES})

    def artifacts(self, arch, directory):
        path = directory / 'build.json'
        facts = json.loads(path.read_bytes())
        target = ('x86_64' if arch == 'x64' else 'aarch64') + '-pc-windows-'
        name = 'immich-folder-watch-windows-' + arch
        image, guard, event = name.encode(), b'guard', b'event'
        files = {k: msi.digest(k.encode()) for k in self.terms.INSTALLED - {msi.MESSAGE}}
        files['LICENSE'] = msi.digest(b'project terms\n')
        native = dict(revision=self.revision, target=target + 'msvc')
        resource = dict(**native, dll=dict(name=msi.MESSAGE, sha256=msi.digest(event)),
                        source=dict(sha256=msi.digest(b'messages')))
        receipt = dict(**native, architecture=arch, name=msi.GUARD, sha256=msi.digest(guard),
                       repeatedSha256=msi.digest(guard), builderSha256=msi.digest(b'builder'),
                       sourceSha256=msi.digest(b'source'), importBuilderSha256=msi.digest(b'imports'))
        facts.update(**native, applicationTarget=target + 'gnullvm', files=files,
                     builderSha256=msi.digest(b'candidate'), baseBuilderSha256=msi.digest(b'base'),
                     archiveSha256=msi.digest(image), processGuard=receipt,
                     eventMessages=dict(**resource['dll'], compilerSha256=msi.digest(encoded(resource))))
        path.write_bytes(encoded(facts).replace(b'\n', b'\r\n'))
        payload = {name + '.zip': image, 'process-guard/compiler.json': encoded(receipt),
                   'process-guard/' + msi.GUARD: guard, 'message-resource/compiler.json': encoded(resource),
                   'message-resource/' + msi.MESSAGE: event}
        if arch == 'x64':
            payload['windows-package.json'] = encoded(dict(
                revision=self.revision, packageSha256=msi.digest(image), repeatSha256=msi.digest(image),
                entries={k: v for k, v in files.items() if k != 'SHA256SUMS'}))
        installed = files | {msi.MESSAGE: msi.digest(event)}
        rows = {k: dict(sha256=v, sha1=self.generator.spdx_sha1(k.encode()), cabinetId=k, directory='test')
                for k, v in installed.items()}
        project = self.evidence(facts, rows, resource)
        apps = {k: v for k, v in files.items() if k not in self.generator.DOCUMENT_LICENSES}
        project['applications'] = dict(sha256=apps)
        inventory = dict(revision=self.revision, msiSha256=facts['sha256'], portableSha256=msi.digest(image),
                         installed=rows, projectLicenseEvidence=project,
                         installerAction=dict(sha256=msi.digest(guard), sourceCommit=self.revision,
                                              license=self.generator.PROJECT_LICENSE,
                                              receiptSha256=msi.digest(encoded(receipt))))
        portable = encoded(dict(creationInfo=dict(created='2026-01-01T00:00:00Z',
                                                  creators=['Tool: immich-folder-watch-portable-sbom']),
                                documentDescribes=['SPDXRef-PortablePackage'], documentNamespace='urn:test:' + arch,
                                packages=[dict(name=name, versionInfo=self.revision)]))
        self.originals[image] = portable, project['applications']
        companion = {'inventory.json': (json.dumps(inventory, indent=2, sort_keys=True) + '\n').encode(),
                     'portable.spdx.json': portable,
                     'project/message-compiler.json': encoded(resource), 'project/Messages.mc': b'messages',
                     'project/process-guard.json': encoded(receipt), 'project/process_guard.py': b'builder',
                     'project/process_guard.rs': b'source'}
        installer = self.generator.spdx_document(facts, rows, guard, portable, b'messages', companion, project)
        companion['installer.spdx.json'] = (json.dumps(installer, indent=2, sort_keys=True) + '\n').encode()
        return payload, companion

    def downloads(self, *, change=None, bad_manifest=False, link=None, mutate=None):
        parent = Path(tempfile.mkdtemp(dir=self.root)) if mutate else self.root
        for arch, label in msi.LABELS.items():
            directory = self.inputs(arch, parent=parent)
            payload, companion = self.artifacts(arch, directory)
            if mutate:
                mutate(arch, payload, companion)
            self.package('windows-payload-' + arch, payload)
            msi.stage('stage', arch, directory)
            msi.stage('verify', arch, directory)
            linked = {p.name: p.read_bytes() for p in directory.iterdir()}
            self.package('windows-linked-' + arch, linked, link)
            final = {**linked, 'companion.zip': companion_zip(companion), **(change or {})}
            sums = ''.join(f'{msi.digest(final[name])}  {name}\n' for name in msi.FINAL)
            final['SHA256SUMS'] = (sums.split('  SOURCE.txt')[0] if bad_manifest else sums).encode()
            self.package('private-rust-msi-' + label, final)

    def check(self):
        return msi.check(self.root, self.records, self.revision)

    def test_require_the_matching_wix_sources_beside_both_installers(self):
        # Supply only the pinned project text files, without an upstream download or SDK.
        project = Path(msi.__file__).resolve().parents[4]

        def blob(command, kind, ref):
            revision, path = ref.split(':', 1)
            self.assertEqual((command, kind, revision), ('cat-file', 'blob', self.revision))
            raw = (project / path).read_bytes().replace(b'\r\n', b'\n')
            return raw + b'changed' if path.endswith(changed) else raw

        changed = ()
        with patch.object(msi, 'git', side_effect=blob):
            text = msi.wix_directions(self.revision, self.binder)
            for key in ('generatorSha256', 'sourceSha256'):
                with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'SDK source or generator'):
                    msi.wix_directions(self.revision, self.binder | {key: 'f'*64})
            for changed in ('wix-edited-recipes.sha256', 'WiX-6.0.2-LICENSE.txt', 'wix_git_texts.py',
                            'wix_candidate_sources.py'):
                with self.subTest(changed=changed), self.assertRaisesRegex(ValueError, 'recipe'):
                    msi.wix_directions(self.revision, self.binder)
        for item in ('wixtoolset/wix/tree/b3f340393117094a75ea8ced77f2357e4aa095e7',
                     'WiX-6.0.2-LICENSE.txt', 'wix-edited-recipes.sha256', 'wix_git_texts.py texts',
                     'wix_candidate_sources.py --original-texts', 'dotnet/standard/18a36291',
                     'acc6e384e4a2f9cbd61426ff1cebbd31ae92fdc57d3c3de5445275260ac03c11  SHA256SUMS',
                     self.binder['generatorSha256'] + '  adapted/', 'GenerateDatabaseCommand.cs',
                     'app.config', 'MS-RL', 'OSMFEULA.txt', 'notices/SimpleJson.txt'):
            self.assertIn(item, text)
        self.format.return_value = 2
        with patch.object(msi, 'wix_directions', return_value=text):
            self.downloads()
            self.assertEqual(set(self.check()), set(msi.LABELS))
            for arch in msi.LABELS:
                self.assertIn(text.encode(), (self.root / arch / 'SOURCE.txt').read_bytes())
            self.format.return_value = 1
            with self.assertRaisesRegex(ValueError, 'directions'):
                self.check()

    def test_require_the_same_project_beside_both_payload_dll_pairs(self):
        import candidate_binaries

        def attach(arch, payload, companion):
            payload.update(candidate_binaries.payload_evidence(
                self.revision, arch, self.records[msi.PROJECT], payload.__getitem__))

        self.workflow.return_value = b'candidate_binaries.py payload'
        self.downloads(mutate=attach)
        self.assertEqual(set(self.check()), set(msi.LABELS))
        for target in msi.LABELS:
            def other_project(arch, payload, companion):
                attach(arch, payload, companion)
                if arch == target:
                    payload['SOURCE.txt'] = payload['SOURCE.txt'].replace(b'artifacts/321', b'artifacts/322')

            self.downloads(mutate=other_project)
            with self.subTest(target=target), self.assertRaisesRegex(ValueError, 'payload source'):
                self.check()

    def test_both_downloads_use_the_original_project_and_committed_license(self):
        self.downloads()
        report = self.check()
        for arch in ('x64', 'arm64'):
            root = self.root / arch
            text = (root / 'SOURCE.txt').read_bytes()
            self.assertNotIn(b'\r', text)
            self.assertNotIn(b'wix_candidate_sources.py', text)
            self.assertEqual((root / 'LICENSE').read_bytes(), b'project terms\n')
            for item in ('actions/runs/789/artifacts/321', self.records[msi.PROJECT]['archive'],
                         self.records[msi.PROJECT]['sha256'], 'windows-support-' + arch, 'wix-candidate-rebuild.md',
                         'windows-x64-sources-' if arch == 'x64' else 'arm64-experimental'):
                self.assertIn(item, text.decode())
            self.assertEqual(report[arch], dict(
                revision=self.revision, sourceId=321, version='0.2.2', container={'fixture': True}, directionsSha256=msi.digest(text),
                licenseSha256=msi.digest(b'project terms\n'),
                sdkSha256=self.sdk, sdkReceiptSha256=msi.digest((root / 'sdk.json').read_bytes()),
                hostSha256=msi.digest((root / 'host.json').read_bytes()),
                portableSha256=msi.digest(('immich-folder-watch-windows-' + arch).encode()),
                buildSha256=msi.digest((root / 'build.json').read_bytes()),
                msiSha256=msi.digest((root / 'prototype.msi').read_bytes())))
        self.assertEqual(self.verify_sdk.call_count, 6)

    def test_reject_an_unverified_installer_despite_matching_companion(self):
        self.downloads()
        self.readback.side_effect = ValueError('Different installed cabinet inventory')
        with self.assertRaisesRegex(ValueError, 'cabinet inventory'):
            self.check()
        raw, facts, inventory, guard = self.readback.call_args.args
        self.assertEqual(msi.digest(raw), facts['sha256'])
        self.assertEqual(msi.digest(guard), inventory['installerAction']['sha256'])
        self.assertEqual(facts['sha256'], inventory['msiSha256'])

    def test_reject_invalid_host_or_unreviewed_compiler_before_upload(self):
        root = self.inputs('arm64')
        for change in (dict(runner='self-hosted'), dict(imageVersion=''), dict(image='linux'),
                       dict(product='Community'), dict(channel='Preview'), dict(installationVersion='18.12.1.0'),
                       dict(displayVersion=''), dict(extra='ignored')):
            (root / 'host.json').write_bytes(encoded(self.host | change))
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, 'Visual Studio'):
                msi.stage('stage', 'arm64', root)
        (root / 'host.json').write_bytes(encoded(self.host))
        self.verify_sdk.side_effect = ValueError('Different VC or Windows SDK tools')
        with self.assertRaisesRegex(ValueError, 'Different VC'):
            msi.stage('stage', 'arm64', root)
        self.assertEqual({p.name for p in root.iterdir()}, set(msi.LINKED))

    def test_reject_inconsistent_binder_and_sdk_payload(self):
        for arch in msi.LABELS:
            for change in (dict(sdkSha256='0'*64), dict(files={'program': 'e'*64}),
                           *(dict(sourceBinder=self.binder | {key: 'changed'}) for key in self.binder)):
                root = self.inputs(arch, **change)
                with self.subTest(arch=arch, change=change), self.assertRaisesRegex(ValueError, 'SDK'):
                    msi.stage('stage', arch, root)
            root = self.inputs(arch)
            path = root / 'sdk.json'
            sdk = json.loads(path.read_bytes())
            sdk['binding']['targets'][arch]['sha256'] = msi.digest((root / 'prototype.msi').read_bytes())
            path.write_bytes(encoded(sdk))
            with self.assertRaisesRegex(ValueError, 'product SDK'):
                msi.stage('stage', arch, root)

    def test_import_rechecks_sdk_despite_matching_outer_digests(self):
        self.downloads()
        self.verify_sdk.side_effect = ValueError('Different SDK layout')
        with self.assertRaisesRegex(ValueError, 'SDK layout'):
            self.check()

    def test_reject_wrong_build_before_writing(self):
        for change in (dict(version='0.2.1'), dict(revision='a'*40), dict(architecture='arm64'),
                       dict(experimental=True), dict(sha256='a'*64), dict(repeatedSha256='b'*64)):
            root = self.inputs('x64', **change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                msi.stage('stage', 'x64', root)
            self.assertEqual({p.name for p in root.iterdir()}, set(msi.LINKED))

    def test_reject_malformed_or_changed_reference_and_refuse_overwrite(self):
        root = self.inputs('arm64')
        for env in (dict(SOURCE_ID='0'), dict(GITHUB_RUN_ID='-1'), dict(SOURCE_DIGEST='invalid')):
            with self.subTest(env=env), patch.dict(os.environ, **env), self.assertRaises(ValueError):
                msi.stage('stage', 'arm64', root)
        msi.stage('stage', 'arm64', root)
        with self.assertRaisesRegex(ValueError, 'Unexpected linked'):
            msi.stage('stage', 'arm64', root)
        with patch.dict(os.environ, SOURCE_ID='322'), self.assertRaisesRegex(ValueError, 'SOURCE.txt'):
            msi.stage('verify', 'arm64', root)
        (root / 'LICENSE').write_bytes(b'altered')
        with self.assertRaisesRegex(ValueError, 'LICENSE'):
            msi.stage('verify', 'arm64', root)

    def test_reject_other_source_and_run_on_import(self):
        self.downloads()
        with patch.dict(self.records[msi.PROJECT], id=999), self.assertRaisesRegex(ValueError, 'directions'):
            self.check()
        with patch.dict(self.records['windows-linked-arm64'], run=999), self.assertRaisesRegex(ValueError, 'run'):
            self.check()
        with patch.dict(self.records['windows-payload-x64'], run=999), self.assertRaisesRegex(ValueError, 'run'):
            self.check()

    def test_reject_different_payload_despite_valid_outer_digests(self):
        for target in msi.LABELS:
            for name, error in [(f'immich-folder-watch-windows-{target}.zip', 'portable payload'),
                                ('process-guard/process-guard.dll', 'process guard'),
                                ('message-resource/ImmichFolderWatchMessages.dll', 'message resource')]:
                def change(arch, payload, companion):
                    if arch == target:
                        payload[name] += b'changed'
                self.downloads(mutate=change)
                with self.subTest(target=target, name=name), self.assertRaisesRegex(ValueError, error):
                    self.check()

    def test_reject_changed_x64_package_record(self):
        def change(arch, payload, companion):
            if arch == 'x64':
                record = json.loads(payload['windows-package.json'])
                payload['windows-package.json'] = encoded(record | dict(entries={}))
        self.downloads(mutate=change)
        with self.assertRaisesRegex(ValueError, 'portable receipt'):
            self.check()

    def test_reject_mixed_companion_with_updated_final_manifest(self):
        for name, error in [('inventory.json', 'inventory'), ('project/process_guard.rs', 'sources'),
                            ('installer.spdx.json', 'SPDX'), ('portable.spdx.json', 'SPDX')]:
            swapped = {}

            def change(arch, payload, companion):
                if arch == 'x64':
                    swapped.update(companion)
                elif name == 'project/process_guard.rs':
                    companion[name] = b'changed source'
                else:
                    companion[name] = swapped[name]

            self.downloads(mutate=change)
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, error):
                self.check()

    def test_require_committed_sources_despite_consistent_companion_and_receipts(self):
        self.downloads()
        git = msi.git
        for filename in ('candidate.py', 'build.py', 'named_imports.py', 'process_guard.py', 'process_guard.rs',
                         'Messages.mc'):
            def changed(*args):
                raw = git(*args)
                return raw + b'changed' if args[-1].endswith('/' + filename) else raw

            with self.subTest(filename=filename), patch.object(msi, 'git', side_effect=changed), \
                    self.assertRaisesRegex(ValueError, 'committed MSI source .*' + filename):
                self.check()

    def test_refuse_unreviewed_claims_in_the_inventory(self):
        for field, value in [('distributionApproved', True), ('licenseConcluded', 'MIT')]:
            def change(arch, payload, companion):
                report = json.loads(companion['inventory.json'])
                report[field] = value
                companion['inventory.json'] = (json.dumps(report, indent=2, sort_keys=True) + '\n').encode()

            self.downloads(mutate=change)
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, 'inventory fields'):
                self.check()

    def test_reject_rewritten_installer_spdx_with_refreshed_manifest(self):
        for target in msi.LABELS:
            for alter in (lambda d: d['packages'][0].update(licenseConcluded='MIT'),
                          lambda d: d['files'][0].update(licenseConcluded='NONE'),
                          lambda d: d['files'].pop(),
                          lambda d: d['relationships'].pop(),
                          lambda d: d['externalDocumentRefs'].clear(),
                          lambda d: d['hasExtractedLicensingInfos'].clear()):
                def change(arch, payload, companion):
                    if arch == target:
                        name = 'installer.spdx.json'
                        doc = json.loads(companion[name])
                        alter(doc)
                        companion[name] = (json.dumps(doc, indent=2, sort_keys=True) + '\n').encode()

                self.downloads(mutate=change)
                with self.subTest(arch=target, alter=alter), self.assertRaisesRegex(ValueError, 'SPDX'):
                    self.check()

    def test_reject_changed_portable_and_application_evidence(self):
        for target in ('portable', 'applications'):
            def change(arch, payload, companion):
                if target == 'portable':
                    companion['portable.spdx.json'] += b' '
                else:
                    report = json.loads(companion['inventory.json'])
                    report['projectLicenseEvidence']['applications']['other'] = True
                    companion['inventory.json'] = encoded(report)
            self.downloads(mutate=change)
            with self.subTest(target=target), self.assertRaisesRegex(ValueError, 'portable SPDX|license evidence'):
                self.check()

    def test_reject_changed_license_evidence_with_intact_spdx(self):
        def change(arch, payload, companion):
            report = json.loads(companion['inventory.json'])
            report['projectLicenseEvidence']['documentGrant'] = 'other'
            companion['inventory.json'] = encoded(report)
        self.downloads(mutate=change)
        with self.assertRaisesRegex(ValueError, 'license evidence'):
            self.check()

    def test_reject_changed_receipt_before_inventory(self):
        root = self.inputs('arm64')
        msi.stage('stage', 'arm64', root)
        for name in ('host.json', 'sdk.json', 'build.json'):
            path = root / name
            data = path.read_bytes()
            path.write_bytes(data + b'\n')
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'SOURCE.txt'):
                msi.stage('verify', 'arm64', root)
            path.write_bytes(data)

    def test_reject_updated_manifest_with_different_link_input(self):
        self.downloads(change={'host.json': b'other'})
        with self.assertRaisesRegex(ValueError, 'linked and final'):
            self.check()

    def test_reject_incomplete_manifest(self):
        self.downloads(bad_manifest=True)
        with self.assertRaisesRegex(ValueError, 'manifest'):
            self.check()

    def test_reject_link_in_first_upload(self):
        self.downloads(link='LICENSE')
        with self.assertRaisesRegex(ValueError, 'members'):
            self.check()
