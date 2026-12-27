"""Refuse incomplete license comparisons, unreviewed sources and missing diagnostics."""
import json
import tomllib
import unittest
from unittest.mock import patch

import cargo_inventory as audit


class InventoryTests(unittest.TestCase):
    def test_only_unpublished_project_paths_may_omit_versions(self):
        child = dict(name='safe-fs', source=None, req='*', path='/project/rust/crates/safe-fs')
        parent = dict(name='ifw-persistence', publish=[], source=None, license='AGPL-3.0-only',
                      manifest_path='/project/rust/crates/ifw-persistence/Cargo.toml', dependencies=[child])
        self.assertEqual(audit.sources(dict(packages=[parent])), [['ifw-persistence', 'safe-fs']])
        for change in (dict(publish=None), dict(manifest_path='/other'), dict(source=audit.REGISTRY),
                       dict(dependencies=[dict(child, path='/other')]),
                       dict(dependencies=[dict(child, source=audit.REGISTRY)]),
                       dict(dependencies=[dict(child, name='egui', path='/project/' + audit.LOCAL['egui'])])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                audit.sources(dict(packages=[parent | change]))

    def test_foreign_registry_refused(self):
        for source in ('git+https://example.invalid', 'registry+https://example.invalid'):
            with self.assertRaises(ValueError):
                audit.sources(dict(packages=[dict(name='foo', source=source, dependencies=[])]))

    def test_boost_scope(self):
        for role in ('worker', 'desktop'):
            for target in ('x86_64-pc-windows-msvc', 'aarch64-pc-windows-gnullvm', 'aarch64-unknown-linux-gnu'):
                allowed = tomllib.loads(audit.policy_for(role, target))['licenses']['allow']
                self.assertEqual('BSL-1.0' in allowed, role == 'desktop' and 'windows' in target)

    def test_both_boost_notices_are_required(self):
        manifest = dict(platform='windows-x64', revision='rev', packages={
            name: dict(licenseDeclared='BSL-1.0', licenseConcluded='BSL-1.0',
                       reviewedTopLevelLicense='BSL-1.0', notices=[name])
            for name in ('clipboard-win v5.4.3', 'error-code v3.4.0')})
        files = {name: b'original' for name in manifest['packages']}
        with patch.object(audit, 'members', return_value=files), patch.object(audit, 'BOOST', audit.sha(b'original')):
            files['manifest.json'] = json.dumps(manifest)
            self.assertEqual(audit.inventory(None, 'rev', 'windows-x64'), manifest['packages'])
            files['error-code v3.4.0'] = b'changed'
            with self.assertRaises(ValueError):
                audit.inventory(None, 'rev', 'windows-x64')

    def test_matching_name_version_source_and_license_terms(self):
        key = 'sample 1 ' + audit.REGISTRY
        listing = {key: dict(licenses=['MIT', 'ISC'])}
        receipt = dict(target='target', binary='app', units=[dict(package='sample v1')])
        packages = {'sample v1': dict(licenseConcluded='NOASSERTION', reviewedTopLevelLicense='MIT AND ISC')}

        def check(data, record=receipt, allowed=frozenset(('MIT', 'ISC'))):
            return audit.reconcile(data, record, 'target', 'app', packages, allowed)

        self.assertEqual(check(listing), {'sample v1'})
        for data in ({}, {key: dict(licenses=['MIT'])}, {'sample 1 path+file:///other': listing[key]},
                     {key.replace(' 1 ', ' 2 '): listing[key]}):
            with self.assertRaises(ValueError):
                check(data)
        with self.assertRaises(ValueError):
            check(listing, allowed={'ISC'})
        with self.assertRaises(ValueError):
            check(listing, dict(receipt, target='other'))

    def test_diagnostics_cannot_disappear(self):
        summary = dict(type='summary', fields={kind: dict(errors=0, warnings=int(kind == 'bans'))
                                              for kind in ('bans', 'licenses', 'sources')})
        warning = dict(type='diagnostic', fields=dict(code='duplicate', severity='warning', message='two versions'))

        def check(*items):
            return audit.reports('\n'.join(map(json.dumps, items)))

        self.assertEqual(check(warning, summary), ['two versions'])
        with self.assertRaises(ValueError):
            check(summary)
        warning['fields']['code'] = 'wildcard'
        with self.assertRaises(ValueError):
            check(warning, summary)


if __name__ == '__main__':
    unittest.main()
