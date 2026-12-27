"""Run native NTFS link and large-album checks in the disposable standard account."""
import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
import traceback
from zipfile import ZipFile


HERE = Path(__file__).resolve().parent
WORKER = 'immich-folder-watch-worker.exe'
WORKER_BIN = 'immich-folder-watch-worker'
HARNESSES = {
    'safe_fs': ('lib', 'safe_fs.exe'),
    'immich_folder_watch': ('lib', 'immich_folder_watch.exe'),
    WORKER_BIN: ('bin', 'worker-guard-tests.exe'),
}
START_REVISION = 'f685f996f37dac4c818e0c3bd62e5eeeccef16cd'
START_OWNERS = {'handles': 'safe_fs', 'stopped_wal': 'ifw_persistence'}
START_TESTS = {
    'mappingLength': ('handles', 'private_ntfs_mapping_flush_requires_write_sharing_and_never_extends_the_file'),
    'mappingAlias': ('handles', 'private_ntfs_mapping_flush_refuses_an_alias_and_a_byte_identical_replacement'),
    'walReadonly': ('stopped_wal', 'ntfs::private_start_requires_write_access_to_both_wal_files_for_flushing'),
    'walLive': ('stopped_wal', 'ntfs::flushing_a_live_index_preserves_sqlites_lock_and_the_original_pair'),
    'walZero': ('stopped_wal', 'ntfs::a_full_size_zeroed_index_never_authorizes_a_committed_wal'),
    'walEmpty': ('stopped_wal', 'empty_wal_and_zero_index_headers_still_require_inspection'),
}
TESTS = {
    'safe_fs': ('safe_fs', 'unlink_windows::tests::query_the_original_object_through_move_and_removal_of_both_names'),
    'immich_folder_watch': ('immich_folder_watch',
                            'upload_worker::tests::published_download_replaced_before_observation_cannot_rebind_on_retry'),
}
GUARD_TESTS = {
    'childNames': ('safe_fs', 'identity_tests::child_name_filter_keeps_the_open_parent_and_propagates_interruptions'),
    'stageNames': (WORKER_BIN, 'legacy_import::successor::tests::stage_names_follow_platform_case_rules_and_require_both_numbers'),
    'offlineFence': (WORKER_BIN, 'legacy_import::successor::tests::offline_fence_checks_the_stage_beside_an_unrelated_link'),
    'portableAdmission': (WORKER_BIN, 'legacy_import::windows::installed::tests::'
                          'portable_admission_blocks_wpf_until_the_last_reader_releases_the_original'),
}
INDEX_TESTS = {
    'disconnectedClaim': (WORKER_BIN, 'legacy_import::successor::tests::'
                          'a_reservation_without_its_claim_excludes_paths_but_never_selects_a_writer'),
    'retiredWriter': (WORKER_BIN, 'legacy_import::successor::tests::'
                      'earlier_writer_cannot_resume_after_a_durable_retirement_before_the_registry_link'),
    'serviceOrigin': (WORKER_BIN, 'legacy_import::successor::tests::'
                      'ordinary_successors_remember_an_original_service_import'),
}
# Only select tests compiled into the corresponding original worker harness.
BACKUP_TESTS = {
    'occupiedGenerations': (WORKER_BIN, 'tests::occupied_generations_are_skipped_without_replacing_them'),
    'unsealedCopy': (WORKER_BIN, 'legacy_import::tests::only_a_private_unsealed_copy_can_be_set_aside'),
}
LINK_TESTS = {
    'publicationPair': (WORKER_BIN, 'legacy_import::tests::'
                        'interrupted_publication_requires_exactly_two_names_of_the_same_object'),
}
# Only these workers include the Windows root comparison before the first inventory.
PEER_REVISIONS = {
    '9bd98eb0b94a4d401a4d246d66b240247d0b6395',
    '3c272064d2a18d5d96035da5ce9e27a22b87c46b',
    'eb9e9adba31ff29759aae2d7de31d744235dcedb',
    '89770be31685d810e66b12843d9d9a5d41d1a5ae',
    '586c6c36fd6116e6927dae12b23f188ab5b7ae96',
    'bc7b7918849bf5d16f182fd3b583315599b774b5',
    'd0e8d92e854256ad7416fcade700aa41049c9293',
    'bcb582c189ec9a4f81e98ce75241614e716cdd5d',
    '6db1b8ece884a478711654c55f791936b1730699',
    '56a250079d0ebbe4f2751c9714648ad801ea706e',
    '07e3a7efc245916cccf2236985b6cb91d56fd93c',
    '0caf81653c615fa148419f7e68d19b46aa8a39ba',
    'af03720db80a6bea63d3183c8def3a8851b4f468',
    'c77a5a00379ad3899d7860458a85ad81f07f77d2',
    '35097ab0763ca096a4f72f31693caed26507bf6c',
    '6860e9607a6d1a4e52ca5ead4f8699ad35b927c0',
    'e2845a6cfe4b4f342c2170cfa41317ab2933a243',
    '44fb4fa42b348de1486359c37bc80fbe2d0d8920',
    'd20952e97b6760df008c3c2ed99d5b7e6c6dc17d',
    '43976a0479b5139ecf1fe094486fcd25fff20d47',
    START_REVISION,
}
PEER_TESTS = {
    'peerRootSpelling': ('immich_folder_watch', 'upload_worker::tests::'
                         'ordinary_and_canonical_windows_roots_compare_across_inventory_order'),
    'peerUnopened': ('immich_folder_watch', 'upload_worker::reconcile::planning_tests::'
                     'a_peer_without_an_inventory_can_hold_only_live_matching_downloads'),
    'peerDisconnected': ('immich_folder_watch', 'upload_worker::reconcile::planning_tests::'
                         'disconnected_upload_drive_still_blocks_only_matching_downloads'),
    'peerMirrorFirst': ('immich_folder_watch', 'upload_worker::reconcile::planning_tests::'
                        'first_mirror_inventory_respects_an_unopened_upload_peers_deletion'),
}
PEER_CONTROL = 'peer-control.exe'
PEER_OBSERVER = 'peer_tombstone.py'
PEER_INPUTS = dict(revision='ebfbe9f5d7c3e378711365d47216f0a448ed8cdc',
                   packageSha256='1a51057c7a980f1cf42399bfec626534b69bf8a2de9e1373a6b657677a92af88',
                   workerSha256='8da4cb085bd47bd4d43aac2d2539757ab5d768d94dc76647ea4ed4a421651ec6',
                   observerSha256='91a2f3e1fb1a55935de5dbdb74a1f774c6262bd3fb2a5d98a1faeff4bc996379')
REPLACEMENT_REVISIONS = {
    *PEER_REVISIONS,
    '83b43f00850439d494ff33454609e686cacbaa27',
    'ebfbe9f5d7c3e378711365d47216f0a448ed8cdc',
    'f6ca516cc64acf0c6591f03946548c9c3cc12851',
    '58d546665ad7dd1b74c445563b025ea3dc1974db',
    '2d37d9187c717f32d2100b5fd269165bedfc8515',
    '37a79e7706d19b9ec4c5e167e1f9dca2fa01c917',
    'bb98cf11ca2b64e9f710f77fe8d7f1dbee013170',
    '00ef48f4fca976135323ff8f360a69aab3244cb1',
    '567c847299727fc1e7bd24791f043bf2f77c0102',
    'f69ded148f2eb0fb1e8be85af2441bafe0072266',
    '7fb475ba29d8080d4d36cf66206a2e1b81611cf0',
    '11ed12c49f9b434a25fca8cc064bcd7b6e5c44b5',
}
# Only this archived guest observer predates the four whole-library imports.
PREVIOUS_REPLACEMENT = ('11ed12c49f9b434a25fca8cc064bcd7b6e5c44b5',
                        'cd00fc594862b395c3c6ace93ee140abaa85a9f0999762cecb79049b9f883346')
