"""Small synthetic controls for open Cargo package and linker relationships."""
import io
from pathlib import Path
import sys
import tarfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import cargo_link_evidence as audit
    from cargo_link_inputs import linux, sha
finally:
    sys.path.pop(0)


class ArchiveTests(unittest.TestCase):
    def index(self, paths, unique=False):
        data = io.BytesIO()
        with tarfile.open(fileobj=data, mode='w') as package:
            for name, payload in paths:
                item = tarfile.TarInfo(name + '/demo-1.crate')
                item.size = len(payload)
                package.addfile(item, io.BytesIO(payload))
        data.seek(0)
        return audit.source_index(data, {'demo v1': sha(b'a')}, unique=unique)

    def test_equal_copies_remain_distinct(self):
        self.assertEqual(len(self.index([('first', b'a'), ('second', b'a')])['demo v1']), 2)

    def test_bad_second_copy(self):
        with self.assertRaises(ValueError):
            self.index([('first', b'a'), ('second', b'b')])

    def test_missing(self):
        with self.assertRaises(ValueError):
            self.index([])

    def test_duplicate_path(self):
        with self.assertRaises(ValueError):
            self.index([('first', b'a'), ('first', b'a')])

    def test_unique_source(self):
        with self.assertRaises(ValueError):
            self.index([('first', b'a'), ('second', b'a')], unique=True)


