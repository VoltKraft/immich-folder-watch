"""Refuse altered handover evidence before opening the installed desktop."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
import unittest

import uid_checkpoint as fixture


class UidCheckpoint(unittest.TestCase):
    def test_isolated_staging(self):
        command = fixture.docker_command(Path('/scratch/input'), 'pinned')
        for flag in ('--pull=never', '--network=none', '--read-only', '--cap-drop=ALL',
                     '--security-opt=no-new-privileges', '--cpus=1', '--memory=650m', '--memory-swap=650m'):
            self.assertIn(flag, command)
        self.assertEqual(command[command.index('--user') + 1], '65532:65532')
        self.assertEqual(command.count('--volume'), 1)
        self.assertEqual(command[command.index('--volume') + 1], '/scratch/input:/trial:ro,Z')
        self.assertNotIn('--privileged', command)

    def test_named_album_journals_at_the_stopped_profile_root(self):
        data = dict(port=43001, attempts=5, peer={}, requests=[], result={}, dates={})
        for kind in ('members', 'removals'):
            prefix = f'profile/album-{kind}-' + 'a7' * 32
            for slot in (0, 1):
                name = f'{prefix}-{slot}.pending'
                self.assertEqual(fixture.decode(json.dumps(dict(data, files={name: 'YQ=='})))['files'],
                                 {name: b'a'})
            for name in (prefix + '-2.pending', prefix[:-1] + '-0.pending',
                         prefix.replace('profile/', 'profile/active/') + '-0.pending'):
                with self.subTest(path=name), self.assertRaises(ValueError):
                    fixture.decode(json.dumps(dict(data, files={name: 'YQ=='})))

    def test_rejects_noncanonical_paths_and_binary_fields(self):
        name = 'media/remote.jpg'
        data = dict(port=43001, attempts=5, peer={}, requests=[], result={}, dates={}, files={name: 'YQ=='})
        self.assertEqual(fixture.decode(json.dumps(data))['files'][name], b'a')
        for invalid in ('/media/remote.jpg', '../profile/config.yaml', 'media/../remote.jpg', 'media//remote.jpg',
                        'media/local.jpg', 'profile/active/config.yaml\n', 'profile/active/sync-state.db-wal'):
            with self.subTest(path=invalid), self.assertRaises(ValueError):
                fixture.decode(json.dumps(dict(data, files={invalid: 'YQ=='})))
        for patch in (dict(files={name: 'YR=='}), dict(files={name: 'bad!'}), dict(port=True),
                      dict(port=0), dict(port=65536), dict(path='.'), dict(files={})):
            with self.subTest(change=patch), self.assertRaises(ValueError):
                fixture.decode(json.dumps(dict(data, **patch)))
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            fixture.decode(json.dumps(data).replace('"port":', '"port":1,"port":'))
        with self.assertRaisesRegex(ValueError, 'Oversized'):
            fixture.decode(b' ' * (fixture.LIMIT + 1))

    def test_rejects_lost_trash_changed_dates_and_repeated_original(self):
        album = fixture.FLOW['COLLECTION']
        new, existing = fixture.FLOW['NEW'], fixture.FLOW['EXISTING']
        assets = {'local-id': dict(name='local.jpg', bytes=new, album=album, trashed=True),
                  'remote-id': dict(name='remote.jpg', bytes=existing, album=album, trashed=False,
                                    created=fixture.DATES['CREATED'], modified=fixture.DATES['MODIFIED'])}
        deletes = [{'path': '/api/assets', 'body': {'ids': ['local-id'], 'force': False}}]
        source = SimpleNamespace(assets=assets, albums={album: 'Summer'}, uploads=[new],
                                 originals=['remote-id', 'local-id'], trash=['local-id'], deletions=deletes)
        result = dict(originalRequests=source.originals, trashRequests=deletes,
                      peerOriginalSha256={k: hashlib.sha256(v['bytes']).hexdigest() for k, v in assets.items()})
        requests = [['GET', '/api/assets/remote-id/original'], ['POST', '/api/assets'],
                    ['PUT', f'/api/albums/{album}/assets'], ['GET', '/api/assets/local-id/original'],
                    ['DELETE', '/api/assets']]
        state = fixture.peer_state(source)
        target = SimpleNamespace()
        fixture.restore_peer(target, state, requests, result)
        self.assertEqual(fixture.peer_state(target), state)
        changed = deepcopy(state)
        changed['assets']['remote-id']['modified'] = fixture.DATES['CREATED']
        forced = deepcopy(state)
        forced['deletions'][0]['body']['force'] = True
        for bad, log in ((changed, requests), (forced, requests), (dict(state, trash=[]), requests),
                         (state, requests + requests[:1]), (state, requests[:-1])):
            with self.assertRaises(ValueError):
                fixture.restore_peer(SimpleNamespace(), bad, log, result)

    def test_receipts_bind_the_source_endpoint_and_all_three_generation_pairs(self):
        url = 'http://127.0.0.1:43001/api'
        config = f"  serverApiUrl: '{url}'\n    path: '/qa/run/media'\n".encode()
        scope = hashlib.sha256((url + '\n' + fixture.FLOW['KEY']).encode()).hexdigest()
        files = {'profile/active/config.yaml': config, 'media/remote.jpg': fixture.FLOW['EXISTING'],
                 'witness/local.jpg': fixture.FLOW['NEW']}
        generations = []
        for n in (1, 2, 3):
            db = f'database {n}'.encode()
            name, backup = f'ifw-restored-{n:016x}', f'profile/backups/ifw-backup-{n:016x}'
            receipt = dict(profileId='test', sequence=str(n), configSha256=hashlib.sha256(config).hexdigest(),
                           databaseSha256=hashlib.sha256(db).hexdigest())
            files[f'{backup}/recovery.manifest'] = b'manifest'
            files[f'{backup}/snapshot.db'] = files[f'profile/{name}/sync-state.db'] = db
            files[f'{backup}/config.yaml'] = files[f'profile/{name}/config.yaml'] = config
            rows = dict(sync_account_status=[dict(account_scope=scope)],
                        sync_entries=[dict(account_scope=scope, source_path='/qa/run/media')])
            generations.append(dict(receipt=receipt, copy=name, rows=rows))
        data = dict(port=43001, files=files, result=dict(generations=generations[:2]),
                    dates=dict(generation=generations[-1], previousSequence='2', fileMtimeNsAfter='1623931994000000000'))
        self.assertEqual(fixture.verify_donor(data), (generations, scope))
        for path in (('port',), ('files', 'witness/local.jpg'), ('files', 'profile/active/config.yaml'),
                     ('files', 'profile/backups/ifw-backup-0000000000000002/snapshot.db'),
                     ('files', 'profile/ifw-restored-0000000000000001/config.yaml'),
                     ('dates', 'fileMtimeNsAfter'), ('dates', 'generation', 'copy'),
                     ('dates', 'generation', 'rows', 'sync_entries', 0, 'account_scope'),
                     ('dates', 'generation', 'rows', 'sync_entries', 0, 'source_path')):
            changed = deepcopy(data)
            entry = changed
            for key in path[:-1]:
                entry = entry[key]
            entry[path[-1]] = 42001 if path == ('port',) else 'different'
            with self.subTest(field=path), self.assertRaises(ValueError):
                fixture.verify_donor(changed)


if __name__ == '__main__':
    unittest.main()