# This observer checked both destinations, without a start between selections.
DIRECT_REPLACEMENT = ('7fb475ba29d8080d4d36cf66206a2e1b81611cf0',
                      '924b1110587273aaa42af8bd89851b2693794a624ca0e161358c9f935a48c86d')
REPLACEMENT_INPUTS = {
    'checkpoint.py': 'dd5919b2702f858222e88c923f47f9282d737db9745c283d3e871d56da290eb5',
    'checkpoint_deletion.py': '59fad0fabd19445866bed6b9c2ce27c4764364a772ecd6245a7f2bbf3d47d21a',
    'local_trash_replacement.py': '8274a787d59cb8508f4dd83f0be04e0e2144b6687ce18740329bacfcd8e26c26',
}
ACCOUNT_TOMBSTONE_REVISIONS = {
    *REPLACEMENT_REVISIONS,
    'f20c4f99ec6b2361dfea179085f974b7c0ea2eac',
}
OFFLINE_EDIT_REVISIONS = {
    *ACCOUNT_TOMBSTONE_REVISIONS,
    'edbe202430b4232cd4c49c5e3728d214f0820b07',
}
INDEXED_MOVE_REVISIONS = {
    *OFFLINE_EDIT_REVISIONS,
    '01d419856ec34dfb4d6ad291c8882dbc5d7aa67f',
    '0c18cca72fdcdac1ca9908f3b77394f2d7177c62',
}
INDEXED_MOVE_TESTS = {
    'indexedChildren': ('immich_folder_watch',
                        'upload_worker::rename_moves::indexed_album_move_releases_only_selected_children'),
}
NTFS_RENAME_REVISIONS = {
    *INDEXED_MOVE_REVISIONS,
    '0b717dbc23217861094403bd0d29c20d08ca4e2e',
}
NTFS_RENAME_TESTS = {
    'pinnedRename': ('immich_folder_watch',
                     'upload_worker::rename_moves::pinned_ntfs_rename_requires_the_original_file_and_parent'),
}
RENAME_CONFLICT_REVISIONS = {
    *NTFS_RENAME_REVISIONS,
    'd1ef8a39f8e51c0bc53666b2eacb09e37447d722',
}
RENAME_CONFLICT_TESTS = {
    'albumRenameConflict': ('immich_folder_watch', 'upload_worker::albums::'
                            'album_move_checks_every_destination_and_rolls_back_a_late_conflict'),
}
ALBUM_HISTORY_REVISIONS = {
    *RENAME_CONFLICT_REVISIONS,
    '635d0c64ed1022f2ad0df6ce4316b3325ba34e7e',
}
ALBUM_HISTORY_INPUTS = {
    'download_order.py': '3e79da8e522521cc71922a9d09022856f68059422bd053d792496caa41ab30d9',
    'duplicate_album_titles.py': 'ada351a87d76a6ab54deffa186353f1f27eb0e2c2acb7b18444f641a7625f4fe',
    'duplicate_names.py': '1144eea0d69c46b1a8b783c1bd6eff63950affce2404511af6be47733265ce90',
    'large_album_rename.py': '9ad6db27f204c3fb44ec1a2faa6a27ab67f2a9428cde613d28e08d8915840a5a',
    'large_cold_history.py': '246a1f1e44d1993c51ea097f070340127c479dbe8a599ec0eb9832cf800d5da7',
    'large_filtered_move.py': '169f4dc0884bc331905350d892689091a44b1208c5733d9c17e8987b6f62d04d',
    'large_folder_moves.py': '97a20b811444cf01083ef369415f50f193995bcfaaeb728f6f4e7ff873fbbca5',
    'reserved_album.py': 'fba9ef27ff388fd5367cace04b34ebf10309bc263c35050804bc978f48770a69',
    'sync_flow.py': '72d7a41a92a35881022b5d338589caae02d13292e4cb3a9d52f72b9fcd568bc9',
    'upload_new_stop.py': '66488c2da4d087b0cbad2968a86964607c30e104b733cb6a3c5a287099dbe84b',
    'worker_flow.py': '16ab8771efa15948372b298d6d04bf6e4717ebaf4751cc0be77ec2669b80becd',
}
RENAME_CONFLICT_INPUTS = {
    **ALBUM_HISTORY_INPUTS,
    'album_rename_conflict.py': 'fca0f25a9e6848424142f310ce6b930c102834a607e89c6396e2c38cb98d7897',
}
NTFS_RENAME_INPUTS = {
    **RENAME_CONFLICT_INPUTS,
    'album_rename_conflict.py': '81df8cdbf56521ddcd66615555969ce65400c9d748411bf58fa00d0a5f1e43d7',
    'large_album_rename.py': '0967ec9e5b8fdfe0e7072f588b2b83d07fa2395458c241d0952128af3e6769c5',
    'large_filtered_move.py': '66300d2c7d9328c6199dd3e3135fe9fc765035dccb754d212b63e1e27e8a5bee',
}
INDEXED_MOVE_INPUTS = {
    **NTFS_RENAME_INPUTS,
    'large_filtered_move.py': 'cd7e1ee4674fc83c7eee9da74a52f051142273386cf6db986402af02495f92d8',
    'indexed_album_move.py': '3ebb954246f8e5ea1679892d76c31d5f425522fdcd47131ca3b2bc8d929ea2ce',
}
ACTIVE_HISTORY_REVISIONS = {
    *ALBUM_HISTORY_REVISIONS,
    '49860d2b5153e6279359a7bc939666a216916aef',
}
ACTIVE_HISTORY_INPUTS = {
    'active_history_guards.py': 'ac2cc592c18e6c93ce7071ec14e5759a9b10784365a34cfb6f46c655e7cca610',
    'large_active_history.py': '07370521f4d1a39051aa7abc8ea29cfb46572b547c516f6d56155817049e2fd7',
    'large_sync_inventory.py': '948c0f65cd62512bc5df8575313262351d1788fa3104da5a494e68978f5c6f71',
    'sync_flow.py': '72d7a41a92a35881022b5d338589caae02d13292e4cb3a9d52f72b9fcd568bc9',
    'upload_new_stop.py': '66488c2da4d087b0cbad2968a86964607c30e104b733cb6a3c5a287099dbe84b',
    'worker_flow.py': '16ab8771efa15948372b298d6d04bf6e4717ebaf4751cc0be77ec2669b80becd',
}
RESTORED_ALBUM_REVISIONS = {
    *ACTIVE_HISTORY_REVISIONS,
    'a83ecf87cebfabf171644a777eec9df0002b400d',
    '49418a6fdc5cf8088b27f03eabd72e73af66c2fe',
    '9153d990cc4868b043839c9288f9c14f4ef56579',
}
RESTORED_ALBUM_INPUTS = {
    'restored_album_edit.py': '7dca67234cc62ab5cc87b2954b19340a3f35f061bbc5347f8e78f884de467bd9',
    'cold_album_membership.py': '81cc9f0d7169c5da79981ba60bdccd7eaf75e9da21ddf4a0dba89c4d443289b5',
}
# Preserve interrupted settings in an unopened import after a second donor change.
SAVE_CHANGED_REVISIONS = {
    *RESTORED_ALBUM_REVISIONS,
    'b38fec328663985b84575b55d61cb08c5c904332',
    '1782c07f84f89d880aa7639234373b7d5db6f225',
}
# The WAL comparison supplements the standalone control for the listed revisions.
WAL_IMPORT_REVISIONS = {
    *RESTORED_ALBUM_REVISIONS,
    'b38fec328663985b84575b55d61cb08c5c904332',
    '1782c07f84f89d880aa7639234373b7d5db6f225',
    '600e58ab6a2d083fbb72faaf840f9a3d32cbd976',
    '9ada748036edc4e6d6feb8ef838fb05e4ac2767f',
    '78c476695b51adba2a429bcdaad1e8462fb63ecc',
}
# Pin the package commit after it is built. Keep older results on their original plan.
LARGE_IMPORT_REVISIONS = {
    *RESTORED_ALBUM_REVISIONS,
    'b38fec328663985b84575b55d61cb08c5c904332',
    '1782c07f84f89d880aa7639234373b7d5db6f225',
    '600e58ab6a2d083fbb72faaf840f9a3d32cbd976',
    '9ada748036edc4e6d6feb8ef838fb05e4ac2767f',
    '78c476695b51adba2a429bcdaad1e8462fb63ecc',
    '47f0cd280e290d86ebc2d60e041151a46dea7e20',
    'e9d077f76a81cac14e33350b6c82d2c8d582cb66',
    'e1b3b728279c123a30ac6ce01f2177bb688e5f4d',
    '982ec3a9725a353a7140da1e1c8948528c978d6e',
    'fea47882d9e42d8743e26b331e1b099eb1ec18bf',
    '6d89e7d45497f7c485250cc57811d31cc8cd56e1',
    '659dcc94dbef2d72ad33e375680aad1db17186ba',
}
BACKUP_PLANS = {
    **{revision: BACKUP_TESTS | LINK_TESTS for revision in LARGE_IMPORT_REVISIONS},
    '9334ec7681b2496e6d2447d92a3d2fedfe4abea1': BACKUP_TESTS,
    '473eca1e0359b33561aef7531243c9dc78895991': BACKUP_TESTS | LINK_TESTS,
}
# These archived controls predate the disconnected-claim regression test.
PRE_INDEX = {
    '448d53b9d669cf6046438e48acc4ed4a20e4ef50',
    '08551812640401294e09668d7d0e70f6f52bc3ea',
    '0bbaf0d7ec7cb127a6aab2251c7729a70b2f4d4b',
    '77569b9fdd139e4f13fece40d4d0cf8a87a6ce1e',
}
# The guest observer, independent of the product revision, determines the
# required writer trials. Only these archived scripts predate the single scan.
PRE_SCAN_OBSERVERS = {
    'af49044a88b12eeacca431facb176ebc7da58d5d83edbb1ea6f885f35f08da55': (False, False),  # c6c1130a
    'a6dc84acd4bb7af4b0984ccee6ebf490405e553381e3c5689b6335bdd8be21cb': (True, False),   # f63545e8
    'f6ec03ae84251c33e2a000a3df08f4b36a14a80531e5c10159f9bf8b87705459': (True, True),    # 0ef64328
}
CASES = {
    'survivingLink': (),
    'immediate': ('--move-unlink-guard',),
    'delayed': ('--move-unlink-guard', '--settle-before-move'),
    'replacement': ('--replacement-guard',),
    'offlineEdit': ('--restored-content-guard',),
    'cancelLast': ('--windows-cancel-disposition-guard',),
    'cancelFirst': ('--windows-cancel-disposition-guard', '--primary-target'),
}
SCRIPTS = ('windows_delete_name.py', 'large_folder_deletion.py', 'large_folder_moves.py',
           'sync_flow.py', 'upload_new_stop.py', 'worker_flow.py')


