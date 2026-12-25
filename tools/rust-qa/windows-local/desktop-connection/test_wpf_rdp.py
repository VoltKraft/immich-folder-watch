"""Synthetic transport and provenance checks. These do not run any guest application."""
import base64
from contextlib import redirect_stderr
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import hashlib
import io
import json
from pathlib import Path, PureWindowsPath
import runpy
import tempfile
import unittest
from unittest.mock import Mock, patch
import zipfile

import install
import wpf_rdp as observer


VERIFY = runpy.run_path(str(install.QA/'shipping-handover/windows/verify_fresh_handover.py'))
WPF = VERIFY['WPF']
DIGEST = 'cb'*32
LOCAL = PureWindowsPath('C:/Users/ifw-ui/AppData/Local')
AREA = LOCAL/'IFW-QA/portable-import-test'
MEDIA = AREA/'Pictures'


def observations():
    files = {'app/immich-folder-watch-worker.exe':'12'*32, 'app/immich-folder-watch.exe':'34'*32,
             'cutover_profile.py':DIGEST, 'powershell.zip':install.PWSH_SHA}
    hashes = {n: DIGEST for n in ('wpf_rdp.py','service_rdp.ps1','service_rdp_workers.py')}
    inputs = dict(revision='a'*40, trial='guided-handover', files=files, wpfRdpGuard=hashes, packageSha256=DIGEST,
                  shipping=dict(powershellSha256=install.PWSH_SHA))
    desktop = dict(session=1, user='ifw-ui', sid='S-1-5-21-2-3-4-1001', administrator=False, explorer=11,
                   rdpCertificateSha256=DIGEST, fs='NTFS', label='IFWDesktop', preparationMediumAbsent=True, logonCleanup=True)
    remote = dict(session=3, sid=desktop['sid'], protocol=2, state=0, admin=False, explorer=21)
    pins = dict(revision=inputs['revision'], adapterMac=install.RDP_ADAPTER_MAC, wpfRdpGuard=hashes.copy(),
                sha256=files['app/immich-folder-watch.exe'], workerSha256=files['app/immich-folder-watch-worker.exe'])
    source, dest = str(LOCAL/'Immich Folder Watch'), str(LOCAL/'immich-folder-watch-imported')
    owner = dict(pid=91, session=1, created=2, sha256=WPF)
    refused = dict(pid=92, session=3, created=3, owner=owner, pins=pins, source=source, destination=dest,
                   error=observer.REFUSAL, exit=1)
    held = dict(pid=93, session=3, created=4, unchanged=2, held=[33,33])
    stopped = dict(holder=deepcopy(held), selection=DIGEST, locks=['ef:1','ef:2'], released=[0,0], uploaded=1, exit=0)
    interaction = 'verifiedHighlightedCommandId=3; nativeMouseClick'
    shown = dict(pid=91, hwnd=13, text='02.01.2026 03:04:01', expected='02.01.2026 03:04:01')
    original = dict(pid=91, root=13, created=2, interaction=interaction, visibleClock=shown,
                    initialScan=f'Persistent reconciliation for uploadAll queued 0 changed file(s) from {MEDIA}.')
    denied = dict(Read=32, Write=32, sha256=DIGEST)
    blocked = dict(session=1, defaultGuidance='de', sha256=WPF, app=str(AREA/'retained-wpf/ImmichFolderWatch.exe'),
                   pid=94, hwnd=14, quit=dict(pid=94, root=14, created=5, interaction=interaction),
                   uploadCountBefore=0, uploadCountAfter=0, sharing=denied.copy())
    tree = dict(count=2, sha256=DIGEST)
    donor = {'config.yaml':[200,DIGEST], 'sync-state.db':[201,DIGEST]}
    proof = dict(console=1, remote=remote, installed=tree, retained=tree.copy(), refused=refused, original=original,
                 originalUploads=[], installedDonor=deepcopy(donor), liveBefore=deepcopy(donor), liveAfter=deepcopy(donor),
                 blocked=blocked, held=held, ready=deepcopy(held),
                 stopped=stopped, before=denied, after=denied.copy(), released=dict(Read=0, Write=0, sha256=DIGEST))
    result = dict(source=source, destination=dest, wpfRdpGuard=proof, wpfSha256=WPF, donorBefore=donor, claimSha256=DIGEST,
                  packageSha256=DIGEST, sourceRevision=inputs['revision'], standardUser=True, architecture='AMD64',
                  sha256={k[4:]:v for k,v in files.items() if k.startswith('app/')}, msi={},
                  wpf=dict(seed=dict(created=1), returned=dict(created=6), reopened=dict(created=7)))
    for i, stage in enumerate(('install', 'remove', 'reinstall')):
        installed = stage != 'remove'
        result['msi'][stage] = dict(stage=stage, exitCode=0, msiSha256=install.MSI_SHA,
            productCode='{50554B02-DB63-4388-A959-8F0B25856F5A}', imagePresent=installed,
            productState=5 if installed else -1, wpfSha256=WPF if installed else None,
            logSha256=str(i)*64, authenticode='NotSigned', actorSid='S-1-5-18' if i else 'S-1-5-21-2-3-4-500',
            rdpAdapter=dict(mac='52-54-00-49-46-57', pnp=r'PCI\VEN_8086&DEV_10D3&FOO'))
    result.update(rows={}, photos={}, uploads=dict(reject=[], reopen=[], checkpoint=[], wpfReopen=[]))
    originals = list(VERIFY['ORIGINALS'])
    originals.insert(2, ('rdp', 'rdp-rust.jpg', 'rdp-rust-asset', observer.PHOTO))
    entries = []
    for i, (stage, phase) in enumerate(zip(('seed','reopened','rust','returned'), originals, strict=True), 1):
        key, name, asset, data = phase
        entries.append(dict(relative_path=name, asset_id=asset, file_size=len(data), direction=0, status=0, account_scope='local'))
        clock = dict(account_scope='local', last_successful_sync_utc=f'2026-01-02T03:04:0{i}.0000000+00:00')
        result['rows'][stage] = dict(sync_entries=deepcopy(entries), sync_account_status=[clock],
                                     sync_timestamp_repairs=[], owned_albums=[])
        photo = dict(path=str(MEDIA/name), bytes=len(data), ntfsId=i, sha256=hashlib.sha256(data).hexdigest())
        if key == 'rdp':
            proof['photo'] = photo
        else:
            result['photos'][key] = photo
        result['uploads']['import' if key == 'rust' else key] = [photo['sha256']]
    rows = result['rows']
    rows.update(restored=deepcopy(rows['rust']), wpfBeforeWitness=deepcopy(rows['rust']), wpfReopened=deepcopy(rows['returned']))
    proof['stoppedRows'] = deepcopy(rows['seed'])
    proof['installedDonor']['sync-state.db'][1] = 'df'*32
    result['claim'] = dict(source=source, destination=dest)
    result['donorAfter'] = deepcopy(donor)
    result['checkpoint'] = dict(sequence='3', profileId='profile', configSha256=DIGEST, databaseSha256=DIGEST)
    result['checkpointSequences'] = ['1','2','3']
    result['restoredCopy'] = dict(result['checkpoint'], directory=str(PureWindowsPath(dest)/'ifw-restored-0000000000000003'))
    result['rust'] = {}
    for i, phase in enumerate(('rejected', 'imported', 'reopened')):
        ui = result['rust'][phase] = dict(pid=105+i, hwnd=30+i, exit=0, command='editor.exe')
        if i < 2:
            ui['prompt'] = dict(source=source, destination=dest, confirm=True, sourceLabel=True, destLabel=True)
        if not i:
            ui.update(rejection='MSI', afterRefusal=dict(defaultExists=False, destinationExists=False,
                                                        registryExists=False, watcherCount=0))
            continue
        detail = dict(ntfsId=200, sha256=DIGEST)
        free, held = dict(Read=0, Write=0), dict(Read=32, Write=32)
        clock = rows['seed' if i == 1 else 'reopened']['sync_account_status'][0]['last_successful_sync_utc']
        ui.update(donorBefore=detail, donorAfter=detail.copy(), clock=clock,
                  donorAccess=dict(before=free, monitoring=held, beforeQuit=held.copy(), released=free.copy()),
                  initialScan=f'{i} unchanged, 0 uploaded', watcher=dict(pid=120+i, command=f'{dest} {DIGEST}'))
    result['rust']['imported']['newScan'] = '1 uploaded'
    for i, phase in enumerate(('seed', 'returned', 'reopened')):
        ui = result['wpf'][phase]
        ui.update(pid=151+i, root=50+i, interaction=interaction)
        if i:
            stamp = f'02.01.2026 03:04:0{i+2}'
            ui.update(initialScan=original['initialScan'], visibleClock=dict(pid=ui['pid'], hwnd=ui['root'],
                                                                          text=stamp, expected=stamp))
    return inputs, desktop, result


