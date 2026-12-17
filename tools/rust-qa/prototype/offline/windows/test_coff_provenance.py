"""Small synthetic controls for the offline COFF comparison."""
from copy import deepcopy
import hashlib
import io
from pathlib import Path
import tempfile
import unittest
import zipfile

from coff_provenance import (IMPORT, TARGET, cargo_inputs, checked, contributions,
                             differences, native_objects, normalized, tool_inputs)


def archive():
    return dict(sha256='archive', bytes=60, members=[
        dict(name='KERNEL32.dll', sha256='first', bytes=10),
        dict(name='KERNEL32.dll', sha256='second', bytes=10),
        dict(name='lib.rmeta', sha256='metadata', bytes=20),
    ], observedMemberNames={'KERNEL32.dll': 1})


def capture():
    return dict(files={'a/one.rcgu.o': {'sha256': 'first'}, 'b/two.rcgu.o': {'sha256': 'second'}},
                capturedFileOrder=['a/one.rcgu.o', 'b/two.rcgu.o'],
                orderedResponse=[{'file': 'b/two.rcgu.o'}, {'argument': '/NATVIS:q/debug.natvis'},
                                 {'file': 'a/one.rcgu.o'}, {'file': 'a/one.rcgu.o'},
                                 {'argument': '/libpath:q/path'}, {'argument': '/debug:none'}],
                dataContributions=[dict(responseIndex=2, objectSha256='first', offset=0, bytes=8)])