def album_inputs(revision):
    if revision in INDEXED_MOVE_REVISIONS:
        return INDEXED_MOVE_INPUTS
    if revision in NTFS_RENAME_REVISIONS:
        return NTFS_RENAME_INPUTS
    if revision in RENAME_CONFLICT_REVISIONS:
        return RENAME_CONFLICT_INPUTS
    return ALBUM_HISTORY_INPUTS if revision in ALBUM_HISTORY_REVISIONS else {}


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def stage_peer_control(job, qa, files):
    previous = qa.resolve().parents[2]/'artifacts/rust/prototype'/PEER_INPUTS['revision']/'local-1216/windows-payload-x64'
    folder = Path(os.environ.get('IFW_NTFS_PEER_CONTROL', previous))
    package = folder/'immich-folder-watch-windows-x64.zip'
    receipt = json.loads((folder/'windows-package.json').read_bytes())
    if (receipt['revision'] != PEER_INPUTS['revision'] or receipt['entries'][WORKER] != PEER_INPUTS['workerSha256']
            or not digest(package) == receipt['packageSha256'] == receipt['repeatSha256'] == PEER_INPUTS['packageSha256']):
        raise ValueError('Different double-built upload peer control package.')
    with ZipFile(package) as kit:
        prefix = 'immich-folder-watch-windows-x64/'
        if kit.read(prefix+'REVISION.txt').decode('ascii').strip() != PEER_INPUTS['revision']:
            raise ValueError('Wrong upload peer control revision.')
        with kit.open(prefix+WORKER) as source, (job/PEER_CONTROL).open('xb') as output:
            shutil.copyfileobj(source, output)
    files[PEER_CONTROL] = digest(job/PEER_CONTROL)
    if files[PEER_CONTROL] != PEER_INPUTS['workerSha256'] or files[PEER_OBSERVER] != PEER_INPUTS['observerSha256']:
        raise ValueError('Different upload peer control or observer.')


def harnesses(revision):
    """Keep archived DVDs on their original selection of native test programs."""
    if revision == START_REVISION:
        return HARNESSES | {name: ('test', name+'.exe') for name in START_OWNERS}
    return HARNESSES


def workspace_receipt(archive, expected, revision, job=None):
    """Verify the original compiler stream and harness bytes, optionally staging them."""
    workspace = runpy.run_path(str(HERE.parent/'workspace.py'))
    sha = digest(archive)
    if sha != expected.removeprefix('sha256:'):
        raise ValueError('The workspace archive differs from the expected digest.')
    selected = {}
    with ZipFile(archive) as kit:
        manifest = json.loads(kit.read('build.json'))
        compiler = kit.read('compiler.jsonl')
        rows = workspace['harnesses'](compiler)
        workspace['workspace_target'](manifest, rows)
        if (len(kit.namelist()) != len(set(kit.namelist())) or manifest['suite'] != 'workspace'
                or manifest['revision'] != revision
                or manifest['lockSha256'] != digest(workspace['LOCKS']['workspace'])
                or hashlib.sha256(compiler).hexdigest() != manifest['compilerSha256']
                or set(rows) != set(manifest['binaries'])):
            raise ValueError('The workspace compiler receipt differs from the package or compiler stream.')
        for target, (kind, filename) in harnesses(revision).items():
            names = [name for name, row in rows.items() if row['target'] == target and row['kind'] == [kind]]
            if len(names) != 1:
                raise ValueError(f'Expected exactly one {target} {kind} test harness.')
            name, = names
            if target in START_OWNERS:
                owners = [r['package'] for r in rows.values()
                          if r['target'] == START_OWNERS[target] and r['kind'] == ['lib']]
                if owners != [rows[name]['package']]:
                    raise ValueError(f'Unexpected integration test package for {target}.')
            entry = manifest['binaries'][name]
            if entry != dict(rows[name], sha256=entry['sha256']):
                raise ValueError(f'Unexpected compiler target for {target}.')
            with kit.open(name) as source:
                if job is None:
                    actual = hashlib.file_digest(source, 'sha256').hexdigest()
                else:
                    destination = job/filename
                    with destination.open('xb') as output:
                        shutil.copyfileobj(source, output)
                    actual = digest(destination)
            if actual != entry['sha256']:
                raise ValueError(f'Unexpected executable hash for {target}.')
            selected[target] = dict(name=name, sha256=entry['sha256'])
        if rows[selected[WORKER_BIN]['name']]['package'] != rows[selected['immich_folder_watch']['name']]['package']:
            raise ValueError('The worker test harness must come from the application package.')
    return dict(archiveSha256=sha, compilerSha256=manifest['compilerSha256'], harnesses=selected)


