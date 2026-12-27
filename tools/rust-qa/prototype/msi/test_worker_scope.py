"""Portable controls for the worker route and component decisions."""
import unittest

import worker_scope as w


class WorkerScope(unittest.TestCase):
    def test_locked_but_uncompiled_user_does_not_add_a_worker_path(self):
        lock = [dict(name=owner, version='1', dependencies=[dep]) for dep, owners in w.PARENTS.items()
                for owner in owners]
        units = {row['name'] + ' v1' for row in lock}
        lock.append(dict(name='simd_cesu8', version='1', dependencies=['simdutf8']))
        self.assertEqual(w.parents(lock, units), w.PARENTS)
        with self.assertRaisesRegex(ValueError, 'dependency routes'):
            w.parents(lock, units | {'simd_cesu8 v1'})

    def test_worker_features_are_target_specific(self):
        keys = w.SOURCE_ONLY | {w.HTTP, w.TOWER, w.REDIRECT, w.YAML, w.PARSER, w.ICU}
        chosen = {w.PARSER: ['deserialize', 'serialize'], w.ICU: ['baked']}
        target = 'aarch64-pc-windows-gnullvm'
        rows = [dict(package=k, compiledFor=[target], kinds=['lib'], features=chosen.get(k, [])) for k in keys]
        rows.append(dict(package=w.HTTP, compiledFor=['host'], kinds=['lib'], features=['stream']))
        compiler = dict(target=target, compilerUnits=dict(units=rows))
        self.assertEqual(w.features(compiler)[w.HTTP], [])
        for key, feature in [(w.HTTP, 'stream'), (w.HTTP, 'charset'), (w.HTTP, 'blocking'), (w.HTTP, 'multipart'),
                             (w.HTTP, 'http3'), (w.PARSER, 'include'), (w.ICU, 'alloc'), (w.TOWER, 'balance')]:
            flags = next(row for row in rows if row['package'] == key)['features']
            flags.append(feature)
            with self.subTest(feature=feature), self.assertRaises(ValueError):
                w.features(compiler)
            flags.pop()

    def test_reader_input_and_boxed_clone_are_distinct_from_decoder_and_wrapper(self):
        entries = ['ReaderInput', 'BoxCloneSyncService']
        with self.assertRaisesRegex(ValueError, 'counts'):
            w.symbol_sites(entries)
        for token in ('BoxService', 'SyncWrapper', 'DecodeReaderBytes', 'from_reader', 'simdutf8'):
            with self.subTest(token=token), self.assertRaisesRegex(ValueError, 'Review worker symbol'):
                w.symbol_sites(entries + ['_R' + token])

    def test_noncomment_calls_include_indented_lines(self):
        files = {'file': b'  // from_reader\n    a::from_reader(data);\n'}
        self.assertEqual(w.code_lines(files, rb'from_reader'), ['file:2'])

    def test_compound_source_decision_requires_a_reviewed_portion(self):
        grants = {w.ICU: dict(sourceTerms='Unicode-3.0 AND MIT AND CC-BY-SA-4.0'),
                  'other': dict(sourceTerms='MIT AND CC0-1.0')}
        self.assertEqual(w.portion_terms({w.ICU}, grants, {}), {w.ICU: 'Unicode-3.0 AND MIT'})
        with self.assertRaisesRegex(ValueError, 'additional terms'):
            w.portion_terms(set(grants), grants, {})