class ProvenanceTests(unittest.TestCase):
    def test_digest_check_rejects_replaced_archive_of_same_size(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / 'archive.zip'
            path.write_bytes(b'abc')
            pin = hashlib.sha256(b'abc').hexdigest()
            self.assertEqual(checked(path, pin), path)
            path.write_bytes(b'bad')
            with self.assertRaisesRegex(ValueError, 'Digest mismatch'):
                checked(path, pin)

    def test_explicit_repetitions_and_non_path_options_are_retained(self):
        order, _, args, paths = normalized(capture())
        self.assertEqual(order, ['one.rcgu.o', 'two.rcgu.o'])
        self.assertEqual(args, [('file', 'two.rcgu.o'), ('natvis', 'debug.natvis'),
                                ('file', 'one.rcgu.o'), ('file', 'one.rcgu.o'),
                                ('argument', '/debug:none')])
        self.assertEqual(paths, 1)

    def test_ambiguous_basename_or_invalid_capture_rejected(self):
        for path in ('c/ONE.rcgu.o', 'a/one.rcgu.o'):
            x = capture()
            x['files'][path] = {}
            x['capturedFileOrder'].append(path)
            with self.subTest(path=path), self.assertRaises(ValueError):
                normalized(x)
        x = capture()
        x['orderedResponse'][0]['file'] = 'moved/two.rcgu.o'
        with self.assertRaisesRegex(ValueError, 'Unrecorded explicit file'):
            normalized(x)

    def test_data_bound_to_exact_response_position_and_hash(self):
        self.assertEqual(contributions(capture())[0]['name'], 'one.rcgu.o')
        for index in (-1, 0, 1, 12):
            x = capture()
            x['dataContributions'][0]['responseIndex'] = index
            with self.subTest(index=index), self.assertRaises(ValueError):
                contributions(x)

    def test_metadata_change_is_distinct_from_archive_member_reordering(self):
        first = {'lib.rlib': archive()}
        second = deepcopy(first)
        second['lib.rlib']['sha256'] = 'updated'
        second['lib.rlib']['members'][2]['sha256'] = 'updated-metadata'
        count, changes = differences(first, second)
        self.assertEqual(count, 3)
        self.assertEqual(changes, [dict(archive='lib.rlib', ordinal=2,
                                        hosted='metadata', guest='updated-metadata')])
        second['lib.rlib']['members'][:2] = second['lib.rlib']['members'][1::-1]
        with self.assertRaisesRegex(ValueError, 'archive member'):
            differences(first, second)

    def test_changed_observation_or_unexplained_archive_rejected(self):
        for field, value in [('observedMemberNames', {}), ('sha256', 'other'), ('members', [])]:
            x = archive()
            x[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                differences({'lib.rlib': archive()}, {'lib.rlib': x})

    def test_only_expected_object_names_can_differ(self):
        before = dict(sha256='hosted', bytes=10)
        after = dict(sha256='guest', bytes=12)
        name = 'x-cgu.04.rcgu.o'
        self.assertEqual(differences({name: before}, {name: after})[1][0]['guestBytes'], 12)
        with self.assertRaisesRegex(ValueError, 'Unexpected input'):
            differences({'unknown.o': before}, {'unknown.o': after})

    def test_search_only_target_libraries_and_keep_multiplicities(self):
        target = dict(compiledFor=[TARGET], kinds=['lib'], targetName='one')
        units = dict(target=TARGET, units=[target, target, dict(target, compiledFor=['host']),
                                         dict(target, kinds=['bin'])])
        row = dict(observedMemberNames={'x': 1})
        index = {'files': {'build/out/libone-0123456789abcdef.rlib': row,
                           'sysroot/lib/libone-0123456789abcdef.rlib': row}}
        report = cargo_inputs(index, units)
        self.assertEqual(report['captured'], 1)
        self.assertEqual(report['absentFromCapture'], {'one': 1})
        self.assertEqual(report['repeatedTargetNames'], {'one': 2})
        index['files']['build/out/libunexpected-0123456789abcdef.rlib'] = row
        with self.assertRaisesRegex(ValueError, 'without target'):
            cargo_inputs(index, units)

    def test_guest_tool_case_folding_requires_unique_entry_and_real_bytes(self):
        for duplicate, changed in [(False, False), (False, True), (True, False)]:
            data = io.BytesIO()
            pin = hashlib.sha256(b'original').hexdigest()
            with zipfile.ZipFile(data, 'w') as tools:
                tools.writestr('sdk/X.Lib', b'replaced' if changed else b'original')
                if duplicate:
                    tools.writestr('sdk/x.lib', b'original')
            index = {'files': {'C/q/n/tools/sdk/x.lib': {'sha256': pin}}}
            with self.subTest(duplicate=duplicate, changed=changed), zipfile.ZipFile(data) as tools:
                if changed or duplicate:
                    with self.assertRaisesRegex(ValueError, 'tool input'):
                        tool_inputs(index, tools, {})
                else:
                    self.assertEqual(tool_inputs(index, tools, {}), {'sdk/X.Lib': pin})

    def test_original_import_library_must_match(self):
        index = {'files': {'vendor/' + IMPORT: {'sha256': 'different'}}}
        with zipfile.ZipFile(io.BytesIO(), 'w') as tools:
            with self.assertRaisesRegex(ValueError, 'import archive'):
                tool_inputs(index, tools, {IMPORT: 'original'})

    def test_native_member_spelling_hash_and_observation(self):
        originals = {'test-nasm.o': 'original'}
        ring = dict(members=[dict(name=r'D:\src\test-nasm.o', sha256='original'),
                             dict(name='other.o', sha256='plain'),
                             dict(name='ignored.rcgu.o', sha256='rust')],
                    observedMemberNames={'test-nasm.o': 1})
        files = {'libring-id.rlib': ring, 'liblibsqlite3_sys-id.rlib':
                 dict(members=[dict(name='sqlite3.o', sha256='sql')], observedMemberNames={'sqlite3.o': 1})}
        self.assertEqual(native_objects(files, originals)['ring']['unobserved'], ['other.o'])
        with self.assertRaisesRegex(ValueError, 'NASM'):
            native_objects(files, {'test-nasm.o': 'changed'})
        ring['observedMemberNames'] = {}
        with self.assertRaisesRegex(ValueError, 'NASM'):
            native_objects(files, originals)
        ring['members'].append(dict(name='test-nasm.o', sha256='original'))
        with self.assertRaisesRegex(ValueError, 'Duplicate native'):
            native_objects(files, originals)


if __name__ == '__main__':
    unittest.main()