def verify_workspace(archive, expected, inputs):
    receipt = workspace_receipt(archive, expected, inputs['revision'])
    if (any(inputs['unlinkWorkspace'].get(key) != value for key, value in receipt.items())
            or any(inputs['files'].get(filename) != receipt['harnesses'][target]['sha256']
                   for target, (_, filename) in harnesses(inputs['revision']).items())):
        raise ValueError('The staged workspace differs from the original compiler archive.')


def stage(job, qa, archive, expected, revision, files):
    receipt = workspace_receipt(archive, expected, revision, job)
    for target, (_, filename) in harnesses(revision).items():
        files[filename] = receipt['harnesses'][target]['sha256']
    transfers = HERE/'ntfs_transfers.py'
    scripts = set(SCRIPTS) | set(runpy.run_path(str(transfers))['SCRIPTS'])
    peer = revision in PEER_REVISIONS
    if peer:
        scripts.add(PEER_OBSERVER)
    restored = revision in RESTORED_ALBUM_REVISIONS
    if restored:
        scripts.update(RESTORED_ALBUM_INPUTS)
    observers = [HERE/'ntfs_unlink.py', HERE/'ntfs_profile_media.py', transfers]
    replacements = revision in REPLACEMENT_REVISIONS
    if replacements:
        observers.append(HERE/'ntfs_replacements.py')
        scripts.update(REPLACEMENT_INPUTS)
    active = revision in ACTIVE_HISTORY_REVISIONS
    if active:
        observers.append(HERE/'ntfs_active_history.py')
        scripts.update(ACTIVE_HISTORY_INPUTS)
    albums = album_inputs(revision)
    if albums:
        observers.append(HERE/'ntfs_album_history.py')
        scripts.update(albums)
    restart = LINK_TESTS.keys() <= BACKUP_PLANS.get(revision, {}).keys()
    if restart:
        observers.append(HERE/'ntfs_restart.py')
    for source in [*observers, *(qa/name for name in sorted(scripts))]:
        # A replay of an older package must use its original fixture bytes.
        if (source.name in albums and albums[source.name] != INDEXED_MOVE_INPUTS[source.name]
                and digest(source) == INDEXED_MOVE_INPUTS[source.name]):
            original = subprocess.check_output(
                ['git', '-C', qa, 'show', revision+':tools/rust-qa/prototype/'+source.name])
            (job/source.name).write_bytes(original)
        else:
            shutil.copyfile(source, job/source.name)
        files[source.name] = digest(job/source.name)
    if replacements and any(files[name] != sha for name, sha in REPLACEMENT_INPUTS.items()):
        raise ValueError('Different local replacement fixture.')
    if restored and any(files[name] != sha for name, sha in RESTORED_ALBUM_INPUTS.items()):
        raise ValueError('Different restored album observer or cold-start fixture.')
    if active and any(files[name] != sha for name, sha in ACTIVE_HISTORY_INPUTS.items()):
        raise ValueError('Different active history observer or fixture.')
    if any(files[name] != sha for name, sha in albums.items()):
        raise ValueError('Different album history fixture.')
    if peer:
        stage_peer_control(job, qa, files)
    return dict(receipt,
                alignment54=True, lateLogClaim=True, guardTests=True, profileMediaSha256=files['ntfs_profile_media.py'],
                transferSha256=files['ntfs_transfers.py'], indexTests=revision not in PRE_INDEX,
                writerSha256=files['cleanup_open_writer.py'], keepAfterUpload=True, singleScan=True,
                backupTests=list(BACKUP_PLANS.get(revision, {})),
                **({'peerTombstone': PEER_INPUTS.copy()} if peer else {}),
                **({'restoredAlbumInputs': RESTORED_ALBUM_INPUTS.copy()} if restored else {}),
                **({'replacementInputs': REPLACEMENT_INPUTS.copy(),
                    'replacementSha256': files['ntfs_replacements.py']} if replacements else {}),
                **({'activeHistoryInputs': ACTIVE_HISTORY_INPUTS.copy(),
                    'activeHistorySha256': files['ntfs_active_history.py']} if active else {}),
                **({'albumHistoryInputs': albums.copy(),
                    'albumHistorySha256': files['ntfs_album_history.py']} if albums else {}),
                **({'restartSha256': files['ntfs_restart.py']} if restart else {}))


def writer_plan(workspace, files):
    """Require the trials staged by the host even when the guest omits a result."""
    observer = workspace['transferSha256']
    if observer != files['ntfs_transfers.py']:
        raise ValueError('Different NTFS transfer observer in the workspace receipt.')
    writer, keep = PRE_SCAN_OBSERVERS.get(observer, (True, True))
    scan = observer not in PRE_SCAN_OBSERVERS
    if (('writerSha256' in workspace) != writer or ('cleanup_open_writer.py' in files) != writer
            or (writer and workspace['writerSha256'] != files['cleanup_open_writer.py'])
            or workspace.get('keepAfterUpload', False) is not keep
            or workspace.get('singleScan', False) is not scan):
        raise ValueError('Mismatched NTFS shared-writer test plan.')
    return dict(open_writer=writer, keep=keep, scan=scan)


