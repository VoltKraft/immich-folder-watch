"""Rehearse reconstruction of an unopened successor and the Windows observer."""
from contextlib import closing, nullcontext
import hashlib
import json
import os
from pathlib import Path
import runpy
import sqlite3
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch


class ChangedDonor(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        with patch.dict(os.environ, LOCALAPPDATA=str(self.root)):
            self.module = runpy.run_path(str(Path(__file__).with_name('repeat_import.py')))
        self.source = self.module['SOURCE']
        self.source.mkdir()
        self.dest = self.root/'imported-3'
        self.stage = self.root/'ifw-import-123-456'
        active = self.dest/'active'
        active.mkdir(parents=True)
        (self.dest/'backups').mkdir()
        self.db = active/'sync-state.db'
        with closing(sqlite3.connect(self.db)) as db:
            for name in self.module['trial']['TABLES']:
                db.execute(f'CREATE TABLE {name}(asset TEXT)')
                db.execute(f"INSERT INTO {name} VALUES ('synthetic')")
            db.commit()
        config = active/'config.yaml'
        config.write_bytes(b'# synthetic\n')
        digest = self.module['trial']['digest']
        identity = lambda path: [1]*8 + list(path.stat().st_ino.to_bytes(16, 'big'))
        self.claim = dict(destination=str(self.dest), stagingName=self.stage.name,
                          sourceId=identity(self.source), destinationId=identity(self.dest),
                          activeId=identity(active), configSha256=digest(config),
                          stagedDatabase={self.db.name: dict(id=identity(self.db), sha256=digest(self.db))})
        self.link = self.root/'successor.json'

    def move(self):
        self.link.write_text(json.dumps(self.claim))
        (self.dest/'legacy-import.json').write_bytes(self.link.read_bytes())
        return self.module['checked_stage'](self.dest, self.claim, self.link)

    def test_move_preserves_directory_and_database(self):
        original = self.dest.stat().st_ino
        member = self.db.stat().st_ino
        stage, files = self.move()
        self.assertEqual(stage, self.stage)
        self.assertFalse(self.dest.exists())
        self.assertEqual(stage.stat().st_ino, original)
        self.assertEqual(files['active/sync-state.db'][0], member)
        copy = self.root/'read-only-observer'
        copy.mkdir()
        rows = self.module['stopped_copy'](stage/'active', copy)
        self.assertEqual(rows['sync_entries'], [dict(rowid=1, asset='synthetic')])
        self.assertEqual(files, self.module['inventory'](stage))

    def test_refuse_new_source_identity(self):
        self.source.rename(self.root/'retained')
        self.source.mkdir()
        with self.assertRaises(AssertionError):
            self.move()
        self.assertTrue(self.dest.exists())

    def test_refuse_database_replacement_or_edit(self):
        other = self.root/'held.db'
        self.db.rename(other)
        self.db.write_bytes(other.read_bytes())
        with self.assertRaises(AssertionError):
            self.move()
        self.db.rename(self.root/'same-bytes.db')
        other.rename(self.db)
        self.db.write_bytes(b'changed')
        with self.assertRaises(AssertionError):
            self.move()
        self.assertFalse(self.stage.exists())

    def test_refuse_occupied_or_unrelated_names(self):
        self.stage.mkdir()
        with self.assertRaises(AssertionError):
            self.move()
        for invalid in ('ifw-import-1', 'ifw-import-1-2/child', '../ifw-import-1-2', 'unrelated'):
            with self.subTest(name=invalid), self.assertRaises(AssertionError):
                self.claim['stagingName'] = invalid
                self.move()
        self.assertTrue(self.dest.exists())

    def test_refuse_opened_database_or_new_journal(self):
        (self.dest/'backups'/'initial').mkdir()
        with self.assertRaises(AssertionError):
            self.move()
        (self.dest/'backups'/'initial').rmdir()
        (self.dest/'active/sync-state.db-journal').write_bytes(bytes(512))
        with self.assertRaises(AssertionError):
            self.move()
        self.assertFalse(self.stage.exists())

    def test_version_gate_and_replay(self):
        fresh = self.module['fresh']
        phases = []
        seen = {}

        def saved(name, run):
            if name not in seen:
                seen[name] = run()
            return seen[name]

        def ordinary(*args):
            phases.append('ordinary')
            return dict(selection='A')

        def compare(trip, prior, *args):
            self.assertEqual(prior, dict(selection='A'))
            phases.append('changed')
            return dict(mappings=[4, 3, 4])

        with patch.dict(fresh.__globals__, ordinary_repeat=ordinary, compare_changed_donor=compare):
            old = fresh(dict(sourceRevision='9ada748036edc4e6d6feb8ef838fb05e4ac2767f'), 123, None, saved)
            self.assertEqual(old, dict(selection='A'))
            self.assertFalse(seen)
            self.assertEqual(phases, ['ordinary'])
            for revision in ('600e58ab6a2d083fbb72faaf840f9a3d32cbd976', '1782c07f84f89d880aa7639234373b7d5db6f225',
                             'b38fec328663985b84575b55d61cb08c5c904332',
                             '9153d990cc4868b043839c9288f9c14f4ef56579',
                             '49418a6fdc5cf8088b27f03eabd72e73af66c2fe',
                             'a83ecf87cebfabf171644a777eec9df0002b400d',
                             'edbe202430b4232cd4c49c5e3728d214f0820b07',
                             'f20c4f99ec6b2361dfea179085f974b7c0ea2eac',
                             '98a2b39f2750335d2ca5c110b3a90fb9591d0d53',
                             '00ef48f4fca976135323ff8f360a69aab3244cb1',
                             'bb98cf11ca2b64e9f710f77fe8d7f1dbee013170',
                             '37a79e7706d19b9ec4c5e167e1f9dca2fa01c917',
                             '2d37d9187c717f32d2100b5fd269165bedfc8515',
                             '58d546665ad7dd1b74c445563b025ea3dc1974db',
                             'f6ca516cc64acf0c6591f03946548c9c3cc12851',
                             '83b43f00850439d494ff33454609e686cacbaa27',
                             'ebfbe9f5d7c3e378711365d47216f0a448ed8cdc',
                             '9bd98eb0b94a4d401a4d246d66b240247d0b6395',
                             '3c272064d2a18d5d96035da5ce9e27a22b87c46b',
                             'eb9e9adba31ff29759aae2d7de31d744235dcedb',
                             '89770be31685d810e66b12843d9d9a5d41d1a5ae',
                             '586c6c36fd6116e6927dae12b23f188ab5b7ae96',
                             'bc7b7918849bf5d16f182fd3b583315599b774b5'):
                with self.subTest(revision=revision):
                    seen.clear()
                    phases.clear()
                    for _ in range(2):
                        result = fresh(dict(sourceRevision=revision), 123, None, saved)
                        self.assertEqual(result['changedDonor']['mappings'], [4, 3, 4])
                    self.assertEqual(phases, ['ordinary', 'changed'])

    def test_changed_donor_requires_two_offers_and_the_new_selection_after_restart(self):
        module = runpy.run_path(str(Path(__file__).with_name('verify_fresh_handover.py')))
        revisions = module['CHANGED_DONOR_REVISIONS']
        self.assertEqual(self.module['CHANGED_DONOR_REVISIONS'], revisions)
        verify = module['verify_changed_donor']
        a, b, c = [dict(path='C:/profiles/'+name, selection=name*64) for name in 'abc']
        b.update(directoryId=1, marker=[2, 'f'*64])
        latest = dict(sync_entries=[1, 2, 3, 4])
        repeat = dict(selection=a, loginShortcut=dict(target='app.exe'))
        report = dict(source='source', sourceRevision='0'*40, repeat=repeat)
        self.assertIsNone(verify(report, latest))
        for revision in sorted(revisions):
            with self.subTest(revision=revision), self.assertRaises(AssertionError):
                verify(dict(report, sourceRevision=revision), latest)
        ui = dict(exit=0, hwnd=1, startupLinks=[])
        prompt = dict(source='source', confirm='keep', previous=a['path'], destination=b['path'])
        kept = dict(ui, beforeKeep=0, beforeImport=0, review='updated', prompt=prompt)
        command = c['path']+' '+c['selection']
        opened = dict(ui, watcher=dict(command=command), scan='0 uploaded, 4 unchanged')
        accepted = dict(opened, watcherCount=0, prompt=dict(prompt, heading='updated', previous=b['path'],
                                                          destination=c['path']))
        args = '--autostart --profile "{}" --expect-profile {}'
        login = dict(disabled=True, target='app.exe', arguments=args.format(a['path'], a['selection']),
                     sha256='d'*64, path='Startup/old.lnk')
        cleanup = dict(cancelled='1:'+'d'*64, refusedIdenticalCopy='2:'+'d'*64, refusedReplacement='3:'+'e'*64,
                       reconfirmed='4:'+'d'*64, current='5:'+'f'*64, former=login['path'], currentPath='Startup/new.lnk',
                       previous=a['path'], currentTarget=login['target'], sameEditorRecheckPid=1, watcherPid=2,
                       currentArguments=args.format(c['path'], c['selection']), watcherCommand=command, scan=opened['scan'])
        changed = dict(previous=a, preserved=b, current=c, mappings=[4, 3, 4], previousFilesRetained=True,
                       firstOfferConnections=0, uploadedBodies=0, kept=kept, accepted=accepted, reopened=opened,
                       sourceRowsSha256=hashlib.sha256(json.dumps(latest, sort_keys=True).encode()).hexdigest(),
                       loginShortcut=login, retiredLogin=cleanup)
        repeat['changedDonor'] = changed
        for revision in sorted(revisions):
            with self.subTest(revision=revision):
                self.assertEqual(verify(dict(report, sourceRevision=revision), latest)['preservedDirectory'], 1)
        report['sourceRevision'] = '9153d990cc4868b043839c9288f9c14f4ef56579'
        for obj, change in [(changed, dict(uploadedBodies=1)), (kept, dict(beforeKeep=1)),
                            (accepted['prompt'], dict(previous=a['path'])), (changed, dict(sourceRowsSha256='9'*64)),
                            (opened['watcher'], dict(command=a['path']+' '+a['selection'])),
                            (cleanup, dict(previous=b['path'])), (report, dict(sourceRevision='0'*40))]:
            with self.subTest(change=change), patch.dict(obj, change), self.assertRaises(AssertionError):
                verify(report, latest)

    def test_first_change_isolated_rehearsal_and_report(self):
        self.check_first_change('49418a6fdc5cf8088b27f03eabd72e73af66c2fe', check_login=False)

    def test_first_change_checks_login_after_both_launches(self):
        self.check_first_change('a83ecf87cebfabf171644a777eec9df0002b400d', check_login=True)

    def test_large_import_candidate_checks_both_login_histories(self):
        self.check_first_change('edbe202430b4232cd4c49c5e3728d214f0820b07', check_login=True)

    def test_cross_folder_candidate_checks_both_login_histories(self):
        self.check_first_change('f20c4f99ec6b2361dfea179085f974b7c0ea2eac', check_login=True)

    def test_replacement_candidate_checks_both_login_histories(self):
        self.check_first_change('98a2b39f2750335d2ca5c110b3a90fb9591d0d53', check_login=True)

    def test_remap_candidate_checks_both_login_histories(self):
        self.check_first_change('00ef48f4fca976135323ff8f360a69aab3244cb1', check_login=True)

    def test_platform_types_candidate_checks_both_login_histories(self):
        self.check_first_change('bb98cf11ca2b64e9f710f77fe8d7f1dbee013170', check_login=True)

    def test_notification_portal_candidate_checks_both_login_histories(self):
        self.check_first_change('37a79e7706d19b9ec4c5e167e1f9dca2fa01c917', check_login=True)

    def test_source_credits_candidate_checks_both_login_histories(self):
        self.check_first_change('2d37d9187c717f32d2100b5fd269165bedfc8515', check_login=True)

    def test_import_retry_candidate_checks_both_login_histories(self):
        self.check_first_change('58d546665ad7dd1b74c445563b025ea3dc1974db', check_login=True)

    def test_login_confirmation_candidate_checks_both_login_histories(self):
        self.check_first_change('f6ca516cc64acf0c6591f03946548c9c3cc12851', check_login=True)

    def test_tray_activation_candidate_checks_both_login_histories(self):
        self.check_first_change('3c272064d2a18d5d96035da5ce9e27a22b87c46b', check_login=True)

    def test_scan_rendering_candidate_checks_both_login_histories(self):
        self.check_first_change('eb9e9adba31ff29759aae2d7de31d744235dcedb', check_login=True)

    def test_software_redraws_candidate_checks_both_login_histories(self):
        self.check_first_change('89770be31685d810e66b12843d9d9a5d41d1a5ae', check_login=True)

    def test_retained_open_candidate_checks_both_login_histories(self):
        self.check_first_change('586c6c36fd6116e6927dae12b23f188ab5b7ae96', check_login=True)

    def test_hidden_editor_candidate_checks_both_login_histories(self):
        self.check_first_change('bc7b7918849bf5d16f182fd3b583315599b774b5', check_login=True)

    def test_overlapping_peer_candidate_checks_both_login_histories(self):
        self.check_first_change('9bd98eb0b94a4d401a4d246d66b240247d0b6395', check_login=True)

    def test_album_recovery_candidate_checks_both_login_histories(self):
        self.check_first_change('ebfbe9f5d7c3e378711365d47216f0a448ed8cdc', check_login=True)

    def test_detached_drive_candidate_checks_both_login_histories(self):
        self.check_first_change('83b43f00850439d494ff33454609e686cacbaa27', check_login=True)

    def check_first_change(self, revision, *, check_login):
        trial = self.module['trial']
        digest = trial['digest']
        compare = self.module['compare_changed_first']
        verifier = runpy.run_path(str(Path(__file__).with_name('verify_fresh_handover.py')))
        self.assertEqual(self.module['FIRST_CHANGED_REVISIONS'], verifier['FIRST_CHANGED_REVISIONS'])
        self.assertNotIn('9153d990cc4868b043839c9288f9c14f4ef56579', verifier['FIRST_CHANGED_REVISIONS'])
        verify = verifier['verify_changed_first']
        self.assertIn(revision, verifier['FIRST_CHANGED_REVISIONS'])
        self.assertEqual(self.module['FIRST_LOGIN_REVISIONS'], verifier['FIRST_LOGIN_REVISIONS'])
        self.assertEqual(revision in verifier['FIRST_LOGIN_REVISIONS'], check_login)
        (self.root/'REVISION.txt').write_text(revision + '\n', encoding='ascii')
        trial['MEDIA'].mkdir(parents=True)
        worker = self.root/trial['WINDOWS']['WORKER']
        worker.write_bytes(b'host control')
        (self.source/'config.yaml').write_bytes(b'# original\n')
        with closing(sqlite3.connect(self.db)) as db:
            db.execute("ALTER TABLE sync_account_status ADD COLUMN last_successful_sync_utc TEXT DEFAULT 'clock'")
            db.commit()
        dbname = 'sync-state.db'
        (self.source/dbname).write_bytes(self.db.read_bytes())
        seed = dict(port=17, before=trial['rows'](self.source, stopped=True), files=trial['fingerprints'](),
                    workerSha256=digest(worker))
        first = self.root/'immich-folder-watch-imported'
        second = self.root/'immich-folder-watch-imported-2'
        claim = self.module['CLAIM']
        refusals = []
        visits, queries = [], []

        def publish(path, link, **extra):
            active = path/'active'
            active.mkdir(parents=True)
            (path/'backups').mkdir()
            for name in ('config.yaml', dbname):
                (active/name).write_bytes((self.source/name).read_bytes())
            identity = lambda p: [1]*8 + list(p.stat().st_ino.to_bytes(16, 'big'))
            record = dict(destination=str(path), stagingName=self.stage.name,
                          sourceId=identity(self.source), destinationId=identity(path), activeId=identity(active),
                          configSha256=digest(active/'config.yaml'), sourceGeneration=digest(active/'config.yaml'),
                          stagedDatabase={dbname: dict(id=identity(active/dbname), sha256=digest(active/dbname))}, **extra)
            link.write_text(json.dumps(record))
            (path/'legacy-import.json').write_bytes(link.read_bytes())
            return record

        def selected(exe, *args, refused=False):
            self.assertEqual(exe, worker)
            if refused:
                self.assertEqual(args[:2], ('--profile', first))
                refusals.append((args[2], args[5] if len(args) > 5 else None))
                return 'refused'
            if args == ('select-profile', '--offer-import'):
                data = dict(source=str(self.source), destination=str(first), token='1'*64, resume=False)
                if first.exists():
                    data.update(destination=str(second), token='4'*64, previousDestination=str(first))
                elif self.stage.exists():
                    data.update(token='2'*64, resume=True)
                    if trial['fingerprints']()['config.yaml'][1] != seed['files']['config.yaml'][1]:
                        data.update(token='3'*64, preserveOnly=True, preserveFirst=True)
                return dict(importOffer=data)
            if args == ('select-profile', '--background'):
                return dict(path=str(second), selection=digest(second/'legacy-import.json'))
            if args[-1] == 'retired-login-profile':
                token = digest(second/'legacy-import.json')
                self.assertEqual(args, ('--profile', str(second), '--expect-profile', token, 'retired-login-profile'))
                queries.append(visits[-1])
                return dict(current=dict(path=str(second), selection=token), previous=None)
            self.assertEqual(args, ('--profile', first, 'import-legacy', self.source, '--expect-offer', '1'*64))
            claim.parent.mkdir()
            record = publish(first, claim)
            self.module['FIRST_IMPORT'].write_bytes(claim.read_bytes())
            return dict(importedProfile=record, alreadyImported=False)

        def observe(gui, mode, path, clock, **kwargs):
            visits.append(mode)
            ui = dict(hwnd=23, exit=0, startupLinks=[])
            token = digest(claim)
            if mode == 'preserve-first':
                self.assertEqual(path, first)
                self.assertEqual(refusals, [('import-legacy', '2'*64), ('import-legacy', '3'*64),
                                            ('preserve-interrupted-import', '2'*64), ('preserve-interrupted-import', None)])
                self.stage.rename(first)
                (first/'active/settings-transactions').write_text(json.dumps(
                    dict(format='ifw-preserved-import-v1', selection=token)))
                return dict(ui, prompt=dict(source=str(self.source), confirm='Keep copy and review', destination=str(first)),
                            beforeKeep=0, beforeImport=0, review='updated', nextDestination=str(second))
            self.assertEqual(path, second)
            link = claim.parent/('successor-' + token + '.json')
            if mode == 'confirm-first':
                successor = publish(second, link, previousDestination=str(first), previousSelection=token)
                pending = dict(activeId=json.loads(claim.read_bytes())['activeId'], successor=successor)
                (first/'pending-successor-v1.json').write_text(json.dumps(pending, sort_keys=True, separators=(',', ':')))
                ui.update(prompt=dict(source=str(self.source), previous=str(first), heading='updated', destination=str(second)),
                          watcherCount=0)
            return dict(ui, watcher=dict(command=str(second)+' '+digest(link)), scan='0 uploaded, 1 unchanged', clock=clock)

        with patch.dict(os.environ, USERNAME='ifw-ui', COMPUTERNAME='ifw-desktop-qa'), \
                patch.dict(compare.__globals__, selected=selected, observe=observe, sys=SimpleNamespace(platform='win32')), \
                patch.dict(trial, APP=self.root/'absent', peer=lambda *a, **k: nullcontext(SimpleNamespace(uploads=[]))):
            changed = compare(seed, self.root/'editor')
        self.assertEqual(seed['files'], trial['fingerprints']())
        self.assertFalse(any(path.exists() for path in (first, second, claim.parent)))
        report = dict(source=str(self.source), destination=str(first), sourceRevision=revision,
                      donorBefore=seed['files'], rows=dict(seed=seed['before']), repeat={})
        with self.assertRaises(AssertionError):
            verify(report)
        report['repeat']['changedFirst'] = changed
        result = verify(report)
        self.assertEqual(result['preservedDirectory'], changed['preserved']['directoryId'])
        self.assertEqual(queries, ['confirm-first', 'reopen-first'] if check_login else [])
        self.assertEqual('loginHistory' in result, check_login)
        for visit in ('accepted', 'reopened'):
            ui = changed[visit]
            self.assertEqual('loginHistory' in ui, check_login)
            current = changed['current']
            if check_login:
                self.assertEqual(result['loginHistory'][visit], dict(current=current, previous=None))
                with patch.dict(ui), self.assertRaises(AssertionError):
                    del ui['loginHistory']
                    verify(report)
                for bad in (dict(current=current), dict(current=current, previous=changed['preserved']),
                            dict(current=dict(current, path=str(first)), previous=None),
                            dict(current=dict(current, selection=changed['preserved']['selection']), previous=None)):
                    with self.subTest(visit=visit, bad=bad), patch.dict(ui, loginHistory=bad), \
                            self.assertRaises(AssertionError):
                        verify(report)
            else:
                with patch.dict(ui, loginHistory=dict(current=current, previous=None)), self.assertRaises(AssertionError):
                    verify(report)
        for item, update in [(changed['keep'], dict(previousDestination=str(second))),
                             (changed['keep'], dict(preserveFirst=False)), (changed['keep'], dict(preserveOnly=False)),
                             (changed['keep'], dict(token='2'*64)), (changed['fresh'], dict(destination=str(first))),
                             (changed['kept'], dict(beforeImport=1)), (changed, dict(importedConfig=changed['originalConfig'])),
                             (changed['reopened']['watcher'], dict(command=str(first))), (changed, dict(rowsSha256='0'*64)),
                             (report, dict(sourceRevision='9153d990cc4868b043839c9288f9c14f4ef56579'))]:
            with self.subTest(update=update), patch.dict(item, update), self.assertRaises(AssertionError):
                verify(report)

    def test_native_command_size_and_arguments(self):
        for mode in ('capture', 'preserve', 'confirm-current', 'confirm', 'preserve-first', 'confirm-first', 'reopen-first'):
            with self.subTest(mode=mode), patch.object(subprocess, 'run') as command:
                command.return_value.returncode = 0
                command.return_value.stdout = '{}'
                self.module['observe'](self.root/'editor.exe', mode, self.dest, fresh_desktop=True,
                                       capture_selection='a'*64 if mode == 'capture' else None)
                launch = subprocess.list2cmdline(command.call_args.args[0])
                self.assertLess(len(launch.encode('utf-16-le')) // 2, 32767)
                env = command.call_args.kwargs['env']
                self.assertEqual(env['IFW_REPEAT_MODE'], mode)
                if mode == 'capture':
                    self.assertEqual(env['IFW_GUIDED_LOGIN_ARCHIVE'], str(self.module['CHANGED_LOGIN']))
                if mode in ('preserve', 'preserve-first'):
                    self.assertEqual(env['IFW_CHANGED_KEEP'], 'Kopie behalten und prüfen')


if __name__ == '__main__':
    unittest.main()
