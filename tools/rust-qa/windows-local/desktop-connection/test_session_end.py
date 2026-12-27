"""Synthetic identity, receipt, multipart and staging tests. No session or network access."""
from copy import deepcopy
import ast
from hashlib import sha256
from http.client import HTTPMessage
import io
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import candidate_pair as candidate
import session_end as trial


def example(revision=candidate.REVISION):
    package, pair = candidate.PACKAGES[revision]
    probe = runpy.run_path(str(trial.HERE/'pipe_loss.py'))['load_probe'](trial.HERE.parents[1]/'prototype')
    names = (probe['FIRST'], probe['LATE'])
    def login(value):
        state = dict(session=value, activeConsoleSession=value, windowStation='WinSta0', stationVisible=True,
                     inputDesktop='Default', threadDesktop='Default', threadReceivesInput=True,
                     inputObjectReceivesInput=True, wts=dict(session=value, connectionState=0, lockFlags=1))
        return dict(session=value, explorer=value*10, explorerStarted=value*100, sid='S-1-5-21-1-2-3-1000',
                    logonId=str(value)*64, beforeProcesses=[], console=state)

    def app(value):
        return dict(editor=value*10+1, worker=value*10+2, hwnd=14, editorStarted=value*100+10,
                    workerStarted=value*100+20, parent=value*10+1, session=value, profileMatched=True,
                    visibleQuit='Quit')

    files = {'app/'+key:digest for key,digest in pair.items()}
    files.update({name:sha256(data).hexdigest() for name,data in trial.observer_sources().items()})
    inputs = dict(trial=trial.MODE, revision=revision, packageSha256=package, files=files)
    first, second = login(1), login(2)
    photos = [dict(fileId=i, size=len(probe['FILES'][name]), created=1, written=2, changed=3,
                   readOnly=True, links=1, sha256=sha256(probe['FILES'][name]).hexdigest())
              for i,name in enumerate(names, 1)]
    posts = [dict(name=names[i], id=probe['IDS'][names[i]], sha256=photos[i]['sha256'], result=status)
             for i,status in ((0,'accepted'),(0,'duplicate'),(1,'created'))]
    rows = [[i, name, probe['IDS'][name], len(probe['FILES'][name]), 0, 0] for i,name in enumerate(names, 1)]
    db = dict(rows=rows, clocks=['2026-12-17T14:00:00.0000000+00:00'])
    probes = dict(permissionProbes=list(runpy.run_path(str(trial.permission_source()))['PROBES']), unexpectedRequests=0)
    held = dict(revision=revision, login=deepcopy(first), app=app(1), file=photos[0], config='a'*64,
                access=deepcopy(probes),
                db=dict(rows=[],clocks=[]), port=51002, posts=deepcopy(posts[:1]))
    checksum = sha256(trial.encode(held)).hexdigest()
    cut = dict(commandPid=30, heldSha256=checksum, openAfterRequest=True, worker=12, editor=11, workerStarted=120)
    report = dict(standardUser=True, architecture='AMD64', sourceRevision=revision, sha256=pair,
                  packageSha256=package, profilesRemoved=True, firstLogin=first, secondLogin=second,
                  held=held, heldSha256=checksum, signOut=cut, restarted=app(2), access=probes, quitExit=0, processesAfterQuit=[],
                  beforeRestart=deepcopy(photos[0]), afterQuit=deepcopy(photos[0]), afterScan=deepcopy(photos[0]),
                  late=photos[1], lateAfterScan=deepcopy(photos[1]), configBefore='a'*64, configAfter='a'*64,
                  restoredPort=51002, beforeDb=deepcopy(held['db']), posts=posts, scanPosts=[],
                  recovered=deepcopy(dict(db,rows=rows[:1])), afterQuitDb=db, afterScanDb=deepcopy(db),
                  scan=dict(uploaded=0, downloaded=0, failed=0, pending=0, unchanged=2))
    return inputs, deepcopy(first), report