def verify_names(names, *, alignment54=False):
    modes = {'unlink', 'move-then-unlink', 'hard-link', 'win32-delete', 'legacy-disposition',
             'legacy-hard-link', 'cancel-disposition', 'delete-both-links', 'cancel-final-link'}
    if set(names) != modes:
        raise ValueError('Incomplete native name observations.')
    before = names['delete-both-links']['before']
    if alignment54 or 'alignment54' in before:
        aligned, shifted = before['alignment54']
        for offset, sample in ((0, aligned), (4, shifted)):
            if (sample['bufferMod8'] != offset or sample['ioStatusMod8'] != 0 or sample['requested'] != 12
                    or not re.fullmatch('0x[0-9a-f]{1,8}', sample['ntstatus'])):
                raise ValueError('Unexpected class 54 alignment or status.')
            # A local kernel may accept either buffer. Only the aligned query must succeed.
            if offset and int(sample['ntstatus'], 16) != 0:
                if not sample['win32Error'] or sample['returned'] != 0 or any(
                        sample[k] is not None for k in ('accessible', 'total', 'deletePending')):
                    raise ValueError('Invalid data from a refused class 54 query.')
            elif (sample['ntstatus'] != '0x0' or sample['win32Error'] or sample['returned'] != 12
                  or sample['accessible'] != 1 or sample['total'] != 1 or sample['deletePending'] is not False):
                raise ValueError('The class 54 query did not identify one accessible name.')
    for mode, states in names.items():
        required = {'before': 1}
        if mode in ('hard-link', 'legacy-hard-link', 'delete-both-links', 'cancel-final-link'):
            required['twoNames'] = 2
        if mode in ('delete-both-links', 'cancel-final-link'):
            required['afterFirstRemoval'] = 1
        if mode == 'cancel-disposition':
            required.update(clearedWithDeleterOpen=1, movedOutsideAfterCancel=1)
        elif mode == 'cancel-final-link':
            required['survivingLink'] = 1
        else:
            required['afterUnlink'] = int(mode in ('hard-link', 'legacy-hard-link'))
        if mode == 'move-then-unlink':
            required['afterMove'] = 1
        if mode.startswith('cancel-') and 'markedWithDeleterOpen' not in states:
            raise ValueError(f'Missing pending disposition for {mode}.')
        for phase, sample in states.items():
            info = sample['fileStandardLink']
            if info['ntstatus'] != '0x0' or info['returned'] != 12:
                raise ValueError(f'NTFS class 54 failed at {mode}/{phase}.')
        for phase, accessible in required.items():
            if states[phase]['fileStandardLink']['accessible'] != accessible:
                raise ValueError(f'Unexpected accessible link count at {mode}/{phase}.')


def verify_album(case, record, worker):
    asset = 'photo-000' if case == 'cancelFirst' else 'photo-256'
    trash = case in ('survivingLink', 'immediate', 'delayed')
    mutations = [['DELETE', '/api/assets', {'ids': [asset], 'force': False}]] if trash else []
    before, after = record['before'], record['after']
    restart = record['restart']
    if (record['workerSha256'] != worker or record['asset'] != asset or record['unaffectedOriginals'] != 256
            or record['localAbsent'] is not True or record['trashed'] is not trash or record['mutations'] != mutations
            or before[1:] != [asset, 'Large Album', 0, None] or before[:3] != after[:3]
            or restart['uploaded'] or restart['downloaded']
            or (not trash and before != after)
            or (trash and (after[3] != 1 or not after[4] or record['restartExitCode'] or record['restartErrors']
                           or restart != dict(uploaded=0, downloaded=0, unchanged=256, pending=0, failed=0)))):
        raise ValueError(f'Unexpected trash request or restart history in {case}.')
    if case == 'survivingLink':
        if not all(record[key]['remoteActive'] for key in ('moveOutside', 'retainHardLink')):
            raise ValueError('The original did not survive its outside link.')
    if case in ('immediate', 'delayed'):
        if (record['beforeOutsideUnlink']['remoteActive'] is not True or record['unlinkedOutside'] is not True
                or ('settledBeforeMove' in record) != (case == 'delayed')):
            raise ValueError(f'Unexpected move sequence in {case}.')
        if case == 'immediate' and not all(record['windowsWorkerHandle'][step]['workerHoldsFile'] is True
                                           for step in ('afterDownload', 'beforeMove')):
            raise ValueError('The worker did not hold the newly downloaded original.')
    if case.startswith('cancel'):
        cancel = record['cancelledDisposition']
        pending = cancel['whilePending']
        original = hashlib.sha256(('synthetic original ' + asset).encode()).hexdigest()
        if (pending['pageTwoRequests'] < 3 or pending['mutations'] or pending['row'] != before
                or cancel['survivingOriginalSha256'] != original):
            raise ValueError(f'Unconfirmed cancellation in {case}.')
    if case == 'replacement':
        changed = record['replacedThenMoved']
        if not changed['unavailablePass'] or changed['oldFileId'] == changed['copyFileId']:
            raise ValueError('Missing independent replacement during outage.')
    if case == 'offlineEdit' and record['restoredLocalEdit']['postRemovalOriginalsRead'] != [asset]:
        raise ValueError('Missing comparison of the edited file with its original.')


def verify_offline_edit(record):
    """Distinguish a confirmed content mismatch from a missing unlink observation."""
    data = b'synthetic original photo-256'
    edit = record['restoredLocalEdit']
    observations = edit.get('observations')
    if (record.get('windowsWorkerHandle', {}).get('beforeOfflineUnlink', {}).get('workerHoldsFile') is not True
            or edit.get('reopenedUnchanged') != 257 or edit.get('reopenedPages', 0) < 1
            or edit.get('originalSha256') != hashlib.sha256(data).hexdigest()
            or edit.get('offlineEditSha256') != hashlib.sha256(b'X' * len(data)).hexdigest()
            or edit.get('originalsThroughStop') != ['photo-256']
            or not observations or observations[-1]['pages'] < 3
            or not any(r['originals'] == 1 and r['failed'] == 1
                       and any('restored local file differs' in e for e in r['errors']) for r in observations)):
        raise ValueError('Incomplete offline edit comparison.')


def verify_restored_album(result, worker):
    cases = result['cases']
    if (result['workerSha256'] != worker or result['control'] is not False
            or set(cases) != {'unchanged', 'edited', 'replaced'}):
        raise ValueError('Incomplete restored album comparison or wrong worker.')
    original = '48286a6e69635e3b677c2cf12b01e54fce742ee2dad4b40666b240e758bd21df'
    edit = '3e93a09d33a0981d50f20761cb58cb56c5c06a07cc2aff828b43736f0179fa1a'
    for name, case in cases.items():
        before, retained = case['original'], case['retained']
        failures = int(name != 'unchanged')
        if (case['restarts'] != [dict(failed=failures, unchanged=2-failures)] * 2
                or case['explicitRecovery'] is not (name == 'edited')
                or before['sha256'] != original or retained['sha256'] != (edit if name == 'edited' else original)
                or before['device'] != retained['device'] or before['mtimeNs'] != retained['mtimeNs']
                or any(not re.fullmatch('[1-9][0-9]*', f['fileId']) for f in (before, retained))
                or (before['fileId'] != retained['fileId']) != (name == 'replaced')):
            raise ValueError(f'Unexpected restored album history for {name}.')
        rows = case['mappings']
        if (set(rows) != {'first', 'second'} or len({row['rowId'] for row in rows.values()}) != 2
                or any(row['path'] != 'photo.jpg' or row['album'] != album
                       or row['id'] != 'afc16e7d-4594-4193-88bd-96d955c2c69a'
                       or row['status'] != 0 or row['direction'] != 1 or row['rowId'] <= 0
                       for row, album in ((rows['first'], 'One'), (rows['second'], 'Two')))):
            raise ValueError(f'Unexpected restored album mappings for {name}.')