class WpfRdpTests(unittest.TestCase):
    def test_return_storage_and_required_media_before_provisioning(self):
        argv = ['install.py', 'iso', 'python', 'zip', 'receipt', 'output', '--trial', 'guided-return']
        media = ['--msi', 'shipping.msi', '--powershell', 'powershell.zip']
        for storage in ('ram-zstd', 'encrypted-local'):
            with self.subTest(storage=storage), patch('sys.argv', argv + media + ['--storage', storage]), \
                    patch.object(install.subprocess, 'check_output', return_value='no-tmpfs') as check, \
                    redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit):
                install.main()
            check.assert_called_once_with(['stat', '-f', '-c', '%T', install.TMP], text=True)
            self.assertIn('requires /tmp on tmpfs', err.getvalue())
        for args in (media, media[:2] + ['--storage', 'encrypted-local'],
                     media[2:] + ['--storage', 'encrypted-local']):
            with self.subTest(args=args), patch('sys.argv', argv + args), \
                    patch.object(install.subprocess, 'check_output') as check, \
                    redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit):
                install.main()
            check.assert_not_called()
            self.assertIn('needs the pinned --msi and --powershell', err.getvalue())

    def test_encrypted_return_requires_retired_disk_and_no_network(self):
        stats = dict(storage='encrypted-local', network='none', scratchRemoved=True, shutdownAcknowledged=True,
                     encryptedDisk=dict(format='qcow2', encryption='luks', keyDestroyed=True, removed=True))
        verify = VERIFY['verify_encrypted_guest']
        verify(stats, 'none')
        for field in ('scratchRemoved', 'shutdownAcknowledged', 'encryptedDisk.keyDestroyed',
                      'encryptedDisk.removed', 'encryptedDisk.encryption', 'network', 'storage'):
            changed = deepcopy(stats)
            section, _, key = field.rpartition('.')
            (changed[section] if section else changed)[key] = False
            with self.subTest(field=field), self.assertRaises(AssertionError):
                verify(changed, 'none')

    def test_only_the_opt_in_guest_gets_the_protected_observer(self):
        for mode, trial in (('ram-zstd','guided-handover'), ('encrypted-local','guided-repeat')):
            with self.assertRaisesRegex(ValueError, 'WPF RDP guard'):
                install.prepare(None, None, None, None, None, mode, trial, None, wpf_rdp_guard=True)
        digest = install.bootstrap.digest
        for enabled in (False, True):
            with self.subTest(enabled=enabled), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                package, receipt = root/'app.zip', root/'build.json'
                revision = 'e'*40
                entries = {}
                with zipfile.ZipFile(package,'x') as archive:
                    for name in install.PACKAGE_FILES:
                        data = (revision if name == 'REVISION.txt' else name).encode()
                        entries[name] = hashlib.sha256(data).hexdigest()
                        archive.writestr('immich-folder-watch-windows-x64/'+name, data)
                install.write_json(receipt,dict(revision=revision, packageSha256=digest(package),
                                                repeatSha256=digest(package), entries=entries))
                shipping = json.loads(VERIFY['RELEASE'].read_bytes())['assets']['windows-x64']
                msi = root/'shipping.msi'
                with msi.open('xb') as f:
                    f.truncate(shipping['bytes'])
                (root/'python.zip').touch()
                (root/'powershell.zip').touch()
                (root/'OVMF_VARS_4M.qcow2').touch()
                simulated = {'input.iso':install.bootstrap.ISO_SHA, 'python.zip':install.bootstrap.PYTHON_SHA,
                             'shipping.msi':install.MSI_SHA, 'powershell.zip':install.PWSH_SHA}
                seed = {}
                def disc(target, label, directory):
                    target.touch()
                    if label == 'IFWGUISEED':
                        seed.update({p.name:p.read_bytes() for p in directory.iterdir()})
                def checksum(p):
                    return simulated[p.name] if p.name in simulated else digest(p)
                real = install.shutil.copyfile
                with patch.object(install, 'make_dvd', side_effect=disc), patch.object(install,'answer'), \
                        patch.object(install.bootstrap, 'digest', side_effect=checksum), \
                        patch.object(install.bootstrap, 'FIRMWARE', root), \
                        patch.object(install.subprocess, 'check_output', return_value=''), \
                        patch.object(install.shutil, 'copyfile') as copy:
                    copy.side_effect = lambda src, dst: dst.touch() if src == msi else real(src,dst)
                    inputs = install.prepare(root, root/'input.iso', root/'python.zip', package, receipt,
                                             'encrypted-local','guided-handover',root,msi,root/'powershell.zip',
                                             wpf_rdp_guard=enabled)
                inputs['files'].update(install.observer_files(root/'job','guided-handover',root))
                self.assertEqual('service_rdp.ps1' in seed, enabled)
                self.assertEqual('wpf_rdp.py' in seed, enabled)
                self.assertEqual('cutover_profile.py' in inputs['files'], enabled)
                self.assertEqual('wpfRdpGuard' in inputs, enabled)
                if enabled:
                    pins = json.loads(seed['service-rdp-package.json'])
                    self.assertEqual(pins['workerSha256'], entries['immich-folder-watch-worker.exe'])
                    self.assertEqual(pins['wpfRdpGuard'], inputs['wpfRdpGuard'])
                    self.assertEqual(pins['wpfRdpGuard'], {n:hashlib.sha256(seed[n]).hexdigest()
                                                           for n in ('wpf_rdp.py','service_rdp_workers.py','service_rdp.ps1')})

    def test_ordered_handover(self):
        inputs, desktop, result = observations()
        VERIFY['verify_rdp'](inputs, desktop, result)
        self.assertEqual(len(VERIFY['verify_transfers'](result)), 4)
        self.assertEqual(install.manifest(inputs, inputs['files'])['wpfRdpGuard'], inputs['wpfRdpGuard'])
        stats = dict(desktop=desktop, shippingReceipts=deepcopy(result['msi']))
        payload = json.dumps(result).encode()
        with tempfile.TemporaryDirectory() as tmp:
            install.save_result(Path(tmp), inputs, stats, base64.b64encode(payload))
            install.require_combined_checks(inputs, stats)
            self.assertTrue(stats['uiResultAccepted'])
            self.assertEqual((Path(tmp)/'native-com1-result.json').read_bytes(), payload)
            self.assertEqual(stats['nativeDesktopSha256'], hashlib.sha256(payload).hexdigest())

    def test_require_the_original_packet_and_disposable_guest_cleanup(self):
        inputs, desktop, result = observations()
        stats = dict(desktop=desktop, shippingReceipts=deepcopy(result['msi']), storage='encrypted-local',
                     network='restrict=on, loopback RDP only', scratchRemoved=True, shutdownAcknowledged=True,
                     encryptedDisk=dict(format='qcow2', encryption='luks', keyDestroyed=True, removed=True))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            install.save_result(root, inputs, stats, base64.b64encode(json.dumps(result).encode()))
            VERIFY['verify_rdp_run'](root, inputs, stats, result)
            for name, value in (('storage','ram'), ('network','none'), ('retryInputs',{'2':{}}),
                                ('rdpError','disconnected'), ('shutdownAcknowledged',False), ('scratchRemoved',False),
                                ('shippingReceipts', {}), ('nativeDesktopSha256',DIGEST),
                                ('encryptedDisk.keyDestroyed',False), ('encryptedDisk.removed',False)):
                with self.subTest(field=name), self.assertRaises(AssertionError):
                    changed = deepcopy(stats)
                    if '.' in name:
                        section, key = name.split('.')
                        changed[section][key] = value
                    else:
                        changed[name] = value
                    VERIFY['verify_rdp_run'](root, inputs, changed, result)
            (root/'native-com1-result.json').write_bytes(b'{}')
            with self.assertRaises(AssertionError):
                VERIFY['verify_rdp_run'](root, inputs, stats, result)

    def test_no_stale_sessions_images_or_missing_refusals(self):
        for path, replacement in (
            ('remote.admin',True), ('remote.session',1), ('remote.sid','another'), ('remote.state',4),
            ('remote.explorer',11), ('remote.protocol',0), ('retained.sha256','ab'*32),
            ('refused.owner.created',1), ('refused.owner.sha256','a'*64), ('refused.owner.pid',9),
            ('refused.session',1), ('refused.pid',91), ('refused.error','uninstall the MSI'), ('refused.exit',0),
            ('refused.pins.workerSha256',DIGEST), ('refused.pins.wpfRdpGuard.service_rdp',DIGEST),
            ('original.initialScan','stale'), ('original.visibleClock.text','stale'), ('originalUploads',[DIGEST]),
            ('liveAfter',{}), ('stoppedRows.sync_entries',[]),
            ('blocked.defaultGuidance',None), ('blocked.session',3), ('blocked.sharing.Read',0), ('blocked.quit.pid',0),
            ('blocked.uploadCountAfter',1), ('after.Write',0), ('ready.pid',100), ('stopped.holder.created',1),
            ('stopped.locks',['ef:1','ef:1']), ('stopped.exit',1), ('stopped.selection','f'*64),
            ('stopped.released',[33,0]), ('stopped.uploaded',0), ('released.Write',32)):
            with self.subTest(path=path):
                inputs, desktop, result = observations()
                record = result['wpfRdpGuard']
                keys = path.split('.')
                for k in keys[:-1]:
                    record = record[k]
                record[keys[-1]] = replacement
                with self.assertRaises(AssertionError):
                    VERIFY['verify_rdp'](inputs, desktop, result)
        inputs, desktop, result = observations()
        result['msi']['remove']['rdpAdapter']['mac'] = 'another'
        with self.assertRaises(AssertionError):
            VERIFY['verify_rdp'](inputs, desktop, result)

    def test_no_skipped_clock_duplicate_upload_or_loss_on_return(self):
        for kind in ('clock', 'uploads', 'rows', 'photo'):
            with self.subTest(kind=kind):
                _, _, result = observations()
                if kind == 'clock':
                    result['rows']['reopened']['sync_account_status'] = result['rows']['rust']['sync_account_status']
                elif kind == 'uploads':
                    result['uploads']['rdp'] *= 2
                elif kind == 'rows':
                    result['rows']['wpfBeforeWitness']['sync_entries'].pop()
                else:
                    result['wpfRdpGuard']['photo']['ntfsId'] = 1
                with self.assertRaises(AssertionError):
                    VERIFY['verify_transfers'](result)

    def test_missing_peer_retains_native_evidence_and_fails_after_shutdown(self):
        inputs, desktop, result = observations()
        stats = dict(desktop=desktop)
        del result['wpfRdpGuard']
        payload = json.dumps(result).encode()
        with tempfile.TemporaryDirectory() as tmp:
            install.save_result(Path(tmp), inputs, stats, base64.b64encode(payload))
            self.assertEqual((Path(tmp)/'native-com1-result.json').read_bytes(), payload)
            self.assertFalse(stats['uiResultAccepted'])
            with self.assertRaisesRegex(RuntimeError,'cross-session'):
                install.require_combined_checks(inputs, stats)

    def test_no_substitute_for_live_wpf_refusal(self):
        _, _, result = observations()
        for error in (observer.REFUSAL, 'uninstall the MSI', 'operation would block'):
            with self.subTest(error=error):
                proof = result['wpfRdpGuard']['refused']
                peer = observer.Participant.__new__(observer.Participant)
                peer.receive = Mock(return_value=proof['owner'])
                peer.send = Mock()
                peer.env = {}
                peer.source, peer.profile, peer.original = proof['source'], proof['destination'], Path('retained')
                peer.pair, peer.binding = Mock(), Mock(return_value=proof['pins'])
                peer.identity = Mock(return_value=dict(pid=92,session=3,created=3))
                with patch.object(observer, 'digest', return_value=WPF), patch.object(observer.subprocess,'Popen') as launch:
                    proc = launch.return_value.__enter__.return_value
                    proc.returncode = proc.poll.return_value = 1
                    proc.communicate.return_value = (b'',json.dumps(dict(error=error)).encode())
                    if error == observer.REFUSAL:
                        peer.refuse()
                        self.assertEqual(peer.pair.call_count, 2)
                        peer.send.assert_called_once_with('refused', proof)
                    else:
                        with self.assertRaises(AssertionError):
                            peer.refuse()
                        peer.send.assert_not_called()

    def test_rdp_watch_needs_both_elections_and_normal_stop(self):
        _, _, result = observations()
        proof = result['wpfRdpGuard']
        peer = observer.Participant.__new__(observer.Participant)
        console = observer.Console.__new__(observer.Console)
        for party in peer, console:
            party.nonce = 'a'*32
        peer.binding = Mock(return_value=proof['refused']['pins'])
        peer.paths = ('imports','writer')
        peer.registry = peer.profile = Path('synthetic')
        peer.env = {}
        peer.identity = Mock(return_value=dict(pid=93, session=3, created=4))
        peer.check = lambda held: [33,33] if held else [0,0]
        peer.receive = lambda tag, *args: observer.Participant.receive(peer, tag, timeout=3)
        row = dict(unchanged=2, uploaded=0, downloaded=0, pending=0, failed=0)
        reports = [json.dumps(r).encode()+b'\n' for r in (row, dict(row, uploaded=1))]
        with tempfile.TemporaryDirectory() as tmp, patch.object(observer, 'WORK', Path(tmp)), \
                patch.object(observer, 'digest', return_value=DIGEST), patch.object(observer.subprocess,'Popen') as launch, \
                patch.dict(observer.COMMON, probe_lock=Mock(side_effect=[('ef:1',0),('ef:2',0)])), ThreadPoolExecutor(1) as pool:
            proc = launch.return_value.__enter__.return_value
            proc.poll.side_effect = lambda: 0 if proc.wait.called else None
            proc.stdout = io.BytesIO(b''.join(reports))
            proc.wait.return_value = proc.returncode = 0
            task = pool.submit(peer.takeover)
            console.send('launch', DIGEST)
            self.assertEqual(console.receive('held',3), proof['held'])
            self.assertFalse(console.path('ready').exists())
            console.send('quit', True)
            self.assertEqual(console.receive('ready',3), proof['ready'])
            self.assertEqual(console.receive('stopped',3), proof['stopped'])
            task.result()
            proc.stdin.write.assert_called_once_with(b'stop\n')
            proc.kill.assert_not_called()


if __name__ == '__main__':
    unittest.main()
