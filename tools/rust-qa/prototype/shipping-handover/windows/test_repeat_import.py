"""Rehearse reconstruction of an unopened successor and the Windows observer."""
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import runpy
import sqlite3
import subprocess
import tempfile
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
                             '9153d990cc4868b043839c9288f9c14f4ef56579'):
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

    def test_native_command_size_and_arguments(self):
        for mode in ('capture', 'preserve', 'confirm-current', 'confirm'):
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
                if mode == 'preserve':
                    self.assertEqual(env['IFW_CHANGED_KEEP'], 'Kopie behalten und prüfen')


if __name__ == '__main__':
    unittest.main()
