"""Synthetic negative controls for four-target notice comparisons."""
import copy
import io
import json
import tarfile
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import notice_inventory as audit


class NoticeTests(unittest.TestCase):
    def test_runtime_credits_and_edges_must_match_each_specific_image(self):
        target = 'x86_64-pc-windows-gnullvm'
        prefix = 'crates/windows_x86_64_gnullvm-0.52.6/'
        originals = {p: p.encode() for p in audit.native.LICENSES}
        notices = {prefix + p: data for p, data in originals.items()}
        revision = 'e' * 40
        ident = audit.fonts.elf_fonts.sbom.ident
        desktop, worker, starter = [ident('Executable', n) for n in audit.fonts.PROGRAMS[audit.fonts.WINDOWS]]

        def read(path):
            return (audit.fonts.ROOT / path).read_bytes()

        def edge(src, relation, dest):
            return dict(spdxElementId=src, relationshipType=relation, relatedSpdxElement=dest)

        with patch.dict(audit.native.LICENSES, {p: audit.sha(raw) for p, raw in originals.items()}), \
                patch.object(audit.fiat.provenance, 'git', side_effect=lambda *a: read(a[-1].split(':')[1])):
            expected = audit.native.add(notices, target, read)
            rows = [dict(name=name, SPDXID=ident('Native', name), licenseConcluded=item['licenseConcluded'],
                         sourceInfo=item['source'], versionInfo=item['version']) for name, item in expected.items()]
            edges = [edge(exe, 'STATIC_LINK', ident('Native', lib))
                     for exe in (desktop, worker) for lib in ('mingw-w64', 'libunwind')]
            edges.append(edge(ident('Native', 'windows-rs'), 'BUILD_DEPENDENCY_OF', desktop))
            doc = dict(packages=rows, relationships=edges)

            def verify():
                audit.check_native(dict(nativeComponents=expected), notices, doc, target, revision)

            verify()
            with patch.dict(rows[0], licenseConcluded='MIT'), self.assertRaisesRegex(ValueError, 'terms'):
                verify()
            with patch.dict(edges[0], spdxElementId=starter), self.assertRaisesRegex(ValueError, 'relationships'):
                verify()
            with patch.dict(notices, {expected['libunwind']['notices'][0]: b'altered'}), \
                    self.assertRaisesRegex(ValueError, 'notices'):
                verify()

    def test_installer_documents_follow_the_candidate_recipe_even_with_the_same_open_count(self):
        revision = 'e'*40
        recipe = Path(audit.msi.__file__).read_bytes()
        license_text = (audit.fonts.ROOT/'LICENSE').read_bytes()
        grant = '\n'.join(license_text.decode().splitlines()[4:6])
        payload = {name: name.encode() for name in audit.msi.build.FILES}
        payload.update({'LICENSE': license_text, 'README.md': b'Guide', 'REVISION.txt': (revision + '\n').encode()})
        payload['SHA256SUMS'] = ''.join(f'{audit.sha(payload[n])}  {n}\n'
                                       for n in sorted(payload.keys()-{'SHA256SUMS'})).encode()
        payload[audit.msi.MESSAGE] = b'resource'
        installed = {name: dict(sha256=audit.sha(data), sha1=audit.msi.spdx_sha1(data), directory='bin')
                     for name, data in payload.items()}
        rows = {name: dict(fileName='./bin/'+name, checksums=audit.msi.checksums(row['sha256'], row['sha1']),
                           licenseConcluded=audit.UNKNOWN) for name, row in installed.items()}
        rows[audit.msi.MESSAGE]['licenseConcluded'] = 'AGPL-3.0-only'
        document = dict(files=list(rows.values()), packages=[dict(licenseConcluded=audit.UNKNOWN)])
        evidence = {}

        def verify():
            return audit.installer_licenses(document, installed, revision, 'x64', evidence)

        with patch.object(audit.fiat.provenance, 'git', return_value=b'older recipe'), \
                patch.object(audit, 'PRE_DOCUMENT_REVIEW', audit.sha(b'older recipe')):
            self.assertEqual(verify(), 11)
            with patch.dict(rows['LICENSE'], licenseConcluded='AGPL-3.0-only'), self.assertRaises(ValueError):
                verify()
        with patch.object(audit.fiat.provenance, 'git', return_value=b'unknown recipe'), \
                self.assertRaisesRegex(ValueError, 'changed MSI license inventory'):
            verify()
        with patch.object(audit.fiat.provenance, 'git', side_effect=lambda *a:
                          license_text if a[-1].endswith(':LICENSE') else recipe), \
                patch.object(audit.msi.subprocess, 'check_output', return_value=b'Guide'):
            with self.assertRaisesRegex(ValueError, 'document evidence'):
                verify()
            evidence.update(audit.msi.portable_documents(revision, 'x64', installed), documentGrant=grant)
            for name, decision in audit.msi.DOCUMENT_LICENSES.items():
                rows[name]['licenseConcluded'] = decision
            ref = dict(licenseId='LicenseRef-FSF-Verbatim', extractedText=grant)
            document['hasExtractedLicensingInfos'] = [ref]
            with patch.object(audit, 'LLVM_MSI', set()), \
                    patch.object(audit, 'DOCUMENT_REVIEWS', {audit.sha(recipe)}):
                self.assertEqual(verify(), 7)
            with self.assertRaisesRegex(ValueError, 'application evidence'):
                verify()
            evidence['applications'] = dict(target=audit.candidate.APPLICATION_TARGETS['x64'],
                sha256={k: v['sha256'] for k, v in installed.items() if k.endswith(('.exe', '.json', '.zip'))})
            for name in audit.msi.build.EXES:
                rows[name + '-compiler.json']['licenseConcluded'] = 'NONE'
            rows['Start-Immich-Folder-Watch.exe']['licenseConcluded'] = 'AGPL-3.0-only'
            package, = document['packages']
            package.update(licenseDeclared='AGPL-3.0-only', licenseInfoFromFiles=[audit.UNKNOWN])
            self.assertEqual(verify(), 3)
            # Replay both prior LLVM generators under the same evidence checks.
            digest = audit.sha
            for predecessor in ('67f388ccdcbe3bd40b0c704c69f02ff137fc0590190f9bafee9bbd51157056f2',
                                '526f1a4bcc6fb4e7e3e01b9bc2166ba59afc479cb37aebc79cb2921d75008f90'):
                with patch.object(audit, 'sha', lambda raw: predecessor if raw == recipe else digest(raw)):
                    self.assertEqual(verify(), 3)
                    with patch.dict(evidence['applications'], target='msvc'), self.assertRaises(ValueError):
                        verify()
            with patch.dict(package, licenseDeclared=audit.UNKNOWN), self.assertRaises(ValueError):
                verify()
            with patch.dict(evidence['applications'], target='msvc'), self.assertRaises(ValueError):
                verify()
            with patch.dict(rows['immich-folder-watch-compiler.json'], licenseConcluded=audit.UNKNOWN), \
                    self.assertRaisesRegex(ValueError, 'file conclusion'):
                verify()
            with patch.dict(ref, extractedText='other terms'), self.assertRaisesRegex(ValueError, 'FSF'):
                verify()
            with patch.dict(rows['README.md'], licenseConcluded=audit.UNKNOWN), \
                    patch.dict(rows['immich-folder-watch.exe'], licenseConcluded='AGPL-3.0-only'), \
                    self.assertRaisesRegex(ValueError, 'file conclusion'):
                verify()
            with patch.dict(rows['SHA256SUMS'], checksums=rows['LICENSE']['checksums']), \
                    self.assertRaisesRegex(ValueError, 'digest'):
                verify()

    def test_zbus_profile_is_selected_by_commit_and_unknown_inventory_is_refused(self):
        revision = 'a' * 40
        folder = (audit.fonts.ROOT/audit.CREDITS).parent
        current = json.loads((folder/'review.json').read_bytes())['inventorySha256']
        self.assertEqual(json.loads((folder/'ordinary/profile.json').read_bytes())['priorInventorySha256'], current)
        self.assertEqual(current, audit.PROJECTED_INVENTORY)
        self.assertNotIn(current, audit.ZBUS_REVIEWS | audit.BEFORE_ZBUS)
        self.assertTrue(audit.ZBUS_REVIEWS.isdisjoint(audit.BEFORE_ZBUS))
        with patch.object(audit.fiat.provenance, 'git') as git:
            for digest in (current, audit.BEFORE_FIXTURES, audit.NINE_INVENTORY, audit.FIRST_INVENTORY, audit.AFTER_ZBUS):
                git.return_value = json.dumps(dict(inventorySha256=digest)).encode()
                self.assertIsNone(audit.zbus_required(revision))
                self.assertEqual(audit.projected_sources(revision), digest != audit.AFTER_ZBUS)
            for digest in audit.BEFORE_ZBUS | audit.ZBUS_REVIEWS:
                git.return_value = json.dumps(dict(inventorySha256=digest)).encode()
                self.assertEqual(audit.zbus_required(revision), digest in audit.ZBUS_REVIEWS)
                self.assertEqual(git.call_args.args[-1], revision + ':tools/rust-qa/combined-profile/review.json')
            git.return_value = b'{"inventorySha256":"unknown"}'
            with self.assertRaisesRegex(ValueError, 'coverage'):
                audit.zbus_required(revision)

    def test_removed_validators_require_linux_only_backport_and_original_grant(self):
        path = 'tools/rust-qa/gui/flatpak-accessibility/atspi-review.json'
        grant = 'crates/atspi-common-0.13.0/LICENSE-MIT.txt'
        files = {'repository/' + path: (audit.fonts.ROOT/path).read_bytes(), grant: b'original'}
        report = json.loads(files['repository/' + path])
        changes = [dict(path=n, **r) for n, r in sorted(report['files'].items())]
        tree = dict(originalSha256=report['archiveSha256'], files=57, transformations=changes,
                    compilerTreeSha256=report['compilerTree']['sha256'])
        row = dict(compilerTree=tree, archiveSha256=report['archiveSha256'], notices=sorted(files),
                   verifiedReconstruction=report, licenseConcluded='MIT')
        packages = {'atspi-common v0.13.0': row}
        with patch.object(audit.removed, 'ATSPI_MIT', audit.sha(files[grant])):
            audit.check_zbus(packages, files, 'linux-x64', None, {})
            audit.check_zbus({}, {}, 'windows-arm64', None, {})
            for target, pkgs, members in [
                    ('linux-arm64', {}, {}), ('windows-x64', packages, files),
                    ('linux-x64', packages, {**files, grant: b'changed'}),
                    ('linux-x64', packages, {**files, 'crates/zbus-lockstep-0.5.2/LICENSE': b'old'}),
                    ('windows-x64', {}, {'source-notices/' + audit.ZBUS_CREDIT['sha256'] + '.txt': b'old'})]:
                with self.assertRaises(ValueError):
                    audit.check_zbus(pkgs, members, target, None, {})
            for name in audit.removed.REMOVED:
                with self.assertRaisesRegex(ValueError, 'Retired compiler'):
                    audit.check_zbus({name+' v1.0': {}}, {}, 'windows-x64', None, {})
            changes.pop()
            with self.assertRaisesRegex(ValueError, 'compiler tree'):
                audit.check_zbus(packages, files, 'linux-x64', None, {})

    def test_zbus_historical_absence_and_exact_linux_only_ownership(self):
        credit, terms = audit.ZBUS_CREDIT['sha256'], audit.ZBUS_TERMS['sha256']
        path, label = ('source-notices/' + value + '.txt' for value in (credit, terms))
        texts = {credit: b'example paragraph', terms: b'example terms'}
        source = dict(sha256=audit.ZBUS_README, ranges=[audit.ZBUS_TERMS])
        row = dict(archiveSha256=audit.ZBUS_CRATE, compilerTree={}, licenseConcluded=audit.UNKNOWN,
                   notices=[label], sourceAttributions={'README.md': source})
        packages = {audit.ZBUS: row}
        files = {label: texts[terms]}
        check = audit.check_zbus
        for arch in ('x64', 'arm64'):
            self.assertFalse(check(packages, files, 'linux-' + arch, False, texts)['packaged'])
            for required in (False, True):
                self.assertFalse(check({}, {}, 'windows-' + arch, required, texts)['packaged'])
                with self.assertRaises(ValueError):
                    check(packages, files, 'windows-' + arch, required, texts)
        with self.assertRaises(ValueError):
            check(packages, files, 'linux-x64', True, texts)
        row['notices'].append(path)
        files[path] = texts[credit]
        with self.assertRaises(ValueError):
            check(packages, files, 'linux-x64', True, texts)
        source['ranges'].insert(0, audit.ZBUS_CREDIT)
        for arch in ('x64', 'arm64'):
            self.assertTrue(check(packages, files, 'linux-' + arch, True, texts)['packaged'])
        for owners, members, required in [
                (packages, files, False),
                (packages, {**files, path: texts[credit] + b'\n'}, True),
                (packages, {**files, 'extra': texts[credit]}, True),
                (packages, {**files, label: b'changed'}, True),
                ({**packages, 'other v1': dict(notices=[path])}, files, True),
                ({audit.ZBUS: dict(row, archiveSha256='0'*64)}, files, True),
                ({audit.ZBUS: dict(row, licenseConcluded='MIT')}, files, True)]:
            with self.assertRaises(ValueError):
                check(owners, members, 'linux-x64', required, texts)

    def test_dep5_is_bound_to_original_owner_and_bytes(self):
        path = 'crates/half-2.7.1/.reuse/dep5'
        data = b'Files: *\r\n'
        row = dict(archiveSha256=audit.HALF_ARCHIVE, notices=[path])
        with patch.object(audit, 'HALF_DEP5', audit.sha(data)):
            self.assertEqual(audit.check_reuse({audit.HALF: row}, {path: data}), audit.sha(data))
            for packages, content in [({'other': row}, data), ({audit.HALF: dict(row, notices=[])}, data),
                                      ({audit.HALF: row}, data.replace(b'\r', b''))]:
                with self.assertRaisesRegex(ValueError, 'REUSE'):
                    audit.check_reuse(packages, {path: content})

    def setUp(self):
        self.text = audit.sha(b'license')
        self.path = 'source-notices/' + self.text + '.txt'
        self.hashes = {self.path: self.text}
        self.row = dict(notices=[self.path], sourceAttributions={'x': dict(ranges=[dict(sha256=self.text)])},
                        licenseDeclared='MIT', licenseConcluded=audit.UNKNOWN, reviewedTopLevelLicense='MIT',
                        compilerTree=dict(files=2), archiveSha256='a'*64, upstreamArchive='upstream', sourceInfo='crate')
        self.manifest = dict(packages={'example v1': self.row}, notices=self.hashes)
        self.package = dict(name='example', versionInfo='1', SPDXID='SPDXRef-Cargo-example', sourceInfo='crate',
                            licenseDeclared='MIT', licenseConcluded=audit.UNKNOWN, downloadLocation='upstream',
                            checksums=audit.msi.checksums('a'*64))

    def test_shader_only_evidence_requires_the_exact_replacement_grant_and_receipt(self):
        kit = audit.kit_source
        prefix = kit.EGUI
        key = 'egui-wgpu v0.37.0'
        names = ['repository/rust/audit/notices/' + path for path in ('egui-MIT', 'samples-8.md')]
        notices = {n: audit.sha((audit.fonts.ROOT/n.removeprefix('repository/')).read_bytes()) for n in names}
        receipt = dict(archiveSha256=kit.DERIVED[prefix], reviewSha256=audit.sha(kit.REVIEW.read_bytes()))
        files, tree = audit.PROJECTED_TREES[prefix]
        compiler = dict(files=files, compilerTreeSha256=tree, originalSha256=kit.PINS[prefix],
                        transformations=kit.changes(prefix))
        shaders = {'src/egui.wgsl': 'a227b209c9cfe5129927ac4dacc4a4790c28c07592943d62e101c131083af925',
                   'src/texture_copy.wgsl': 'b5f7873cceca89e13932ce8d32e487feed2124f414e9959fc7dbe4a5d33939c6'}
        row = dict(self.row, archiveSha256=kit.PINS[prefix], compilerTree=compiler, notices=names,
                   sourceProjection=receipt, verifiedReconstruction=receipt, retainedShaderInputs=shaders)
        del row['sourceAttributions']
        package = dict(self.package, name='egui-wgpu', versionInfo='0.37.0', checksums=[], downloadLocation=audit.UNKNOWN)

        def verify(record, texts=notices):
            return audit.cargo_rows(dict(packages={key: record}, notices=texts), [package])

        self.assertEqual(verify(row), {key: row})
        for field, value in [('retainedShaderInputs', {'src/egui.wgsl': '0'*64}),
                             ('verifiedReconstruction', {}), ('notices', names[1:]),
                             ('reviewedTopLevelLicense', 'Apache-2.0')]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                verify(dict(row, **{field: value}))
        with self.assertRaises(ValueError):
            verify(row, {**notices, names[1]: 'a'*64})

    def test_supply_list_refuses_mixed_revisions_and_changed_archive_bytes(self):
        revision = '0'*40
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'archives').mkdir()
            (root/'checks').mkdir()
            receipt = audit.candidate_receipt
            self.enterContext(patch.object(receipt, 'workflow', return_value=b''))
            kinds = sorted(receipt.expected_names(revision))
            rows = {kind: dict(run=1, id=i, archive=f'{kind}-{revision}.zip', sha256=self.text)
                    for i, kind in enumerate(kinds, 1)}
            (root/'checks/archives.sha256').write_text(''.join(f"{self.text}  {r['archive']}\n" for r in rows.values()))
            verified = root/'verified.json'
            verified.write_text(json.dumps(rows))
            archive, used = audit.originals(verified, revision)
            path = root/'archives'/rows[kinds[0]]['archive']
            path.write_bytes(b'license')
            self.assertEqual(archive(kinds[0]), path)
            self.assertEqual(used[kinds[0]]['sha256'], self.text)
            path.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'Different Actions archive'):
                archive(kinds[0])
            with self.assertRaisesRegex(ValueError, 'Actions list'):
                audit.originals(verified, '1'*40)
            rows.pop(kinds[9])
            verified.write_text(json.dumps(rows))
            with self.assertRaisesRegex(ValueError, 'Actions list'):
                audit.originals(verified, revision)

    def test_match_exact_cargo_row_and_license(self):
        self.assertEqual(audit.cargo_rows(self.manifest, [self.package]), self.manifest['packages'])
        for changed in [[], [self.package]*2, [dict(self.package, licenseConcluded='MIT')],
                        [dict(self.package, sourceInfo='other')], [dict(self.package, checksums=[])]]:
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                audit.cargo_rows(self.manifest, changed)

    def test_upstream_notice_requires_the_git_original_and_its_own_cargo_row(self):
        key, path = 'example v1', 'rust/audit/notices/example-1-original'
        member = 'repository/' + path
        files = {member: b'license'}
        rows = {key: dict(notices=[member])}
        entry = f'100644 blob {"a"*40}\t{path}\0'.encode()
        with patch.object(audit, 'PORT_NOTICES', {key: {'original': self.text}}), \
                patch.object(audit.subprocess, 'check_output') as git:
            git.return_value = b''
            self.assertEqual(audit.check_ports('0'*40, {}, {}, 'linux-x64'), {})
            with self.assertRaisesRegex(ValueError, 'Unexpected upstream notice'):
                audit.check_ports('0'*40, rows, files, 'linux-x64')
            git.return_value = entry.replace(b'100644', b'120000')
            with self.assertRaisesRegex(ValueError, 'upstream notice mode'):
                audit.check_ports('1'*40, rows, files, 'linux-x64')
            git.side_effect = [entry, b'license']
            self.assertEqual(audit.check_ports('1'*40, rows, files, 'linux-x64'), {key: {member: self.text}})
            for packages, texts, original in [
                ({}, {}, b'license'), ({}, files, b'license'),
                ({'other v1': rows[key]}, files, b'license'),
                (dict(rows, other=rows[key]), files, b'license'),
                (rows, {member: b'license\r\n'}, b'license'),
                (rows, {member: b'changed'}, b'changed'),
            ]:
                git.side_effect = [entry, original]
                with self.subTest(packages=packages, texts=texts), self.assertRaisesRegex(ValueError, 'upstream notice'):
                    audit.check_ports('1'*40, packages, texts, 'linux-x64')

    def test_linux_header_is_required_only_for_the_two_linux_packages(self):
        key = 'xkbcommon-dl v0.4.2'
        path = 'rust/audit/notices/xkbcommon-dl-0.4.2-libxkbcommon-header'
        member = 'repository/' + path
        entry = f'100644 blob {"a"*40}\t{path}\0'.encode()
        rows = {key: dict(notices=[member])}
        files = {member: b'license'}
        with patch.object(audit, 'PORT_NOTICES', {key: {'libxkbcommon-header': self.text}}), \
                patch.object(audit.subprocess, 'check_output') as git:
            for arch in ['x64', 'arm64']:
                git.side_effect = [entry, b'license']
                self.assertIn(key, audit.check_ports('1'*40, rows, files, 'linux-' + arch))
                git.side_effect = [entry, b'license']
                with self.assertRaisesRegex(ValueError, 'upstream notice'):
                    audit.check_ports('1'*40, {}, {}, 'linux-' + arch)
                git.side_effect = None
                git.return_value = entry
                self.assertEqual(audit.check_ports('1'*40, {}, {}, 'windows-' + arch), {})
                for owners, texts in [(rows, {}), ({}, files), ({'other v1': rows[key]}, {})]:
                    with self.assertRaisesRegex(ValueError, 'Linux upstream notice'):
                        audit.check_ports('1'*40, owners, texts, 'windows-' + arch)

    def test_reconstructed_tree_must_not_claim_the_upstream_archive(self):
        for field in [self.row, self.row['compilerTree']]:
            field['transformations' if field is not self.row else 'verifiedReconstruction'] = ['changed']
            with self.assertRaisesRegex(ValueError, 'modified source'):
                audit.cargo_rows(self.manifest, [self.package])
            audit.cargo_rows(self.manifest, [dict(self.package, checksums=[], downloadLocation=audit.UNKNOWN)])
            self.row.pop('verifiedReconstruction', None)

    def test_receipt_only_and_transformed_sources_keep_target_manifest_hashes(self):
        receipt = dict(files=2, sha256='c'*64, patchCommit='b'*40)
        gui = dict(self.row, compilerTree=dict(files=2, sha256='c'*64),
                   verifiedReconstruction=receipt, sourceInfo='upstream with reviewed changes; '
                   + json.dumps(receipt, sort_keys=True, separators=(',', ':')))
        tree = dict(originalSha256='a'*64, transformations=[dict(path='README.md')])
        filtered = dict(self.row, compilerTree=tree, licenseConcluded='MIT')
        patched = dict(gui, compilerTree=tree)
        packages = dict(gui=gui, patched=patched, filtered=filtered, original=self.row)
        before = copy.deepcopy(packages)
        changed = audit.modified_sources(packages)
        self.assertEqual(packages, before)
        self.assertEqual(set(changed), {'gui', 'patched', 'filtered'})
        self.assertEqual(changed['filtered']['licenseConcluded'], 'MIT')
        self.assertNotIn('verifiedReconstruction', changed['filtered'])
        self.assertEqual(changed['filtered']['compilerTree'], tree)
        self.assertEqual(changed['patched']['compilerTree'], tree)
        open_rows = audit.worksheet({'linux-x64': ({'gui': gui, 'patched': patched}, self.hashes)})
        for key in open_rows:
            self.assertEqual(changed[key]['licenseConcluded'], audit.UNKNOWN)
            self.assertEqual(changed[key]['verifiedReconstruction'], receipt)
            self.assertEqual(changed[key]['manifestRowSha256'], open_rows[key]['manifestRowSha256']['linux-x64'])
        self.assertNotEqual(changed['gui']['manifestRowSha256'], changed['patched']['manifestRowSha256'])

    def test_modified_sources_refuse_missing_or_conflicting_receipts(self):
        source = 'upstream with reviewed changes; {"files":2}'
        for row in [dict(self.row, sourceInfo=source),
                    dict(self.row, verifiedReconstruction=dict(files=2)),
                    dict(self.row, sourceInfo=source, verifiedReconstruction=dict(files=3))]:
            with self.subTest(row=row), self.assertRaisesRegex(ValueError, 'reconstruction'):
                audit.modified_sources({'example v1': row})
        tree = dict(originalSha256='c'*64, transformations=[dict(path='README.md')])
        with self.assertRaisesRegex(ValueError, 'modified source archive'):
            audit.modified_sources({'example v1': dict(self.row, compilerTree=tree)})

    def test_excerpt_bytes_and_protocol_text_are_bound_to_this_row(self):
        audit.check_texts('example', self.row, self.hashes)
        with self.assertRaisesRegex(ValueError, 'source excerpts'):
            audit.check_texts('example', self.row, {self.path: 'b'*64})
        grant = dict(protocolXml=['protocol.xml'], protocolGrants={'protocol.xml': dict(text='license')},
                     notices=['protocol.xml', 'license'])
        texts = {'protocol.xml': 'a'*64, 'license': self.text}
        audit.check_texts('protocol', grant, texts)
        grant['notices'].remove('license')
        with self.assertRaisesRegex(ValueError, 'protocol grant'):
            audit.check_texts('protocol', grant, texts)

    def test_only_target_selection_can_differ_in_shared_ring_rows(self):
        left = ({audit.RING: self.row}, self.hashes)
        right = copy.deepcopy(left)
        right[0][audit.RING]['ringTargetSelection'] = {'kind': 'arm'}
        self.assertEqual(audit.compare(left, right)['differences'], {audit.RING: ['ringTargetSelection']})
        worksheet = audit.worksheet(dict(first=left, second=right))
        self.assertEqual(len(set(worksheet[audit.RING]['manifestRowSha256'].values())), 2)
        right[0][audit.RING]['reviewedTopLevelLicense'] = 'other'
        with self.assertRaisesRegex(ValueError, 'shared row'):
            audit.compare(left, right)
        with self.assertRaisesRegex(ValueError, 'shared notice'):
            audit.compare(left, (left[0], {self.path: 'c'*64}))

    def test_ring_requires_correct_target_and_original_authors(self):
        rule = audit.fiat.provenance.source_notices
        build = b'build recipe'
        raw = {'build.rs': build, audit.fiat.FIAT: b'AUTHORS file'}
        row = dict(ringSourceInputs={'build.rs': audit.sha(build)}, ringTargetSelection={'generatedFrom': {}},
                   notices=[audit.AUTHORS])
        with patch.object(rule, 'ring_targets', return_value={'arm64': {'generatedFrom': {'a': 'b'}},
                                                              'x64': {'generatedFrom': {}}}), \
                patch.object(audit.fiat, 'metadata', return_value={'crateSha256': 'a'*64}), \
                patch.object(audit.fiat, 'notice_set', return_value={'attributedFiles': 1}):
            with self.assertRaisesRegex(ValueError, 'target-specific ring inputs'):
                audit.check_ring(raw, row, {}, {}, '0'*40, 'arm64')
            with self.assertRaisesRegex(ValueError, 'Fiat attribution'):
                audit.check_ring(raw, row, {audit.AUTHORS: b'different'}, {}, '0'*40, 'x64')


