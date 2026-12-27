"""Synthetic tests for the separate desktop restart. No VM, MSI or guest process."""
import copy
import hashlib
import json
from pathlib import Path, PureWindowsPath
import runpy
import tempfile
import unittest
from unittest.mock import Mock, patch

import candidate_msi_pair as pins
import install
import prototype_msi_disc as disc
import prototype_msi_reboot as system
import prototype_msi_reboot_user as user
import prototype_msi_reboot_verify as verify


def step(name, boot):
    result = dict(stage=name, actorSid=system.SYSTEM, boot=boot)
    if name != 'resume':
        result['exitCode'] = verify.EXITS[name]
    if name == 'upgrade':
        result.update(before={'old': {}}, after={'new': {}}, pendingBefore=[],
                      events=dict(baseline=50, starts=[52], ends=[56], inUse=[]))
    return result


def desktop(boot):
    return dict(user='ifw-ui', administrator=False, logonCleanup=True, preparationMediumAbsent=True,
                session=1, explorer=11, sid='fixture', fs='NTFS', label='IFWDesktop', boot=boot,
                edition='test', ntBuild=1, runtimeSha256='a'*64)


def build(label, revision, version, digest):
    return dict(revision=revision, version=version, sha256=digest, applicationTarget='x86_64-pc-windows-gnullvm',
                upgradeCode=system.FAMILY, productCode=label, packageCode=label,
                files={'REVISION.txt': label}, processGuard={})