class LinuxTests(unittest.TestCase):
    def setUp(self):
        self.revision = '1' * 40
        self.unit = dict(targetName='egui', package='egui v0.37.0', compiledFor=[linux.portable.TARGET], kinds=['lib'])
        self.receipt = dict(target=linux.portable.TARGET, units=[self.unit])
        self.identity = 'path+file:///tmp/ifw-prototype-build-11111111/source/tools/rust-qa/gui/artifacts/text/egui#0.37.0'
        self.row = dict(library='libegui-0123456789abcdef.rlib', packageIdSha256=sha(self.identity.encode()),
                        linkerInput=False)
        self.program = dict(targetRlibs=[self.row], archives=0, extractedObjects=0,
                            extractedObjectsWithRetainedSections=0, objectTextSections=0)

    def bind(self):
        return audit.links.linux_bindings(self.program, self.receipt, self.revision)

    def test_local_identity(self):
        rows, local = self.bind()
        self.assertEqual(local['egui v0.37.0']['packageId'], self.identity)
        self.assertEqual(audit.links.linux_stage(rows['egui v0.37.0']), 'compiled-no-input')

    def test_wrong_local_digest(self):
        self.row['packageIdSha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'Different local Cargo ID'):
            self.bind()

    def test_different_stage(self):
        self.revision = '2' * 40
        with self.assertRaisesRegex(ValueError, 'Different local Cargo ID'):
            self.bind()

    def test_registry_cannot_replace_local_id(self):
        lock = {'demo v1': {}}
        with self.assertRaises(ValueError):
            audit.links.check_origin({'registryPackage': 'demo@1'}, 'demo v1', lock, {'archiveSha256': '1' * 64})

    def test_wrong_registry_archive(self):
        lock = {'demo v1': {'source': linux.REGISTRY, 'checksum': '1' * 64}}
        with self.assertRaises(ValueError):
            audit.links.check_origin({'registryPackage': 'demo@1'}, 'demo v1', lock, {'archiveSha256': '2' * 64})

    def test_stages(self):
        row = dict(linkerInput=True, extracted=0, retained=0, textBytes=0)
        self.assertEqual(audit.links.linux_stage(row), 'input-no-extraction')
        for field, stage in [('extracted', 'extracted-no-retained-section'),
                             ('retained', 'sections-no-text'), ('textBytes', 'text')]:
            row[field] = 1
            self.assertEqual(audit.links.linux_stage(row), stage)


class WindowsTests(unittest.TestCase):
    def setUp(self):
        self.record = dict(target='x64', units=[dict(targetName='demo', package='demo v1',
                                                       compiledFor=['x64'], kinds=['lib'])])
        self.name = 'target/out/libdemo-0123456789abcdef.rlib'
        self.files = {self.name: dict(sha256='a' * 64, members=[dict(name='obj')])}

    def test_ambiguous_version_never_inherits_a_hash(self):
        self.record['units'].append(dict(self.record['units'][0], package='demo v2'))
        result, ambiguities = audit.links.windows_bindings(self.files, self.record)
        self.assertEqual(ambiguities['demo']['packages'], ['demo v1', 'demo v2'])
        self.assertEqual(result['demo v1'], dict(stage='coff-ambiguous-version'))
        self.assertEqual(result['demo v1'], result['demo v2'])

    def test_uncaptured_archive(self):
        result, _ = audit.links.windows_bindings({}, self.record)
        self.assertEqual(result['demo v1']['stage'], 'coff-not-captured')

    def test_observed_name(self):
        for count, stage in [(0, 'coff-input-only'), (1, 'coff-name-observed')]:
            self.files[self.name]['observedMemberNames'] = {'obj': 1} if count else {}
            result, _ = audit.links.windows_bindings(self.files, self.record)
            self.assertEqual(result['demo v1']['stage'], stage)

    def test_host_unit_does_not_resolve_target(self):
        self.record['units'][0]['compiledFor'] = ['host']
        with self.assertRaises(ValueError):
            audit.links.windows_bindings(self.files, self.record)

    def test_missing_member_name(self):
        self.files[self.name]['observedMemberNames'] = {'missing': 1}
        with self.assertRaises(ValueError):
            audit.links.windows_bindings(self.files, self.record)

    def test_full_path_and_ambiguous_names(self):
        observation = audit.links.observed_names(dict(
            members=[dict(name=r'C:\build\member.o'), dict(name='a.dll'), dict(name='a.dll')],
            observedMemberNames={'member.o': 1, 'a.dll': 1}))
        self.assertEqual(observation, dict(observedMemberNames=2, uniqueMemberNames=1, repeatedMemberNames=1))

    def repeated(self):
        self.record['units'].append(dict(self.record['units'][0], package='demo v2'))
        return [dict(package='demo v' + str(i), targetName='demo', packageId=linux.REGISTRY + '#demo@' + str(i),
                     library='libdemo-' + code + '.rlib', sha256='a' * 64, linkerInput=(i == 1))
                for i, code in [(1, '0123456789abcdef'), (2, 'fedcba9876543210')]]

    def test_hash_bound_and_absent_versions(self):
        data = self.repeated()
        result, ambiguous = audit.links.windows_bindings(self.files, self.record, data)
        self.assertEqual(ambiguous, {})
        self.assertEqual(result['demo v1']['stage'], 'coff-input-only')
        self.assertEqual(result['demo v2']['stage'], 'coff-not-captured')
        self.assertNotIn('sha256', result['demo v2'])

    def test_different_hash_identity_or_membership(self):
        first, second = self.repeated()
        for change in (dict(sha256='b' * 64), dict(packageId=second['packageId']),
                       dict(library=second['library']), dict(linkerInput=False), dict(targetName='unrelated')):
            with self.subTest(change=change), self.assertRaises(ValueError):
                audit.links.windows_bindings(self.files, self.record, [{**first, **change}, second])

    def test_no_partial_observation(self):
        data = self.repeated()
        with self.assertRaises(ValueError):
            audit.links.windows_bindings(self.files, self.record, data[:1])
        with self.assertRaises(ValueError):
            audit.links.windows_bindings(self.files, self.record, [*data, data[1]])

    def test_extra_target(self):
        self.files['target/out/libdemo-1111111111111111.rlib'] = dict(sha256='b' * 64, members=[dict(name='obj')])
        with self.assertRaises(ValueError):
            audit.links.windows_bindings(self.files, self.record)


class RelationTests(unittest.TestCase):
    def test_wrong_role(self):
        with self.assertRaises(ValueError):
            audit.roles_for([dict(compiledFor=['host'])], ['host'], {('src', 'dst'): ['Cargo compiled for: x64']},
                            'src', 'dst', 'x64')

    def test_repeated_edge(self):
        with self.assertRaises(ValueError):
            audit.roles_for([dict(compiledFor=['host'])], ['host'], {('src', 'dst'): ['Cargo compiled for: host'] * 2},
                            'src', 'dst', 'x64')

    def test_host_only_has_no_link(self):
        with self.assertRaises(ValueError):
            audit.link_fields('windows-x64', 'demo', {'demo': {}}, '')

    def test_windows_and_arm_do_not_raise_linux_status(self):
        row = dict(cargo='demo', manifestSha256='1' * 64, program='worker')
        result = audit.summarize([dict(row, platform='windows-x64', stage='coff-name-observed'),
                                  dict(row, platform='linux-arm64', stage='compiler-receipt')])
        self.assertEqual(result['linuxByKey']['demo'], 'no-linux-x64-target')

    def test_distinct_roles_one_key(self):
        row = dict(cargo='demo', platform='linux-x64', manifestSha256='1' * 64)
        result = audit.summarize([dict(row, program='desktop', stage='input-no-extraction'),
                                  dict(row, program='worker', stage='text')])
        self.assertEqual((result['programRows'], result['targetRows'], result['keys']), (2, 1, 1))
        self.assertEqual(result['linuxByKey']['demo'], 'text')


if __name__ == '__main__':
    unittest.main()