class SessionEnd(unittest.TestCase):
    @unittest.skipUnless(os.environ.get('IFW_TEST_PWSH'), 'Set IFW_TEST_PWSH for an offline syntax check')
    def test_guest_powershell_parses_without_execution(self):
        source = ast.parse((trial.HERE/'session_end_guest.py').read_text())
        scripts = [(trial.HERE/name).read_text('ascii') for name in ('session_end.ps1','no_tray.ps1')]
        scripts.extend(ast.literal_eval(n.args[0]) for n in ast.walk(source)
                       if isinstance(n, ast.Call) and getattr(n.func,'id',None) == 'run_ps')
        parser = ('$t=$null; $e=$null; $null=[Management.Automation.Language.Parser]::ParseInput('
                  '[Console]::In.ReadToEnd(),[ref]$t,[ref]$e); if($e){throw $e[0]}')
        for script in scripts:
            subprocess.run([os.environ['IFW_TEST_PWSH'],'-NoProfile','-NonInteractive','-Command',parser],
                           input=script, text=True, timeout=30, check=True)

    def test_exact_package_and_sources(self):
        inputs, desktop, report = example()
        trial.verify(inputs, desktop, report)
        for key in ('revision','packageSha256'):
            with self.subTest(key=key), self.assertRaises(ValueError):
                trial.verify(dict(inputs, **{key:'0'*len(inputs[key])}), desktop, report)
        for key in inputs['files']:
            with self.subTest(key=key), self.assertRaises(ValueError):
                trial.verify(dict(inputs, files=dict(inputs['files'], **{key:'0'*64})), desktop, report)

    def test_archived_console_sources_are_bound_to_the_original_pair(self):
        inputs, desktop, report = example(candidate.BATCH_EDIT)
        archived = {**inputs['files'], **trial.BATCH_SOURCES}
        trial.verify(dict(inputs, files=archived), desktop, report)
        for name in trial.BATCH_SOURCES:
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'Changed session observer'):
                mixed = {**archived, name: inputs['files'][name]}
                trial.verify(dict(inputs, files=mixed), desktop, report)
        inputs, desktop, report = example(candidate.PARENT_EDIT)
        inputs['files'].update(trial.BATCH_SOURCES)
        with self.assertRaisesRegex(ValueError, 'Changed session observer'):
            trial.verify(inputs, desktop, report)

    def test_parent_console_and_new_console_cannot_mix_package_lists(self):
        inputs, desktop, report = example(candidate.PARENT_EDIT)
        archived = {**inputs['files'], **trial.PARENT_SOURCES}
        trial.verify(dict(inputs, files=archived), desktop, report)
        for name in trial.PARENT_SOURCES:
            for other in (inputs['files'], trial.BATCH_SOURCES):
                with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'Changed session observer'):
                    trial.verify(dict(inputs, files={**archived, name: other[name]}), desktop, report)
        for revision in (candidate.CLOSE_EDIT, candidate.NTFS_EDIT, candidate.WAL_EDIT,
                         candidate.SEPARATION_EDIT, candidate.HANDOFF_EDIT,
                         candidate.PUBLICATION_EDIT):
            inputs, desktop, report = example(revision)
            trial.verify(inputs, desktop, report)
            for sources in (trial.PARENT_SOURCES, trial.BATCH_SOURCES):
                with self.assertRaisesRegex(ValueError, 'Changed session observer'):
                    trial.verify(dict(inputs, files={**inputs['files'], **sources}), desktop, report)

    def test_handoff_console_requires_the_whole_original_disc(self):
        inputs, desktop, report = example(candidate.HANDOFF_EDIT)
        archived = {**inputs['files'], **trial.HANDOFF_SOURCES}
        trial.verify(dict(inputs, files=archived), desktop, report)
        for name in trial.HANDOFF_SOURCES:
            for other in (inputs['files'], trial.BATCH_SOURCES, trial.PARENT_SOURCES):
                with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'Changed session observer'):
                    trial.verify(dict(inputs, files={**archived, name: other[name]}), desktop, report)
        for revision in set(trial.REVISIONS) - {candidate.HANDOFF_EDIT}:
            inputs, desktop, report = example(revision)
            with self.subTest(revision=revision), self.assertRaisesRegex(ValueError, 'Changed session observer'):
                trial.verify(dict(inputs, files={**inputs['files'], **trial.HANDOFF_SOURCES}), desktop, report)

    def test_2862_console_lists_require_the_original_pair_and_all_three_sources(self):
        inputs, desktop, report = example(candidate.RUST_2862)
        archived = {**inputs['files'], **trial.RUST_2862_SOURCES}
        trial.verify(dict(inputs, files=archived), desktop, report)
        for name in trial.RUST_2862_SOURCES:
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'Changed session observer'):
                mixed = {**archived, name: inputs['files'][name]}
                trial.verify(dict(inputs, files=mixed), desktop, report)
        inputs, desktop, report = example(candidate.RUST_2930)
        with self.assertRaisesRegex(ValueError, 'Changed session observer'):
            trial.verify(dict(inputs, files={**inputs['files'], **trial.RUST_2862_SOURCES}), desktop, report)

    def test_both_logins_must_use_the_same_reviewed_pair(self):
        source = (trial.HERE/'session_end.ps1').read_text('ascii')
        pins = dict(re.findall(r"'([a-f0-9]{40})' = '([a-f0-9]{64})'", source))
        self.assertEqual(pins, {r: candidate.PACKAGES[r][0] for r in trial.REVISIONS})
        self.assertIn(candidate.LOCAL_RECOVERY, pins)
        self.assertIn(candidate.QUEUED_EDIT, pins)
        self.assertIn(candidate.COMMIT_EDIT, pins)
        self.assertIn(candidate.MAPPING_EDIT, pins)
        self.assertIn(candidate.INCOMPLETE_EDIT, pins)
        self.assertIn(candidate.BATCH_EDIT, pins)
        self.assertIn(candidate.PARENT_EDIT, pins)
        self.assertIn(candidate.CLOSE_EDIT, pins)
        self.assertIn(candidate.NTFS_EDIT, pins)
        self.assertIn(candidate.WAL_EDIT, pins)
        self.assertIn(candidate.SEPARATION_EDIT, pins)
        self.assertIn(candidate.HANDOFF_EDIT, pins)
        self.assertIn(candidate.PUBLICATION_EDIT, pins)
        self.assertIn(candidate.RUST_2862, pins)
        self.assertIn(candidate.RUST_2930, pins)
        for name in candidate.RUST_2930_PAIR:
            with self.subTest(mixed_2930=name), self.assertRaises(ValueError):
                trial.check_package(candidate.RUST_2930, candidate.RUST_2930_PACKAGE,
                                    {**candidate.RUST_2930_PAIR, name: candidate.RUST_2862_PAIR[name]})
        trial.check_package(candidate.RUST_2862, candidate.RUST_2862_PACKAGE, candidate.RUST_2862_PAIR)
        for name in candidate.RUST_2862_PAIR:
            with self.subTest(mixed_rust=name), self.assertRaises(ValueError):
                trial.check_package(candidate.RUST_2862, candidate.RUST_2862_PACKAGE,
                                    {**candidate.RUST_2862_PAIR, name: candidate.RUST_MSI_PAIR[name]})
        for name in candidate.PUBLICATION_PAIR:
            with self.subTest(mixed_publication=name), self.assertRaises(ValueError):
                trial.check_package(candidate.PUBLICATION_EDIT, candidate.PUBLICATION_PACKAGE,
                                    {**candidate.PUBLICATION_PAIR, name: candidate.HANDOFF_PAIR[name]})
        for name in candidate.HANDOFF_PAIR:
            with self.subTest(mixed_handoff=name), self.assertRaises(ValueError):
                trial.check_package(candidate.HANDOFF_EDIT, candidate.HANDOFF_PACKAGE,
                                    {**candidate.HANDOFF_PAIR, name: candidate.SEPARATION_PAIR[name]})
        for name in candidate.SEPARATION_PAIR:
            with self.subTest(mixed_separation=name), self.assertRaises(ValueError):
                trial.check_package(candidate.SEPARATION_EDIT, candidate.SEPARATION_PACKAGE,
                                    {**candidate.SEPARATION_PAIR, name: candidate.WAL_PAIR[name]})
        for name in candidate.WAL_PAIR:
            with self.subTest(mixed_wal=name), self.assertRaises(ValueError):
                trial.check_package(candidate.WAL_EDIT, candidate.WAL_PACKAGE,
                                    {**candidate.WAL_PAIR, name: candidate.NTFS_PAIR[name]})
        for name in candidate.NTFS_PAIR:
            with self.subTest(mixed_ntfs=name), self.assertRaises(ValueError):
                trial.check_package(candidate.NTFS_EDIT, candidate.NTFS_PACKAGE,
                                    {**candidate.NTFS_PAIR, name: candidate.FLUSH_PAIR[name]})
        for name in candidate.CLOSE_PAIR:
            with self.subTest(mixed_close=name), self.assertRaises(ValueError):
                trial.check_package(candidate.CLOSE_EDIT, candidate.CLOSE_PACKAGE,
                                    {**candidate.CLOSE_PAIR, name: candidate.PARENT_PAIR[name]})
        for name in candidate.PARENT_PAIR:
            with self.subTest(mixed_parent=name), self.assertRaises(ValueError):
                trial.check_package(candidate.PARENT_EDIT, candidate.PARENT_PACKAGE,
                                    {**candidate.PARENT_PAIR, name: candidate.BATCH_PAIR[name]})
        for name in candidate.BATCH_PAIR:
            with self.subTest(mixed_batch=name), self.assertRaises(ValueError):
                trial.check_package(candidate.BATCH_EDIT, candidate.BATCH_PACKAGE,
                                    {**candidate.BATCH_PAIR, name: candidate.INCOMPLETE_PAIR[name]})
        for name in candidate.INCOMPLETE_PAIR:
            with self.subTest(mixed_incomplete=name), self.assertRaises(ValueError):
                trial.check_package(candidate.INCOMPLETE_EDIT, candidate.INCOMPLETE_PACKAGE,
                                    {**candidate.INCOMPLETE_PAIR, name: candidate.MAPPING_PAIR[name]})
        for name in candidate.MAPPING_PAIR:
            with self.subTest(mixed_mapping=name), self.assertRaises(ValueError):
                trial.check_package(candidate.MAPPING_EDIT, candidate.MAPPING_PACKAGE,
                                    {**candidate.MAPPING_PAIR, name: candidate.COMMIT_PAIR[name]})
        for name in candidate.COMMIT_PAIR:
            with self.subTest(mixed_commit=name), self.assertRaises(ValueError):
                trial.check_package(candidate.COMMIT_EDIT, candidate.COMMIT_PACKAGE,
                                    {**candidate.COMMIT_PAIR, name: candidate.EDIT_PAIR[name]})
        for name in candidate.EDIT_PAIR:
            with self.subTest(mixed_edit=name), self.assertRaises(ValueError):
                trial.check_package(candidate.QUEUED_EDIT, candidate.EDIT_PACKAGE,
                                    {**candidate.EDIT_PAIR, name: candidate.LOCAL_PAIR[name]})
        for name in candidate.LOCAL_PAIR:
            with self.subTest(local_image=name), self.assertRaises(ValueError):
                trial.check_package(candidate.LOCAL_RECOVERY, candidate.LOCAL_PACKAGE,
                                    {**candidate.LOCAL_PAIR, name: candidate.PAIR[name]})
        with self.assertRaises(ValueError):
            trial.check_package(candidate.PREVIOUS, candidate.PREVIOUS_PACKAGE, candidate.PREVIOUS_PAIR)
        for revision in pins:
            inputs, desktop, report = example(revision)
            trial.verify(inputs, desktop, report)
            for other in pins.keys() - {revision}:
                with self.assertRaises(ValueError):
                    trial.verify(dict(inputs, packageSha256=pins[other]), desktop, report)
                with self.assertRaises(ValueError):
                    trial.verify(inputs, desktop, dict(report, sourceRevision=other))
                # Even a self-consistent first-login record must identify the tested package.
                changed = deepcopy(report)
                changed['held']['revision'] = other
                changed['signOut']['heldSha256'] = changed['heldSha256'] = sha256(trial.encode(changed['held'])).hexdigest()
                with self.assertRaises(ValueError):
                    trial.verify(inputs, desktop, changed)

    def test_requires_an_open_upload_and_new_clean_session(self):
        inputs, desktop, report = example()
        for path, replacement in (
                (('access','permissionProbes'),[]), (('access','unexpectedRequests'),1),
                (('heldSha256',), 'a'*64), (('signOut','openAfterRequest'), False),
                (('signOut','commandPid'), 0), (('signOut','workerStarted'), 121), (('signOut','worker'), 88),
                (('secondLogin','logonId'), '1'*64), (('secondLogin','sid'), 'S-1-5-21-1-2-3-1001'),
                (('secondLogin','beforeProcesses'), [11]), (('secondLogin','explorerStarted'), 99),
                (('secondLogin','console','wts','lockFlags'),0), (('restarted','parent'),15),
                (('restarted','profileMatched'),False), (('quitExit',),1), (('processesAfterQuit',),[12]),
                (('restoredPort',),50111), (('beforeRestart','changed'),8), (('beforeRestart','fileId'),2),
                (('configAfter',),'c'*64), (('beforeDb','rows'),[[1]]), (('posts',1,'result'),'created'),
                (('recovered','rows',0,2),'another'), (('afterScanDb','rows',0,0),3),
                (('afterQuitDb','clocks'),[]), (('scanPosts',),['held.png']), (('scan','uploaded'),1),
                (('lateAfterScan','sha256'),'a'*64), (('profilesRemoved',),False)):
            changed = deepcopy(report)
            target = changed
            for key in path[:-1]:
                target = target[key]
            target[path[-1]] = replacement
            with self.subTest(path=path), self.assertRaises(ValueError):
                trial.verify(inputs, desktop, changed)

    def test_staged_observer_is_importable_in_isolation(self):
        with tempfile.TemporaryDirectory() as name:
            job = Path(name)
            inventory = trial.stage(job)
            self.assertEqual(inventory, {path.name:sha256(path.read_bytes()).hexdigest() for path in job.iterdir()})
            with self.assertRaises(FileExistsError):
                trial.stage(job)
            subprocess.run([sys.executable,'-IB','-c',
                            'import runpy; ns=runpy.run_path("session_end_guest.py"); '
                            'pair=runpy.run_path("candidate_pair.py"); '
                            'ns["check_package"](pair["REVISION"],pair["PACKAGE"],pair["PAIR"]); '
                            'assert "preflight" in runpy.run_path("windows_guest.py"); '
                            'assert "Desktop" in runpy.run_path("console_win32.py")'], cwd=job, check=True)

    def test_receipt_requires_complete_content_and_same_name(self):
        guest = load_guest()
        original = guest['FILES']['held.png']
        kind = 'multipart/form-data; boundary=example'
        def body(name, data):
            return (b'--example\r\nContent-Type: application/octet-stream\r\n'
                    b'Content-Disposition: form-data; name="assetData"; filename="'+name+b'"\r\n\r\n'
                    +data+b'\r\n--example--\r\n')
        self.assertEqual(guest['parse_upload'](kind,body(b'held.png',original)),('held.png',original))
        for name,data in ((b'late.png',original), (b'held.png',original[:-1]), (b'held.png',original+b' ')):
            with self.assertRaises(ValueError):
                guest['parse_upload'](kind,body(name,data))
        with tempfile.TemporaryDirectory() as name:
            peer = SimpleNamespace(initial=True, lock=threading.Lock(), posts=[], failed=threading.Event(),
                                   probes=[], checked=threading.Event(),
                                   accepted=threading.Event(), finished=threading.Event())
            peer.finished.set()
            handler = object.__new__(guest['Receiver'])
            handler.command = 'POST'
            handler.server, handler.path, handler.connection = peer, '/api/assets', object()
            handler.reply = Mock()
            root = Path(name)
            with patch.dict(handler.do_POST.__globals__, LEDGER=root/'accepted.png', AREA=root):
                def send(raw, content_type):
                    handler.headers = HTTPMessage()
                    handler.headers['x-api-key'] = guest['KEY']
                    handler.headers['Content-Type'] = content_type
                    handler.headers['Content-Length'] = str(len(raw))
                    handler.rfile = io.BytesIO(raw)
                    handler.do_POST()
                def deliver(photo):
                    send(body(photo.encode(), guest['FILES'][photo]), kind)
                boundary = '01234567-89ab-4cde-8123-456789abcdef'
                empty = f'--{boundary}\r\n\r\n--{boundary}--\r\n'.encode()
                probe = f'multipart/form-data; boundary="{boundary}"'
                send(empty, probe)
                handler.reply.assert_called_once_with(400, {})
                handler.reply.reset_mock()
                self.assertEqual(peer.probes, ['POST /api/assets'])
                self.assertEqual(peer.posts, [])
                self.assertFalse(peer.accepted.is_set() or peer.failed.is_set() or (root/'accepted.png').exists())
                deliver('held.png')
                handler.reply.assert_not_called()
                self.assertEqual((root/'accepted.png').read_bytes(), original)
                peer.initial = False
                deliver('held.png')
                deliver('late.png')
                self.assertEqual([x['result'] for x in peer.posts], ['accepted','duplicate','created'])
                self.assertEqual([x.args[0] for x in handler.reply.call_args_list], [200,201])
                with self.assertRaises(ValueError):
                    deliver('held.png')
                with self.assertRaises(ValueError):
                    send(empty+b'x', probe)
                self.assertEqual(peer.probes, ['POST /api/assets'])

    def test_editor_and_watcher_are_identified_before_the_first_photo(self):
        guest = load_guest()
        events = []
        peer = SimpleNamespace(server_port=32100, posts=[], failed=threading.Event(), accepted=Mock())
        peer.accepted.wait.side_effect = lambda _: events.append('wait') or True
        app = Mock()
        def worker(action, draft=None):
            events.append(action)
            return dict(localization={})
        def pending(server, editor):
            self.assertIs(server, peer)
            self.assertIs(editor, app)
            events.append('socket')
            raise InterruptedError
        with tempfile.TemporaryDirectory() as name:
            area = Path(name)/'session'
            with patch.dict(guest['begin'].__globals__, AREA=area, MEDIA=area/'media', worker=worker,
                            start=lambda *_: peer, editor=lambda: app,
                            pair=lambda *_: events.append('pair'), access_report=lambda _: events.append('access'),
                            add=lambda _: events.append('photo'),
                            pending=pending), self.assertRaises(InterruptedError):
                guest['begin']({}, None, candidate.REVISION)
        self.assertEqual(events, ['describe', 'save', 'pair', 'access', 'photo', 'wait', 'socket'])

    def test_eof_and_exited_editor_are_not_pending(self):
        guest = load_guest()
        peer = SimpleNamespace(upload=Mock(), posts=[1], failed=threading.Event())
        app = Mock()
        app.poll.return_value = None
        with patch.object(guest['select'], 'select', return_value=([],[],[])) as select:
            guest['pending'](peer, app)
            app.poll.return_value = 0
            with self.assertRaises(ValueError):
                guest['pending'](peer, app)
            app.poll.return_value = None
            peer.failed.set()
            with self.assertRaisesRegex(ValueError, 'peer rejected'):
                guest['pending'](peer, app)
            peer.failed.clear()
            peer.posts.append(2)
            with self.assertRaisesRegex(ValueError, 'exactly one'):
                guest['pending'](peer, app)
            peer.posts.pop()
            select.return_value = ([],[],[peer.upload])
            with self.assertRaisesRegex(ValueError, 'Exceptional socket'):
                guest['pending'](peer, app)
            select.return_value = ([peer.upload],[],[])
            peer.upload.recv.return_value = b''
            with self.assertRaisesRegex(ValueError, 'client closed'):
                guest['pending'](peer, app)
            peer.upload.recv.assert_called_once_with(1, guest['socket'].MSG_PEEK)
            peer.upload.recv.return_value = b'x'
            with self.assertRaisesRegex(ValueError, 'Additional bytes'):
                guest['pending'](peer, app)
            peer.upload.recv.side_effect = ConnectionResetError
            with self.assertRaises(ConnectionResetError):
                guest['pending'](peer, app)


def load_guest():
    with patch.object(sys, 'path', [str(trial.HERE.parents[1]/'prototype'), str(trial.permission_source().parent), *sys.path]):
        return runpy.run_path(str(trial.HERE/'session_end_guest.py'))


if __name__ == '__main__':
    unittest.main()
