"""Mutation tests for the Windows successor comparison, with synthetic records only."""
from copy import deepcopy
import json
import unittest

from msi_snippets import snippet
from notice_arrangement import rebuild
import recipient_decisions as review


class RecipientReview(unittest.TestCase):
    def test_header_control_needs_this_revision_and_all_seven_changes(self):
        compiled = {'a.o': 'hash', 'b-sqlite3.o': review.OBJECTS['x64']}
        prior = dict(compiled={**compiled, 'a.o': 'old'}, bindingsSha256=review.BINDINGS_SHA,
                     memberSha256=review.OBJECTS['x64'], verifiedSections=6, defaultSha256='a', withRbuSha256='b')
        target = dict(prior, compiled=compiled)
        record = dict(revision='a', omitted='generic-w64-mingw32/include/stdarg.h',
                      replacedWithEmpty=sorted(review.EMPTY), distributionApproved=False, targets={'x64': target})
        self.assertEqual(review.control(record, 'a', 'x64', prior), compiled)
        for change in (dict(revision='b'), dict(omitted='other'), dict(replacedWithEmpty=[]),
                       dict(distributionApproved=True)):
            with self.assertRaisesRegex(ValueError, 'header control'):
                review.control(dict(record, **change), 'a', 'x64', prior)
        for change in (dict(withRbuSha256='other'), dict(compiled={'a.o': 'hash'}),
                       dict(compiled={'a.o': 'hash', 'b-sqlite3.o': 'other'})):
            with self.assertRaisesRegex(ValueError, 'SQLite control'):
                review.control(dict(record, targets={'x64': dict(target, **change)}), 'a', 'x64', prior)

    def test_changed_objects_need_recompilation_and_same_contribution(self):
        before = [dict(library='libring-id.rlib', object=str(i) + '.o', mappedBytes=5, objectSha256='a')
                  for i in range(13)]
        before.extend([dict(before[0], object='x-nasm.o'), dict(before[0], library='libunwind.a', object='c.o')])
        after = deepcopy(before)
        after[0]['objectSha256'] = 'b'
        compiled = {r['object']: r['objectSha256'] for r in after[:13]}

        def check(rows, control=compiled):
            return review.objects(review.WORKER, 'x64', before, rows, control)

        self.assertEqual(check(after), dict(retained=15, compiledMatches=13, changedObjects=['0.o']))
        with self.assertRaisesRegex(ValueError, 'header control'):
            check(after, {})
        for index, key, value in [(0, 'mappedBytes', 4), (0, 'library', 'other.rlib'),
                                  (13, 'objectSha256', 'b'), (14, 'objectSha256', 'b')]:
            changed = deepcopy(after)
            changed[index][key] = value
            with self.assertRaisesRegex(ValueError, 'native contribution'):
                check(changed, {**compiled, changed[index]['object']: 'b'})
        with self.assertRaises(ValueError):
            check(after[:-1])
        with self.assertRaises(ValueError):
            review.objects(review.EDITOR, 'x64', before, after, compiled)

    def test_bind_the_actual_import_archive_to_the_rebuilt_target(self):
        def compiler(cpu, value):
            files = {} if value is None else {'libwindows.0.52.0.a': value}
            return dict(target=cpu + '-pc-windows-gnullvm', gnullvm=dict(inputs=files))

        rebuilt = {'x86_64_gnullvm': 'x', 'aarch64_gnullvm': 'a'}
        for cpu, value in [('x86_64', None), ('x86_64', 'x'), ('aarch64', 'a')]:
            before = compiler(cpu, value)
            self.assertEqual(review.windows_imports(before, before, rebuilt), value)
            for changed in {None, 'x', 'a'} - {value}:
                with self.assertRaisesRegex(ValueError, 'windows-rs'):
                    review.windows_imports(before, compiler(cpu, changed), rebuilt)
        with self.assertRaisesRegex(ValueError, 'Microsoft source rebuild'):
            review.compare(None, 'a'*40, 'x64', b'', b'', b'{}')

    def test_old_test_dlls_must_match_the_removal_list(self):
        old = dict(retainedNativeInputs={'test.dll': 'a'}, sourceInfo='url')
        new = dict(compilerTree={}, verifiedReconstruction=dict(removedTestFiles={'test.dll': 'b'}))
        with self.assertRaisesRegex(ValueError, 'test files'):
            review.project_fixture(dict(packages={review.FIXTURE: old}), dict(packages={review.FIXTURE: new}))

    def test_spdx_preserves_grants_and_records_transformed_source(self):
        old = dict(creationInfo={}, documentNamespace='repo-' + review.SUCCESSOR + '-hash',
                   packages=[dict(name='libloading', versionInfo='0.8.9', checksums=['original'],
                                  downloadLocation='upstream', licenseConcluded='ISC'),
                             dict(name=review.WORKER, packageFileName=review.WORKER,
                                  licenseConcluded=review.UNKNOWN)])
        manifest = dict(revision='b', programs={review.WORKER: dict(sha256='exe', compilerReceiptSha256='compiler')},
                        packages={review.FIXTURE: dict(sourceInfo='modified')})
        doc = json.loads(review.expected_spdx(review.encoded(old), manifest, 'now'))
        self.assertEqual(doc.pop('documentNamespace'), 'repo-b-' + review.digest(review.encoded(doc)))
        crate, program = doc['packages']
        self.assertEqual(crate, dict(name='libloading', versionInfo='0.8.9', licenseConcluded='ISC',
                                     downloadLocation=review.UNKNOWN, sourceInfo='modified'))
        self.assertEqual(program['licenseConcluded'], review.UNKNOWN)
        self.assertEqual(program['checksums'][0]['checksumValue'], 'exe')
        self.assertIn('compiler.', program['sourceInfo'])

    def test_guide_substitution_does_not_allow_modified_credits(self):
        def files(rev, text=b'grant'):
            return {review.NOTICES: rebuild({'NOTICE.txt': rev, 'credit': text, 'manifest.json': b'{"notices":{}}'})}
        old = files(b'old')
        raw = old[review.NOTICES]
        row = snippet('host', raw, 'credit', raw.index(b'grant'), 5, review.digest(b'grant'),
                      review.UNKNOWN, 'detection', 'MIT')

        def remap(new):
            return review.remap_ranges([row], old, new, {'host': review.NOTICES}, source='old', revision='new')

        self.assertEqual(remap(files(b'new')), [row])
        for bad in (files(b'wrong'), files(b'new', b'other')):
            with self.assertRaisesRegex(ValueError, 'notice'):
                remap(bad)