def verify(inputs, report):
    if (report['unlinkWorkspace'] != inputs['unlinkWorkspace'] or report['packageSha256'] != inputs['packageSha256']
            or report['temporaryProfilesRemoved'] is not True):
        raise ValueError('Unexpected workspace, package or temporary profile state.')
    workspace = inputs['unlinkWorkspace']
    staged = workspace.get('harnesses', {})
    expected = harnesses(inputs['revision'])
    # Older trials shipped only the two library harnesses.
    tests = TESTS
    if (inputs['revision'] == START_REVISION or 'guardTests' in workspace or WORKER_BIN in staged
            or expected[WORKER_BIN][1] in inputs['files']
            or GUARD_TESTS.keys() & report['tests'].keys()):
        if (workspace.get('guardTests') is not True or set(staged) != set(expected)
                or any(inputs['files'].get(filename) != staged[target]['sha256']
                       for target, (_, filename) in expected.items())):
            raise ValueError('Incomplete or inconsistent native guard harnesses.')
        tests = TESTS | GUARD_TESTS
    if 'indexTests' in workspace or 'transferSha256' in workspace:
        if workspace.get('indexTests', False) is not (inputs['revision'] not in PRE_INDEX) or tests == TESTS:
            raise ValueError('Mismatched import reservation test plan.')
        if workspace.get('indexTests'):
            tests = tests | INDEX_TESTS
    plan = BACKUP_PLANS.get(inputs['revision'], {})
    if workspace.get('backupTests', []) != list(plan) or (plan and workspace.get('indexTests') is not True):
        raise ValueError('Mismatched first backup test plan.')
    tests = tests | plan
    if inputs['revision'] in RENAME_CONFLICT_REVISIONS:
        tests.update(RENAME_CONFLICT_TESTS)
    if inputs['revision'] in NTFS_RENAME_REVISIONS:
        tests.update(NTFS_RENAME_TESTS)
    if inputs['revision'] in INDEXED_MOVE_REVISIONS:
        tests.update(INDEXED_MOVE_TESTS)
    if inputs['revision'] in PEER_REVISIONS:
        tests.update(PEER_TESTS)
    if inputs['revision'] == START_REVISION:
        tests.update(START_TESTS)
    if report['tests'].keys() != tests.keys():
        raise ValueError('Unexpected or incomplete native test results.')
    for key, (_, test) in tests.items():
        result = report['tests'][key]
        log = result['log']
        if (result['exit'] != 0 or f'test {test} ... ok' not in log.splitlines()
                or not re.search(r'^test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out;', log, re.M)):
            raise ValueError(f'{key} failed its exact test. {log[-900:]}')
    if report['errors']:
        raise ValueError(f"Native NTFS observations failed: {', '.join(report['errors'])}.")
    if LINK_TESTS.keys() <= plan.keys():
        expected = workspace.get('restartSha256')
        if (not expected or expected != inputs['files'].get('ntfs_restart.py') or 'restart' not in report):
            raise ValueError('Missing or inconsistent NTFS restart evidence.')
        runpy.run_path(str(HERE/'ntfs_restart.py'))['verify'](
            report['restart'], inputs['files']['app/'+WORKER], large=inputs['revision'] in LARGE_IMPORT_REVISIONS,
            wal=inputs['revision'] in WAL_IMPORT_REVISIONS,
            save_changed=inputs['revision'] in SAVE_CHANGED_REVISIONS)
    elif 'restartSha256' in workspace or 'ntfs_restart.py' in inputs['files'] or 'restart' in report:
        raise ValueError('Unexpected NTFS restart evidence.')
    # Older archive receipts predate the profile probe. A staged probe always needs its own report.
    if ('profileMediaSha256' in inputs['unlinkWorkspace'] or 'ntfs_profile_media.py' in inputs['files']
            or 'profileMedia' in report):
        if inputs['unlinkWorkspace']['profileMediaSha256'] != inputs['files']['ntfs_profile_media.py']:
            raise ValueError('Different NTFS profile observer in the workspace receipt.')
        runpy.run_path(str(HERE/'ntfs_profile_media.py'))['verify'](
            report['profileMedia'], inputs['files']['app/'+WORKER],
            late_claim=inputs['unlinkWorkspace'].get('lateLogClaim', False))
    # Original workspace receipts predate the alignment comparison.
    verify_names(report['names'], alignment54=inputs['unlinkWorkspace'].get('alignment54', False))
    for case in CASES:
        verify_album(case, report['albums'][case], inputs['files']['app/'+WORKER])
    if inputs['revision'] in OFFLINE_EDIT_REVISIONS:
        verify_offline_edit(report['albums']['offlineEdit'])
    if 'transferSha256' in workspace or 'ntfs_transfers.py' in inputs['files'] or 'transfers' in report:
        runpy.run_path(str(HERE/'ntfs_transfers.py'))['verify'](
            report['transfers'], inputs['files']['app/'+WORKER], inputs['revision'],
            **writer_plan(workspace, inputs['files']))
    if inputs['revision'] in RESTORED_ALBUM_REVISIONS:
        if (workspace.get('restoredAlbumInputs') != RESTORED_ALBUM_INPUTS
                or any(inputs['files'].get(name) != sha for name, sha in RESTORED_ALBUM_INPUTS.items())
                or 'restoredAlbumEdit' not in report):
            raise ValueError('Missing or inconsistent restored album evidence.')
        verify_restored_album(report['restoredAlbumEdit'], inputs['files']['app/'+WORKER])
    elif ('restoredAlbumInputs' in workspace or 'restoredAlbumEdit' in report
          or RESTORED_ALBUM_INPUTS.keys() & inputs['files'].keys()):
        raise ValueError('Unexpected restored album evidence.')
    if inputs['revision'] in ACTIVE_HISTORY_REVISIONS:
        if (workspace.get('activeHistoryInputs') != ACTIVE_HISTORY_INPUTS
                or any(inputs['files'].get(name) != sha for name, sha in ACTIVE_HISTORY_INPUTS.items())
                or not workspace.get('activeHistorySha256')
                or workspace['activeHistorySha256'] != inputs['files'].get('ntfs_active_history.py')
                or 'activeHistory' not in report):
            raise ValueError('Missing or inconsistent active history evidence.')
        runpy.run_path(str(HERE/'ntfs_active_history.py'))['verify'](
            report['activeHistory'], inputs['files']['app/'+WORKER], inputs['revision'],
            account_tombstones=inputs['revision'] in ACCOUNT_TOMBSTONE_REVISIONS)
    elif ('activeHistoryInputs' in workspace or 'activeHistorySha256' in workspace or 'activeHistory' in report
          or 'ntfs_active_history.py' in inputs['files']
          or (ACTIVE_HISTORY_INPUTS.keys() - set(SCRIPTS)) & inputs['files'].keys()):
        raise ValueError('Unexpected active history evidence.')
    conflicts = inputs['revision'] in RENAME_CONFLICT_REVISIONS
    if not conflicts and 'album_rename_conflict.py' in inputs['files']:
        raise ValueError('Unexpected album history conflict fixture.')
    if inputs['revision'] in ALBUM_HISTORY_REVISIONS:
        expected = album_inputs(inputs['revision'])
        if (workspace.get('albumHistoryInputs') != expected
                or any(inputs['files'].get(name) != sha for name, sha in expected.items())
                or not workspace.get('albumHistorySha256')
                or workspace['albumHistorySha256'] != inputs['files'].get('ntfs_album_history.py')
                or 'albumHistory' not in report):
            raise ValueError('Missing or inconsistent album history evidence.')
        runpy.run_path(str(HERE/'ntfs_album_history.py'))['verify'](
            report['albumHistory'], inputs['files']['app/'+WORKER], inputs['revision'], conflicts=conflicts,
            ntfs_renames=inputs['revision'] in NTFS_RENAME_REVISIONS,
            indexed_moves=inputs['revision'] in INDEXED_MOVE_REVISIONS)
    elif ('albumHistoryInputs' in workspace or 'albumHistorySha256' in workspace or 'albumHistory' in report
          or 'ntfs_album_history.py' in inputs['files']
          or (ALBUM_HISTORY_INPUTS.keys() - set(SCRIPTS) - {'download_order.py'}) & inputs['files'].keys()):
        raise ValueError('Unexpected album history evidence.')
    if inputs['revision'] in REPLACEMENT_REVISIONS:
        if (workspace.get('replacementInputs') != REPLACEMENT_INPUTS or not workspace.get('replacementSha256')
                or workspace['replacementSha256'] != inputs['files'].get('ntfs_replacements.py')
                or any(inputs['files'].get(name) != sha for name, sha in REPLACEMENT_INPUTS.items())
                or 'replacements' not in report):
            raise ValueError('Missing or inconsistent replacement evidence.')
        observer = (inputs['revision'], workspace['replacementSha256'])
        runpy.run_path(str(HERE/'ntfs_replacements.py'))['verify'](
            report['replacements'], inputs['files']['app/'+WORKER],
            previous=observer == PREVIOUS_REPLACEMENT, direct=observer == DIRECT_REPLACEMENT)
    elif ('replacementInputs' in workspace or 'replacementSha256' in workspace or 'replacements' in report
          or 'ntfs_replacements.py' in inputs['files'] or REPLACEMENT_INPUTS.keys() & inputs['files'].keys()):
        raise ValueError('Unexpected replacement evidence.')
    verify_peer(inputs, report)