class RestartTest(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.root = Path(area.name)

    def test_exact_pair_and_mode(self):
        old = build('old', system.OLD, '0.2.2526', pins.UPDATE_2526['new.msi'])
        new = build('new', system.NEW, '0.2.2862', pins.RUST_2862['new.msi'])
        system.require_pair(dict(old=old, new=new))
        for change in (dict(revision='a'*40), dict(version='0.2.2858'), dict(upgradeCode='other'),
                       dict(applicationTarget='x86_64-pc-windows-msvc'), dict(productCode='old'),
                       dict(packageCode='old'), dict(files=old['files'])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                system.require_pair(dict(old=old, new={**new, **change}))
        media = {'candidate_msi_pair.py': '', 'upload_new_stop.py': ''}
        self.assertEqual(disc.trial_stages(media), disc.GUARDED_STAGES)
        media['prototype_msi_reboot.py'] = ''
        self.assertEqual(disc.trial_stages(media), tuple(verify.EXITS))
        with self.assertRaises(AssertionError):
            disc.verify_native_outputs(self.root, dict(msiBuildInputs=media, msiReboot=False, trial='prototype-msi'))

    def test_only_directed_authenticated_successors(self):
        first = build('first', system.OLD, '0.2.2526', pins.UPDATE_2526['new.msi'])
        middle = build('middle', system.NEW, '0.2.2862', pins.RUST_2930['old.msi'])
        last = build('last', system.RUST_2930, '0.2.2930', pins.RUST_2930['new.msi'])
        for old in (first, middle, last):
            for new in (first, middle, last):
                with self.subTest(old=old['version'], new=new['version']):
                    if (old, new) in ((first, middle), (middle, last)):
                        system.require_pair(dict(old=old, new=new))
                    else:
                        with self.assertRaises(ValueError):
                            system.require_pair(dict(old=old, new=new))
        for side in ('old', 'new'):
            for edit in (dict(sha256='a'*64), dict(version='0.2.2858'), dict(revision='a'*40),
                         dict(applicationTarget='aarch64-pc-windows-gnullvm'), dict(upgradeCode='other')):
                builds = dict(old=middle, new=last)
                builds[side] = {**builds[side], **edit}
                with self.subTest(side=side, edit=edit), self.assertRaises(ValueError):
                    system.require_pair(builds)

    def test_stage_and_replay_bind_each_successors_installed_check(self):
        fixture = self.root/'fixture'
        fixture.write_bytes(b'fixture')
        original = runpy.run_path
        for new, old in system.PREDECESSORS.items():
            directory = self.root/new
            directory.mkdir()
            builds = dict(old=build('old', old, *system.INSTALLERS[old]), new=build('new', new, *system.INSTALLERS[new]))
            def reader(path):
                if Path(path).name == 'candidate_msi_pair.py':
                    return dict(verify_pair=Mock(return_value=builds), verify_payload=Mock())
                return original(path)
            with (patch.object(disc.runpy, 'run_path', side_effect=reader),
                  patch.object(disc, 'verify_sdk'), patch.object(disc, 'create_evidence_disk')):
                media = disc.stage_candidate(directory, directory, {}, *([fixture]*4), system_ucrt=True, reboot=True)
            media['BOUND.ID'] = 'fixture'
            files = install.observer_files(directory/'user', 'prototype-msi', directory, service_inputs=media)
            inputs = dict(revision=new, trial='prototype-msi', msiReboot=True, msiSystemUcrt=True,
                          msiRebootSessionSha256=verify.HOST['session_sha256'](), msiBuildInputs=media, files=files)
            verify.verify_observers(inputs, vars(disc))
            other = system.NEW if new == system.RUST_2930 else system.RUST_2930
            media[disc.INSTALLED_CHECK] = disc.sha(disc.HERE/disc.INSTALLATION_CHECKS[other])
            with self.assertRaises(AssertionError):
                verify.verify_observers(inputs, vars(disc))

    def test_only_3010_with_complete_transaction_and_empty_marker_can_request_restart(self):
        row = step('upgrade', 100)
        marker = self.root/'msi-reboot-ready'
        api = dict(UI=self.root, SYSTEM=self.root, wait_file=Mock(), observe_ucrt=lambda: {},
                   products=lambda: row['after'])
        with (patch.object(system.subprocess, 'run') as invoke, patch.object(system, 'quiet'),
              patch.object(system.time, 'sleep')):
            for code in (0, 1603, 1641):
                system.restart_if_required(api, dict(row, exitCode=code), {})
            api['wait_file'].assert_not_called()
            for edit in (dict(events=dict(baseline=50, starts=[], ends=[56])), dict(actorSid='user'),
                         dict(before={}), dict(after={}), dict(pendingBefore=['fixture']), dict(boot=0),
                         dict(events=dict(baseline=50, starts=[52], ends=[51]))):
                with self.subTest(edit=edit), self.assertRaises((AssertionError, ValueError)):
                    system.restart_if_required(api, {**row, **edit}, {})
            marker.write_bytes(b'wrong')
            with self.assertRaises(AssertionError):
                system.restart_if_required(api, row, {})
            invoke.assert_not_called()
            marker.write_bytes(b'')
            system.restart_if_required(api, row, {})
            invoke.assert_called_once_with([self.root/'shutdown.exe', '/r', '/t', '0'], check=True, timeout=20)

    def test_transaction_identity_and_log_return(self):
        msi = self.root/'new/prototype.msi'
        rows = [dict(recordId=i, code=code, data=[path]) for i, code, path in (
            (49, 1040, str(msi)), (51, 1040, 'unrelated'), (52, 1040, str(msi)),
            (54, 1025, 'in-use'), (56, 1042, str(msi)))]
        events = dict(records=lambda _: rows, installer_xml=lambda: '')
        self.assertEqual(system.transaction(events, 50, msi), dict(baseline=50, starts=[52], ends=[56], inUse=[54]))
        log = self.root/'upgrade.log'
        for encoding in ('utf-16le', 'ascii'):
            log.write_bytes('MSI (c) (30:00) [00]: MainEngineThread is returning 3010\r\n'.encode(encoding))
            verify.verify_exit(log, 3010)
            with self.assertRaises(AssertionError):
                verify.verify_exit(log, 0)
        log.write_text('MSI (s) (30:00) [00]: MainEngineThread is returning 3010\n')
        with self.assertRaises(AssertionError):
            verify.verify_exit(log, 3010)

    def test_qmp_reset_and_two_sessions(self):
        event = dict(event='RESET', data={'guest': True, 'reason': 'guest-reset'})
        path = self.root/'qmp.jsonl'
        path.write_text(json.dumps(event)+'\n')
        stats = dict(msiReboot=dict(guestReset=event['data'], loginSent=True, resetsBefore=0,
                                    firstDesktop=desktop(100)), desktop=desktop(200))
        request = stats['reloginRequested'] = dict(user='ifw-ui', sid='fixture', explorer=11)
        originals = {'desktop-ready.json': dict(desktop=desktop(100)), 'relogin-requested.json': request}
        for name, value in originals.items():
            (self.root/name).write_text(json.dumps(value))
        verify.verify_boot(self.root, stats)
        for name, altered in [('desktop-ready.json', dict(desktop=desktop(101))),
                              ('relogin-requested.json', dict(request, explorer=12))]:
            (self.root/name).write_text(json.dumps(altered))
            with self.subTest(original=name), self.assertRaises(AssertionError):
                verify.verify_boot(self.root, stats)
            (self.root/name).write_text(json.dumps(originals[name]))
        for alternate in (dict(boot=100), dict(sid='different'), dict(logonCleanup=False), dict(administrator=True)):
            with self.subTest(change=alternate), self.assertRaises((AssertionError, ValueError)):
                verify.verify_boot(self.root, dict(stats, desktop={**stats['desktop'], **alternate}))
        for count in (0, 2):
            path.write_text((json.dumps(event)+'\n')*count)
            with self.assertRaises(AssertionError):
                verify.verify_boot(self.root, stats)

    def test_returned_installer_receipts_log_and_pending_work(self):
        runtime = dict(systemDll=r'C:\Windows\System32\ucrtbase.dll', vcInstalled=False,
                       registry={'32': None, '64': None}, dllSha256='a'*64)
        (self.root/'runtime.json').write_text(json.dumps(runtime))
        api = dict(sha=disc.sha, verify_event_provider=Mock(), verify_installed_check=Mock(),
                   verify_advertisement=Mock())
        builds = {key: dict(sha256=key, productCode=key, version=key, files={'REVISION.txt': key})
                  for key in ('old', 'new')}
        rows = {}
        for stage in ('install', 'upgrade', 'resume', 'uninstall'):
            key = 'old' if stage == 'install' else 'new'
            row = rows[stage] = step(stage, 100 if stage in ('install', 'upgrade') else 200)
            row.update(systemUcrtSha256='a'*64, eventProvider={}, pending=[],
                       after={key: dict(name='Immich Folder Watch Rust Prototype (x64)', version=key,
                                        productCode=key)}, files=builds[key]['files'])
            if stage != 'resume':
                log = self.root/(stage+'.log')
                log.write_text(f"MSI (c) (00:00) [00]: MainEngineThread is returning {row['exitCode']}\n")
                row.update(msiSha256=key, logSha256=disc.sha(log))
        rows['install']['advertisement'] = {}
        rows['upgrade'].update(before=rows['install']['after'], pendingAfter=['REVISION.txt'],
                               held=dict(name='REVISION.txt', sha256='old', access='read', share='read'),
                               revisionAfter='old')
        rows['uninstall'].update(after={}, files={})
        def verify_rows():
            for name, row in rows.items():
                (self.root/(name+'.json')).write_text(json.dumps(row))
            verify.verify_stages(self.root, builds, dict(msiBuildInputs={}), api)
        verify_rows()
        api['verify_installed_check'].assert_called_once_with(dict(rows['resume'], stage='upgrade'), builds['new'], {})
        for stage, edit in [('upgrade', dict(held={})), ('upgrade', dict(exitCode=0)),
                            ('resume', dict(boot=100)), ('resume', dict(pending=['REVISION.txt'])),
                            ('resume', dict(files=builds['old']['files'])), ('resume', dict(systemUcrtSha256='b'*64)),
                            ('uninstall', dict(after=rows['resume']['after']))]:
            with self.subTest(stage=stage, change=edit), patch.dict(rows[stage], edit), self.assertRaises(AssertionError):
                verify_rows()
        (self.root/'upgrade.log').write_bytes(b'changed')
        with self.assertRaises(AssertionError):
            verify_rows()


class AccountTest(unittest.TestCase):
    def setUp(self):
        self.configure(system.OLD, system.NEW)

    def configure(self, old, new):
        self.images = {key: {name: key+'-'+name for name in user.EXES} for key in ('old', 'new')}
        self.inputs = dict(revision=new, trial='prototype-msi', msiReboot=True, msiSystemUcrt=True,
                           msiBuildInputs={'candidate_msi_pair.py': 'fixture'}, candidateImages=self.images,
                           files={'app/'+n: self.images['new'][n] for n in user.EXES[1:]})
        self.before = self.report(False, old)
        self.after = self.report(True, new)
        for which, stage, revision in [('old', 'install', old), ('new', 'upgrade', new)]:
            version, digest = system.INSTALLERS[revision]
            self.inputs['msiBuildInputs'][which+'.msi'] = digest
            self.before['stages'][stage].update(msiSha256=digest, after={which:dict(version=version)})
        self.after.update(before=self.before, priorToLaunch=copy.deepcopy(self.before['history']))

    def report(self, resume, revision):
        count, key = (2, 'new') if resume else (1, 'old')
        root = PureWindowsPath(r'C:\Program Files\Immich Folder Watch Rust Prototype')
        profile = r'C:\Users\ifw-ui\AppData\Local\immich-folder-watch-prototype'
        entry = dict(productCode=key, path='fixture.lnk', target=str(root/user.EXES[0]))
        generation = dict(entry=entry, productCode=key, images=self.images[key],
                          revision=revision)
        identity = dict(editor=str(root/user.EXES[1]), worker=str(root/user.EXES[2]), editorPid=20,
                        workerPid=21, session=1, profile=profile)
        label = f'0 uploaded  ·  0 downloaded  ·  {count-1} unchanged  ·  0 pending  ·  0 failed'
        ui = dict(**identity, quit=dict(**identity, quit=True, clockLabel=str(count)),
                  inventory=label, overview=label, scanHeading='Last scan')
        originals = {name: [i+10, hashlib.sha256(user.PHOTOS[i]).hexdigest()]
                     for i, name in enumerate(user.NAMES[:count])}
        history = dict(originals=originals, databaseId=10, configSha256='b'*64, clocks=[str(count)],
                       rows=[[i+1, name, f'msi-photo-{i+1}', 0, 0, i] for i, name in enumerate(originals)])
        stages = ('resume', 'uninstall') if resume else ('install', 'upgrade')
        return dict(phase='after' if resume else 'before', userSid='fixture', explorerPid=11, session=1,
                    standardUser=True, architecture='AMD64', msiReboot=True, sourceRevision=self.inputs['revision'],
                    sha256={n: self.images['new'][n] for n in user.EXES[1:]}, peerPort=49000, profile=profile,
                    stages={name: step(name, count*100) for name in stages}, generation=generation, ui=ui,
                    shortcut=entry['path'], history=history, afterTransaction=copy.deepcopy(history),
                    uploads=[originals[user.NAMES[count-1]][1]], restartRequired=not resume)

    def test_rust_pair_requires_matching_media_and_distinct_boots(self):
        self.configure(system.NEW, system.RUST_2930)
        user.verify_before(self.inputs, desktop(100), self.before)
        user.verify(self.inputs, desktop(200), self.after)
        for side, stage in [('old', 'install'), ('new', 'upgrade')]:
            with patch.dict(self.inputs['msiBuildInputs'], {side+'.msi': 'a'*64}), self.assertRaises(AssertionError):
                user.verify_before(self.inputs, desktop(100), self.before)
            row = self.before['stages'][stage]
            with patch.dict(row, msiSha256='a'*64), self.assertRaises(AssertionError):
                user.verify_before(self.inputs, desktop(100), self.before)
            with patch.dict(row['after'][side], version='0.2.2858'), self.assertRaises(AssertionError):
                user.verify_before(self.inputs, desktop(100), self.before)
        with patch.dict(self.before['generation'], revision=system.OLD), self.assertRaises(AssertionError):
            user.verify_before(self.inputs, desktop(100), self.before)
        with self.assertRaises(AssertionError):
            user.verify(self.inputs, desktop(100), self.after)

    def test_same_profile_and_new_transfer(self):
        user.verify_before(self.inputs, desktop(100), self.before)
        user.verify(self.inputs, desktop(200), self.after)
        for change in (dict(peerPort=49001), dict(userSid='other'), dict(priorToLaunch={}),
                       dict(uploads=self.before['uploads']), dict(afterTransaction=self.before['history'])):
            with self.subTest(change=change), self.assertRaises(AssertionError):
                user.verify(self.inputs, desktop(200), {**self.after, **change})
        self.before['stages']['upgrade']['exitCode'] = 0
        with self.assertRaises(AssertionError):
            user.verify_before(self.inputs, desktop(100), self.before)

    def test_no_missing_or_changed_history(self):
        for key, changed in [('databaseId', 99), ('configSha256', 'e'*64), ('clocks', ['1'])]:
            result = copy.deepcopy(self.after)
            for record in ('history', 'afterTransaction'):
                result[record][key] = changed
            result['ui']['quit']['clockLabel'] = result['history']['clocks'][0]
            with self.subTest(key=key), self.assertRaises(AssertionError):
                user.verify(self.inputs, desktop(200), result)


if __name__ == '__main__':
    unittest.main()