class FileReviewTests(unittest.TestCase):
    def setUp(self):
        self.body = b'// SPDX-License-Identifier: MIT\nfn run() {}'
        self.fragment = self.body.splitlines()[0]
        self.path = 'source-notices/' + audit.sha(self.fragment) + '.txt'
        self.hashes = {self.path: audit.sha(self.fragment)}
        self.source = {'src/lib.rs': dict(sha256=audit.sha(self.body), ranges=[
            dict(start=0, bytes=len(self.fragment), sha256=audit.sha(self.fragment))])}
        self.direct = {'LICENSE': audit.sha(b'MIT')}

    @staticmethod
    def archive(files, mode='w:gz'):
        stream = io.BytesIO()
        with tarfile.open(fileobj=stream, mode=mode) as tar:
            for name, body in files:
                item = tarfile.TarInfo(name)
                item.size = len(body)
                tar.addfile(item, io.BytesIO(body))
        return stream.getvalue()

    def compare(self, *extra):
        raw = self.archive([('sample-1/LICENSE', b'MIT'), ('sample-1/src/lib.rs', self.body), *extra])
        return audit.check_fragments(raw, 'sample-1', self.direct, self.source, self.hashes)

    def test_file_observation_requires_the_original_and_the_excerpt(self):
        record = self.compare()
        self.assertEqual(record['src/lib.rs']['observedSpdxLines'], ['MIT'])
        self.body += b' '
        with self.assertRaisesRegex(ValueError, 'source checksum'):
            self.compare()
        self.body = self.body[:-1]
        self.hashes[self.path] = audit.sha(b'changed')
        with self.assertRaisesRegex(ValueError, 'packaged source excerpt'):
            self.compare()

    def test_missing_repeated_or_different_notice(self):
        with self.assertRaisesRegex(ValueError, 'Unexpected source member'):
            self.compare(('sample-1/LICENSE', b'MIT'))
        self.direct['COPYING'] = self.direct['LICENSE']
        with self.assertRaisesRegex(ValueError, 'Missing original'):
            self.compare()
        self.direct['LICENSE'] = audit.sha(b'CHANGED')
        with self.assertRaisesRegex(ValueError, 'Different direct'):
            self.compare()

    def test_out_of_bounds_excerpt(self):
        self.source['src/lib.rs']['ranges'][0]['start'] = len(self.body)
        with self.assertRaisesRegex(ValueError, 'byte range'):
            self.compare()

    def test_license_from_another_crate_has_one_origin(self):
        grant = 'crates/provider-1/LICENSE'
        hashes = {grant: audit.sha(b'MIT')}
        first = self.archive([('provider-1/LICENSE', b'MIT')])
        second = self.archive([('consumer-2/README', b'example')])

        def row(raw):
            return dict(archiveSha256=audit.sha(raw), compilerTree={}, reviewedTopLevelLicense='MIT',
                        licenseConcluded=audit.UNKNOWN, notices=[grant])

        rows = {'provider v1': row(first), 'consumer v2': row(second)}
        with tempfile.TemporaryDirectory() as work:
            kit = Path(work)/'sources.tar'

            def review(*inputs):
                kit.write_bytes(self.archive(inputs, 'w'))
                return audit.review_sources(kit, '0'*40, {'test': (rows, hashes)})

            provider = ('cache/provider-1.crate', first)
            consumer = ('cache/consumer-2.crate', second)
            self.assertEqual(review(provider, consumer)['consumer v2']['notices'], hashes)
            with self.assertRaisesRegex(ValueError, 'archives missing'):
                review(consumer)
            with self.assertRaisesRegex(ValueError, 'Ambiguous input'):
                review(provider, consumer, provider)
            with self.assertRaisesRegex(ValueError, 'Different original crate'):
                review((provider[0], second), consumer)