def verify_peer(inputs, report):
    files, workspace = inputs['files'], inputs['unlinkWorkspace']
    if inputs['revision'] not in PEER_REVISIONS:
        if ('peerTombstone' in workspace or 'peerTombstone' in report
                or PEER_OBSERVER in files or PEER_CONTROL in files):
            raise ValueError('Unexpected upload peer evidence.')
        return
    cases = report.get('peerTombstone', {})
    current = files['app/'+WORKER]
    if (workspace.get('peerTombstone') != PEER_INPUTS or files.get(PEER_OBSERVER) != PEER_INPUTS['observerSha256']
            or files.get(PEER_CONTROL) != PEER_INPUTS['workerSha256'] or current == files[PEER_CONTROL]
            or set(cases) != {'previous', 'candidate'}):
        raise ValueError('Missing or inconsistent upload peer evidence.')
    check = runpy.run_path(str(HERE.parents[1]/'prototype'/PEER_OBSERVER))['verify_case']
    check(cases['previous'], PEER_INPUTS['workerSha256'], previous=True)
    check(cases['candidate'], current, previous=False)


def run_peer(area, worker, env, report):
    workspace = report['unlinkWorkspace']
    albums = album_inputs(report['sourceRevision'])
    expected = {**albums, 'ntfs_restart.py': workspace['restartSha256'],
                PEER_OBSERVER: PEER_INPUTS['observerSha256'], PEER_CONTROL: PEER_INPUTS['workerSha256']}
    if (not albums or workspace.get('albumHistoryInputs') != albums or workspace.get('peerTombstone') != PEER_INPUTS
            or any(digest(HERE/name) != sha for name, sha in expected.items())):
        raise ValueError('Different upload peer fixtures in the guest.')
    restart = runpy.run_path(str(HERE/'ntfs_restart.py'))
    clean, _, _, job = restart['guest_environment'](area, worker, env)
    if job['sourceRevision'] != report['sourceRevision'] or job['packageExecutables'][WORKER] == expected[PEER_CONTROL]:
        raise ValueError('Expected the new package and an independent older worker.')
    probe = runpy.run_path(str(HERE/PEER_OBSERVER))
    cases = {}
    for label, executable in (('previous', HERE/PEER_CONTROL), ('candidate', worker)):
        cases[label] = probe['trial'](area/('peer-'+label), executable, clean, restart)
    return cases


def run_restored_album(area, worker, env, workspace):
    if (workspace.get('restoredAlbumInputs') != RESTORED_ALBUM_INPUTS
            or any(digest(HERE/name) != sha for name, sha in RESTORED_ALBUM_INPUTS.items())):
        raise ValueError('Different restored album observer in the guest.')
    command = [sys.executable, '-X', 'utf8', '-IB', HERE/'restored_album_edit.py', worker]
    run = subprocess.run(command, cwd=area, env=env, encoding='utf-8', capture_output=True, timeout=300)
    if run.returncode:
        raise RuntimeError(f'Restored album trial exited {run.returncode}. {run.stderr[-1500:]}')
    result = json.loads(run.stdout)
    verify_restored_album(result, digest(worker))
    return result


def run_exact_tests(area, env, report):
    tests = TESTS | GUARD_TESTS
    if report['unlinkWorkspace'].get('indexTests'):
        tests.update(INDEX_TESTS)
    plan = BACKUP_PLANS.get(report.get('sourceRevision'), {})
    if report['unlinkWorkspace'].get('backupTests', []) != list(plan):
        raise ValueError('Mismatched guest backup test plan.')
    tests.update(plan)
    if report.get('sourceRevision') in RENAME_CONFLICT_REVISIONS:
        tests.update(RENAME_CONFLICT_TESTS)
    if report.get('sourceRevision') in NTFS_RENAME_REVISIONS:
        tests.update(NTFS_RENAME_TESTS)
    if report.get('sourceRevision') in INDEXED_MOVE_REVISIONS:
        tests.update(INDEXED_MOVE_TESTS)
    if report.get('sourceRevision') in PEER_REVISIONS:
        tests.update(PEER_TESTS)
    if report.get('sourceRevision') == START_REVISION:
        tests.update(START_TESTS)
    programs = harnesses(report.get('sourceRevision'))
    for key, (target, test) in tests.items():
        program = HERE/programs[target][1]
        if digest(program) != report['unlinkWorkspace']['harnesses'][target]['sha256']:
            raise ValueError(f'Different executable on the guest for {target}.')
        try:
            run = subprocess.run([program, '--exact', '--nocapture', test], cwd=area, env=env, timeout=90,
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding='utf-8', errors='replace')
            report['tests'][key] = dict(exit=run.returncode, log=run.stdout[-4096:])
        except (OSError, subprocess.TimeoutExpired):
            report['tests'][key] = dict(exit=None, log=traceback.format_exc()[-2000:])


