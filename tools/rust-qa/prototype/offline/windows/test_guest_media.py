import io
import json
from pathlib import Path
import shutil
import tarfile
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from cold_build import PACKAGE_REFERENCES, qualified_package
import guest_media
from guest_media import CURRENT, REVISION, UPDATE, add, checked, package_from_build, sha, stage_drivers, write_iso, zip_tree


class LocalCompilerMediaTests(unittest.TestCase):
    def test_both_measured_candidate_discs_use_the_archived_driver_set(self):
        revisions = {'182d21a443d1ee9abe0ae5043bfc22d1c87e9c1d', 'a531bdfd6b57fc6ccd0288ec58f2847142db4e78'}
        self.assertLessEqual(revisions, guest_media.FROZEN_CANDIDATES.keys())
        for revision in revisions:
            with (self.subTest(revision=revision), tempfile.TemporaryDirectory() as name,
                  patch.object(guest_media, 'archived_driver', wraps=guest_media.archived_driver) as archived):
                root = Path(name)
                stage_drivers(root, revision)
                self.assertEqual({p.name:sha(p) for p in root.iterdir()}, guest_media.FROZEN_DRIVER_HASHES)
                self.assertEqual(archived.call_count, 4)
                for driver in guest_media.FROZEN_DRIVER_HASHES:
                    archived.assert_any_call('ae5efbbf233f70ed539ae781629fb275ebc37941', driver)

    def test_changed_archived_driver_is_rejected_before_staging(self):
        original = guest_media.archived_driver

        def altered(commit, name):
            return b'changed' if name == 'guest_checkout.py' else original(commit, name)

        for revision in guest_media.FROZEN_CANDIDATES:
            with (self.subTest(revision=revision), tempfile.TemporaryDirectory() as name,
                  patch.object(guest_media, 'archived_driver', altered)):
                root = Path(name)
                with self.assertRaisesRegex(ValueError, 'Archived DVD driver differs: guest_checkout.py'):
                    stage_drivers(root, revision)
                self.assertEqual(list(root.iterdir()), [])

    def test_08551812_can_reproduce_its_own_dvd_driver_hashes(self):
        revision = '08551812640401294e09668d7d0e70f6f52bc3ea'
        expected = {**guest_media.FROZEN_DRIVER_HASHES,
                    'guest_checkout.py': '7a60372f94b59a4f6d9225a52aad60cd32bc6efca004036c7e86373bad6478e4'}
        with (tempfile.TemporaryDirectory() as name,
              patch.object(guest_media, 'archived_driver', wraps=guest_media.archived_driver) as archived):
            root = Path(name)
            stage_drivers(root, revision)
            self.assertEqual({p.name: sha(p) for p in root.iterdir()}, expected)
            self.assertEqual(archived.call_count, 4)
            for driver in expected:
                archived.assert_any_call('918c0ecd5d35ea0f994f9953f4b104f8320ae4e1', driver)

    def test_later_candidate_uses_the_matching_checkout_driver(self):
        revision = 'a'*40
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            for driver in guest_media.FROZEN_DRIVER_HASHES:
                (root/driver).write_bytes(b'current driver')
            checkout = root/'guest_checkout.py'
            checkout.write_text('CANDIDATES = ()')
            with self.assertRaisesRegex(ValueError, 'Unknown Windows compiler DVD revision'):
                stage_drivers(root, revision)
            with patch.object(guest_media, 'HERE', root), patch.dict(guest_media.CANDIDATES, {revision:{}}):
                stale = root/'stale'
                stale.mkdir()
                with self.assertRaisesRegex(ValueError, 'Checkout driver does not admit'):
                    stage_drivers(stale, revision)
                checkout.write_text(f'CANDIDATES = ({revision!r},)')
                stage = root/'stage'
                stage.mkdir()
                stage_drivers(stage, revision)
                for driver in guest_media.FROZEN_DRIVER_HASHES:
                    self.assertEqual((stage/driver).read_bytes(), (root/driver).read_bytes())
                with self.assertRaises(FileExistsError):
                    stage_drivers(stage, revision)
                checkout.unlink()
                checkout.symlink_to(stage/'guest_checkout.py')
                with self.assertRaisesRegex(ValueError, 'regular DVD driver'):
                    stage_drivers(stale, revision)

    def test_measured_checkout_drivers_do_not_depend_on_the_current_sources(self):
        controls = {
            '0bbaf0d7ec7cb127a6aab2251c7729a70b2f4d4b':
                '78255eb4be1d6f09c0df19740de4e6fa7c7c50ee9fb0d4e6264fbbd419261e21',
            'c4612411aa52b1e4f570326342305e8452f4096e':
                '169291ffab9605df0325f43fccc3ca44e8dd83dc4220a649ff2a6f0441927d9c',
            '473eca1e0359b33561aef7531243c9dc78895991':
                '64ad832c76a34232f9643278d5613f890ce29a37301dd3f94d8dc03c21e8b1c9',
            '659dcc94dbef2d72ad33e375680aad1db17186ba':
                '164f4725790ae51b9e973879269c7d36286e962ad70b4a196f3d99304e759a71',
            '6d89e7d45497f7c485250cc57811d31cc8cd56e1':
                'd99763dd8cddd2bb9cfc766074eb91d39c65753cdd56d0d874629cf243f50876',
            'fea47882d9e42d8743e26b331e1b099eb1ec18bf':
                'd361ce1a985ba174f489f7ef416159c56b84d78ea4567def8fdc2400d38a2a6f',
            '982ec3a9725a353a7140da1e1c8948528c978d6e':
                'a31dbde4744770985eda6334e05de793dc7af4403b38fb27708c20391fe7ec74',
            'e1b3b728279c123a30ac6ce01f2177bb688e5f4d':
                '20ea41987c963c7b85f0ef65aa2bb7ed7b6cbfd013f534745e8a5adfdf20c731',
            'e9d077f76a81cac14e33350b6c82d2c8d582cb66':
                '6d2e8bb82d7a76693661fe86ccdf5d3d79f7504d4dc76d02db63715c4fe38928',
            '78c476695b51adba2a429bcdaad1e8462fb63ecc':
                '1ec05de3c6dd3c8c06c2a2d9c1eeaf5e78311852755bb5e243c2fa2d2b2ca7b1',
            '600e58ab6a2d083fbb72faaf840f9a3d32cbd976':
                '6a0edd346a6cdeb37dcf89f0e73aec98a5da0f3f5b40def64001cc62ed872888',
            '1782c07f84f89d880aa7639234373b7d5db6f225':
                '0fc9f5299ccb582761ca6b25ab8eab6bc9529dc1db885c42a4b569d152b801a2',
            'b38fec328663985b84575b55d61cb08c5c904332':
                '188d324064ef32f265d6b9b8115b9474189bd9ddd2348ba53a4d1d928cdb3979',
            '9153d990cc4868b043839c9288f9c14f4ef56579':
                '2ceda09c0376a0a5309dd5c73ce615aa9dc55612e0ad3b2f36c2781bf323ad18',
            '49418a6fdc5cf8088b27f03eabd72e73af66c2fe':
                'dea22f273b32a17dfb397737b37504884984a780b2eea7b34e123c985ca70a55',
            'a83ecf87cebfabf171644a777eec9df0002b400d':
                'a0f2348ccd9cf3c91c3760be37499e475ea58839dbb1f63fa1297e91d8d7aeff',
            '49860d2b5153e6279359a7bc939666a216916aef':
                '4e178af64b6a7970d9560e35b6e8e23cf4d79958f339e802b0c073c7d5149d44',
            '635d0c64ed1022f2ad0df6ce4316b3325ba34e7e':
                'b5b6906c9dfad157343e285b602ee443032e2ce9ae531db5565fc8e0d4a07c56',
            'd1ef8a39f8e51c0bc53666b2eacb09e37447d722':
                '561809c941f78af060a9d6e3c7d427b5c0c7f43cbe33bcbe5b0bf9083bc565fd',
            '0b717dbc23217861094403bd0d29c20d08ca4e2e':
                '92fb5f5915e4ee9ecd7aff83c3a911b849fb2fdbe8956389ef41eca2586e2ab2',
            '0c18cca72fdcdac1ca9908f3b77394f2d7177c62':
                '05b6e88a2b182cece57321a14c300438f3f672422dabe951ae32d18f576c45f3',
            '01d419856ec34dfb4d6ad291c8882dbc5d7aa67f':
                '4e46dfc2e00aea1073f80afccb583775b17ac224747205d1693de570d52227c4',
            'edbe202430b4232cd4c49c5e3728d214f0820b07':
                '6ea2186d87aa7ace5a5dc70982fe645bf8b63d1c11a36169ff032769341ea396',
            'f20c4f99ec6b2361dfea179085f974b7c0ea2eac':
                'b0b0bb414bfe6a9e0bf844868b596a922bdcc527bc8b62eb18f2ff0c83df39a0',
            '11ed12c49f9b434a25fca8cc064bcd7b6e5c44b5':
                'fec621bb134943f0c42ed06c69dee4bbd49361341bf2269b19894c19691fed3f',
            '7fb475ba29d8080d4d36cf66206a2e1b81611cf0':
                '86a9858343910679970244355ebb0183a45fedad90749a0e11a9bddbddb3fa22',
            '567c847299727fc1e7bd24791f043bf2f77c0102':
                'c2d1c5e4a1e04bab43b07011f931bc3ba058c2dcf36ad1ef07ae25cc083f6aba',
            '00ef48f4fca976135323ff8f360a69aab3244cb1':
                'c1b9d13790a2467e77e8c5eca6aaad5ad4ae2ba371c4f82773a8dc9bcb93ab6e',
            'bb98cf11ca2b64e9f710f77fe8d7f1dbee013170':
                '4424062e2be117c616bb842494097d00b2718a5e648735b1a541e42036bde4f7',
            '37a79e7706d19b9ec4c5e167e1f9dca2fa01c917':
                '38b14f7c9fe95afba6b1e918cdc9a51a3fc14b275cc2b658681cef4d6292415e',
            '2d37d9187c717f32d2100b5fd269165bedfc8515':
                '584e4e42a7bee64938b9c349f9a2e532ea3553dc721820223bb8166dc0a16044',
            '58d546665ad7dd1b74c445563b025ea3dc1974db':
                'a5014f2b2b9caf8586823910e4c8ea7bcc7fda812891d8cf60417913e269555e',
            'f6ca516cc64acf0c6591f03946548c9c3cc12851':
                '51cca176c83f7940d011286be7fe04b5bb9cbf703ddadfac969f721e91297bad',
            '83b43f00850439d494ff33454609e686cacbaa27':
                'afd918c6ad245ad0090d16cedfe1ba683519b2e1c4a1aefecdac5d31ced35e90',
            '9bd98eb0b94a4d401a4d246d66b240247d0b6395':
                '32f852a787d70e6c406eefe6f278a6071f132a92e9ef325e319096511363741b',
            'ebfbe9f5d7c3e378711365d47216f0a448ed8cdc':
                'ab8c528822a6818df8c59599cf5c6c1b2a20438460ecc0d74001c81aba51816c',
            'bc7b7918849bf5d16f182fd3b583315599b774b5':
                'a4268bd7196b0e3dd2bcc87003d8798e6215167005b01104af001150137fd2ce',
            'd0e8d92e854256ad7416fcade700aa41049c9293':
                '1ca24f2a3e4227884c67ab0de46ec199b93f47056fb717af90446984e994e0bd',
            'bcb582c189ec9a4f81e98ce75241614e716cdd5d':
                '4a0090ce247339266b5715e84058d127bf9df934434e2ed2b60cf50eeca54fb4',
            '6db1b8ece884a478711654c55f791936b1730699':
                'd9404909a4731e2cd8fd06e07bc74a313223519abe02b80b878cfd1de9c3083d',
            '56a250079d0ebbe4f2751c9714648ad801ea706e':
                '07a62e1af93198fd6f07a1145f6957c11f9f4fdc31a5e9e2742255d1b1768562',
        }
        for revision, expected in controls.items():
            with self.subTest(revision=revision), tempfile.TemporaryDirectory() as name:
                root = Path(name)
                self.assertIn(revision, guest_media.FROZEN_CANDIDATES)
                stage_drivers(root, revision)
                self.assertEqual(sha(root / 'guest_checkout.py'), expected)

    def test_shutdown_fix_and_excluded_worker_use_separate_checkout_drivers(self):
        revision = '07e3a7efc245916cccf2236985b6cb91d56fd93c'
        excluded = '56a250079d0ebbe4f2751c9714648ad801ea706e'
        self.assertEqual(guest_media.review_inputs(revision), guest_media.review_inputs(excluded))
        for field in ('sources', 'reference', 'portable'):
            self.assertNotEqual(guest_media.CANDIDATES[revision][field], guest_media.CANDIDATES[excluded][field])
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            old, new = root/'excluded', root/'current'
            old.mkdir()
            new.mkdir()
            stage_drivers(old, excluded)
            stage_drivers(new, revision)
            self.assertNotEqual(sha(old/'guest_checkout.py'), sha(new/'guest_checkout.py'))
            with patch.object(guest_media, 'HERE', old), self.assertRaisesRegex(ValueError, 'Checkout driver'):
                stage_drivers(root, revision)

    def test_driver_selection_preserves_the_original_control(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            for revision in (REVISION, CURRENT, UPDATE):
                directory = root / revision
                directory.mkdir()
                stage_drivers(directory, revision)
                self.assertEqual((directory/'coff_inputs.py').exists(), revision != REVISION)
                self.assertEqual((directory/'guest_checkout.py').exists(), revision == UPDATE)
            self.assertEqual(sha(root/REVISION/'cold_build.py'),
                             'ec160173a9c4c11ec89f1ae0ccf084ccb7734f8b982bd3b0f3d5504e5bc625ae')
            self.assertEqual(sha(root/REVISION/'cold_build.ps1'),
                             '382d71f30c108a8a14f2fad10f8fb849febd1b833a2ff69192bd9c9892c44e45')
            self.assertEqual(sha(root/UPDATE/'cold_build.py'),
                             '60b3f2ef71e6884ba771c4a5708253ae8df567e5e9224d666233ef67c367fa8c')
            self.assertEqual(sha(root/UPDATE/'guest_checkout.py'),
                             '619f936a0f0b5a95f7343820bfaee9da5b3dbc5086ec3a6c5da1be912becb98c')

    def test_candidate_receipt_binds_revision_both_assemblies_and_digest(self):
        with tempfile.TemporaryDirectory() as name:
            kit = Path(name)
            (kit/'reference').mkdir()
            path = kit/'reference/portable-package.json'
            revision = next(iter(guest_media.CANDIDATES))
            receipt = dict(revision=revision, packageSha256='a'*64, repeatSha256='a'*64,
                           comparison='two portable assemblies from one compiler pair')
            path.write_text(json.dumps(receipt))
            candidate = dict(revision=revision, reference=sha(path), portable='a'*64)
            self.assertEqual(qualified_package(kit, candidate), receipt)
            for key, value in [('revision', UPDATE), ('reference', '0'*64), ('portable', 'b'*64)]:
                with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'qualified portable'):
                    qualified_package(kit, {**candidate, key:value})
            for key in ('repeatSha256', 'comparison', 'packageSha256'):
                path.write_text(json.dumps({**receipt, key:'different'}))
                with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'qualified portable'):
                    qualified_package(kit, dict(candidate, reference=sha(path)))

    def test_fiat_inventory_is_scoped_to_discs_that_include_the_authors(self):
        old = guest_media.review_inputs('c4612411aa52b1e4f570326342305e8452f4096e')
        new = guest_media.review_inputs('473eca1e0359b33561aef7531243c9dc78895991')
        self.assertEqual(guest_media.review_inputs('659dcc94dbef2d72ad33e375680aad1db17186ba'), new)
        self.assertEqual(guest_media.review_inputs('6d89e7d45497f7c485250cc57811d31cc8cd56e1'), new)
        self.assertEqual(guest_media.review_inputs('fea47882d9e42d8743e26b331e1b099eb1ec18bf'), new)
        self.assertEqual(guest_media.review_inputs('982ec3a9725a353a7140da1e1c8948528c978d6e'), new)
        self.assertEqual(old, guest_media.REVIEW)
        self.assertEqual(set(new), set(old))
        self.assertEqual([name for name in old if new[name] != old[name]], ['inventory.json'])
        self.assertEqual(new['inventory.json'], '8ff91fb0fdc418d2e199df32581a8d975d9cbd656781311975bfac44718e8425')

    def test_upstream_notices_change_only_the_new_disc_inventory(self):
        previous = guest_media.review_inputs('982ec3a9725a353a7140da1e1c8948528c978d6e')
        for revision, expected in (
            ('e1b3b728279c123a30ac6ce01f2177bb688e5f4d',
             '0abd81ffa93b6b480fad2fa83397782ca521d7aee07dbab316706ce9fe6a6e8a'),
            ('e9d077f76a81cac14e33350b6c82d2c8d582cb66',
             'ca336cc45348d70b6dec8298716b4ef0850add0ae40159e69b7076b48a4a0e7e'),
            ('78c476695b51adba2a429bcdaad1e8462fb63ecc',
             'c9b435031ff35cb063debb1248df7cce1eaa59f83cbc3d709a4ae755f25b8548'),
        ):
            with self.subTest(revision=revision):
                current = guest_media.review_inputs(revision)
                self.assertEqual(current, {**previous, 'inventory.json': expected})
                self.assertNotEqual(current['inventory.json'], previous['inventory.json'])
                previous = current
        for revision in ('600e58ab6a2d083fbb72faaf840f9a3d32cbd976', '1782c07f84f89d880aa7639234373b7d5db6f225'):
            self.assertEqual(guest_media.review_inputs(revision), previous)

    def test_zbus_acknowledgement_changes_the_combined_inventory_but_not_windows_features(self):
        previous = guest_media.review_inputs('01d419856ec34dfb4d6ad291c8882dbc5d7aa67f')
        current = guest_media.review_inputs('edbe202430b4232cd4c49c5e3728d214f0820b07')
        expected = 'c6221a5bde3bd8dd3794a5fa9ab57f8ff1e6b3651339efb49c5276490feec04f'
        self.assertEqual(current, {**previous, 'inventory.json': expected})
        self.assertNotEqual(current['inventory.json'], previous['inventory.json'])
        self.assertEqual(guest_media.review_inputs('f20c4f99ec6b2361dfea179085f974b7c0ea2eac'), current)
        self.assertEqual(guest_media.review_inputs('11ed12c49f9b434a25fca8cc064bcd7b6e5c44b5'), current)
        self.assertEqual(guest_media.review_inputs('7fb475ba29d8080d4d36cf66206a2e1b81611cf0'), current)
        self.assertEqual(guest_media.review_inputs('567c847299727fc1e7bd24791f043bf2f77c0102'), current)
        self.assertEqual(guest_media.review_inputs('00ef48f4fca976135323ff8f360a69aab3244cb1'), current)
        self.assertEqual(guest_media.review_inputs('bb98cf11ca2b64e9f710f77fe8d7f1dbee013170'), current)
        self.assertEqual(guest_media.review_inputs('37a79e7706d19b9ec4c5e167e1f9dca2fa01c917'), current)

    def test_source_comments_preserve_the_previous_inventory_and_windows_features(self):
        previous = guest_media.review_inputs('37a79e7706d19b9ec4c5e167e1f9dca2fa01c917')
        current = guest_media.review_inputs('2d37d9187c717f32d2100b5fd269165bedfc8515')
        self.assertEqual(guest_media.review_inputs('58d546665ad7dd1b74c445563b025ea3dc1974db'), current)
        self.assertEqual(guest_media.review_inputs('f6ca516cc64acf0c6591f03946548c9c3cc12851'), current)
        self.assertEqual(guest_media.review_inputs('83b43f00850439d494ff33454609e686cacbaa27'), current)
        self.assertEqual(guest_media.review_inputs('ebfbe9f5d7c3e378711365d47216f0a448ed8cdc'), current)
        self.assertEqual(guest_media.review_inputs('9bd98eb0b94a4d401a4d246d66b240247d0b6395'), current)
        self.assertEqual(guest_media.review_inputs('bc7b7918849bf5d16f182fd3b583315599b774b5'), current)
        expected = 'cc1381eab8b9b057288d42aed4b1a1abbd4d4ec01b45043359b0939a9f472a7c'
        self.assertEqual(current, {**previous, 'inventory.json': expected})
        self.assertNotEqual(current['inventory.json'], previous['inventory.json'])

    def test_reuse_declaration_changes_only_the_new_disc_inventory(self):
        previous = guest_media.review_inputs('1782c07f84f89d880aa7639234373b7d5db6f225')
        current = guest_media.review_inputs('b38fec328663985b84575b55d61cb08c5c904332')
        self.assertEqual(guest_media.review_inputs('9153d990cc4868b043839c9288f9c14f4ef56579'), current)
        self.assertEqual(guest_media.review_inputs('49418a6fdc5cf8088b27f03eabd72e73af66c2fe'), current)
        self.assertEqual(guest_media.review_inputs('a83ecf87cebfabf171644a777eec9df0002b400d'), current)
        self.assertEqual(guest_media.review_inputs('49860d2b5153e6279359a7bc939666a216916aef'), current)
        self.assertEqual(guest_media.review_inputs('635d0c64ed1022f2ad0df6ce4316b3325ba34e7e'), current)
        self.assertEqual(guest_media.review_inputs('d1ef8a39f8e51c0bc53666b2eacb09e37447d722'), current)
        self.assertEqual(guest_media.review_inputs('0b717dbc23217861094403bd0d29c20d08ca4e2e'), current)
        self.assertEqual(guest_media.review_inputs('0c18cca72fdcdac1ca9908f3b77394f2d7177c62'), current)
        self.assertEqual(guest_media.review_inputs('01d419856ec34dfb4d6ad291c8882dbc5d7aa67f'), current)
        expected = '99258b9295352327f4343c1c3f54a011238d2f4e7d8655c8049220fb5b55dd81'
        self.assertEqual(current, {**previous, 'inventory.json': expected})
        self.assertNotEqual(current['inventory.json'], previous['inventory.json'])

    def test_inventory_and_native_features_must_match_the_selected_git_review(self):
        with tempfile.TemporaryDirectory() as name:
            path = Path(name)
            graph = guest_media.TARGET+'.json'
            (path/graph).write_text('{"features":{}}')
            (path/'inventory.json').write_text('{}')
            empty = sha(path/'inventory.json')
            pins = {graph:sha(path/graph), 'inventory.json':empty}
            target = dict(normalBuildFeatureSetsSha256=empty)
            review = dict(inventorySha256=empty, targets={guest_media.TARGET:target})
            with patch.object(guest_media, 'REVIEW', pins), patch.object(guest_media.subprocess, 'check_output') as git:
                git.return_value = json.dumps(review)
                self.assertEqual(guest_media.candidate_review(path, UPDATE), path/'inventory.json')
                self.assertIn(UPDATE+':tools/rust-qa/combined-profile/review.json', git.call_args.args[0])
                for source in (graph, 'inventory.json'):
                    original = (path/source).read_bytes()
                    (path/source).write_text('{"features":{"unexpected":[]}}')
                    with self.assertRaisesRegex(ValueError, 'Original input differs'):
                        guest_media.candidate_review(path, UPDATE)
                    with patch.dict(pins, {source:sha(path/source)}), self.assertRaisesRegex(ValueError, 'Git review'):
                        guest_media.candidate_review(path, UPDATE)
                    (path/source).write_bytes(original)

    def test_rejects_an_unidentified_toolchain_before_staging(self):
        with tempfile.TemporaryDirectory() as name:
            path = Path(name)
            (path/'inputs.json').write_text('{}')
            with self.assertRaisesRegex(ValueError, 'Original input differs'):
                guest_media.candidate_media(path, path, path/'stage', next(iter(guest_media.CANDIDATES)))
            self.assertFalse((path/'stage').exists())

    def test_candidate_rejects_a_swapped_restored_manifest_or_compiler_archive(self):
        with tempfile.TemporaryDirectory() as name:
            path = Path(name)
            revision = next(iter(guest_media.CANDIDATES))
            root = path/'prototype'/revision[:7]/'offline/windows-current/isolated'
            kit = root/'kit'
            (kit/'reference').mkdir(parents=True)
            (path/'inputs.json').write_text('{}')
            (root/'worker.zip').write_bytes(b'original')
            digest = sha(root/'worker.zip')
            manifest = dict(revision=revision, target=guest_media.TARGET,
                            compilerArchives=dict(worker=digest, package='a'*64))
            (kit/'kit.json').write_text(json.dumps(manifest))
            with tarfile.open(root/'windows-x64-sources.tar', 'w') as archive:
                archive.add(kit/'kit.json', 'kit.json')
            receipt = kit/'reference/portable-package.json'
            receipt.write_text(json.dumps(dict(revision=revision, packageSha256='a'*64, repeatSha256='a'*64,
                                               comparison='two portable assemblies from one compiler pair')))
            pins = dict(sources=sha(root/'windows-x64-sources.tar'), reference=sha(receipt), portable='a'*64)
            with (patch.object(guest_media, 'CACHE', path),
                  patch.object(guest_media, 'UPDATE_INPUTS', sha(path/'inputs.json')),
                  patch.dict(guest_media.CANDIDATES, {revision:pins})):
                (kit/'kit.json').write_text('{}')
                with self.assertRaisesRegex(ValueError, 'Restored manifest differs'):
                    guest_media.candidate_media(path, path, path/'stage', revision)
                (kit/'kit.json').write_text(json.dumps(manifest))
                (root/'worker.zip').write_bytes(b'replacement')
                with self.assertRaisesRegex(ValueError, 'Original input differs'):
                    guest_media.candidate_media(path, path, path/'stage', revision)
            self.assertFalse((path/'stage').exists())

    def test_package_reference_binds_its_archives_and_revision(self):
        with tempfile.TemporaryDirectory() as name:
            kit = Path(name)
            (kit/'reference').mkdir()
            path = kit/'reference/portable-package.json'
            row = dict(revision=CURRENT, byteIdentical=True, packageSha256='a'*64, repeatSha256='a'*64)
            path.write_text(json.dumps(row))
            with patch.dict(PACKAGE_REFERENCES, {CURRENT:(sha(path), 'a'*64)}):
                self.assertEqual(qualified_package(kit), row)
                path.write_text(json.dumps({**row, 'repeatSha256':'b'*64}))
                with self.assertRaisesRegex(ValueError, 'qualified portable'):
                    qualified_package(kit)
                path.write_text(json.dumps({**row, 'revision':REVISION}))
                with self.assertRaisesRegex(ValueError, 'qualified portable'):
                    qualified_package(kit)

    def test_returned_images_cannot_select_another_packaging_revision(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            (root/'reference').mkdir()
            path = root/'reference/portable-package.json'
            path.write_text(json.dumps({'revision':REVISION}))
            with self.assertRaisesRegex(ValueError, 'another revision'):
                package_from_build(CURRENT, root, root, root, root, {})
            with self.assertRaisesRegex(ValueError, 'Original input differs'):
                package_from_build(REVISION, root, root, root, root, {})

    def test_dvd_readback_names_a_regular_file_even_under_dev(self):
        def run(args, **kwargs):
            nonlocal image
            if '-indev' in args:
                self.assertEqual(args[args.index('-indev') + 1], f'stdio:{image}')
                Path(args[-1]).mkdir()
            else:
                image = Path(args[args.index('-o') + 1]).resolve()
                image.write_bytes(b'fixture')

        image = None
        with tempfile.TemporaryDirectory() as name, patch.object(guest_media.subprocess, 'run', run):
            root = Path(name)
            (root/'stage').mkdir()
            write_iso(root/'stage', root/'test.iso')
            self.assertEqual((root/'test.iso').read_bytes(), b'fixture')

    @unittest.skipUnless(shutil.which('xorriso'), 'requires the DVD mastering tool')
    def test_iso_is_stable_across_independent_staging_directories(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            for label in ('first','second'):
                media = root/label
                media.mkdir()
                (media/'inputs.json').write_bytes(b'dvd test')
                write_iso(media, root/(label+'.iso'))
            self.assertEqual(sha(root/'first.iso'), sha(root/'second.iso'))
            (root/'second/inputs.json').write_bytes(b'changed')
            write_iso(root/'second', root/'changed.iso')
            self.assertNotEqual(sha(root/'first.iso'), sha(root/'changed.iso'))

    def test_only_the_requested_toolset_tree_is_mapped(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            vsix = root/'tools.vsix'
            prefix = 'Contents/VC/Tools/MSVC/14.52.37025/'
            with zipfile.ZipFile(vsix, 'w') as archive:
                archive.writestr(prefix+'bin/Hostx64/x64/cl.exe', b'compiler')
                archive.writestr('metadata.xml', b'metadata')
                archive.writestr('Contents/VC/Tools/MSVC/14.51.0/bin/Hostx64/x64/cl.exe', b'other compiler')
            zip_tree(vsix, prefix, 'vc', root/'tree')
            files = [p for p in (root/'tree').rglob('*') if p.is_file()]
            self.assertEqual(files, [root/'tree/vc/bin/Hostx64/x64/cl.exe'])
            self.assertEqual(files[0].read_bytes(), b'compiler')
            with self.assertRaises(FileExistsError):
                zip_tree(vsix, prefix, 'vc', root/'tree')

    def test_changed_original_and_unsafe_layout_are_rejected(self):
        with tempfile.TemporaryDirectory() as name:
            path = Path(name)
            original = path/'input'
            original.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'Original input differs'):
                checked(original, '0'*64)
            for unsafe in ('../escape', '/absolute', 'C:/absolute', 'vc/..\\escape'):
                with self.subTest(path=unsafe), self.assertRaises(ValueError):
                    add(path, unsafe, io.BytesIO(b'file'))


if __name__ == '__main__':
    unittest.main()