class SourceCreditTests(unittest.TestCase):
    def setUp(self):
        self.key = 'polling v3.11.0'
        self.text = b'// credit\r\n'
        self.body = self.text * 2
        self.digest = audit.sha(self.text)
        self.path = 'source-notices/' + self.digest + '.txt'
        self.excerpts = {self.digest: self.text}
        self.notices = {self.path: self.text}
        self.crate = FileReviewTests.archive([('polling-3.11.0/src/lib.rs', self.body)])
        self.file = dict(sha256=audit.sha(self.body), ranges=[
            dict(start=start, bytes=len(self.text), sha256=self.digest) for start in (0, len(self.text))])
        self.credit = dict(archiveSha256=audit.sha(self.crate), files={'src/lib.rs': self.file})
        self.row = dict(archiveSha256=self.credit['archiveSha256'], compilerTree={}, notices=[self.path],
                        sourceAttributions=copy.deepcopy(self.credit['files']))

    def test_candidate_git_tree_selects_the_pinned_credit_review(self):
        revision = 'a' * 40
        entry = f'100644 blob {"b"*40}\t{audit.CREDITS}\0'.encode()
        data = (audit.fonts.ROOT/audit.CREDITS).read_bytes()
        with patch.object(audit.subprocess, 'check_output') as git:
            git.return_value = b''
            self.assertEqual(audit.reviewed_credits(revision), {})
            git.return_value = entry.replace(b'100644', b'120000')
            with self.assertRaisesRegex(ValueError, 'credit mode'):
                audit.reviewed_credits(revision)
            git.side_effect = [entry, data + b' ']
            with self.assertRaisesRegex(ValueError, 'credit inventory'):
                audit.reviewed_credits(revision)
            git.side_effect = [entry, data]
            credits = audit.reviewed_credits(revision)
            self.assertEqual(git.call_args.args[0][-1], revision + ':' + audit.CREDITS)

        def counts(keys):
            files = [source for key in keys for source in credits[key]['files'].values()]
            spans = [span for source in files for span in source['ranges']]
            return len(keys), len(files), len(spans), len({s['sha256'] for s in spans})

        self.assertEqual(counts(credits.keys()), (45, 85, 103, 68))
        self.assertEqual(counts(credits.keys() - audit.LINUX_CREDITS), (34, 72, 85, 57))

    def test_eight_additional_comments_preserve_prior_credits_and_reuse_checks(self):
        credits = json.loads((audit.fonts.ROOT/audit.CREDITS).read_bytes())
        expected = {
            'displaydoc v0.2.7': ('src/lib.rs', [(3918, 431)]),
            'event-listener v5.4.2': ('src/lib.rs', [(39, 92), (355, 83)]),
            'proc-macro2 v1.0.107': ('src/rustc_literal_escaper.rs', [(0, 106)]),
            'thiserror v1.0.69': ('tests/test_expr.rs', [(142, 147), (1139, 31)]),
            'thiserror v2.0.21': ('tests/test_expr.rs', [(166, 147), (1163, 31)]),
        }
        self.assertEqual(expected.keys() & audit.LINUX_CREDITS, {'event-listener v5.4.2', 'thiserror v1.0.69'})
        self.assertIn(audit.credit_digest(credits), audit.fiat.provenance.REUSE_CREDIT_REVIEWS)
        # Restore the former tutorial entry before reversing the first two changes.
        self.assertEqual(audit.credit_digest(credits), audit.PROJECTED_CREDITS)
        credits.pop('vello_common v0.2.0')
        self.assertEqual(audit.credit_digest(credits), audit.NINE_CREDITS)
        self.assertNotIn('x11rb v0.13.2', credits)
        credits['x11rb v0.13.2'] = dict(archiveSha256=audit.kit_source.PINS[audit.kit_source.X11RB], files={
            'examples/tutorial.rs': dict(sha256='413dd0aef2f023d52d4bcbddd4dd5a5189c4c7a7356b5ebe78b2bbc12d8055b0',
                ranges=[dict(start=1517, bytes=296,
                             sha256='e64ed232132ff9d7ceaa43d9d24c6367b567108875ebd4948c7c5e66da1ab931')])})
        self.assertEqual(audit.credit_digest(credits), audit.FIRST_CREDITS)
        libc = credits['libc v0.2.191']['files']
        self.assertNotIn('src/unix/nto/mod.rs', libc)
        libc['src/unix/nto/mod.rs'] = dict(
            sha256='eda4d6eda067dcf7fe58c67b0cba20c2eae451a282c2e5e45bfd160265b42b2a',
            ranges=[dict(bytes=568, start=21090,
                         sha256='604e4fa61ba86206e5cdde0e93995186b4b792c5f26067a9c8ae07a7906ff3be')])
        detect = credits['libm v0.2.16']['files']['src/math/arch/x86/detect.rs']
        change, = audit.kit_source.changes(audit.kit_source.MATH)
        self.assertEqual(detect['sha256'], change['filtered_sha256'])
        detect['sha256'] = change['original_sha256']
        self.assertEqual(audit.credit_digest(credits), '61631f581c9685c51dbfb3d26d8b6dad30ebde33fdc8ea6ea04e7d26d5ee7bb5')
        texts = {}
        for key, (path, offsets) in expected.items():
            files = credits.pop(key)['files']
            self.assertEqual(set(files), {path})
            ranges = files[path]['ranges']
            self.assertEqual([(r['start'], r['bytes']) for r in ranges], offsets)
            texts[key] = [r['sha256'] for r in ranges]
        self.assertEqual(texts['thiserror v1.0.69'], texts['thiserror v2.0.21'])
        prior = 'ef213dc2147ed2ebce253d1d361405eab7300276ca927eea082a01a6dcef0685'
        self.assertEqual(audit.credit_digest(credits), prior)
        self.assertIn(prior, audit.fiat.provenance.REUSE_CREDIT_REVIEWS)

    def test_projection_receipts_and_notices_must_belong_to_each_compiled_target(self):
        kit = audit.kit_source
        notices = {'repository/' + path: (audit.fonts.ROOT/path).read_bytes()
                   for path in (audit.KIT_NOTICE, audit.KIT_REVIEW)}
        packages = {}
        for prefix, (files, tree) in audit.PROJECTED_TREES.items():
            receipt = dict(archiveSha256=kit.DERIVED[prefix], reviewSha256=audit.sha(kit.REVIEW.read_bytes()))
            compiler = dict(files=files, compilerTreeSha256=tree, originalSha256=kit.PINS[prefix],
                            transformations=kit.changes(prefix))
            packages[' v'.join(prefix.rsplit('-', 1))] = dict(archiveSha256=kit.PINS[prefix], compilerTree=compiler,
                notices=sorted(notices), sourceProjection=receipt, verifiedReconstruction=receipt.copy())
        extras = {'x11rb-credits.txt': ('x11rb ',), 'xkeysym-credits.txt': ('xkeysym ',),
                  'pxfm-credits.txt': ('pxfm ',), 'vello-credits.txt': ('vello_common ',),
                  'samples-8.md': ('egui-wgpu ', 'read-fonts ')}
        for name, prefixes in extras.items():
            path = 'rust/audit/notices/' + name
            notices['repository/' + path] = (audit.fonts.ROOT/path).read_bytes()
            for key, row in packages.items():
                if key.startswith(prefixes):
                    row['notices'].append('repository/' + path)
        windows = {key: row for key, row in packages.items() if not key.startswith(('quick-xml ', 'x11rb ', 'xkeysym '))}
        with patch.object(audit.fiat.provenance, 'git', side_effect=lambda *a:
                          (audit.fonts.ROOT/a[-1].split(':')[1]).read_bytes()):
            def check(rows=packages, platform='linux-x64', projected=True):
                selected = {k: v for k, v in notices.items() if not (
                    platform.startswith('windows') and k.startswith('repository/rust/audit/notices/x'))}
                audit.check_projections(rows, selected, platform, 'a'*40, projected)

            check()
            check(windows, 'windows-arm64')
            tutorial = 'source-notices/e64ed232132ff9d7ceaa43d9d24c6367b567108875ebd4948c7c5e66da1ab931.txt'
            with patch.dict(notices, {tutorial: b'old'}), self.assertRaisesRegex(ValueError, 'tutorial'):
                check()
            with self.assertRaises(ValueError):
                check(windows)
            with self.assertRaises(ValueError):
                check(packages, 'windows-x64')
            with self.assertRaises(ValueError):
                check(projected=False)
            with patch.dict(notices, {'repository/' + audit.KIT_NOTICE: b'changed'}), self.assertRaises(ValueError):
                check()
            for row in packages.values():
                for change in (dict(archiveSha256='0'*64), dict(sourceProjection={}), dict(verifiedReconstruction={}),
                               dict(compilerTree=dict(row['compilerTree'], transformations=[])), dict(notices=[])):
                    with patch.dict(row, change), self.assertRaises(ValueError):
                        check()

    def test_libloading_rejects_restored_native_inputs_or_changed_isc(self):
        helper = audit.kit_fixtures
        archive = 'libloading-0.8.9.crate'
        grant = 'crates/libloading-0.8.9/LICENSE'
        text = {grant: b'synthetic'}
        tree = dict(originalSha256=helper.ORIGINALS[archive], files=23, transformations=[],
                    compilerTreeSha256='6c13fa02604e1b5f908a9aedef22bc0a67e9764266c5ff23f150f54f286c96f6')
        changes = dict(modified='2026-12-22', archiveSha256=helper.REDUCED[archive],
                       removedTestFiles=helper.REMOVALS['libloading-0.8.9'])
        row = dict(archiveSha256=helper.ORIGINALS[archive], compilerTree=tree, verifiedReconstruction=changes,
                   licenseDeclared='ISC', licenseConcluded='ISC', reviewedTopLevelLicense='ISC', notices=[grant])
        packages = {'libloading v0.8.9': row}
        with patch.object(audit, 'sha', return_value='b29f8b01452350c20dd1af16ef83b598fea3053578ccc1c7a0ef40e57be2620f'):
            audit.check_fixture_notices(packages, text)
            for change in (dict(retainedNativeInputs={}), dict(compilerTree=dict(tree, files=25)),
                           dict(verifiedReconstruction=dict(changes, removedTestFiles={})), dict(licenseConcluded='MIT')):
                with patch.dict(row, change), self.assertRaisesRegex(ValueError, 'ISC notice'):
                    audit.check_fixture_notices(packages, text)
            with self.assertRaisesRegex(ValueError, 'ISC notice'):
                audit.check_fixture_notices(dict(packages, **{'wit-bindgen v0.57.1': {}}), text)
        with self.assertRaisesRegex(ValueError, 'ISC notice'):
            audit.check_fixture_notices(packages, text)

    def test_base64_source_identity_and_both_preserved_licenses(self):
        base = audit.kit_base64
        texts = {'LICENSE-MIT': b'mit', 'LICENSE-APACHE': b'apache'}
        notices = {'crates/' + base.NAME + '/' + k: v for k, v in texts.items()}
        changes = [{'path': 'README.md'}, {'path': 'icon_CLion.svg'}]
        review = dict(name='base64', archive_sha256=base.ORIGINAL, license_declared='MIT OR Apache-2.0',
                      license_selected='MIT', filtered_tree_sha256='a'*64, source_filter=changes,
                      notices=[dict(path=k, sha256=audit.sha(v)) for k, v in texts.items()])
        tree = dict(originalSha256=base.ORIGINAL, compilerTreeSha256='a'*64, files=38, transformations=changes)
        row = dict(archiveSha256=base.ORIGINAL, compilerTree=tree, licenseDeclared=review['license_declared'],
                   licenseConcluded='MIT', reviewedTopLevelLicense='MIT', notices=sorted(notices))
        packages = {'base64 v0.23.1': row}
        with tempfile.TemporaryDirectory() as tmp, patch.object(base, 'QA', Path(tmp)):
            path = base.QA / 'yaml/inputs.json'
            path.parent.mkdir()
            path.write_bytes(json.dumps(dict(packages=[review])).encode())
            with self.assertRaisesRegex(ValueError, 'base64 review'):
                audit.check_base64(packages, notices)
            with patch.dict(base.YAML, YAML_REVIEW=audit.sha(path.read_bytes())):
                audit.check_base64(packages, notices)
                for name in notices:
                    with self.assertRaisesRegex(ValueError, 'base64 compiler'):
                        audit.check_base64(packages, notices | {name: b'changed'})
                for change in (dict(archiveSha256=base.FILTERED), dict(compilerTree=dict(tree, files=39)),
                               dict(compilerTree=dict(tree, transformations=changes[:1])),
                               dict(licenseConcluded='Apache-2.0'), dict(notices=row['notices'][:1])):
                    with patch.dict(row, change), self.assertRaisesRegex(ValueError, 'base64 compiler'):
                        audit.check_base64(packages, notices)

    def test_projected_kits_require_all_reviewed_archives_and_matching_vendor_tars(self):
        kit = audit.kit_source
        samples = {key: key.encode() for key in kit.PINS}
        atspi = ('inputs/' + audit.removed.ATSPI + '.crate', b'backport')
        vendors = [('desktop-vendor.tar', b'desktop'), ('worker-vendor.tar', b'worker')]
        with patch.dict(kit.DERIVED, {k: audit.sha(v) for k, v in samples.items()}), \
                patch.dict(kit.PINS, {kit.NAME: audit.sha(b'original')}), \
                patch.object(audit.removed, 'ATSPI_CRATE', audit.sha(atspi[1])), \
                patch.object(audit.removed, 'PROJECTED_TAR', audit.sha(b'desktop')), \
                patch.object(audit, 'PROJECTED_WORKER_TAR', audit.sha(b'worker')):
            for windows in (True, False):
                cache = 'inputs/artifacts/rust/assessment-cache/registry/cache/reviewed/' if windows else audit.PROJECTED_CACHE
                entries = [(cache + key + '.crate', data) for key, data in samples.items()]
                if windows:
                    entries.extend(vendors)

                def check(items, projected=True, filtered=False, fixtures=False):
                    raw = FileReviewTests.archive([atspi, *items], 'w')
                    with tarfile.open(fileobj=io.BytesIO(raw), mode='r|') as archive:
                        audit.check_retired_inputs(archive, windows, projected=projected,
                                                   filtered_base64=filtered, filtered_fixtures=fixtures)

                import kit_base64 as base
                with patch.multiple(base, FILTERED=audit.sha(b'filtered'), ORIGINAL=audit.sha(b'promotion')):
                    current = [*entries, (cache + base.FILE, b'filtered')]
                    check(current, filtered=True)
                    extra = audit.kit_fixtures
                    with patch.multiple(extra, REDUCED={'a.crate': audit.sha(b'a'), 'b.crate': audit.sha(b'b')},
                                        ORIGINALS={'a.crate': audit.sha(b'old')}, VENDOR=audit.sha(b'clean')):
                        revised = [(name, b'clean' if name == 'desktop-vendor.tar' else raw) for name, raw in current]
                        additions = [(cache + 'a.crate', b'a'), (cache + 'b.crate', b'b')]
                        complete = revised + additions
                        check(complete, filtered=True, fixtures=True)
                        invalid = [complete[:-1], [*complete, ('renamed', b'old')], [*complete, ('copy', b'a')],
                                   [*revised, additions[1], (cache + 'a.crate', b'bad')]]
                        if windows:
                            invalid.append(current + additions)
                        for bad in invalid:
                            with self.assertRaises(ValueError):
                                check(bad, filtered=True, fixtures=True)
                    for bad in (entries, [*current, ('backup', b'promotion')], [*current, ('copy', b'filtered')],
                                [*entries, (cache + base.FILE, b'wrong')]):
                        with self.assertRaises(ValueError):
                            check(bad, filtered=True)
                check(entries)
                with self.assertRaises(ValueError):
                    check(entries, projected=False)
                for bad in (entries[1:], entries[:-1], [*entries, entries[0]], [*entries, ('copy.bin', b'original')],
                            [('other.crate', entries[0][1]), *entries[1:]], [*entries[:-1], (entries[-1][0], b'bad')]):
                    with self.assertRaises(ValueError):
                        check(bad)

    def test_credited_ranges_use_only_the_archive_selected_by_the_review(self):
        prefix = audit.kit_source.MATH
        key = 'libm v0.2.16'
        archive = FileReviewTests.archive
        projected = archive([(prefix + '/src/lib.rs', self.body)])
        original = archive([(prefix + '/src/lib.rs', self.body), (prefix + '/extra', b'removed')])
        ring = archive([('ring-0.17.14/build.rs', b'build recipe')])
        # Both inputs have identical attributed file bytes, but only one archive belongs to each review.
        credits = {key: dict(self.credit, archiveSha256=audit.sha(original))}
        with tempfile.TemporaryDirectory() as work, \
                patch.dict(audit.fiat.CRATES[audit.fiat.RING], checksum=audit.sha(ring)), \
                patch.dict(audit.kit_source.PINS, {prefix: audit.sha(original)}), \
                patch.dict(audit.kit_source.DERIVED, {prefix: audit.sha(projected)}):
            kit = Path(work)/'sources.tar'

            def read(crate):
                kit.write_bytes(archive([('ring-0.17.14.crate', ring), (prefix + '.crate', crate)], 'w'))
                return audit.original_inputs(kit, credits)[1]

            self.assertEqual(read(original), self.excerpts)
            with self.assertRaisesRegex(ValueError, 'credit archive'):
                read(projected)
            with patch.object(audit, 'PROJECTED_CREDITS', audit.credit_digest(credits)):
                self.assertEqual(read(projected), self.excerpts)
                with self.assertRaisesRegex(ValueError, 'credit archive'):
                    read(original)

    def test_ranges_are_recovered_from_each_original_crate_even_without_file_review(self):
        ring = FileReviewTests.archive([('ring-0.17.14/build.rs', b'build recipe')])
        sample = ('cache/polling-3.11.0.crate', self.crate)
        with tempfile.TemporaryDirectory() as work, patch.dict(
                audit.fiat.CRATES[audit.fiat.RING], checksum=audit.sha(ring)):
            kit = Path(work)/'sources.tar'

            def read(*items, credits=None):
                kit.write_bytes(FileReviewTests.archive([('cache/ring-0.17.14.crate', ring), *items], 'w'))
                return audit.original_inputs(kit, {self.key: self.credit} if credits is None else credits)

            self.assertEqual(read(credits={}), ({'build.rs': b'build recipe'}, {}))
            self.assertEqual(read(sample)[1], self.excerpts)
            with self.assertRaisesRegex(ValueError, 'Missing original'):
                read()
            with self.assertRaisesRegex(ValueError, 'Unexpected source input'):
                read(sample, sample)
            with self.assertRaisesRegex(ValueError, 'credit archive'):
                read((sample[0], ring))
            self.file['ranges'][1]['start'] += 1
            with self.assertRaisesRegex(ValueError, 'original credit range'):
                read(sample)
            self.file['sha256'] = '0'*64
            with self.assertRaisesRegex(ValueError, 'credit source'):
                read(sample)

    def test_same_text_can_have_multiple_owners_but_each_occurrence_is_required(self):
        other = 'winit v0.30.13'
        credits = {self.key: self.credit, other: self.credit}
        packages = {self.key: self.row, other: copy.deepcopy(self.row)}

        def check(rows, platform='linux-x64'):
            return audit.check_credits(credits, self.excerpts, rows, self.notices, platform)

        digest = audit.sha((json.dumps(credits, sort_keys=True, indent=2) + '\n').encode())
        self.assertEqual(check(packages), dict(inventorySha256=digest,
                                               owners=2, files=2, ranges=4, excerpts=1))
        for arch in ['x64', 'arm64']:
            self.assertEqual(check({other: self.row}, 'windows-' + arch)['ranges'], 2)
            with self.assertRaisesRegex(ValueError, 'credit owners'):
                check(packages, 'windows-' + arch)
            with self.assertRaisesRegex(ValueError, 'credit owners'):
                check({other: self.row}, 'linux-' + arch)
        with self.assertRaisesRegex(ValueError, 'range or owner'):
            check(dict(packages, wrong=self.row))
        for package in [dict(self.row, archiveSha256='0'*64), dict(self.row, verifiedReconstruction={'files': 1}),
                        dict(self.row, compilerTree={'transformations': ['changed']})]:
            with self.assertRaisesRegex(ValueError, 'credit package'):
                check(packages | {other: package})
        source = self.row['sourceAttributions']['src/lib.rs']
        for changed in [dict(source, sha256='0'*64), dict(source, ranges=source['ranges'][:1]),
                        dict(source, ranges=source['ranges'][:1]*2), dict(source, ranges=source['ranges']*2)]:
            with self.subTest(changed=changed), self.assertRaisesRegex(ValueError, 'range or owner'):
                self.row['sourceAttributions']['src/lib.rs'] = changed
                check(packages)

    def test_missing_edited_or_unowned_installed_credit(self):
        credits = {self.key: self.credit}
        self.assertEqual(audit.check_credits(credits, self.excerpts, {}, {}, 'windows-arm64')['owners'], 0)
        for rows, texts, platform in [({self.key: self.row}, {}, 'linux-x64'),
                                      ({self.key: self.row}, {self.path: self.text.rstrip()}, 'linux-arm64'),
                                      ({}, self.notices, 'windows-x64')]:
            with self.subTest(platform=platform), self.assertRaisesRegex(ValueError, 'credit bytes'):
                audit.check_credits(credits, self.excerpts, rows, texts, platform)


if __name__ == '__main__':
    unittest.main()