def run_cases(area, worker, report):
    if 'IFW_RUST_SMB_FIXTURE' in os.environ:
        raise RuntimeError('A share fixture would skip the native unlink test.')
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    volume = ctypes.create_unicode_buffer(32768)
    name = ctypes.create_unicode_buffer(64)
    if (not kernel.GetVolumePathNameW(str(area), volume, len(volume))
            or not kernel.GetVolumeInformationW(volume.value, None, 0, None, None, None, name, len(name))
            or name.value != 'NTFS' or kernel.GetDriveTypeW(volume.value) != 3):
        raise RuntimeError('The test root must be on a local fixed NTFS volume.')
    env = dict(os.environ, TEMP=str(area), TMP=str(area), TMPDIR=str(area), RUST_BACKTRACE='0')
    run_exact_tests(area, env, report)
    try:
        report['names'] = runpy.run_path(str(HERE/'windows_delete_name.py'))['observe'](area)
    except Exception:
        report['errors']['names'] = traceback.format_exc()[-2000:]
    try:
        probe = HERE/'ntfs_profile_media.py'
        if digest(probe) != report['unlinkWorkspace']['profileMediaSha256']:
            raise ValueError('Different NTFS profile observer in the guest.')
        report['profileMedia'] = runpy.run_path(str(probe))['trial'](area, worker, env)
    except Exception:
        report['errors']['profileMedia'] = traceback.format_exc()[-2000:]
    for case, options in CASES.items():
        command = [sys.executable, '-X', 'utf8', '-IB', HERE/'large_folder_deletion.py', worker, *options]
        try:
            run = subprocess.run(command, cwd=area, env=env, encoding='utf-8', capture_output=True, timeout=540)
            if run.returncode:
                report['errors'][case] = dict(exit=run.returncode, log=run.stderr[-2000:])
            if run.stdout:
                report['albums'][case] = json.loads(run.stdout)
        except Exception:
            report['errors'][case] = traceback.format_exc()[-2000:]
    probe = HERE/'ntfs_transfers.py'
    if digest(probe) != report['unlinkWorkspace']['transferSha256']:
        raise ValueError('Different NTFS transfer observer in the guest.')
    report['transfers'] = {}
    runpy.run_path(str(probe))['exercise'](area, worker, env, report['transfers'], report['errors'])
    if report['sourceRevision'] in RESTORED_ALBUM_REVISIONS:
        try:
            report['restoredAlbumEdit'] = run_restored_album(area, worker, env, report['unlinkWorkspace'])
        except Exception:
            report['errors']['restoredAlbumEdit'] = traceback.format_exc()[-2000:]
    if report['sourceRevision'] in ACTIVE_HISTORY_REVISIONS:
        try:
            probe = HERE/'ntfs_active_history.py'
            workspace = report['unlinkWorkspace']
            if (workspace.get('activeHistoryInputs') != ACTIVE_HISTORY_INPUTS
                    or digest(probe) != workspace.get('activeHistorySha256')
                    or any(digest(HERE/name) != sha for name, sha in ACTIVE_HISTORY_INPUTS.items())):
                raise ValueError('Different active history inputs in the guest.')
            report['activeHistory'] = {}
            active = runpy.run_path(str(probe))
            active['exercise'](area, worker, env, report['activeHistory'], report['errors'])
            if report['sourceRevision'] in ACCOUNT_TOMBSTONE_REVISIONS:
                # The two-source comparison also uses the pinned album peer and import preflight.
                albums = album_inputs(report['sourceRevision'])
                restart = HERE/'ntfs_restart.py'
                if (not albums or workspace.get('albumHistoryInputs') != albums
                        or any(digest(HERE/name) != sha for name, sha in albums.items())
                        or digest(restart) != workspace.get('restartSha256')):
                    raise ValueError('Different account tombstone fixtures in the guest.')
                report['activeHistory']['accountTombstones'] = active['exercise_account_tombstones'](
                    area, worker, env, runpy.run_path(str(restart)))
        except Exception:
            report['errors']['activeHistory'] = traceback.format_exc()[-2000:]
    if report['sourceRevision'] in ALBUM_HISTORY_REVISIONS:
        try:
            probe = HERE/'ntfs_album_history.py'
            workspace = report['unlinkWorkspace']
            expected = album_inputs(report['sourceRevision'])
            if (workspace.get('albumHistoryInputs') != expected
                    or digest(probe) != workspace.get('albumHistorySha256')
                    or any(digest(HERE/name) != sha for name, sha in expected.items())):
                raise ValueError('Different album history inputs in the guest.')
            report['albumHistory'] = {}
            runpy.run_path(str(probe))['exercise'](
                area, worker, env, report['albumHistory'], report['errors'],
                conflicts=report['sourceRevision'] in RENAME_CONFLICT_REVISIONS,
                ntfs_renames=report['sourceRevision'] in NTFS_RENAME_REVISIONS,
                indexed_moves=report['sourceRevision'] in INDEXED_MOVE_REVISIONS)
        except Exception:
            report['errors']['albumHistory'] = traceback.format_exc()[-2000:]
    if report['sourceRevision'] in REPLACEMENT_REVISIONS:
        try:
            workspace = report['unlinkWorkspace']
            probe, restart = HERE/'ntfs_replacements.py', HERE/'ntfs_restart.py'
            albums = album_inputs(report['sourceRevision'])
            if (not albums or workspace.get('albumHistoryInputs') != albums
                    or workspace.get('activeHistoryInputs') != ACTIVE_HISTORY_INPUTS
                    or workspace.get('replacementInputs') != REPLACEMENT_INPUTS
                    or digest(probe) != workspace.get('replacementSha256')
                    or digest(restart) != workspace.get('restartSha256')
                    or any(digest(HERE/name) != sha for name, sha in
                           (albums | ACTIVE_HISTORY_INPUTS | REPLACEMENT_INPUTS).items())):
                raise ValueError('Different replacement observer or fixtures in the guest.')
            report['replacements'] = runpy.run_path(str(probe))['exercise'](
                area, worker, env, runpy.run_path(str(restart)))
        except Exception:
            report['errors']['replacements'] = traceback.format_exc()[-2000:]
    if report['sourceRevision'] in PEER_REVISIONS:
        try:
            report['peerTombstone'] = run_peer(area, worker, env, report)
        except Exception:
            report['errors']['peerTombstone'] = traceback.format_exc()[-2000:]
    # Import registers its destination in the disposable account. Keep this last.
    if 'restartSha256' in report['unlinkWorkspace']:
        try:
            probe = HERE/'ntfs_restart.py'
            if digest(probe) != report['unlinkWorkspace']['restartSha256']:
                raise ValueError('Different NTFS restart observer in the guest.')
            report['restart'] = runpy.run_path(str(probe))['trial'](
                area, worker, env, large=report['sourceRevision'] in LARGE_IMPORT_REVISIONS,
                wal=report['sourceRevision'] in WAL_IMPORT_REVISIONS,
                save_changed=report['sourceRevision'] in SAVE_CHANGED_REVISIONS)
        except Exception:
            report['errors']['restart'] = traceback.format_exc()[-2000:]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('editor', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    work = Path(r'C:\ifw-ui')
    if (os.name != 'nt' or platform.machine().upper() != 'AMD64' or ctypes.windll.shell32.IsUserAnAdmin()
            or os.environ.get('COMPUTERNAME', '').upper() != 'IFW-DESKTOP-QA' or os.environ.get('USERNAME', '').lower() != 'ifw-ui'
            or args.editor != work/'app/immich-folder-watch.exe' or args.output.parent != work):
        parser.error('Expected the disposable Windows x64 standard-user desktop.')
    job = json.loads((HERE/'manifest.json').read_bytes())
    pair = {n: digest(args.editor.parent/n) for n in (args.editor.name, WORKER)}
    if (job['mode'] != 'ntfs-unlink' or pair != job['packageExecutables']
            or args.editor.with_name('REVISION.txt').read_text('ascii').strip() != job['sourceRevision']):
        raise ValueError('Different package or job on the standard desktop.')
    report = dict(sourceRevision=job['sourceRevision'], packageSha256=job['packageSha256'], sha256=pair,
                  standardUser=True, architecture=platform.machine(), unlinkWorkspace=job['unlinkWorkspace'],
                  tests={}, errors={}, albums={})
    with tempfile.TemporaryDirectory(dir=work, prefix='unlink-') as name:
        run_cases(Path(name), args.editor.with_name(WORKER), report)
    report['temporaryProfilesRemoved'] = not Path(name).exists()
    args.output.write_text(json.dumps(report, separators=(',', ':')), encoding='utf-8')


if __name__ == '__main__':
    main()
