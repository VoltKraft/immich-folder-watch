"""Install a fresh Desktop Experience guest and collect an ordinary editor trial."""
import argparse
import base64
import hashlib
from contextlib import contextmanager, ExitStack, nullcontext
import importlib.util
import json
import os
from pathlib import Path
import re
import resource
import runpy
import secrets
import select
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
from xml.etree import ElementTree as ET
import zipfile

HERE = Path(__file__).resolve().parent
CORE = HERE.parent / 'core-worker'
SPEC = importlib.util.spec_from_file_location('ifw_core_install', CORE / 'install.py')
bootstrap = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(bootstrap)
GIB = 1024**3
MIB = 1024**2
DEFAULT_GUEST_RAM_MIB = 2048
RDP_ADAPTER_MAC = '52:54:00:49:46:57'
PINNED_OBSERVERS = ('clock-notifications', 'album-names', 'device-recovery', 'no-tray', 'ntfs-unchanged', 'pipe-loss', 'session-end', 'folder-scope', 'watch-exit')
PRODUCT_UI = ('screen-reader', 'product-ime', 'product-display', *PINNED_OBSERVERS)
IME_CAB = 'Microsoft-Windows-LanguageFeatures-Basic-ja-jp-Package~31bf3856ad364e35~amd64~~.cab'
IME_BYTES = 60_590_466
IME_DIGEST = '1e2f24108e78da689d1a7607110e9c5bd564ec35119ba5e5b754cb8e059a385a'
CONTROL_REVISIONS = {
    'log-target-control': '1e88621dbe4f34af4f66a3edf59ae85e4b6780aa',
    'first-start-control': '86e55443788f9db9f22a7eab0224ec77ef5473d1',
    'batch-control': '0b2bb7c9b9b0b5d41f345404403f5b6263c890dd',
    'album-control': '5b4bdbea2eba616ace125510d5477f28bc962ae0',
    'sync-inventory-control': '87319f0b31b6a504159f70854afac76ddefab77a',
    'membership-control': '76d04ef1693c2d71f905807ea6b5e30d3d7b16e5',
    'membership-interruption': '5ec834d7e8f1f9ae0b475ba57681cc2817f0cfd0',
    'rollback-control': '7de7cdf2de4c8b24bd7d3659f12b9b9587d4d912',
    'connection-control': 'b6435a0138a9371bd7752c680d410e3988801e4c',
    'hot-journal-control': '05fbacc00f4cf1cb6e99da908c2449daf438d78a',
    'space-worker': '1b217e4d9fe3ad6c8b35c80febf2676f7561a9e6',
}
CONTROL_PACKAGES = {
    'log-target-control': 'c0ed58806a05c6f39f3ff557e1f9465ae2c9a86ee57fb9974996355f02f062c8',
    'first-start-control': '9dcd097f7e9a131b0decf57a6febf90c73f2edae2d40e59343c0b4d5e5ca9bf6',
    'batch-control': '6674e1aeb3bbb87512ea862750dfe7ab02fae6e700f95bb89f56c0b119d225ed',
    'sync-inventory-control': '6afed69d6c71c885843b147c6865dbf39db16191d025be7284799b9b6fa7b984',
    'membership-control': '157bbbfbe92f2c58680c0737a8e5c53a560461231a1718b7d057fbaa582bb05c',
    'membership-interruption': 'e3dccd13439462057c86e1777785465381d9767bcb086aa6fd6d0cc8c5ad2dbb',
    'rollback-control': '379cb72c2eb2c02ce5460829da147c6804cedabe81e315a9f7119c8713f6ba22',
    'connection-control': 'e19e4c7bfc249818adab2889b655cce30cf57046be82a646430c6a060f5eadfb',
    'hot-journal-control': '6fcab29796c893f8f3d7e1e8b5c3b0eb338856d48c2a6aa54f232f091c825143',
    'space-worker': '7dd893cd7f9b208249461f2bbd92155f3b962df9bd4d28e3371ecb37ee3dc26e',
}
TMP = Path('/tmp')
QA = HERE.parents[1] / 'prototype'
PACKAGE_FILES = ('immich-folder-watch.exe', 'immich-folder-watch-worker.exe', 'REVISION.txt')
UI_FILES = ('windows_editor.py', 'worker_flow.py', 'shipping-handover/windows/connection_history_ui.py',
            'shipping-handover/windows/connection_history_ui.ps1')
IMMICH_FILES = ('windows_editor.py', 'windows_guest.py', 'shipping-handover/windows/real_immich_guest.py',
                'shipping-handover/windows/real_immich.ps1', 'shipping-handover/windows/launch_controls.ps1',
                'shipping-handover/windows/first_immich_controls.ps1')
REPO = QA.parents[2]
MSI_SHA = '419938c3fec0c113bf0f33dbf1a9bd4a6748df1e7930acb20fec5fc3f265a187'
PWSH_SHA = '7c74e03b20a75b59715847439d046a6214b1863ee79b187872980f139bb4a05f'

GUIDED_STAGES = {
    'guided-handover': ('install', 'remove', 'reinstall'),
    'guided-return': ('install', 'remove', 'reinstall'),
    'guided-repeat': ('install', 'remove', 'reinstall', 'remove-again'),
}
SHIPPING_STAGES = {**GUIDED_STAGES, 'product-budget': ('install',)}
DEFERRED_OBSERVERS = (*GUIDED_STAGES, 'build-language', 'three-folders', 'real-immich-https', 'real-immich-video', 'offline-connection', 'prototype-msi', 'installed-cutover')
FIRST_LAUNCH = ('real-immich', 'real-immich-https', 'paired-desktops')
PAIRED_PHOTOS = ('sample.png', 'local-mirror.png', 'nested-local.png')


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2) + '\n')


def answer(seed, compact, standard=None):
    ns = 'urn:schemas-microsoft-com:unattend'
    wcm = 'http://schemas.microsoft.com/WMIConfig/2002/State'
    ET.register_namespace('', ns)
    ET.register_namespace('wcm', wcm)
    def tag(name):
        return f'{{{ns}}}{name}'
    admin = secrets.token_urlsafe(27) + 'aA1!'
    standard = standard or (secrets.token_urlsafe(27) + 'aA1!')
    xml = ET.fromstring((CORE / 'unattend.xml').read_text().replace('@GENERATED@', admin))
    for node in xml.iter():
        if node.text:
            node.text = node.text.replace('IFW-CORE-QA', 'IFW-DESKTOP-QA').replace('IFWCore', 'IFWDesktop').replace('IFWCORESEED', 'IFWGUISEED')
    image = xml.find('.//' + tag('ImageInstall'))
    assert image.find('.//' + tag('Key')).text == '/IMAGE/INDEX'
    assert image.find('.//' + tag('Compact')).text == 'true'
    image.find('.//' + tag('Compact')).text = 'true' if compact else 'false'
    image.find('.//' + tag('Value')).text = '2'
    accounts = xml.find('.//' + tag('UserAccounts'))
    account = ET.SubElement(ET.SubElement(accounts, tag('LocalAccounts')), tag('LocalAccount'), {f'{{{wcm}}}action': 'add'})
    password = ET.SubElement(account, tag('Password'))
    ET.SubElement(password, tag('Value')).text = standard
    ET.SubElement(password, tag('PlainText')).text = 'true'
    ET.SubElement(account, tag('Group')).text = 'Users'
    ET.SubElement(account, tag('Name')).text = 'ifw-ui'
    ET.ElementTree(xml).write(seed / 'Autounattend.xml', encoding='utf-8', xml_declaration=True)
    (seed / 'logon.txt').write_text(standard, encoding='ascii')


def observer_files(job, trial, output, *, contrast=False, compare_albums=False, compare_inventory=False, compare_membership=False,
                   compare_rollback=False, compare_hot=False, compare_batch=False, first_start=False, runtime_control=False, portable_update=False,
                   check_login_connection=False, check_tray_restart=False, check_build_language=False, check_realtime_history=False, log_target=False, service_inputs=(), service_profile_guards=False, check_login_peer=False, check_upload_new_replacement=False, check_encoded_inventory=False,
                   check_cleanup_permissions=False, checkpoint_return=False):
    files = {}
    if trial == 'product-budget':
        return runpy.run_path(str(HERE/'product_budget/observer.py'))['stage'](job)
    if trial == 'folder-scope':
        return product_observer(trial)['stage'](job, output)
    if trial in PRODUCT_UI:
        files = product_observer(trial)['stage'](job)
        if trial == 'product-ime':
            add_ime_cab(job, files, REPO/'artifacts/rust/windows-ime/offline-ja')
        return files
    if trial in ('ntfs-unlink', 'smb-loopback'):
        return files  # Staged with the selected workspace harnesses.
    if trial == 'upload-new-in-place':
        job.mkdir(exist_ok=True)
        helper = job/'upload_new_in_place.py'
        shutil.copyfile(HERE/helper.name, helper)
        return {helper.name: bootstrap.digest(helper)}
    if trial == 'build-language':
        return runpy.run_path(str(HERE/'three_folder_disc.py'))['language_observer'](QA, job, pending_scan=True)
    if trial == 'installed-cutover':
        return runpy.run_path(str(HERE/'cutover_disc.py'))['observers'](job)
    if trial == 'prototype-msi':
        names = {name: HERE/name for name in ('prototype_msi_user.py', 'prototype_msi_user.ps1',
                                              'prototype_msi_events.py', 'prototype_msi_event_read.ps1')}
        if 'prototype_msi_reboot.py' in service_inputs:
            for name in ('prototype_msi_reboot_user.py', 'msi_resume_console.ps1'):
                names[name] = HERE/name
        if 'legacy-service.msi' in service_inputs:
            for name in ('service_migration.py', 'service_migration.ps1'):
                names[name] = HERE/name
        if 'service-portable.json' in service_inputs:
            names['service_migration_portable.py'] = HERE/'service_migration_portable.py'
        if 'service-successor.json' in service_inputs or 'service-portable.json' in service_inputs:
            for name in ('service_migration_candidate.py', 'service_migration_desktop.py',
                         'service_migration_desktop.ps1', 'service_migration_transfer.py'):
                names[name] = HERE/name
            names.update({'real_immich_guest.py': QA/'shipping-handover/windows/real_immich_guest.py',
                          'windows_guest.py': QA/'windows_guest.py', 'upload_new_stop.py': QA/'upload_new_stop.py',
                          'sample.png': output/'sample.png'})
        if check_upload_new_replacement:
            names['ntfs_upload_new.py'] = HERE/'ntfs_upload_new.py'
            for name in ('upload_new_replacement.py', 'upload_queue_order.py', 'overlapping_uploads.py'):
                names[name] = QA/name
        if service_profile_guards:
            for name in ('service_migration_first_start.py', 'service_migration_first_start.ps1',
                         'service_migration_repeat.py'):
                names[name] = HERE/name
        if 'service-connected.json' in service_inputs:
            tls = job.parent/'service-tls'
            names.update({n:tls/n for n in ('qa-root.der','qa-server.pem','qa-server.key','service-connected.json','service_migration_connected.py')})
            names['https_first.py'] = QA/'shipping-handover/windows/https_first.py'
            for name in ('qa-root.der','service-connected.json','service_migration_connected.py','sample.png'):
                if bootstrap.digest(names[name]) != service_inputs[name]:
                    raise RuntimeError(f'The protected and user inputs disagree for {name}.')
        names['worker_flow.py'] = QA/'worker_flow.py'
        names['launch_controls.ps1'] = QA/'shipping-handover/windows/launch_controls.ps1'
        for name, src in names.items():
            dest = job/name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dest)
            files[name] = bootstrap.digest(dest)
        return files
    if trial == 'offline-connection':
        names = ('worker_flow.py', 'windows_editor.py', 'upload_new_stop.py', 'offline_connection_check.py',
                 'shipping-handover/windows/launch_controls.ps1')
        for name in names:
            target = job/'tools/rust-qa/prototype'/name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(QA/name, target)
            files[target.relative_to(job).as_posix()] = bootstrap.digest(target)
        for suffix in ('py','ps1'):
            name = 'offline_connection_ui.' + suffix
            shutil.copyfile(HERE/name, job/name)
            files[name] = bootstrap.digest(job/name)
        return files
    if trial in ('offline-membership','membership-interruption'):
        names = ('cold_album_membership.py', 'album_unassign.py', 'overlap_delete.py', 'sync_flow.py',
                 'upload_new_stop.py', 'worker_flow.py')
        if trial == 'membership-interruption':
            names += ('offline_membership_interruption.py',)
            local = ('membership_interruption.py',)
        else:
            names += ('large_album_unassign.py', 'large_folder_deletion.py', 'large_folder_moves.py',
                      'windows_editor.py', 'windows_guest.py', 'shipping-handover/windows/launch_controls.ps1',
                      'shipping-handover/windows/missing_album.ps1')
            local = ('offline_membership.py', 'offline_membership_ui.py')
        folder = job/'tools/rust-qa/prototype'
        folder.mkdir(parents=True, exist_ok=True)
        for name in names:
            target = folder/name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(QA/name, target)
            files[target.relative_to(job).as_posix()] = bootstrap.digest(target)
        for name in local:
            shutil.copyfile(HERE/name, job/name)
            files[name] = bootstrap.digest(job/name)
        return files
    if trial == 'desktop-consumer':
        names = ('desktop-consumer/windows_trial.py', 'desktop-consumer/windows_trial.ps1',
                 'prototype/windows_tray.py', 'prototype/windows_guest.py', 'prototype/windows_editor.py',
                 'prototype/checkpoint_acl.py',
                 'prototype/shipping-handover/windows/launch_controls.ps1')
        for name in names:
            relative = Path('tools/rust-qa') / name
            destination = job / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(REPO / relative, destination)
            files[relative.as_posix()] = bootstrap.digest(destination)
        return files
    if trial in ('real-immich-https','real-immich-video'):
        return runpy.run_path(str(HERE/'https_disc.py'))['assemble'](QA, job, output, IMMICH_FILES,
                                                                     video=trial == 'real-immich-video')
    if trial == 'three-folders':
        files.update(runpy.run_path(str(HERE/'three_folder_disc.py'))['assemble'](QA, job, output, runtime_control, portable_update, check_build_language, check_login_peer, check_encoded_inventory))
        if portable_update:
            files.update(observer_files(job, 'desktop-consumer', output))
        if check_realtime_history:
            for name in ('realtime_history_pair.py', 'realtime_history_worker.py', 'connection_status.py'):
                relative = Path('tools/rust-qa/prototype')/name
                target = job/relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(QA/name, target)
                files[relative.as_posix()] = bootstrap.digest(target)
        if check_tray_restart:
            files.update(observer_files(job, 'tray-restart', output))
        if check_login_connection:
            files.update(observer_files(job, 'connection-details', output))
        if log_target:
            files.update(observer_files(job, 'log-target', output))
        if check_cleanup_permissions:
            files.update(observer_files(job, 'cleanup-permissions', output))
        return files
    if trial in GUIDED_STAGES:
        names = json.loads((HERE / 'guided-observer.json').read_bytes())
        if contrast:
            if trial != 'guided-handover':
                raise ValueError('Contrast requires the first guided handover.')
            files.update(runpy.run_path(str(HERE/'guided_contrast.py'))['stage'](job, QA))
        if compare_membership:
            if trial != 'guided-handover':
                raise ValueError('The interrupted membership comparison requires the first guided handover.')
            files.update(observer_files(job, 'membership-interruption', output))
            shutil.copyfile(HERE/'guided_with_membership.py', job/'guided_with_membership.py')
            files['guided_with_membership.py'] = bootstrap.digest(job/'guided_with_membership.py')
        if first_start:
            names.extend('tools/rust-qa/prototype/' + name for name in
                         ('first_profile_start.py', 'shipping-handover/windows/first_profile.py',
                          'shipping-handover/windows/first_profile.ps1'))
            job.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(HERE/'hot_space.py', job/'hot_space.py')
            files['hot_space.py'] = bootstrap.digest(job/'hot_space.py')
        if compare_batch:
            names.extend('tools/rust-qa/prototype/' + name for name in
                         ('upload_batch_interval.py', 'upload_queue_order.py', 'overlapping_uploads.py'))
            names.extend('tools/rust-qa/prototype/shipping-handover/windows/' + name for name in
                         ('upload_batch.py', 'upload_order.py', 'upload_order.ps1', 'remote_time.py'))
        if compare_rollback:
            names.append('tools/rust-qa/prototype/rollback_recovery.py')
        if compare_hot:
            names.extend('tools/rust-qa/prototype/' + name for name in
                         ('hot_journal_recovery.py', 'rollback_recovery.py', 'sync_flow.py'))
            job.mkdir(parents=True, exist_ok=True)
            for name in ('hot_handover.py', 'hot_space.py'):
                shutil.copyfile(HERE/name, job/name)
                files[name] = bootstrap.digest(job/name)
        if trial == 'guided-repeat':
            names.append('tools/rust-qa/prototype/shipping-handover/successor_reservation.py')
            names.extend('tools/rust-qa/prototype/shipping-handover/windows/repeat_import.' + ext
                         for ext in ('py', 'ps1'))
            names.append('tools/rust-qa/prototype/shipping-handover/windows/retired_login.ps1')
        if trial == 'guided-return':
            names.append('tools/rust-qa/prototype/checkpoint_acl.py')
            names.extend('tools/rust-qa/prototype/shipping-handover/windows/return_copy.' + ext
                         for ext in ('py', 'ps1'))
            if checkpoint_return:
                controlled = runpy.run_path(str(QA/'shipping-handover/windows/guided_checkpoint.py'))
                controlled['stage'](job, names, files)
        if compare_albums or compare_inventory:
            job.mkdir(parents=True, exist_ok=True)
            observers = ('large_sync_inventory.py', 'upload_new_stop.py') if compare_inventory else (
                'large_album_directories.py', 'download_order.py')
            names.extend('tools/rust-qa/prototype/' + name for name in (*observers, 'sync_flow.py'))
            shutil.copyfile(HERE/'guided_with_albums.py', job/'guided_with_albums.py')
            files['guided_with_albums.py'] = bootstrap.digest(job/'guided_with_albums.py')
        for name in names:
            path = Path(name)
            source = (REPO / path).resolve(strict=True)
            if (path.is_absolute() or '..' in path.parts or not source.is_relative_to(REPO)
                    or not (source.suffix in ('.py','.ps1') and source.is_relative_to(QA)
                            or name in ('tools/rust-qa/windows-msi-interop/reverse/quit-source.ps1',
                                        'packaging/windows/Test-InstalledUpgrade.ps1'))):
                raise ValueError(f'Unexpected guided observer member {name}')
            dest = job/path
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(source,dest)
            files[name] = bootstrap.digest(dest)
        return files
    sources = IMMICH_FILES if trial in ('real-immich', 'album-selection', 'paired-desktops') else UI_FILES
    if trial == 'paired-desktops':
        sources = (*sources, 'shipping-handover/windows/real_immich_pair.ps1')
    if trial == 'album-selection':
        sources = (*sources, 'shipping-handover/windows/album_selection.py',
                   'shipping-handover/windows/album_selection.ps1')
    if trial == 'log-target':
        sources = ('worker_flow.py', 'windows_editor.py', 'shipping-handover/windows/launch_controls.ps1',
                   'shipping-handover/windows/settings_controls.ps1', 'shipping-handover/windows/log_target.py',
                   'shipping-handover/windows/log_target.ps1')
    if trial == 'cleanup-permissions':
        sources = ('worker_flow.py', 'windows_editor.py', 'windows_guest.py', 'windows_live_apply.py',
                   'shipping-handover/windows/launch_controls.ps1', 'shipping-handover/windows/permission_report.py',
                   'shipping-handover/windows/permission_report.ps1', 'shipping-handover/windows/changed_url.py')
    if trial == 'tray-restart':
        files.update(observer_files(job, 'desktop-consumer', output))
        sources = ('worker_flow.py', 'shipping-handover/windows/tray_restart.py',
                   'shipping-handover/windows/tray_restart.ps1')
    if trial == 'connection-details':
        sources = (*sources, 'connection_details.py', 'shipping-handover/windows/connection_details_ui.ps1')
    for source in sources:
        name = 'tools/rust-qa/prototype/' + source
        destination = job / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(QA / source, destination)
        files[name] = bootstrap.digest(destination)
    if trial in ('real-immich', 'album-selection', 'paired-desktops'):
        for name in PAIRED_PHOTOS if trial == 'paired-desktops' else ('sample.png',):
            shutil.copyfile(output / name, job / name)
            files[name] = bootstrap.digest(job / name)
    return files


def product_observer(trial):
    if trial not in PRODUCT_UI:
        raise ValueError('Unknown product observer')
    folder = HERE if trial in ('product-display', *PINNED_OBSERVERS) else QA/'shipping-handover/windows'
    return runpy.run_path(str(folder/(trial.replace('-', '_')+'.py')))


def add_ime_cab(job, files, root):
    name = 'LanguagesAndOptionalFeatures/' + IME_CAB
    source = root/name
    if (source.is_symlink() or not source.is_file() or source.stat().st_size != IME_BYTES
            or bootstrap.digest(source) != IME_DIGEST):
        raise ValueError('Expected the verified Server 2025 x64 Japanese Basic Typing input.')
    dest = job/name
    dest.parent.mkdir()
    with source.open('rb') as src, dest.open('xb') as out:
        shutil.copyfileobj(src, out)
    if bootstrap.digest(dest) != IME_DIGEST:
        raise ValueError('Japanese Basic Typing input changed while staging.')
    files[name] = IME_DIGEST


def make_dvd(path, label, directory):
    subprocess.run(['xorriso', '-as', 'mkisofs', '-quiet', '-J', '-joliet-long', '-R', '-V', label,
                    '-o', path, directory], check=True)


def manifest(inputs, files):
    return dict(mode=inputs['trial'], sourceRevision=inputs['revision'],
                packageSha256=inputs['packageSha256'],
                packageExecutables={n: inputs['files']['app/' + n] for n in PACKAGE_FILES if n.endswith('.exe')},
                files=files, **{key: inputs[key] for key in
                                ('checkpointReturn','contrast','portableUpdate','runtimeControl','msiSystemUcrt','msiClean','msiReboot','msiRebootSessionSha256','firstStartControl','batchControl','clockControl','albumControl','syncInventoryControl','membershipControl','rollbackControl','connectionControl','hotJournalControl','logTargetControl',
                                 'photoSha256','consumerSha256','installedProfile','rustCutover','serviceProfileGuards','serviceRdpGuard','wpfRdpGuard','checkUploadNewReplacement','ntfsInputs','unlinkWorkspace','smbWorkspace','etwControllerSha256','folderSessionSha256','watchExitSessionSha256') if key in inputs})


def read_worker_control(selection, package, receipt_file):
    receipt = json.loads(receipt_file.read_bytes())
    revision = CONTROL_REVISIONS[selection]
    if (receipt['revision'] != revision or bootstrap.digest(package) != receipt['packageSha256']
            or receipt['packageSha256'] != receipt['repeatSha256']
            or selection in CONTROL_PACKAGES and receipt['packageSha256'] != CONTROL_PACKAGES[selection]):
        raise ValueError(f'{selection} requires the original double-built {revision[:7]} Windows package.')
    worker = 'immich-folder-watch-worker.exe'
    with zipfile.ZipFile(package) as archive:
        members = {name: archive.read('immich-folder-watch-windows-x64/' + name)
                   for name in (worker, 'REVISION.txt')}
    for name, data in members.items():
        if hashlib.sha256(data).hexdigest() != receipt['entries'][name]:
            raise ValueError(f'Unexpected member in {selection}: {name}')
    if members['REVISION.txt'].decode('ascii').strip() != revision:
        raise ValueError(f'Unexpected commit marker in {selection}.')
    return receipt, members


def add_worker_control(job, dirname, package, receipt_file, files, *, version=None):
    receipt, members = read_worker_control(version or dirname, package, receipt_file)
    old = job/dirname
    old.mkdir()
    for name, data in members.items():
        (old/name).write_bytes(data)
        sha = bootstrap.digest(old/name)
        if sha != receipt['entries'][name]:
            raise ValueError(f'Unexpected staged member in {dirname}: {name}')
        files[dirname + '/' + name] = sha
    return dict(revision=receipt['revision'], packageSha256=receipt['packageSha256'],
                workerSha256=files[dirname + '/immich-folder-watch-worker.exe'])


def add_rollback_control(job, control, files):
    package, receipt, captured = control
    result = add_worker_control(job, 'rollback-control', package, receipt, files)
    evidence = captured/'evidence.json'
    if bootstrap.digest(evidence) != '5fc0bafec3159faf664d4f3c0916eff6cc1f390562d9b8d3495572acf016e62e':
        raise ValueError('Expected the original record of the 7de7cdf Windows commit interruption.')
    record = json.loads(evidence.read_bytes())
    family = {'sync-state.db', 'sync-state.db-journal'}
    if record['sourceRevision'] != result['revision'] or set(record['files']) != family:
        raise ValueError('The retained family does not match the previous Windows worker.')
    checksums = {name: record['files'][name]['sha256'] for name in family}
    checksums['evidence.json'] = bootstrap.digest(evidence)
    destination = job/'rollback-control'/'family'
    destination.mkdir()
    for name, checksum in checksums.items():
        target = destination/name
        shutil.copyfile(captured/name, target)
        if bootstrap.digest(target) != checksum:
            raise ValueError(f'The retained Windows capture changed: {name}')
        files[target.relative_to(job).as_posix()] = checksum
    return dict(result, files=checksums)


def add_hot_control(job, control, files):
    package, receipt, captured = control
    result = add_worker_control(job, 'hot-journal-control', package, receipt, files)
    evidence = captured / 'verified.json'
    helper = runpy.run_path(str(HERE/'hot_handover.py'))
    if bootstrap.digest(evidence) != helper['CAPTURE_RECEIPT']:
        raise ValueError('Expected the verified ea8b464 interruption record.')
    cases = json.loads(evidence.read_bytes())['cases']
    if set(cases) != helper['CASES']:
        raise ValueError('Unexpected interruption cases.')
    expected = {'verified.json': helper['CAPTURE_RECEIPT']}
    for name, case in cases.items():
        expected[name + '/interrupted/state.db'] = case['modifiedMain']
        expected[name + '/interrupted/state.db-journal'] = case['hotJournal']
    for name, checksum in expected.items():
        target = job / 'hot-journal-control/captures' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(captured/name, target)
        if bootstrap.digest(target) != checksum:
            raise ValueError(f'The archived SQLite input changed: {name}')
        files[target.relative_to(job).as_posix()] = checksum
    return dict(result, captures=expected)


def standard_seed(seed, python):
    shutil.copyfile(python, seed / 'python.zip')
    for script in ('provision.ps1', 'session.ps1', 'clear-logon.ps1'):
        shutil.copyfile(HERE / script, seed / script)
    shutil.copyfile(CORE / 'finish.ps1', seed / 'finish.ps1')


# ac066754 switched both Windows Notebook jobs to LLVM, later than the
# application itself. Freeze the pre-switch selections at 9d5307ff so new
# package pins never enable MSVC in a Git-free observer.
MSVC_NOTEBOOK_PAIRS = '''
    STOP_FIX PREVIOUS_MSVC FIRST_MINGW RUNTIME_CREDITS DIVISION TEXT REVISION STOP_CONTROL
    DIRECTORY_RECHECK SESSION_MONITOR DISCONNECT PREVIOUS LOCAL_RECOVERY QUEUED_EDIT COMMIT_EDIT
    MAPPING_EDIT INCOMPLETE_EDIT BATCH_EDIT PARENT_EDIT CLOSE_EDIT FLUSH_EDIT NTFS_EDIT WAL_EDIT
    SEPARATION_EDIT HANDOFF_EDIT PUBLICATION_EDIT
'''.split()
# Earlier downloads without a candidate_pair entry. These keys only select
# the manifest. The entry must name the complete product revision.
MSVC_NOTEBOOK_ARCHIVES = frozenset('''
    00ef48f4 01d41985 08551812 0b717dbc 0bbaf0d7 0c18cca7 0ef64328 11ed12c4 1782c07f 182d21a4 25221fec
    2d37d918 2ecb1c08 37a79e77 3c272064 448d53b9 473eca1e 47f0cd28 485cd259 49418a6f 49860d2b 567c8472
    586c6c36 58d54666 5f8f3644 600e58ab 635d0c64 63f54660 659dcc94 6d89e7d4 6fb3f711 77569b9f 78c47669
    7fb475ba 83b43f00 89770be3 8eb2be54 9153d990 9334ec76 982ec3a9 98a2b39f 9bd98eb0 9c2f5565 a531bdfd
    a83ecf87 a98ebe9e b38fec32 b97c7ae0 bb98cf11 bfeb00c3 c4612411 d1ef8a39 dab7a4d5 db0ade09 de3531ce
    df8cb56f e1b3b728 e9d077f7 eb9e9adb ebfbe9f5 edbe2024 f20c4f99 f69ded14 f6ca516c f6f4ace6 fea47882
'''.split())
# Excluded controls have neither a complete download set nor a desktop pin.
MSVC_NOTEBOOK_CONTROLS = frozenset({
    '2017a1aff3f0e925b262652c9d3ffa4b0f95442e',
    '2f93e483111c521247fe0cb51c6a663974deef40',
    '9ada748036edc4e6d6feb8ef838fb05e4ac2767f',
})


def historical_notebook(pin):
    revision = pin['revision']
    if revision in MSVC_NOTEBOOK_CONTROLS:
        return True
    pairs = runpy.run_path(str(HERE/'candidate_pair.py'))
    if revision in {pairs[key] for key in MSVC_NOTEBOOK_PAIRS}:
        return pairs['PACKAGES'][revision][0] == pin['packageSha256']
    if revision[:8] not in MSVC_NOTEBOOK_ARCHIVES or not re.fullmatch('[a-f0-9]{40}', revision):
        return False
    name = 'archives' if revision.startswith('182d21a4') else revision[:8]
    manifest = HERE.parents[3]/'docs/rust'/f'candidate-{name}.sha256'
    entry = f'desktop-consumer-windows-x64-{revision}.zip'
    return any(re.fullmatch('[a-f0-9]{64}  ' + re.escape(entry), line)
               for line in manifest.read_text(encoding='ascii').splitlines())


def check_consumer(compiler, pin, image):
    """Keep the original MSVC receipt separate from the paired, replayed LLVM build."""
    digest = bootstrap.digest(image)
    graph = compiler['dependencies']
    if (compiler['revision'] != pin['revision'] or graph['root'] != 'job-notebook'
            or compiler['executableSha256'] != digest):
        raise ValueError('Different Job Notebook compiler receipt.')
    target = compiler['target']
    if (target == 'x86_64-pc-windows-msvc' and historical_notebook(pin)
            and graph.get('target', target) == target
            and compiler.get('compilerUnits', {}).get('target', target) == target
            and 'gnullvm' not in compiler and 'format' not in compiler):
        return
    if target != 'x86_64-pc-windows-gnullvm' or compiler.get('format') != 'ifw-notebook-gnullvm-v1':
        raise ValueError('Unexpected Job Notebook compiler target.')
    llvm = runpy.run_path(str(QA/'gnullvm.py'))
    link = compiler['gnullvm']
    units = compiler['compilerUnits']
    if (compiler['packageSha256'] != pin['packageSha256'] or compiler['files']['job-notebook.exe'] != digest
            or graph['target'] != target or units['target'] != target or units['binary'] != 'job-notebook.exe'
            or units['rootPackage'] != 'job-notebook v0.0.0' or compiler['registryReceiptSha256'] != llvm['GUI']
            or link['toolchainSha256'] != llvm['PINS']['llvm'] or link['linkerSha256'] != llvm['probe'].LLD
            or link['stdSha256'] != llvm['PINS']['std']['x86_64'] or link['replaySha256'] != digest
            or link['archiveEntriesChecked'] <= 0 or link['retained'] <= 0
            or link['imports'] != llvm['probe'].inspect_image(image, 0x8664, 'desktop')['imports']):
        raise ValueError('Different paired GNU LLVM Notebook build.')


def prepare(root, iso, python, package, receipt_file, mode, trial, output, msi=None, powershell=None, album_control=None,
            consumer_build=None, inventory_control=None, membership_control=None, rollback_control=None, connection_control=None,
            hot_control=None, space_control=None, batch_control=None, first_start_control=None, runtime_control=None, portable_update=None, console_login=None, prototype_msi=None, cutover=None, installed_profile=False, check_launch_aliases=False, minor_update=None, minor_guard_probe=False, minor_guard_client=None, check_login_connection=False, minor_shortcut_starts=False, check_tray_restart=False, check_build_language=False, check_realtime_history=False, log_target_control=None, prototype_events=None, service_reference=None, service_successor=None, service_portable=None, connected_service=False, service_profile_guards=False, service_rdp_guard=False, check_login_peer=False, check_upload_new_replacement=False, ntfs_inputs=None, check_encoded_inventory=False, prototype_event_update=None, prototype_candidate=None,
            check_cleanup_permissions=False, unlink_workspace=None, smb_workspace=None, wpf_rdp_guard=False, contrast=False,
            snapshot_files=None, clock_control=None, system_ucrt=False, prototype_reboot=False, prototype_clean=False):
    if prototype_reboot or prototype_clean:
        if (trial != 'prototype-msi' or mode != 'encrypted-local'
                or not prototype_candidate or len(prototype_candidate) != 4
                or snapshot_files is not None or service_rdp_guard
                or connected_service or wpf_rdp_guard or service_reference or service_successor
                or service_portable or prototype_events or prototype_event_update or prototype_msi
                or runtime_control or portable_update or cutover or msi or system_ucrt
                or (prototype_clean and (prototype_reboot or console_login is not None))
                or (prototype_reboot and not console_login)):
            operation = 'clean install' if prototype_clean else 'restart'
            raise ValueError(f'The MSI {operation} requires a fresh, disconnected, encrypted x64 UCRT trial.')
    if system_ucrt and (trial != 'three-folders' or mode != 'encrypted-local' or runtime_control or portable_update
                        or snapshot_files is not None):
        raise ValueError('The system UCRT trial needs a fresh encrypted desktop and only the candidate package.')
    if contrast and (trial != 'guided-handover' or mode != 'encrypted-local' or wpf_rdp_guard or service_rdp_guard or connected_service):
        raise ValueError('Contrast requires an encrypted guided handover on the offline console.')
    if wpf_rdp_guard and (trial != 'guided-handover' or mode != 'encrypted-local' or service_rdp_guard or connected_service):
        raise ValueError('The WPF RDP guard requires its own encrypted guided handover.')
    if bool(smb_workspace) != (trial == 'smb-loopback') or (smb_workspace and (mode != 'encrypted-local' or service_rdp_guard or connected_service)):
        raise ValueError('SMB requires the isolated encrypted-local desktop without a network adapter.')
    if trial in (*PRODUCT_UI, 'paired-desktops') and (mode != 'encrypted-local' or service_rdp_guard or connected_service):
        raise ValueError('Use a standalone encrypted-local product desktop trial.')
    if trial == 'watch-exit' and (snapshot_files is not None or console_login):
        raise ValueError('Watch exit requires a fresh, disconnected, automatic test console.')
    if clock_control is not None and trial != 'clock-notifications':
        raise ValueError('The clock worker requires its own trial.')
    if trial == 'session-end' and snapshot_files is None:
        raise ValueError('Use the pre-login snapshot runner for a real console sign-out.')
    if bootstrap.digest(iso) != bootstrap.ISO_SHA or bootstrap.digest(python) != bootstrap.PYTHON_SHA:
        raise ValueError('The ISO or Python runtime differs from the verified input.')
    receipt = json.loads(receipt_file.read_bytes())
    if not (bootstrap.digest(package) == receipt['packageSha256'] == receipt['repeatSha256']):
        raise ValueError('The package differs from the repeated Windows x64 build.')
    if trial in PINNED_OBSERVERS:
        product_observer(trial)['check_package'](receipt['revision'], receipt['packageSha256'], receipt['entries'])
    seed = root / 'seed'
    seed.mkdir()
    if snapshot_files is None:
        answer(seed, mode == 'qcow2', console_login)
    elif mode != 'encrypted-local' or console_login:
        raise ValueError('Snapshot trials require the ordinary encrypted local console.')
    portable = runtime_control or portable_update
    if portable or system_ucrt:
        runtime = runpy.run_path(str(HERE/'runtime_disc.py'))
    if portable:
        runtime['stage_seed'](seed, portable[2])
    if cutover and len(cutover) == 3:
        if not installed_profile or minor_update or mode != 'encrypted-local':
            raise ValueError('The private Rust successor requires an isolated installed profile.')
        cutover_inputs = runpy.run_path(str(HERE/'cutover_disc.py'))['stage_rust'](
            root, seed, package, *cutover, msi)
    elif cutover:
        client, sdk, extension, redist = cutover
        runpy.run_path(str(HERE/'runtime_disc.py'))['stage_seed'](seed, redist)
        cutover_inputs = runpy.run_path(str(HERE/'cutover_disc.py'))['stage'](
            root, seed, package, client, sdk, extension, msi, installed_profile=installed_profile, minor_update=minor_update, minor_guard_probe=minor_guard_probe, minor_guard_client=minor_guard_client, minor_shortcut_starts=minor_shortcut_starts)
    if trial in ('real-immich', 'album-selection', 'paired-desktops') or service_successor or service_portable:
        png = runpy.run_path(str(QA / 'immich_server.py'))['png']
        for name in PAIRED_PHOTOS if trial == 'paired-desktops' else ('sample.png',):
            (output / name).write_bytes(png())
    if service_successor:
        old, sdk, extension, redist, pin = service_successor
        runpy.run_path(str(HERE/'runtime_disc.py'))['stage_seed'](seed, redist)
        msi_inputs = runpy.run_path(str(HERE/'service_migration_candidate.py'))['stage'](
            root, seed, package, receipt_file, old, sdk, extension, pin, connected_sample=output/'sample.png' if connected_service else None)
    if trial == 'product-ime':
        shutil.copyfile(HERE/'ime_servicing.ps1', seed/'ime_servicing.ps1')
        shutil.copyfile(QA/'shipping-handover/windows/product_ime_capability.ps1', seed/'product_ime_capability.ps1')
    if trial == 'product-display':
        shutil.copyfile(HERE/'product_display_peer.ps1', seed/'product_display_peer.ps1')
    if service_rdp_guard or wpf_rdp_guard or trial == 'product-display':
        shutil.copyfile(HERE/'service_rdp.ps1', seed/'service_rdp.ps1')
        binding = dict(revision=receipt['revision'], sha256=receipt['entries']['immich-folder-watch.exe'],
                       adapterMac=RDP_ADAPTER_MAC)
        if wpf_rdp_guard:
            for name in ('wpf_rdp.py', 'service_rdp_workers.py'):
                shutil.copyfile(HERE/name, seed/name)
            binding.update(workerSha256=receipt['entries']['immich-folder-watch-worker.exe'],
                           wpfRdpGuard={name: bootstrap.digest(seed/name)
                                        for name in ('wpf_rdp.py', 'service_rdp_workers.py', 'service_rdp.ps1')})
        write_json(seed/'service-rdp-package.json', binding)
    if service_portable:
        old, redist = service_portable
        runpy.run_path(str(HERE/'runtime_disc.py'))['stage_seed'](seed, redist)
        msi_inputs = runpy.run_path(str(HERE/'service_migration_portable.py'))['stage'](root,seed,old,package,receipt_file)
    if service_reference:
        msi_inputs = runpy.run_path(str(HERE/'service_migration.py'))['stage'](root, seed, *service_reference)
    if prototype_candidate:
        system_msi = len(prototype_candidate) == 4
        if not system_msi:
            runpy.run_path(str(HERE/'runtime_disc.py'))['stage_seed'](seed, prototype_candidate[4])
        options = {'clean': True} if prototype_clean else {'reboot': True} if prototype_reboot else {}
        msi_inputs = runpy.run_path(str(HERE/'prototype_msi_disc.py'))['stage_candidate'](
            root, seed, receipt, *prototype_candidate[:4], system_ucrt=system_msi, **options)
        if prototype_clean != ('prototype_msi_clean.py' in msi_inputs):
            raise ValueError('The protected MSI clean install observer does not match the trial.')
        if prototype_reboot != ('prototype_msi_reboot.py' in msi_inputs):
            raise ValueError('The protected MSI restart observer does not match the trial.')
        # Bind the desktop observation to the exact pair validated during staging.
        labels = runpy.run_path(str(HERE/'candidate_msi_pair.py'))['verify_pair'](seed/'prototype-msi')
    if prototype_event_update:
        *media, redist = prototype_event_update
        runpy.run_path(str(HERE/'runtime_disc.py'))['stage_seed'](seed, redist)
        msi_inputs, event_build = runpy.run_path(str(HERE/'prototype_msi_disc.py'))['stage_event_update'](
            root, seed, package, *media)
    if prototype_events:
        sdk, extension, redist, messages, compiler, shipping_msi = prototype_events
        runpy.run_path(str(HERE/'runtime_disc.py'))['stage_seed'](seed, redist)
        msi_inputs = runpy.run_path(str(HERE/'prototype_msi_events.py'))['stage'](
            root, seed, package, sdk, extension, messages, compiler, shipping_msi)
    if prototype_msi:
        old, sdk, extension, redist = prototype_msi
        runpy.run_path(str(HERE/'runtime_disc.py'))['stage_seed'](seed, redist)
        msi_inputs = runpy.run_path(str(HERE/'prototype_msi_disc.py'))['stage'](root, seed, package, old, sdk, extension)
    if space_control or first_start_control:
        volume = runpy.run_path(str(HERE/'hot_space.py'))['create'](root)
        write_json(seed/'hot-space.json', volume)
    if trial in SHIPPING_STAGES:
        release = json.loads((REPO/'tools/RustCompatibilityOracle/installed/release.json').read_bytes())['assets']['windows-x64']
        if (msi.stat().st_size != release['bytes'] or bootstrap.digest(msi) != release['sha256']
                or release['sha256'] != MSI_SHA or trial in GUIDED_STAGES and bootstrap.digest(powershell) != PWSH_SHA):
            raise ValueError('Different archived release MSI or PowerShell x64 editor observer.')
        with tempfile.TemporaryDirectory(dir=root) as temp:
            release_dir = Path(temp)
            shutil.copyfile(msi,release_dir/'shipping.msi')
            make_dvd(root/'shipping.iso','IFWMSI304',release_dir)
        shipping = dict(msiSha256=MSI_SHA,bytes=release['bytes'],asset=release['id'],
                        discSha256=bootstrap.digest(root/'shipping.iso'))
        if trial == 'product-budget':
            (seed/'install-only').touch()
            shutil.copyfile(HERE/'product_budget/etw_controller.py', seed/'etw_controller.py')
            controller_sha = bootstrap.digest(seed/'etw_controller.py')
        else:
            shipping['powershellSha256'] = PWSH_SHA
        shutil.copyfile(HERE/'shipping_msi.ps1',seed/'shipping_msi.ps1')
        if trial == 'guided-repeat':
            (seed/'repeat-import').touch()
    standard_seed(seed, python)
    if prototype_reboot:
        reboot_session = runpy.run_path(str(HERE/'msi_resume_host.py'))['stage'](seed)
    if trial == 'folder-scope':
        if snapshot_files is not None:
            raise ValueError('Folder scope requires its own fresh login medium.')
        folder_session = product_observer(trial)['stage_session'](seed)
    if trial == 'watch-exit':
        watch_session = product_observer(trial)['stage_session'](seed)
    if smb_workspace:
        (seed/'smb-loopback').touch()
    if snapshot_files is None:
        make_dvd(root / 'seed.iso', 'IFWGUISEED', seed)
    elif any(not f.is_file() for f in seed.iterdir()) or {
            f.name: bootstrap.digest(f) for f in seed.iterdir()} != snapshot_files:
        raise ValueError('This job requires different Windows provisioning.')
    shutil.rmtree(seed)
    job = root / 'job'
    app = job / 'app'
    app.mkdir(parents=True)
    files = {}
    imports = {}
    with zipfile.ZipFile(package) as archive:
        for name in PACKAGE_FILES:
            destination = app / name
            destination.write_bytes(archive.read('immich-folder-watch-windows-x64/' + name))
            checksum = bootstrap.digest(destination)
            if checksum != receipt['entries'][name]:
                raise ValueError(f'Unexpected package member {name}')
            files['app/' + name] = checksum
            if name.endswith('.exe'):
                pe = subprocess.check_output(['objdump', '-p', destination], text=True)
                imports[name] = [line.split(': ', 1)[1] for line in pe.splitlines() if 'DLL Name:' in line]
    if (app / 'REVISION.txt').read_text().strip() != receipt['revision']:
        raise ValueError('Different source revision in the package.')
    if trial in GUIDED_STAGES:
        shutil.copyfile(powershell,job/'powershell.zip')
        files['powershell.zip'] = bootstrap.digest(job/'powershell.zip')
        if files['powershell.zip'] != PWSH_SHA:
            raise ValueError('Unexpected copy of the archived PowerShell runtime.')
    elif trial == 'clock-notifications':
        files.update(product_observer(trial)['stage'](job, clock_control))
    elif trial == 'device-recovery':
        files.update(product_observer(trial)['stage'](job, receipt['revision']))
    elif trial not in DEFERRED_OBSERVERS:
        files.update(observer_files(job, trial, output))
    inputs = dict(revision=receipt['revision'], packageSha256=receipt['packageSha256'], trial=trial,
                  files=files, isoSha256=bootstrap.ISO_SHA, pythonSha256=bootstrap.PYTHON_SHA,
                  nativeImports=imports)
    if trial == 'folder-scope':
        inputs['folderSessionSha256'] = folder_session
    if trial == 'watch-exit':
        inputs['watchExitSessionSha256'] = watch_session
    if trial == 'clock-notifications':
        inputs['clockControl'] = product_observer(trial)['CONTROL']
    if contrast:
        inputs['contrast'] = 'fixed'
    if trial == 'product-budget':
        inputs['etwControllerSha256'] = controller_sha
    if smb_workspace:
        archive, expected = smb_workspace
        inputs['smbWorkspace'] = runpy.run_path(str(HERE/'smb_loopback.py'))['stage'](
            job, Path(archive), expected, receipt['revision'], files)
    if unlink_workspace:
        archive, expected = unlink_workspace
        inputs['unlinkWorkspace'] = runpy.run_path(str(HERE/'ntfs_unlink.py'))['stage'](
            job, QA, Path(archive), expected, receipt['revision'], files)
    if ntfs_inputs:
        inputs['ntfsInputs'] = runpy.run_path(str(HERE/'upload_new_in_place.py'))['stage'](
            job, QA, *ntfs_inputs, package, receipt, files)
    if cutover:
        if bootstrap.digest(powershell) != PWSH_SHA:
            raise ValueError('Different PowerShell archive for the shipping WPF observer.')
        shutil.copyfile(powershell, job/'powershell.zip')
        files['powershell.zip'] = PWSH_SHA
        inputs['cutoverInputs'] = cutover_inputs
        if len(cutover) == 3:
            inputs['rustCutover'] = True
        if installed_profile:
            inputs['installedProfile'] = True
    if prototype_msi or prototype_events or prototype_event_update or prototype_candidate or service_reference or service_successor or service_portable:
        inputs['msiBuildInputs'] = msi_inputs
    if prototype_candidate:
        if system_msi:
            inputs['msiSystemUcrt'] = True
        if prototype_clean:
            inputs['msiClean'] = True
        if prototype_reboot:
            inputs.update(msiReboot=True, msiRebootSessionSha256=reboot_session)
        inputs['candidateImages'] = {key: {k: v for k, v in build['files'].items() if k.endswith('.exe')}
                                     for key, build in labels.items()}
    if prototype_event_update:
        inputs['msiEventUpdateBuild'] = event_build
    if connected_service:
        inputs['connectedService'] = True
    if check_upload_new_replacement:
        inputs['checkUploadNewReplacement'] = True
    if service_profile_guards:
        inputs['serviceProfileGuards'] = True
    if service_rdp_guard:
        inputs['serviceRdpGuard'] = True
    if wpf_rdp_guard:
        inputs['wpfRdpGuard'] = binding['wpfRdpGuard']
        shutil.copyfile(HERE/'cutover_profile.py', job/'cutover_profile.py')
        files['cutover_profile.py'] = bootstrap.digest(job/'cutover_profile.py')
    if service_successor or service_portable:
        files['sample.png'] = bootstrap.digest(output/'sample.png')
    if system_ucrt:
        inputs['runtimeControl'] = runtime['stage_ucrt'](job, package, receipt, files, imports)
    if portable:
        key = 'portableUpdate' if portable_update else 'runtimeControl'
        inputs[key] = runtime['stage_packages'](job, portable, package, receipt, files, imports, update=bool(portable_update))
        if portable_update:
            inputs[key]['checkProcessLifetime'] = True
        if check_launch_aliases:
            inputs[key]['checkLaunchAliases'] = True
        if check_login_peer:
            inputs[key]['checkLoginPeer'] = True
        if check_encoded_inventory:
            inputs[key]['checkEncodedInventory'] = True
        if check_login_connection:
            inputs[key]['checkConnectionDetails'] = True
        if check_realtime_history:
            inputs[key]['checkRealtimeHistory'] = True
        if check_build_language:
            inputs[key]['checkBuildLanguage'] = True
        if check_cleanup_permissions:
            inputs[key]['checkCleanupPermissions'] = True
        if check_tray_restart:
            inputs[key]['checkTrayRestart'] = True
    if consumer_build:
        compiler = json.loads((consumer_build/'compiler.json').read_bytes())
        destination = (job if portable_update else app)/'job-notebook.exe'
        shutil.copyfile(consumer_build/destination.name, destination)
        check_consumer(compiler, inputs, destination)
        inputs['consumerSha256'] = files[destination.relative_to(job).as_posix()] = bootstrap.digest(destination)
        shutil.copyfile(consumer_build/'compiler.json', output/'consumer-compiler.json')
    if album_control or inventory_control:
        key, dirname, pair = (('syncInventoryControl', 'sync-inventory-control', inventory_control)
                              if inventory_control else ('albumControl', 'album-control', album_control))
        control = inputs[key] = add_worker_control(job, dirname, *pair, files)
        if control['revision'] == inputs['revision']:
            raise ValueError(f'The candidate must differ from the {dirname} package.')
        if inventory_control:
            control['nonce'] = secrets.token_hex(16)
    if membership_control:
        selection = 'membership-control' if trial == 'offline-membership' else 'membership-interruption'
        control = add_worker_control(job, 'membership-control', *membership_control, files, version=selection)
        if control['revision'] == inputs['revision']:
            raise ValueError('The membership candidate must differ from its previous package.')
        inputs['membershipControl'] = dict(control, nonce=secrets.token_hex(16))
    if rollback_control:
        inputs['rollbackControl'] = add_rollback_control(job, rollback_control, files)
        if inputs['rollbackControl']['revision'] == inputs['revision']:
            raise ValueError('A journal replay needs a candidate built after the original capture.')
    if first_start_control:
        control = add_worker_control(job, 'first-start-control', *first_start_control, files)
        if control['revision'] == inputs['revision']:
            raise ValueError('The first-start comparison needs the archived and current workers.')
        inputs['firstStartControl'] = dict(control, spaceVolume=volume)
    if batch_control:
        inputs['batchControl'] = add_worker_control(job, 'batch-control', *batch_control, files)
        if inputs['batchControl']['revision'] == inputs['revision']:
            raise ValueError('The upload batch comparison requires the former and current packages.')
    if connection_control:
        inputs['connectionControl'] = add_worker_control(job,'connection-control',*connection_control,files)
        if inputs['connectionControl']['revision'] == inputs['revision']:
            raise ValueError('The check with a detached folder needs the previous and current workers.')
    if log_target_control:
        inputs['logTargetControl'] = add_worker_control(job, 'log-target-control', *log_target_control, files)
        if inputs['logTargetControl']['revision'] == inputs['revision']:
            raise ValueError('The log target comparison needs the archived and current workers.')
    if hot_control:
        inputs['hotJournalControl'] = add_hot_control(job, hot_control, files)
        if inputs['hotJournalControl']['revision'] == inputs['revision']:
            raise ValueError('The guided hot journal comparison needs a different current package.')
        if space_control:
            inputs['hotJournalControl']['spaceVolume'] = volume
            inputs['hotJournalControl']['spaceWorker'] = add_worker_control(
                job, 'hot-journal-control/space-worker', *space_control, files, version='space-worker')
    if trial in SHIPPING_STAGES:
        inputs['shipping'] = shipping
    if trial in DEFERRED_OBSERVERS:
        with tempfile.TemporaryDirectory(dir=root) as temp:
            (Path(temp)/'waiting.txt').write_text('Waiting for the desktop observer disc.\n')
            make_dvd(root / 'job.iso', 'IFWGUIWAIT', Path(temp))
    else:
        seal_job(root, inputs, 'job.iso')
    if mode == 'qcow2':
        subprocess.run(['qemu-img', 'create', '-f', 'qcow2', root / 'system.qcow2', '42G'], check=True)
    shutil.copyfile(bootstrap.FIRMWARE / 'OVMF_VARS_4M.qcow2', root / 'uefi.qcow2')
    return inputs


def seal_job(root, inputs, name):
    job = root / 'job'
    write_json(job/'manifest.json',manifest(inputs,inputs['files']))
    inputs['manifestSha256'] = bootstrap.digest(job/'manifest.json')
    make_dvd(root/name,'IFWGUIJOB',job)
    inputs['observerDiscSha256'] = bootstrap.digest(root/name)
    shutil.rmtree(job)


def stage_guided_retry(root, inputs, directory, files):
    """A first-profile failure may precede the guest's local PowerShell copy."""
    original = root/'guided.iso'
    if (bootstrap.digest(original) != inputs['observerDiscSha256']
            or inputs['files']['powershell.zip'] != PWSH_SHA):
        raise ValueError('The original guided observer disc or runtime changed.')
    target = directory/'powershell.zip'
    with target.open('xb') as output:
        subprocess.run(['7z', 'x', '-so', original.resolve(), 'powershell.zip'], stdout=output, check=True)
    if bootstrap.digest(target) != PWSH_SHA:
        raise ValueError('The replacement observer runtime differs from the original.')
    files[target.name] = PWSH_SHA


class Monitor(bootstrap.Monitor):
    def __init__(self, root, output, stack):
        self.sock = stack.enter_context(socket.socket(socket.AF_UNIX))
        # QEMU opens the Unix socket before it finishes loading its encrypted
        # disk and firmware. Give the initial greeting the guest startup budget.
        self.sock.settimeout(20)
        self.sock.connect(str(root / 'monitor.sock'))
        self.stream = stack.enter_context(self.sock.makefile('rwb', buffering=0))
        self.events = stack.enter_context((output / 'qmp.jsonl').open('x'))
        assert 'QMP' in json.loads(self.stream.readline())
        self.sock.settimeout(3)
        self.call('qmp_capabilities')
        assert self.call('query-name') == {'name': 'ifw-desktop-connection'}


def optical_drives(iso, trial, *, wpf_setup=False):
    # A baseline never sees a candidate DVD. A restored console never sees
    # installation media or a fresh unattended setup answer file.
    drives = []
    if iso is not None:
        drives.extend(['-drive', f'if=none,id=install,format=raw,media=cdrom,readonly=on,file={iso}',
                       '-device', 'ide-cd,drive=install,bus=ide.1,bootindex=2',
                       '-drive', 'if=none,id=seed,format=raw,media=cdrom,readonly=on,file=seed.iso',
                       '-device', 'ide-cd,id=seed-disc,drive=seed,bus=ide.2'])
    if trial != 'snapshot-base':
        drives.extend(['-drive', 'if=none,id=retry,format=raw,media=cdrom,readonly=on,file=job.iso',
                       '-device', 'ide-cd,id=retry-disc,drive=retry,bus=ide.3'])
    if wpf_setup:
        if trial != 'snapshot-base' or iso is None:
            raise ValueError('The WPF setup DVD requires a new pre-login installation.')
        drives.extend(['-drive', 'if=none,id=shipping,format=raw,media=cdrom,readonly=on,file=shipping.iso',
                       '-device', 'ide-cd,id=shipping-disc,drive=shipping,bus=ide.4'])
    return drives


def launch(root, iso, max_file, drive, trial, disk_options=(), *, hot_space=False, service_peer=False,
           service_rdp_guard=False, guest_ram_mib=DEFAULT_GUEST_RAM_MIB, direct_firmware=False, wpf_setup=False):
    name = 'ifw-desktop-connection'
    firmware_cache = 'cache=none,' if direct_firmware else ''
    args = ['qemu-system-x86_64', '-name', name, '-nodefaults', '-no-user-config',
            *disk_options, '-machine', 'q35,accel=kvm', '-cpu', 'host,hv-relaxed=on,hv-vapic=on,hv-time=on',
            '-smp', '2', '-m', f'{guest_ram_mib}M', '-nic', 'none', '-display', 'none',
            '-device', 'VGA,vgamem_mb=16', '-device', 'qemu-xhci', '-device', 'usb-tablet',
            '-drive', f'if=pflash,unit=0,format=qcow2,readonly=on,file={bootstrap.FIRMWARE}/OVMF_CODE_4M.qcow2',
            '-drive', f'if=pflash,unit=1,format=qcow2,{firmware_cache}file=uefi.qcow2',
            '-drive', 'if=none,id=os,discard=unmap,detect-zeroes=unmap,'+drive,
            '-device', 'ide-hd,drive=os,bus=ide.0,bootindex=1',
            *optical_drives(iso, trial, wpf_setup=wpf_setup),
            '-qmp', 'unix:monitor.sock,server=on,wait=off', '-serial', 'file:serial.log',
            '-chardev', 'socket,id=console,path=console.sock,server=on,wait=off',
            '-mon', 'chardev=console,mode=control',
            '-serial', 'unix:finish.sock,server=on,wait=off']
    if trial == 'screen-reader':
        # Give the guest an output endpoint for speech initialization. No
        # input device, host audio server, recording or audible playback.
        args.extend(['-audiodev', 'none,id=silent', '-device', 'ich9-intel-hda',
                     '-device', 'hda-output,audiodev=silent'])
    if service_rdp_guard:
        index = args.index('-nic')
        args[index:index + 2] = ['-netdev', 'user,id=ifwrdp,restrict=on',
                                 '-device', f'e1000e,netdev=ifwrdp,mac={RDP_ADAPTER_MAC}']
    if service_peer or trial in (*FIRST_LAUNCH, 'three-folders', 'real-immich-video', 'album-selection', 'folder-scope'):
        rate = ',baudbase=9216000' if trial == 'real-immich-video' else ''
        args.extend(['-chardev', 'socket,id=immich,path=immich.sock,server=on,wait=off',
                     '-device', 'isa-serial,index=2,irq=5,chardev=immich'+rate])
    if trial in ('prototype-msi', 'installed-cutover'):
        args.extend(['-drive', 'if=none,id=msi-results,format=raw,cache=writethrough,file=msi-results.fat',
                     '-device', 'usb-storage,id=msi-usb,drive=msi-results,removable=on'])
    if trial == 'real-immich-video':
        args.extend(['-drive', 'if=none,id=video-slot,format=raw,cache=writethrough,file=video-slot.fat',
                     '-device', 'usb-storage,id=video-usb,drive=video-slot,removable=on'])
    if hot_space:
        args.extend(['-drive', 'if=none,id=hot-ntfs,format=raw,cache=writethrough,file=hot-space.ntfs',
                     '-device', 'usb-storage,id=hot-usb,drive=hot-ntfs,removable=on'])
    if trial in SHIPPING_STAGES:
        args.extend(['-drive','if=none,id=shipping,format=raw,media=cdrom,readonly=on,file=shipping.iso',
                     '-device','ide-cd,id=shipping-disc,drive=shipping,bus=ide.4'])
    # The supervisor owns this foreground helper and its private process group.
    # Losing the helper does not release the QEMU copy of the slot lock.
    bound = bool(disk_options)
    if bound:
        parent = os.getpid()
        lib = runpy.run_path(str(HERE.parent / 'guest_slot.py'))
        gate, release = os.pipe()
    synced, ready = os.pipe()
    pid = os.fork()
    if pid == 0:
        os.close(synced)
        try:
            if bound:
                lib['bind_to_supervisor'](parent)
                os.close(release)
            signal.signal(signal.SIGTERM, signal.SIG_DFL)
            signal.signal(signal.SIGINT, signal.SIG_DFL)
            os.setsid()
            os.write(ready, b'1')
            os.close(ready)
            if bound:
                if os.read(gate, 1) != b'1':
                    raise RuntimeError('No resource guard authorized this guest.')
                os.close(gate)
            # Only the main supervisor may hold the compressed service lease.
            os.closerange(3, os.sysconf('SC_OPEN_MAX'))
            _, hard = resource.getrlimit(resource.RLIMIT_FSIZE)
            resource.setrlimit(resource.RLIMIT_FSIZE, (max_file, hard))
            bootstrap.guest_slot_path()
            if bound:
                lib['exec_foreground'](args, cwd=root)
            else:
                runpy.run_path(str(HERE.parent / 'guest_slot.py'))['run'](args, cwd=root)
        except BaseException as exc:
            print(f'Could not finish the disposable QEMU process: {exc}', flush=True)
            os._exit(1)
        os._exit(0)
    os.close(ready)
    if bound:
        os.close(gate)
    return pid, synced, release if bound else None


def exited(pid):
    # Keep the helper PID reserved until cleanup signals its process group.
    return os.waitid(os.P_PID, pid, os.WEXITED | os.WNOHANG | os.WNOWAIT) is not None


def live_members(group):
    for path in Path('/proc').glob('[0-9]*/stat'):
        try:
            parts = path.read_text().rsplit(') ', 1)[1].split()
        except (FileNotFoundError, ProcessLookupError, PermissionError):
            continue
        if int(parts[2]) == group and parts[0] != 'Z':
            return True
    return False


def group_stopped(pid, seconds):
    end = time.monotonic() + seconds
    while True:
        if exited(pid) and not live_members(pid):
            return True
        if time.monotonic() >= end:
            return False
        time.sleep(.15)


def stop_group(pid):
    if not group_stopped(pid, 0):
        os.killpg(pid, signal.SIGTERM)
        if not group_stopped(pid, 6):
            os.killpg(pid, signal.SIGKILL)
            if not group_stopped(pid, 6):
                raise RuntimeError('The dedicated QEMU process group is still active.')
    os.waitpid(pid, 0)


class NotebookFailure(RuntimeError):
    """The portable update passed its own checks but its paired desktop did not."""


def paired_notebook(inputs):
    return inputs['trial'] == 'three-folders' and 'portableUpdate' in inputs and 'consumerSha256' in inputs


def guided_observer(inputs):
    return 'wpfRdpGuard' in inputs or 'contrast' in inputs


def check_history(session, result):
    first, reopened = result['first'], result['reopened']
    if (any(row['sessionId'] != session or row['quitExit'] != 0
            or not row['editorPid'] or not row['watcherPid'] or row['editorPid'] == row['watcherPid']
            for row in (first, reopened))
            or any(first[key] == reopened[key] for key in ('editorPid', 'watcherPid'))
            or len(first['entries']) != 5 or len(set(first['entries'])) != 5
            or first['entries'] != reopened['entries']
            or any(result[k] != 0 for k in ('uploadCount', 'mappings', 'accountClocks'))
            or result['lastSuccessfulSync'] is not None):
        raise RuntimeError('Unexpected Windows connection history before or after restart.')


def validate_result(inputs, desktop, result):
    pair = {name: inputs['files']['app/' + name] for name in PACKAGE_FILES if name.endswith('.exe')}
    if (result['sourceRevision'] != inputs['revision'] or result['sha256'] != pair
            or result['standardUser'] is not True or result['architecture'].upper() != 'AMD64'
            or desktop['fs'] != 'NTFS' or desktop['label'] != 'IFWDesktop'
            or desktop['user'].lower() != 'ifw-ui' or desktop['administrator'] is not False
            or not desktop['session'] or not desktop['explorer']
            or not desktop['preparationMediumAbsent'] or not desktop['logonCleanup']):
        raise RuntimeError('Guest identity or runtime inputs do not match the pinned trial.')
    if inputs['trial'] == 'product-budget':
        runpy.run_path(str(HERE/'product_budget/observer.py'))['verify'](inputs, desktop, result)
        return
    if inputs['trial'] in PRODUCT_UI:
        product_observer(inputs['trial'])['verify'](inputs, desktop, result)
        return
    if inputs['trial'] == 'smb-loopback':
        runpy.run_path(str(HERE/'smb_loopback.py'))['verify'](inputs, desktop, result)
        return
    if inputs['trial'] == 'ntfs-unlink':
        runpy.run_path(str(HERE/'ntfs_unlink.py'))['verify'](inputs, result)
        return
    if inputs['trial'] == 'upload-new-in-place':
        runpy.run_path(str(HERE/'upload_new_in_place.py'))['verify'](inputs, result, QA)
        return
    if inputs['trial'] == 'album-selection':
        runpy.run_path(str(HERE/'album_selection_peer.py'))['verify_guest'](inputs, result)
        return
    if inputs['trial'] == 'cleanup-permissions':
        runpy.run_path(str(QA/'shipping-handover/windows/permission_report.py'))['verify'](inputs, desktop, result)
        return
    if inputs['trial'] == 'build-language':
        verify = runpy.run_path(str(QA/'shipping-handover/windows/build_language.py'))['verify']
        verify(result, inputs['revision'], dict(session=desktop['session'], startupTarget=r'C:\ifw-ui\app\immich-folder-watch.exe'),
               pair['immich-folder-watch.exe'], pending_scan=True)
        return
    if inputs['trial'] == 'log-target':
        runpy.run_path(str(QA/'shipping-handover/windows/log_target.py'))['verify'](result)
        if 'logTargetControl' in inputs:
            control = result['previous']
            assert control['revision'] == inputs['logTargetControl']['revision']
            assert control['workerSha256'] == inputs['logTargetControl']['workerSha256']
        if any(s['sessionId'] != desktop['session'] for s in result['stages']):
            raise RuntimeError('The log target was read outside the standard Explorer session.')
        return
    if inputs['trial'] == 'tray-restart':
        runpy.run_path(str(QA/'shipping-handover/windows/tray_restart.py'))['verify'](result)
        if result['ui']['sessionId'] != desktop['session'] or result['ui']['explorerPid'] != desktop['explorer']:
            raise RuntimeError('The Restart click did not use the original standard-user Explorer session.')
        if 'consumerSha256' in inputs:
            validate_result(dict(inputs, trial='desktop-consumer'), desktop, result['jobNotebook'])
        return
    if inputs['trial'] == 'connection-history':
        check_history(desktop['session'], result)
        return
    if inputs['trial'] == 'connection-details':
        if (result['ui']['sessionId'] != desktop['session'] or result['ui']['quitExit'] != 0
                or not result['ui']['watcherPid'] or result['logging'] != 'none'
                or result['outage']['status'] != 'Server unreachable' or result['outage']['errors'] != ['server-info: HTTP 503']
                or result['recovery']['status'] != 'Server reachable' or result['recovery']['errors']
                or result['recovery']['checked'] == result['outage']['checked']
                or result['uploads'] or result['mappings'] or result['accountClocks'] or result['lastSuccessfulSync'] is not None):
            raise RuntimeError('Missing ordinary Windows Overview outage and recovery before the first transfer.')
        return
    if inputs['trial'] == 'installed-cutover':
        runpy.run_path(str(HERE/'cutover_disc.py'))['verify_user'](inputs, desktop, result)
    if inputs['trial'] == 'prototype-msi' and 'legacy-service.msi' in inputs['msiBuildInputs']:
        script = 'service_migration_candidate.py' if 'service-successor.json' in inputs['msiBuildInputs'] else 'service_migration.py'
        if 'service-portable.json' in inputs['msiBuildInputs']:
            script = 'service_migration_portable.py'
        runpy.run_path(str(HERE/script))['verify'](inputs, desktop, result)
        return
    if inputs['trial'] == 'prototype-msi':
        if (inputs.get('msiClean', False) is not ('prototype_msi_clean.py' in inputs['msiBuildInputs'])
                or inputs.get('msiClean') and (inputs.get('msiReboot') or inputs.get('msiSystemUcrt') is not True)):
            raise ValueError('Unexpected MSI clean install mode.')
        if inputs.get('msiReboot', False) is not ('prototype_msi_reboot.py' in inputs['msiBuildInputs']):
            raise ValueError('Unexpected MSI restart mode.')
        script = 'prototype_msi_events.py' if 'shipping.msi' in inputs['msiBuildInputs'] else 'prototype_msi_user.py'
        if inputs.get('msiReboot'):
            script = 'prototype_msi_reboot_user.py'
        runpy.run_path(str(HERE/script))['verify'](inputs, desktop, result)
    if inputs['trial'] == 'desktop-consumer':
        observer = runpy.run_path(str(REPO/'tools/rust-qa/desktop-consumer/windows_trial.py'))
        observer['verify'](result, inputs)
        if result['ui']['explorerPid'] != desktop['explorer'] or result['permissions']['private']['user'] != desktop['sid']:
            raise RuntimeError('The desktop consumer was not verified in the original Explorer session and profile.')
    if inputs['trial'] == 'offline-membership':
        runpy.run_path(str(HERE/'offline_membership.py'))['verify'](inputs, result)
    if inputs['trial'] == 'membership-interruption':
        runpy.run_path(str(HERE/'membership_interruption.py'))['verify'](inputs, result)
    if 'hotJournalControl' in inputs:
        runpy.run_path(str(HERE/'hot_handover.py'))['verify'](inputs, result)
        if 'spaceVolume' in inputs['hotJournalControl']:
            runpy.run_path(str(HERE/'hot_space.py'))['verify'](inputs, result['boundedRecoverySpace'])
    if 'firstStartControl' in inputs:
        runpy.run_path(str(QA/'shipping-handover/windows/first_profile.py'))['verify'](inputs, result['firstProfile'])
    if 'batchControl' in inputs:
        runpy.run_path(str(QA/'shipping-handover/windows/upload_batch.py'))['verify'](inputs, result['uploadBatch'])
    if inputs['trial'] == 'offline-connection':
        runpy.run_path(str(HERE/'offline_connection_ui.py'))['verify'](inputs, result)
        if result['packageSha256'] != inputs['packageSha256']:
            raise RuntimeError('The Windows editor used a different package for the saved connection check.')
    if inputs['trial'] in FIRST_LAUNCH:
        first, restarted = result['observations']
        original = first['snapshot']
        if (result['packageSha256'] != inputs['packageSha256'] or original != restarted['snapshot']
                or original['sha256'] != inputs['files']['sample.png'] or not original['fileId']
                or not original['assetId'] or not original['clock'] or original['album'] != 'Windows Camera'
                or original['filename'] != 'windows-camera.png' or not original['configRevision']
                or first['ui']['exit'] != 0 or restarted['ui']['exit'] != 0
                or any(first['ui'][k] == restarted['ui'][k] for k in ('editorPid', 'workerPid'))
                or not runpy.run_path(str(QA/'shipping-handover/windows/verify_first_scan.py'))['verify'](
                    inputs['revision'], first['ui'], restarted['ui'])):
            raise RuntimeError('The real Immich trial did not confirm the same transfer after restart.')
        if inputs['trial'] == 'real-immich-https':
            tls = result['tls']
            if (tls['rootDerSha256'] != inputs['files']['qa-root.der']
                    or tls['leafPemSha256'] != inputs['files']['qa-server.pem'] or tls['serverName'] != 'localhost'
                    or tls['trust']['store'] != 'CurrentUser/Root'
                    or any(tls['trust'][key] is not True for key in ('absentBefore','presentAfterAdd','absentAfterCleanup'))
                    or any(tls['untrusted'][key] != 0 for key in ('accepted','requests','savedSources','mappings','clocks'))
                    or not first['ui']['tlsRejection'] or not tls['untrusted']['alerts'] or not tls['accepted']['handshakes']
                    or any(row['snapshot']['allowInsecureHttp'] is not False or row['ui']['httpOff'] is not True
                           for row in result['observations'])):
                raise RuntimeError('The HTTPS trial did not confirm rejected and trusted native connections.')
        if inputs['trial'] == 'paired-desktops':
            runpy.run_path(str(QA/'paired_desktops.py'))['verify_windows'](inputs, result)
    if inputs['trial'] == 'real-immich-video':
        first, restarted = result['observations']
        clip = first['snapshot']
        tls = result['tls']
        stream = result['videoUpload']
        name = 'prototype-camera.mp4'
        if (result['packageSha256'] != inputs['packageSha256'] or restarted['snapshot'] != clip
                or clip['sha256'] != inputs['files'][name] or clip['filename'] != name or clip['album'] != 'HTTPS Video'
                or not clip['fileId'] or not clip['clock'] or clip['allowInsecureHttp'] is not False
                or stream['assetId'] != clip['assetId'] or stream['prefixBytes'] != 32768 or stream['status'] != 201
                or len(result['videoProbeSeconds']) != 4 or first['ui']['active']['filename'] != name
                or any(first['ui'][k] == restarted['ui'][k] for k in ('editorPid','workerPid'))
                or any(row['ui']['exit'] or row['ui']['httpOff'] is not True for row in result['observations'])
                or tls['rootDerSha256'] != inputs['files']['qa-root.der']
                or tls['leafPemSha256'] != inputs['files']['qa-server.pem'] or tls['serverName'] != 'localhost'
                or tls['trust']['store'] != 'CurrentUser/Root' or not tls['trust']['absentAfterCleanup']):
            raise RuntimeError('The Windows video trial did not confirm the same original after restart.')
    if inputs['trial'] == 'three-folders':
        observations = result['observations']
        sessions = result['sessions']
        if 'runtimeControl' in inputs:
            runpy.run_path(str(QA/'shipping-handover/windows/portable_runtime.py'))['verify'](inputs, result)
        expected = ('initial', 'stopped', 'paused', 'resumed', 'live', 'restart')
        expected_sessions = 4 if 'portableUpdate' in inputs else 2
        runpy.run_path(str(QA/'shipping-handover/windows/three_folders.py'))['verify_processes'](
            sessions, allow_legacy=True)
        if 'portableUpdate' in inputs:
            runpy.run_path(str(QA/'shipping-handover/windows/portable_update.py'))['verify'](
                inputs, result, require_disabled_check=True)
            if inputs['portableUpdate'].get('checkEncodedInventory'):
                runpy.run_path(str(QA/'shipping-handover/windows/encoded_update.py'))['verify'](inputs, result)
        if (result['packageSha256'] != inputs['packageSha256'] or tuple(observations) != expected
                or observations['initial'] != observations['stopped'] or observations['live'] != observations['restart']
                or result['restartInventoryReads'] < 1 or result['observedPauseSeconds'] < 3
                or len(sessions) != expected_sessions):
            raise RuntimeError('The three-folder session did not confirm pause, resume and an ordinary restart.')
        if paired_notebook(inputs):
            try:
                notebook = result['jobNotebook']
                if notebook['passed'] is not True:
                    raise ValueError('Job Notebook did not report success.')
                validate_result(dict(inputs, trial='desktop-consumer'), desktop, notebook['report'])
            except (AssertionError, AttributeError, IndexError, KeyError, RuntimeError, TypeError, ValueError) as error:
                raise NotebookFailure(f'Job Notebook validation failed: {type(error).__name__}: {error}') from error
    if inputs['trial'] in GUIDED_STAGES:
        if ('contrast' in inputs) != ('contrast' in result):
            raise RuntimeError('Unexpected or missing Windows contrast evidence.')
        if 'contrast' in inputs:
            runpy.run_path(str(HERE/'guided_contrast.py'))['verify'](inputs, desktop, result)
        if ('wpfRdpGuard' in inputs) != ('wpfRdpGuard' in result):
            raise RuntimeError('Unexpected or missing WPF cross-session evidence.')
        if guided_observer(inputs):
            verify = runpy.run_path(str(QA/'shipping-handover/windows/verify_fresh_handover.py'))
            if 'wpfRdpGuard' in inputs:
                verify['verify_rdp'](inputs, desktop, result)
            verify['verify_msi'](result['msi'], {'sha256': MSI_SHA}, False)
            verify['verify_desktops'](result, verify['verify_transfers'](result))
            verify['verify_files'](result)
        stages = GUIDED_STAGES[inputs['trial']]
        if set(result['msi']) != set(stages):
            raise RuntimeError('The desktop did not report the expected MSI operations.')
        for stage in stages:
            present = stage in ('install', 'reinstall')
            receipt = result['msi'][stage]
            if (receipt['msiSha256'] != MSI_SHA or receipt['exitCode'] != 0
                    or receipt['imagePresent'] is not present or receipt['productState'] != (5 if present else -1)):
                raise RuntimeError(f'Missing successful shipping MSI {stage} operation.')


def record_desktop_result(inputs, stats, result):
    # Keep the independent sign-in and permission receipts and allow normal guest shutdown.
    try:
        validate_result(inputs, stats['desktop'], result)
    except NotebookFailure as error:
        stats['jobNotebookAccepted'] = False
        stats['jobNotebookError'] = str(error)
    else:
        if paired_notebook(inputs):
            stats.setdefault('jobNotebookAccepted', True)  # A later RESULT cannot erase an earlier failure.


def require_combined_checks(inputs, stats):
    if 'checkpointReturn' in inputs and stats.get('checkpointReturnAccepted') is not True:
        raise RuntimeError(stats.get('checkpointReturnError', 'Missing the independent WPF checkpoint return.'))
    if (inputs['trial'] in (*PRODUCT_UI, 'paired-desktops') or guided_observer(inputs) or 'candidateImages' in inputs) and stats.get('productObserverAccepted') is not True:
        raise RuntimeError(stats.get('productObserverError', 'Missing the native desktop observation.'))
    if inputs['trial'] == 'smb-loopback' and stats.get('smbAccepted') is not True:
        raise RuntimeError(stats.get('smbError', 'Missing the native SMB loopback result.'))
    if inputs['trial'] == 'product-budget' and stats.get('productBudgetAccepted') is not True:
        raise RuntimeError(stats.get('productBudgetError', 'Missing the native product budget comparison.'))
    if paired_notebook(inputs) and stats.get('jobNotebookAccepted') is not True:
        raise RuntimeError(stats.get('jobNotebookError', 'Missing the requested Job Notebook comparison.'))
    if inputs.get('checkUploadNewReplacement') and stats.get('uploadNewReplacementAccepted') is not True:
        raise RuntimeError('Missing or failed NTFS uploadNew replacement comparison.')


def serial_records(root, trial=None):
    log = root/'serial.log'
    if not log.exists():
        return
    limit = 3*MIB if trial == 'product-budget' else MIB
    with log.open('rb') as port:
        raw = port.read(limit+1)
    if len(raw) > limit:
        raise RuntimeError('Unexpected serial output length.')
    if len(raw) > MIB:
        # Only the single, possibly still arriving, budget result gets more room.
        before, marker, tail = (b'\n' + raw).partition(b'\nIFW-DESKTOP RESULT ')
        after = tail.partition(b'\n')[2]
        if not marker or len(before) + len(after) > MIB or b'IFW-DESKTOP RESULT ' in after:
            raise RuntimeError('Unexpected non-budget serial output length.')
    for line in raw.split(b'\n')[:-1]:
        marker, _, value = line.strip(b'\r').partition(b' ')
        if marker == b'IFW-DESKTOP':
            phase, _, details = value.partition(b' ')
            yield phase, details


def save_cleanup_permissions(output, inputs, stats, phase, details):
    """Keep the original login receipt and guest shutdown independent of this extra check."""
    try:
        payload = base64.b64decode(details, validate=True)
        if len(payload) > 131072:
            raise ValueError('Unexpected permission report length.')
        if phase == b'CLEANUPFAILURE':
            raise RuntimeError(payload.decode('utf-8', errors='replace'))
        if phase != b'CLEANUPPERMISSIONS' or 'portableLoginSha256' not in stats:
            raise ValueError('Expected the verified Windows sign-in before the permission report.')
        native = output/'cleanup-permissions.json'
        native.write_bytes(payload)
        stats['cleanupPermissionsSha256'] = bootstrap.digest(native)
        desktop = dict(stats['desktop'], session=stats['portableLoginSession'],
                       explorer=stats['portableLoginExplorer'], startupTarget=stats['portableLoginTarget'])
        validate_result(dict(inputs, trial='cleanup-permissions'), desktop, json.loads(payload))
    except (AssertionError, AttributeError, IndexError, KeyError, OSError, RuntimeError, TypeError, ValueError) as error:
        write_json(output/'cleanup-permissions-failure.json', f'{type(error).__name__}: {error}')
        stats['cleanupPermissionsAccepted'] = False
    else:
        stats['cleanupPermissionsAccepted'] = True


def check_budget_install(inputs, stats):
    """Only the fixed WPF 3.0.4 installation may precede the single standard-user attempt."""
    receipts = stats.get('shippingReceipts', {})
    if (set(receipts) != {'install'} or stats.get('budgetInstalledBeforeLogin') is not True
            or stats.get('budgetAttempt') != '1' or stats.get('observerFailures') or stats.get('retryInputs')):
        raise RuntimeError('Expected one clean Windows product budget run after the shipping installation.')
    msi = receipts['install']
    if (msi['stage'] != 'install' or msi['exitCode'] != 0 or msi['productState'] != 5
            or msi['imagePresent'] is not True or msi['msiSha256'] != MSI_SHA or inputs['shipping']['msiSha256'] != MSI_SHA
            or msi['productCode'] != '{50554B02-DB63-4388-A959-8F0B25856F5A}'
            or msi['wpfSha256'] != 'b8354424bd6c6eba133bb7939ce0de42afbe234bcbb77853b30c25dd645f8675'
            or not re.fullmatch(r'S-1-5-21-\d+-\d+-\d+-500', msi['actorSid'])
            or not re.fullmatch('[a-f0-9]{64}', msi['logSha256']) or msi['authenticode'] != 'NotSigned'):
        raise RuntimeError('The installed WPF image or 3.0.4 shipping MSI receipt differs.')


def verify_session_change(output, stats, result):
    first, second = stats['desktop'], stats['secondDesktop']
    request = stats['reloginRequested']
    if (json.loads((output/'relogin-requested.json').read_bytes()) != request
            or json.loads((output/'second-desktop.json').read_bytes()) != second
            or request != dict(user=first['user'], sid=first['sid'], explorer=first['explorer'],
                               heldSha256=result['heldSha256'])
            or any(first[k] != second[k] for k in ('sid', 'user', 'administrator', 'fs', 'label',
                                                   'ntBuild', 'runtimeSha256', 'runtimeVersion', 'edition'))
            or second['administrator'] is not False or second['logonCleanup'] is not True
            or second['preparationMediumAbsent'] is not True
            or any(second[k] != result['secondLogin'][k] for k in ('sid', 'session', 'explorer'))
            or stats.get('observerFailures') or stats.get('retryInputs')):
        raise ValueError('The two native console logins and pending request do not agree.')


def save_result(output, inputs, stats, details):
    payload = base64.b64decode(details, validate=True)
    if inputs['trial'] == 'product-budget' and len(payload) > 2*MIB:
        raise ValueError('Unexpected product budget result length.')
    result = json.loads(payload)
    if inputs['trial'] in (*PRODUCT_UI, 'smb-loopback', 'paired-desktops') or guided_observer(inputs) or 'candidateImages' in inputs:
        scope = 'smb' if inputs['trial'] == 'smb-loopback' else 'productObserver'
        native = output/'native-com1-result.json'
        native.write_bytes(payload)
        stats['nativeDesktopSha256'] = bootstrap.digest(native)
        try:
            validate_result(inputs, stats['desktop'], result)
            if inputs['trial'] == 'session-end':
                verify_session_change(output, stats, result)
            if guided_observer(inputs) and result['msi'] != stats.get('shippingReceipts'):
                raise RuntimeError('The desktop report differs from the native MSI operation receipts.')
        except (AssertionError, AttributeError, KeyError, TypeError, IndexError, ValueError, RuntimeError) as error:
            stats[scope+'Error'] = f'{type(error).__name__}: {error}'
        stats[scope+'Accepted'] = scope+'Error' not in stats
    elif inputs['trial'] == 'product-budget':
        native = output/'native-com1-result.json'
        native.write_bytes(payload)
        stats['nativeDesktopSha256'] = bootstrap.digest(native)
        # A failed comparison must still return its raw evidence and shut Windows down normally.
        try:
            check_budget_install(inputs, stats)
            validate_result(inputs, stats['desktop'], result)
        except (AssertionError, AttributeError, KeyError, TypeError, IndexError, ValueError, RuntimeError) as error:
            stats['productBudgetError'] = f'{type(error).__name__}: {error}'
        stats['productBudgetAccepted'] = 'productBudgetError' not in stats
    elif inputs['trial'] in ('upload-new-in-place', 'ntfs-unlink'):
        native = output/('native-ntfs-unlink.json' if inputs['trial'] == 'ntfs-unlink'
                         else 'native-ntfs-upload-new-in-place.json')
        native.write_bytes(payload)
        stats['nativeNtfsSha256'] = bootstrap.digest(native)
        # Leave time for the normal COM2 shutdown even when a native check fails.
        try:
            validate_result(inputs, stats['desktop'], result)
        except (AssertionError, KeyError, TypeError, IndexError, ValueError, RuntimeError) as error:
            stats['ntfsComparisonError'] = str(error)
        stats['ntfsComparisonAccepted'] = 'ntfsComparisonError' not in stats
    else:
        record_desktop_result(inputs, stats, result)
    if inputs['trial'] in GUIDED_STAGES and not guided_observer(inputs) and result['msi'] != stats.get('shippingReceipts'):
        raise RuntimeError('The desktop report differs from the native MSI operation receipts.')
    combined_membership = inputs['trial']=='guided-handover' and 'membershipControl' in inputs
    if ('firstStartControl' in inputs or 'batchControl' in inputs or 'albumControl' in inputs or 'syncInventoryControl' in inputs or 'hotJournalControl' in inputs or combined_membership or inputs['trial'] in
            ('connection-history', 'connection-details', 'three-folders', 'album-selection', 'build-language', 'log-target', 'cleanup-permissions', 'real-immich-https', 'real-immich-video', 'guided-return', 'desktop-consumer', 'tray-restart',
             'offline-membership', 'membership-interruption', 'offline-connection', 'prototype-msi', 'installed-cutover')):
        original = output/'native-com1-result.json'
        original.write_bytes(payload)
        stats['nativeDesktopSha256'] = bootstrap.digest(original)
        if inputs.get('portableUpdate', {}).get('checkCleanupPermissions') and (
                'cleanupPermissionsAccepted' not in stats or stats.get('portableLoginSha256') != stats['nativeDesktopSha256']):
            if stats.get('cleanupPermissionsAccepted') is not False:
                write_json(output/'cleanup-permissions-failure.json',
                           'Missing permission report or different final Windows sign-in receipt.')
            stats['cleanupPermissionsAccepted'] = False
        if combined_membership and stats['nativeDesktopSha256'] != stats.get('membershipGuidedSha256'):
            raise RuntimeError('The membership and guided results came from different desktop runs.')
        if 'syncInventoryControl' in inputs:
            if stats['nativeDesktopSha256'] != stats.get('inventoryGuidedSha256'):
                raise RuntimeError('The inventory comparison must follow this exact guided desktop result.')
            stats['inventoryComparisonAccepted'] = True
    write_json(output/'result.json', result)
    if 'checkpointReturn' in inputs:
        # Preserve the ordinary desktop report and allow normal guest shutdown on a failed second return.
        try:
            checkpoint = runpy.run_path(str(QA/'shipping-handover/windows/guided_checkpoint.py'))
            stats['checkpointReturn'] = checkpoint['verify'](inputs, stats['desktop'], result)
        except (AssertionError, KeyError, TypeError, IndexError, ValueError, RuntimeError, zipfile.BadZipFile) as error:
            stats['checkpointReturnError'] = f'{type(error).__name__}: {error}'
        stats['checkpointReturnAccepted'] = 'checkpointReturnError' not in stats
    stats['uiResultAccepted'] = (stats.get('ntfsComparisonAccepted', True) and stats.get('productBudgetAccepted', True)
                                 and stats.get('checkpointReturnAccepted', True)
                                 and stats.get('smbAccepted', True)
                                 and (inputs['trial'] not in PINNED_OBSERVERS or stats['productObserverAccepted'])
                                 and (inputs['trial'] != 'paired-desktops' or stats['productObserverAccepted'])
                                 and (not guided_observer(inputs) or stats['productObserverAccepted'])
                                 and ('candidateImages' not in inputs or stats['productObserverAccepted']))
    return result


def save_guided_membership(output, inputs, stats, details):
    gui_digest, encoded = details.split(b' ', 1)
    if len(gui_digest)!=64 or any(chr(b) not in '0123456789abcdef' for b in gui_digest):
        raise ValueError('Missing SHA-256 for the paired desktop result.')
    payload = base64.b64decode(encoded, validate=True)
    result = json.loads(payload)
    runpy.run_path(str(HERE/'membership_interruption.py'))['verify'](inputs, result)
    if result['sha256'] != {n:inputs['files']['app/'+n] for n in PACKAGE_FILES if n.endswith('.exe')}:
        raise ValueError('The membership trial used different packaged executables.')
    if 'rollbackControl' in inputs:
        verify_rollback_replay(inputs, result['rollbackReplay'])
    original = output/'native-com1-membership.json'
    original.write_bytes(payload)
    stats['nativeMembershipSha256'] = bootstrap.digest(original)
    stats['membershipGuidedSha256'] = gui_digest.decode('ascii')


def verify_rollback_replay(inputs, replay):
    control = inputs['rollbackControl']
    if replay['control'] != control:
        raise ValueError('The Windows journal capture differs from the selected job.')
    report = replay['report']
    former, current = report['previous'], report['recovery']
    family = {k:v for k,v in control['files'].items() if k != 'evidence.json'}
    candidate = inputs['files']['app/immich-folder-watch-worker.exe']
    if (report['source'] != family or not report['originalPreserved'] or former['preservedFamily'] != family
            or former['workerSha256'] != control['workerSha256'] or former['sourceRevision'] != control['revision']
            or current['workerSha256'] != candidate or current['sourceRevision'] != inputs['revision']
            or replay['candidateWorkerSha256'] != candidate):
        raise ValueError('The native replay did not use both packages and preserve the original database and journal.')
    refused = {'error':'the database journal requires inspection'}
    capture = report['captureLogicalSha256']
    if former['refusals'] != [refused, refused] or capture != 'cb1fc3caf70057b6056d7e2635d09fc71a4d2a571a084ba4430b570e1388106c':
        raise ValueError('The previous worker or the captured SQLite records differ from the original run.')
    for reopened in (current, report['completedCommit']):
        scans = reopened['scans']
        if (reopened['workerSha256'] != candidate or reopened['sourceRevision'] != inputs['revision']
                or [s['uploaded'] for s in scans] != [0,0,1,0] or any(s['downloaded'] or s['failed'] for s in scans)
                or any(s['logicalSha256'] != capture for s in scans[:2]) or scans[2]['logicalSha256'] == capture
                or scans[2]['logicalSha256'] != scans[3]['logicalSha256']):
            raise ValueError('The four cold starts did not preserve the retained records and transfer one new photo.')


def save_album_results(output, inputs, stats, details):
    payload = base64.b64decode(details, validate=True)
    results = json.loads(payload)
    control = inputs['albumControl']
    if set(results) != {'previous', 'current'}:
        raise ValueError('Missing a native album-directory comparison.')
    for kind, data in results.items():
        old = kind == 'previous'
        revision = control['revision'] if old else inputs['revision']
        worker_sha = control['workerSha256'] if old else inputs['files']['app/immich-folder-watch-worker.exe']
        if (data['previous'] is not old or data['sourceRevision'] != revision or data['workerSha256'] != worker_sha
                or not data['tempRemoved'] or data['at512']['report']['failed']
                or bool(data['at513']['report']['failed']) != old
                or not old and (not data['ownership'] or data['afterRestart']['report']['unchanged'] != 3)):
            raise RuntimeError(f'The {kind} album-directory comparison differs from its verified package or expected outcome.')
    for kind, data in results.items():
        write_json(output / ('large-album-directories-' + kind + '.json'), data)
    original = output/'native-com1-albums.json'
    original.write_bytes(payload)
    stats['nativeAlbumsSha256'] = bootstrap.digest(original)
    stats['albumComparisonAccepted'] = True


def save_inventory_results(output, inputs, stats, details):
    payload = base64.b64decode(details, validate=True)
    record = json.loads(payload)
    control, runs = inputs['syncInventoryControl'], record['runs']
    if (record['nonce'] != control['nonce'] or list(runs) != ['previous', 'current']
            or len(record['guidedSha256']) != 64):
        raise ValueError('Different inventory job or worker order.')
    old, current = runs.values()
    worker = 'app/immich-folder-watch-worker.exe'
    for data, previous, revision, digest in ((old, True, control['revision'], control['workerSha256']),
                                             (current, False, inputs['revision'], inputs['files'][worker])):
        if (data['previous'] is not previous or data['sourceRevision'] != revision or data['workerSha256'] != digest
                or data['tempRemoved'] is not True or (data['controlEntries'], data['initialEntries']) != (100000, 100001)
                or (data['controlScan']['uploaded'], data['controlScan']['failed']) != (1, 0)):
            raise ValueError('Unexpected packaged worker or 100,000-entry boundary control.')
    first, reopened, removed = old['firstScan'], current['reopened'], current['localDeletion']
    if (not first['failed'] or first['uploaded'] or 'directory enumeration limit reached' not in str(first['errors'])
            or (current['firstScan']['uploaded'], current['firstScan']['failed']) != (1, 0)
            or (current['download']['downloaded'], current['download']['failed']) != (1, 0)
            or not current['incomplete']['failed'] or current['deletes'] or current['originals'] != ['remote-id']
            or [reopened[k] for k in ('uploaded','downloaded','failed','unchanged')] != [0,0,0,2]
            or [r[:4] for r in current['mappings']] != [['local.jpg','local-id',0,0],['remote.jpg','remote-id',1,0]]
            or len(current['localFileIds']) != 2 or not all(current['localFileIds'])
            or current['localFileIds'][0] == current['localFileIds'][1] or not current['clock']
            or removed['actualEntriesAtRefusal'] <= 100000 or removed['remainingEntries'] != 99999
            or 'directory enumeration limit reached' not in str(removed['refused']['errors'])
            or removed['recovered']['failed'] or removed['trash'] != ['local-id']):
        raise ValueError('Unexpected large-mirror transfer, reopened mapping or local deletion result.')
    for kind, data in runs.items():
        write_json(output / ('large-sync-inventory-' + kind + '.json'), data)
    original = output/'native-com1-inventory.json'
    original.write_bytes(payload)
    stats['nativeInventorySha256'] = bootstrap.digest(original)
    stats['inventoryGuidedSha256'] = record['guidedSha256']


def starting_budget(root, guest_ram_mib=DEFAULT_GUEST_RAM_MIB):
    max_file = min(int(11.25*GIB), shutil.disk_usage(root).free - int(3.35*GIB))
    if bootstrap.available() < 10*GIB + guest_ram_mib*MIB or max_file < 9*GIB:
        raise RuntimeError('Insufficient starting headroom for setup on the private tmpfs.')
    return max_file


def guest_and_host_reserve(guest_ram_mib):
    """Keep the host's 4.8 GiB reserve and 0.75 GiB for QEMU beside the guest RAM."""
    return int(5.55*GIB) + guest_ram_mib*MIB


def encrypted_headroom(root, staging=0, guest_ram_mib=DEFAULT_GUEST_RAM_MIB):
    """Reserve room for the guest and staging media when the disk lives on local storage."""
    if (bootstrap.available() < guest_and_host_reserve(guest_ram_mib) + staging
            or shutil.disk_usage(root).free < int(3.45*GIB) + staging):
        raise RuntimeError('Insufficient memory or tmpfs space for the desktop and its staging media.')


def compressed_budget(root, guest_ram_mib, cap_bytes, minimum):
    cap = min(starting_budget(root, guest_ram_mib),
              bootstrap.available() - guest_and_host_reserve(guest_ram_mib))
    if cap_bytes is not None:
        cap = min(cap, cap_bytes)
    cap -= cap % os.sysconf('SC_PAGE_SIZE')
    if cap < minimum:
        raise RuntimeError(f'Compressed desktop needs a {minimum}-byte budget; only {cap} bytes available.')
    return cap


@contextmanager
def independent_guard(root, output, group, disk=None):
    with ExitStack() as stack:
        identity = os.pidfd_open(group)
        stack.callback(os.close,identity)
        read, write = os.pipe()
        stack.callback(os.close,read)
        lease = stack.enter_context(os.fdopen(write, 'wb', buffering=0))
        args = [sys.executable,'-IB',HERE/'reserve_watch.py',str(group),str(identity),str(read),
                root,output/'resource-watcher-stop.json']
        fds = [read,identity]
        if disk is not None:
            receipt, ready = os.pipe()
            stack.callback(os.close,receipt)
            fds.extend([disk.reserve_fd,ready])
            args.extend(map(str,(disk.reserve_fd,disk.reserve_bytes,ready)))
        try:
            proc = subprocess.Popen(args,pass_fds=fds)
        finally:
            if disk is not None:
                os.close(ready)
        try:
            if disk is not None and (not select.select([receipt],[],[],5)[0] or os.read(receipt,1) != b'1'):
                raise RuntimeError('The independent disk and memory guard did not confirm the reserve.')
            yield proc
        finally:
            lease.close()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=3)


def send_standard_login(monitor, console_login):
    """Use only after the operator confirms the disposable account's login field."""
    for char in console_login:
        keys = (['shift'] if char.isupper() else []) + [char.lower()]
        monitor.call('send-key', {'keys':[{'type':'qcode','data':key} for key in keys], 'hold-time':30})
        time.sleep(.09)
    monitor.call('send-key', {'keys':[{'type':'qcode','data':'ret'}]})


def shutdown_events(path):
    events = list(map(json.loads, path.read_text().splitlines()))
    for event in events:
        if event['event'] in ('BLOCK_IO_ERROR', 'GUEST_PANICKED'):
            raise RuntimeError('Unhealthy Windows guest: ' + event['event'])
    return [event['data'] for event in events if event['event'] == 'SHUTDOWN']


def observe(root, output, iso, inputs, stats, requested, backend, console_login=None):
    encrypted = stats['storage'] == 'encrypted-local'
    guest_ram_mib = stats['ramMiB']
    drive = 'format=qcow2,file=system.qcow2'
    disk_options = ()
    if encrypted:
        encrypted_headroom(root, guest_ram_mib=guest_ram_mib)
        drive = backend.drive
        disk_options = backend.qemu_args
        max_file = backend.max_file_bytes
    else:
        max_file = starting_budget(root, guest_ram_mib)
    if backend is not None and not encrypted:
        nbd = 'file.driver=nbd,file.server.type=unix,file.server.path=' + str(backend.socket_path)
        info = subprocess.check_output(['qemu-img','info','--output=json','--image-opts','driver=raw,'+nbd],text=True)
        if json.loads(info)['virtual-size'] != 42*GIB:
            raise RuntimeError('The compressed memory export has the wrong logical size.')
        drive = 'format=raw,' + nbd
    stats.update(diskFileLimit=max_file, vcpus=2, network='none', logicalDiskGiB=42,
                 imageIndex=2, compact=stats['storage'] == 'qcow2', minHostAvailable=bootstrap.available(),
                 minTmpfsFree=shutil.disk_usage(root).free, maxDiskAllocated=0)
    display = inputs['trial'] == 'product-display'
    use_rdp = bool(inputs.get('serviceRdpGuard') or inputs.get('wpfRdpGuard') or display)
    reboot = None
    if inputs.get('msiReboot'):
        if not (encrypted and iso and console_login and not use_rdp and inputs['trial'] == 'prototype-msi'
                and inputs.get('msiSystemUcrt') is True and 'prototype_msi_reboot.py' in inputs['msiBuildInputs']):
            raise ValueError('Unexpected MSI reboot guest configuration.')
        reboot = runpy.run_path(str(HERE/'msi_resume_host.py'))
    if use_rdp:
        stats['network'] = 'restrict=on, loopback RDP only'
    started = time.monotonic()
    early = ExitStack()
    pid, channel, release = launch(root, iso, max_file, drive, inputs['trial'], disk_options,
                                   guest_ram_mib=guest_ram_mib, service_rdp_guard=use_rdp,
                                   wpf_setup='wpfSetup' in inputs,
                                   service_peer=bool({'service-successor.json','service-portable.json'} & inputs.get('msiBuildInputs', {}).keys()),
                                   hot_space='firstStartControl' in inputs or 'spaceVolume' in inputs.get('hotJournalControl', {}))
    try:
        with (os.fdopen(release,'wb',buffering=0) if encrypted else nullcontext()) as start, os.fdopen(channel,'rb') as handoff:
            if handoff.read(1) != b'1':
                raise RuntimeError('The launch helper did not acquire its process group.')
            if encrypted:
                guard = early.enter_context(independent_guard(root, output, pid, backend))
                start.write(b'1')
        while not (root / 'monitor.sock').exists():
            if requested:
                raise InterruptedError(f'Supervisor received {requested[0]}.')
            if exited(pid) or time.monotonic()-started > 20:
                raise RuntimeError('The new offline guest did not start.')
            time.sleep(.2)
        with ExitStack() as stack, (output/'resources.jsonl').open('x') as history:
            monitor = Monitor(root, output, stack)
            memory = monitor.call('query-memory-size-summary')
            stats['qemuMemory'] = memory
            if memory['base-memory'] != guest_ram_mib*MIB or memory.get('plugged-memory', 0) != 0:
                raise RuntimeError('QEMU did not start with the requested fixed guest RAM.')
            if not encrypted:
                guard = stack.enter_context(independent_guard(root, output, pid)) if backend is not None else None
            next_log, next_screen, stop = 0, 0, None
            result = None
            rdp_client = None
            def shutdown_guest():
                stats['shutdownAcknowledged'] = bootstrap.request_guest_shutdown(root)
                if not stats['shutdownAcknowledged']:
                    monitor.call('system_powerdown')
                return time.monotonic()

            def stop_failed_rdp(reason):
                nonlocal stop
                if stop is None:
                    stats['rdpError'] = reason
                    stop = shutdown_guest()

            while True:
                if rdp_client is not None and stop is None:
                    reason = rdp['failure_before_shutdown'](rdp_client.poll(), bool(stats.get('observerFailures')),
                                                           (root/'finish-rdp-trial').is_file())
                    if reason is not None:
                        stop_failed_rdp(reason)
                if requested:
                    raise InterruptedError(f'Supervisor received {requested[0]}.')
                elapsed = time.monotonic()-started
                if stats['storage'] == 'encrypted-local':
                    sample = backend.sample()
                    disk = sample['allocatedBytes']
                    measured = dict(storageCurrent=disk, fileLength=sample['fileLength'], freeDiskBytes=sample['freeDiskBytes'])
                    storage_full = (sample['fileLength'] > max_file - 64*1024**2
                                    or sample['freeDiskBytes'] < backend.reserve_bytes)
                    stats['minDiskFree'] = min(stats.get('minDiskFree',sample['freeDiskBytes']),sample['freeDiskBytes'])
                    stats['maxDiskFileLength'] = max(stats.get('maxDiskFileLength',0), sample['fileLength'])
                elif backend is not None:
                    sample = backend.sample()
                    disk = sample['currentBytes']
                    measured = dict(storageCurrent=disk, storagePeak=sample['peakBytes'], storageSwap=sample['swapBytes'],
                                    storageEvents=sample['events'])
                    storage_limit = stats['storageLimitBytes']
                    storage_full = disk > storage_limit - 64*1024**2
                    stats['storagePeakBytes'] = max(stats.get('storagePeakBytes',0), sample['peakBytes'])
                    if sample['swapBytes'] or sample['events'].get('oom_kill'):
                        raise RuntimeError('The compressed disk exhausted its hard memory limit or used swap.')
                else:
                    image = (root/'system.qcow2').stat()
                    disk = image.st_blocks * 512
                    measured = dict(allocatedDisk=disk, diskFileLength=image.st_size)
                    storage_full = image.st_size > max_file - 64*1024**2
                    stats['maxDiskFileLength'] = max(image.st_size,stats.get('maxDiskFileLength',0))
                free = shutil.disk_usage(root).free
                memory = bootstrap.available()
                stats['minHostAvailable'] = min(memory,stats['minHostAvailable'])
                stats['minTmpfsFree'] = min(free,stats['minTmpfsFree'])
                stats['maxDiskAllocated'] = max(disk,stats['maxDiskAllocated'])
                if elapsed >= next_log:
                    history.write(json.dumps(dict(seconds=round(elapsed), **measured,
                                                  freeTmpfs=free, availableHost=memory))+'\n')
                    history.flush()
                    next_log = elapsed + 10
                if memory < 4.65*GIB or free < 3.35*GIB or storage_full:
                    stats['resourceAtStop'] = dict(availableHost=memory, freeTmpfs=free, **measured)
                    raise RuntimeError('Setup reached the reserved host resources.')
                if guard and guard.poll() is not None:
                    stats['reserveWatcherExit'] = guard.returncode
                    if guard.returncode or not exited(pid):
                        raise RuntimeError('The independent resource monitor stopped or reached its reserve.')
                # serial_records replays the complete COM1 stream on each poll.
                signout_seen = False
                records = serial_records(root, inputs['trial'])
                if reboot and stop is None and not exited(pid):
                    if not stats.get('reloginRequested') and (root/'enter-standard-login').exists():
                        raise ValueError('Early MSI sign-in marker.')
                    records = list(records)
                    monitor.call('query-status')  # Drain RESET events before checking the two logins.
                    try:
                        reboot['poll'](output, inputs, stats, records)
                    except (AssertionError, KeyError, TypeError, ValueError, RuntimeError) as error:
                        stats['productObserverError'] = str(error) or 'Rejected the MSI restart evidence.'
                        stop = shutdown_guest()
                        continue
                for phase, details in records:
                    if inputs['trial'] == 'session-end':
                        if phase == b'RELOGIN':
                            if signout_seen or 'desktop' not in stats:
                                raise ValueError('Unexpected console sign-out sequence.')
                            signout_seen = True
                        elif phase == b'READY' and signout_seen:
                            if 'secondDesktop' not in stats:
                                stats['secondDesktop'] = json.loads(details)
                                write_json(output/'second-desktop.json', stats['secondDesktop'])
                            elif stats['secondDesktop'] != json.loads(details):
                                raise ValueError('Unexpected further console login.')
                    if phase == b'RELOGIN' and console_login and not stats.get('reloginRequested'):
                        stats['reloginRequested'] = json.loads(details)
                        write_json(output/'relogin-requested.json', stats['reloginRequested'])
                    if phase in (b'HOT-GUI', b'HOT-REPLAY') and 'hotJournalControl' in inputs:
                        target = output / (phase.decode().lower() + '-completed.json')
                        if not target.exists():
                            raw = base64.b64decode(details, validate=True)
                            gui = json.loads(raw)
                            validate_result({k:v for k,v in inputs.items() if k != 'hotJournalControl'}, stats['desktop'], gui)
                            if phase == b'HOT-REPLAY':
                                runpy.run_path(str(HERE/'hot_handover.py'))['verify'](inputs, gui)
                            target.write_bytes(raw)
                    if (phase == b'GUIDED' and inputs['trial'] in GUIDED_STAGES
                            and any(k in inputs for k in ('albumControl','syncInventoryControl','membershipControl')) and not stats.get('guidedResultPreserved')):
                        gui = json.loads(base64.b64decode(details, validate=True))
                        validate_result(inputs, stats['desktop'], gui)
                        name = ('guided-before-membership.json' if 'membershipControl' in inputs else
                                'guided-before-inventory.json' if 'syncInventoryControl' in inputs else 'guided-before-albums.json')
                        write_json(output/name, gui)
                        stats['guidedResultPreserved'] = True
                    if phase == b'MEMBERSHIP-TRACE' and inputs['trial']=='guided-handover' and 'membershipControl' in inputs:
                        attempt,encoded=details.split(b' ',1)
                        if attempt not in (b'1',b'2',b'3',b'4'):
                            raise ValueError('Invalid membership diagnostic attempt number.')
                        target = output/('membership-trace-'+attempt.decode('ascii')+'.json')
                        if not target.exists():
                            raw_trace = base64.b64decode(encoded,validate=True)
                            document = json.loads(raw_trace)
                            if document['sourceRevision']!=inputs['revision'] or document['nonce']!=inputs['membershipControl']['nonce']:
                                raise ValueError('The membership diagnostic belongs to a different job.')
                            target.write_bytes(raw_trace)
                    if phase == b'ALBUMS' and 'albumControl' in inputs and not stats.get('albumComparisonAccepted'):
                        save_album_results(output, inputs, stats, details)
                    if phase == b'INVENTORY' and 'syncInventoryControl' in inputs and not stats.get('nativeInventorySha256'):
                        save_inventory_results(output, inputs, stats, details)
                    if (phase == b'MEMBERSHIP' and inputs['trial']=='guided-handover' and 'membershipControl' in inputs
                            and 'nativeMembershipSha256' not in stats):
                        save_guided_membership(output, inputs, stats, details)
                    if phase == b'MSI' and inputs['trial'] in SHIPPING_STAGES:
                        record = json.loads(details)
                        stage = record['stage']
                        if stage not in SHIPPING_STAGES[inputs['trial']]:
                            raise ValueError('Unexpected shipping MSI receipt.')
                        receipts = stats.setdefault('shippingReceipts',{})
                        if receipts.setdefault(stage,record) != record:
                            raise RuntimeError('The shipping MSI receipt changed during the trial.')
                    if phase == b'SNAPSHOT' and inputs['trial'] == 'snapshot-base':
                        if not stats.get('seedEjected'):
                            raise RuntimeError('Snapshot requested before ejecting the setup disc.')
                        stats['snapshotRequested'] = True
                        stop = stop or time.monotonic()
                    if phase in (b'PROVISION', b'RESTART', b'READY'):
                        stats['lastPhase'] = phase.decode()
                    if phase == b'RELEASE-SEED' and not stats.get('seedEjected'):
                        monitor.call('eject',{'id':'seed-disc','force':True})
                        (root/'seed.iso').unlink()
                        stats['seedEjected'] = True
                    if phase == b'READY' and 'desktop' not in stats:
                        stats['desktop'] = json.loads(details)
                        if inputs['trial'] == 'product-budget':
                            stats['budgetInstalledBeforeLogin'] = 'install' in stats.get('shippingReceipts', {})
                        if use_rdp:
                            rdp = product_observer('product-display') if display else runpy.run_path(str(HERE/'service_rdp.py'))
                            rdp_client = stack.enter_context(rdp['client'](monitor, root, stats['desktop'], console_login))
                        write_json(output / 'desktop-ready.json', dict(desktop=stats['desktop'], scratch=str(root),
                                   availableHost=memory, freeTmpfs=free, elapsedSeconds=elapsed))
                    if phase == b'ATTEMPT' and inputs['trial'] == 'product-budget':
                        stats['budgetAttempt'] = details.decode('ascii')
                    if phase == b'OBSERVER64':
                        failed, encoded = details.split(b' ',1)
                        if failed not in (b'1',b'2',b'3'):
                            raise ValueError('Invalid observer attempt number.')
                        attempt = failed.decode()
                        failures = stats.setdefault('observerFailures',{})
                        if attempt not in failures:
                            failures[attempt] = base64.b64decode(encoded, validate=True).decode('utf-8')
                            write_json(output/f'observer-failure-{attempt}.json',failures[attempt])
                    if phase in (b'ERROR', b'ERROR64'):
                        diag = base64.b64decode(details, validate=True) if phase == b'ERROR64' else details
                        message = diag.decode('utf-8', errors='replace')
                        if (inputs['trial'] in PRODUCT_UI or guided_observer(inputs)) and 'desktop' in stats:
                            stats['productObserverError'] = message
                            if stop is None:
                                stop = shutdown_guest()
                            continue
                        if inputs['trial'] == 'product-budget' and 'desktop' in stats:
                            stats['productBudgetAccepted'] = False
                            stats['productBudgetError'] = message
                            if stop is None:
                                stop = shutdown_guest()
                            continue
                        if rdp_client is None:
                            raise RuntimeError(message)
                        stop_failed_rdp(message)
                    check_login = inputs.get('portableUpdate', {}).get('checkConnectionDetails')
                    check_tray = inputs.get('portableUpdate', {}).get('checkTrayRestart')
                    check_language = inputs.get('portableUpdate', {}).get('checkBuildLanguage')
                    check_cleanup = inputs.get('portableUpdate', {}).get('checkCleanupPermissions')
                    check_realtime = inputs.get('portableUpdate', {}).get('checkRealtimeHistory')
                    if (inputs.get('checkUploadNewReplacement') and phase in (b'NTFS-UPLOAD-NEW', b'NTFS-UPLOAD-FAILURE')
                            and 'uploadNewReplacementAccepted' not in stats):
                        try:
                            payload = base64.b64decode(details, validate=True)
                            if len(payload) > 32768:
                                raise ValueError('Unexpected NTFS comparison length.')
                            if phase == b'NTFS-UPLOAD-FAILURE':
                                raise ValueError(payload.decode('utf-8', errors='replace'))
                            (output/'native-ntfs-upload-new.json').write_bytes(payload)
                            worker_sha = inputs['files']['app/immich-folder-watch-worker.exe']
                            runpy.run_path(str(HERE/'ntfs_upload_new.py'))['verify'](json.loads(payload), worker_sha)
                        except (AssertionError, KeyError, TypeError, IndexError, ValueError) as error:
                            write_json(output/'ntfs-upload-new-failure.json', str(error))
                            stats['uploadNewReplacementAccepted'] = False
                        else:
                            stats['uploadNewReplacementAccepted'] = True
                    if check_realtime and phase == b'REALTIMEHISTORY' and 'realtimeHistoryAccepted' not in stats:
                        payload = base64.b64decode(details, validate=True)
                        if len(payload) > 32768:
                            raise ValueError('Unexpected packaged worker observation size.')
                        (output/'native-realtime-result.json').write_bytes(payload)
                        try:
                            report = json.loads(payload)
                            runpy.run_path(str(QA/'realtime_history_pair.py'))['verify'](inputs, report)
                        except (AssertionError, KeyError, TypeError, ValueError) as error:
                            write_json(output/'realtime-history-failure.json', f'Worker report validation: {type(error).__name__} {error}')
                            stats['realtimeHistoryAccepted'] = False
                        else:
                            stats['realtimeHistoryAccepted'] = True
                    if check_realtime and phase == b'REALTIMEFAILURE' and 'realtimeHistoryAccepted' not in stats:
                        write_json(output/'realtime-history-failure.json', base64.b64decode(details, validate=True).decode('utf-8'))
                        stats['realtimeHistoryAccepted'] = False
                    check_target = 'logTargetControl' in inputs and 'portableUpdate' in inputs
                    if (check_login or check_tray or check_language or check_realtime or check_target or check_cleanup) and phase == b'LOGINPROOF' and 'portableLoginSession' not in stats:
                        login_bytes = base64.b64decode(details, validate=True)
                        login = json.loads(login_bytes)
                        record_desktop_result(inputs, stats, login)
                        (output/'portable-signin.json').write_bytes(login_bytes)
                        stats['portableLoginSession'] = login['windowsLogin']['session']
                        stats['portableLoginExplorer'] = login['windowsLogin']['explorer']
                        if check_cleanup:
                            stats['portableLoginTarget'] = login['windowsLogin']['startupTarget']
                            stats['portableLoginSha256'] = hashlib.sha256(login_bytes).hexdigest()
                    if (check_cleanup and phase in (b'CLEANUPPERMISSIONS', b'CLEANUPFAILURE')
                            and 'cleanupPermissionsAccepted' not in stats):
                        save_cleanup_permissions(output, inputs, stats, phase, details)
                    if check_target and phase == b'LOGTARGET':
                        payload = base64.b64decode(details, validate=True)
                        observation = json.loads(payload)
                        validate_result(dict(inputs, trial='log-target'),
                                        dict(stats['desktop'], session=stats['portableLoginSession']), observation)
                        (output/'windows-foreign-log-target.json').write_bytes(payload)
                        stats['logTargetAccepted'] = True
                    if check_target and phase == b'LOGTARGETFAILURE':
                        failure = base64.b64decode(details, validate=True).decode('utf-8')
                        write_json(output/'log-target-failure.json', failure)
                        stats['logTargetAccepted'] = False
                    if check_login and phase == b'CONNECTIONDETAILS' and 'connectionDetailsAccepted' not in stats:
                        observation = json.loads(base64.b64decode(details, validate=True))
                        validate_result(dict(inputs, trial='connection-details'),
                                        dict(stats['desktop'], session=stats['portableLoginSession']), observation)
                        write_json(output/'connection-details.json', observation)
                        stats['connectionDetailsAccepted'] = True
                    if check_language and phase == b'BUILDLANGUAGE' and 'buildLanguageAccepted' not in stats:
                        observation = json.loads(base64.b64decode(details, validate=True))
                        login = json.loads((output/'portable-signin.json').read_bytes())['windowsLogin']
                        verify = runpy.run_path(str(QA/'shipping-handover/windows/build_language.py'))['verify']
                        verify(observation, inputs['revision'], login, inputs['files']['app/immich-folder-watch.exe'])
                        write_json(output/'build-language.json', observation)
                        stats['buildLanguageAccepted'] = True
                    if check_language and phase == b'LANGUAGEFAILURE':
                        failure = base64.b64decode(details, validate=True).decode('utf-8')
                        write_json(output/'build-language-failure.json', failure)
                        stats['buildLanguageAccepted'] = False
                    if check_tray and phase == b'TRAYRESTART':
                        observation = json.loads(base64.b64decode(details, validate=True))
                        tray_inputs = {k:v for k,v in inputs.items() if k != 'consumerSha256'}
                        desktop = dict(stats['desktop'], session=stats['portableLoginSession'], explorer=stats['portableLoginExplorer'])
                        validate_result(dict(tray_inputs, trial='tray-restart'), desktop, observation)
                        write_json(output/'tray-restart.json', observation)
                        stats['trayRestartAccepted'] = True
                    if check_tray and phase == b'TRAYFAILURE':
                        failure = base64.b64decode(details, validate=True).decode('utf-8')
                        write_json(output/'tray-restart-failure.json', failure)
                        stats['trayRestartAccepted'] = False
                    if phase == b'RESULT' and result is None and 'rdpError' not in stats:
                        if reboot and stop is not None:
                            continue
                        if check_language and 'buildLanguageAccepted' not in stats:
                            raise RuntimeError('Missing the build and language observation after Windows sign-in.')
                        if check_tray and 'trayRestartAccepted' not in stats:
                            raise RuntimeError('Missing the tray outcome after the verified Windows sign-in.')
                        if check_login and not stats.get('connectionDetailsAccepted'):
                            raise RuntimeError('Missing connection check in the signed-in desktop session.')
                        result = save_result(output, inputs, stats, details)
                        stop = shutdown_guest()
                if exited(pid):
                    if guard:
                        stats['reserveWatcherExit'] = guard.wait(timeout=5)
                        if stats['reserveWatcherExit'] != 0:
                            raise RuntimeError('The independent resource monitor stopped the guest.')
                    exit_record = os.waitid(os.P_PID, pid, os.WEXITED | os.WNOWAIT)
                    stats['helperExit'] = dict(code=exit_record.si_code, status=exit_record.si_status)
                    try:
                        monitor.drain()
                    except (ConnectionResetError, BrokenPipeError):
                        pass
                    stats['shutdownEvents'] = shutdown_events(output / 'qmp.jsonl')
                    if exit_record.si_code != os.CLD_EXITED or exit_record.si_status != 0:
                        raise RuntimeError('The desktop test completed but the QEMU helper exited abnormally.')
                    if not any(event.get('guest') is True and event.get('reason')=='guest-shutdown'
                               for event in stats['shutdownEvents']):
                        raise RuntimeError('The desktop test completed without a confirmed guest shutdown.')
                    if inputs['trial'] == 'snapshot-base':
                        phases = [phase for phase, _ in serial_records(root)]
                        expected = [b'PROVISION', b'RELEASE-SEED', b'SNAPSHOT']
                        if 'wpfSetup' in inputs:
                            expected.insert(1, b'MSI')
                        if not stats.get('snapshotRequested') or phases != expected:
                            raise RuntimeError('Unexpected Windows state before the first desktop login.')
                        return
                    if result is None:
                        raise RuntimeError(stats.get('productObserverError') or stats.get('productBudgetError') or stats.get('rdpError', 'The guest exited before producing the UI result.'))
                    return
                limit = 50*60 if inputs['trial'] in (*DEFERRED_OBSERVERS, *PRODUCT_UI) else 35*60
                if inputs['trial'] == 'product-budget':
                    # The 200-minute desktop observer starts only after Windows setup.
                    limit = 240*60
                elif ('syncInventoryControl' in inputs or
                      (inputs['trial'] == 'ntfs-unlink' and 'albumHistoryInputs' in inputs['unlinkWorkspace'])):
                    limit = 75*60
                if elapsed >= limit or (stop and time.monotonic()-stop>105):
                    raise TimeoutError('The bounded setup or shutdown time expired.')
                if elapsed >= next_screen and 'desktop' not in stats and not stop:
                    monitor.call('screendump',{'filename': str(root/'screen.ppm')})
                    next_screen = elapsed+20
                retry = root / 'retry-ui'
                load_observer = root / 'load-observer'
                if inputs['trial'] in DEFERRED_OBSERVERS and load_observer.exists() and 'observerDiscSha256' not in inputs:
                    load_observer.unlink()
                    inputs['files'].update(observer_files(root/'job', inputs['trial'], output,
                                                          checkpoint_return='checkpointReturn' in inputs,
                                                          contrast='contrast' in inputs,
                                                          compare_albums='albumControl' in inputs,
                                                          compare_inventory='syncInventoryControl' in inputs,
                                                          compare_membership='membershipControl' in inputs and inputs['trial']=='guided-handover',
                                                          compare_rollback='rollbackControl' in inputs,
                                                          first_start='firstStartControl' in inputs, runtime_control='runtimeControl' in inputs, portable_update='portableUpdate' in inputs,
                                                          check_realtime_history=bool(inputs.get('portableUpdate', {}).get('checkRealtimeHistory')),
                                                          log_target='logTargetControl' in inputs,
                                                          service_inputs=inputs.get('msiBuildInputs', {}), service_profile_guards=inputs.get('serviceProfileGuards', False),
                                                          check_upload_new_replacement=inputs.get('checkUploadNewReplacement', False),
                                                          check_build_language=bool(inputs.get('portableUpdate', {}).get('checkBuildLanguage')),
                                                          check_cleanup_permissions=bool(inputs.get('portableUpdate', {}).get('checkCleanupPermissions')),
                                                          check_tray_restart=bool(inputs.get('portableUpdate', {}).get('checkTrayRestart')),
                                                          check_encoded_inventory=bool(inputs.get('portableUpdate', {}).get('checkEncodedInventory')),
                                                          check_login_peer=bool(inputs.get('portableUpdate', {}).get('checkLoginPeer')),
                                                          check_login_connection=bool(inputs.get('portableUpdate', {}).get('checkConnectionDetails')),
                                                          compare_batch='batchControl' in inputs, compare_hot='hotJournalControl' in inputs))
                    if inputs['trial'] == 'three-folders':
                        inputs['photoSha256'] = json.loads((output/'media-digests.json').read_bytes())
                    seal_job(root,inputs,'guided.iso')
                    monitor.call('blockdev-change-medium',{'id':'retry-disc','filename':str(root/'guided.iso'),
                                                          'format':'raw','read-only-mode':'read-only'})
                    write_json(output/'inputs.json',inputs)
                failures = stats.get('observerFailures',{})
                supplied = stats.setdefault('retryInputs',{})
                next_attempt = str(len(supplied)+2)
                if inputs['trial'] != 'product-budget' and 'wpfRdpGuard' not in inputs and retry.exists() and str(len(supplied)+1) in failures and int(next_attempt) <= 4:
                    retry.unlink()
                    directory = root / ('retry-inputs-'+next_attempt)
                    supplied[next_attempt] = observer_files(directory, inputs['trial'], output,
                                                            checkpoint_return='checkpointReturn' in inputs,
                                                            contrast='contrast' in inputs,
                                                            compare_albums='albumControl' in inputs,
                                                            compare_inventory='syncInventoryControl' in inputs,
                                                            compare_membership='membershipControl' in inputs and inputs['trial']=='guided-handover',
                                                            compare_rollback='rollbackControl' in inputs,
                                                            first_start='firstStartControl' in inputs, runtime_control='runtimeControl' in inputs, portable_update='portableUpdate' in inputs,
                                                            check_realtime_history=bool(inputs.get('portableUpdate', {}).get('checkRealtimeHistory')),
                                                            log_target='logTargetControl' in inputs,
                                                            service_inputs=inputs.get('msiBuildInputs', {}), service_profile_guards=inputs.get('serviceProfileGuards', False),
                                                            check_upload_new_replacement=inputs.get('checkUploadNewReplacement', False),
                                                            check_build_language=bool(inputs.get('portableUpdate', {}).get('checkBuildLanguage')),
                                                            check_cleanup_permissions=bool(inputs.get('portableUpdate', {}).get('checkCleanupPermissions')),
                                                            check_tray_restart=bool(inputs.get('portableUpdate', {}).get('checkTrayRestart')),
                                                            check_encoded_inventory=bool(inputs.get('portableUpdate', {}).get('checkEncodedInventory')),
                                                            check_login_peer=bool(inputs.get('portableUpdate', {}).get('checkLoginPeer')),
                                                            check_login_connection=bool(inputs.get('portableUpdate', {}).get('checkConnectionDetails')),
                                                            compare_batch='batchControl' in inputs, compare_hot='hotJournalControl' in inputs)
                    if inputs['trial'] in GUIDED_STAGES:
                        stage_guided_retry(root, inputs, directory, supplied[next_attempt])
                    write_json(directory/'manifest.json', manifest(inputs, supplied[next_attempt]))
                    dvd = root / ('retry-'+next_attempt+'.iso')
                    make_dvd(dvd, 'IFWGUIR0'+next_attempt, directory)
                    monitor.call('blockdev-change-medium',{'id':'retry-disc','filename': str(dvd),
                                                          'format':'raw','read-only-mode':'read-only'})
                # Submit the disposable password only after the operator observes
                # this account's secure login field. It never enters a receipt.
                unlock = root/'enter-standard-login'
                if reboot and unlock.exists() and (stop is not None or not stats.get('reloginRequested')):
                    raise ValueError('Unexpected MSI sign-in request outside the verified restart.')
                if console_login and stats.get('reloginRequested') and unlock.is_file():
                    if reboot:
                        reboot['confirm_login'](stats, unlock)
                    unlock.unlink()
                    send_standard_login(monitor, console_login)
                    if reboot:
                        stats['msiReboot']['loginSent'] = True
                if iso is not None and (elapsed < 9 or (root/'continue-setup').exists()):
                    key = 'spc' if elapsed<9 else 'ret'
                    (root/'continue-setup').unlink(missing_ok=True)
                    monitor.call('send-key',{'keys':[{'type':'qcode','data':key}]})
                if stop:
                    # Receive the OS power-off QMP event before the socket closes.
                    try:
                        monitor.drain()
                    except (ConnectionResetError, BrokenPipeError):
                        pass
                time.sleep(.5)
    finally:
        try:
            stop_group(pid)
        finally:
            early.close()
        stats['elapsedSeconds'] = round(time.monotonic()-started,1)
        if not reboot and not stats.get('uiResultAccepted') and 'productBudgetAccepted' not in stats:
            try:
                for phase, details in serial_records(root, inputs['trial']):
                    if phase == b'READY' and (inputs['trial'] != 'session-end' or 'desktop' not in stats):
                        stats['desktop'] = json.loads(details)
                    if phase == b'RESULT':
                        save_result(output, inputs, stats, details)
            except (ValueError, KeyError, RuntimeError) as error:
                stats['lateEvidenceError'] = str(error)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('windows_iso','python_zip','package','receipt','output'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--storage', choices=('qcow2','ram-zstd','encrypted-local'), default='qcow2')
    parser.add_argument('--guest-ram-mib', type=int, choices=(2048, 3072, 4096), default=DEFAULT_GUEST_RAM_MIB,
                        help='fixed Windows guest RAM in MiB (default 2048)')
    parser.add_argument('--trial', choices=('connection-history','connection-details','log-target','tray-restart','real-immich','paired-desktops','desktop-consumer','offline-membership',
                                          'membership-interruption','upload-new-in-place','ntfs-unlink','smb-loopback','album-selection','cleanup-permissions','product-budget',*PRODUCT_UI,*DEFERRED_OBSERVERS), default='connection-history')
    parser.add_argument('--log-target-control', nargs=2, type=Path, metavar=('OLD_ZIP','OLD_RECEIPT'),
                        help='Compare the archived worker before the foreign-target editor trial')
    parser.add_argument('--check-tray-restart', action='store_true',
                        help='Exercise the native Restart command after verifying the portable update at Windows sign-in.')
    parser.add_argument('--consumer-build', type=Path, help='Independent desktop x64 compiler output directory')
    parser.add_argument('--msi',type=Path,help='Archived shipping WPF 3.0.4 x64 MSI')
    parser.add_argument('--powershell',type=Path,help='Archived PowerShell 7.7.0 x64 ZIP for the WPF tray observer')
    parser.add_argument('--contrast', action='store_true',
                        help='Check Windows contrast pixels in the ordinary editor and WPF prompt before confirming import.')
    parser.add_argument('--installed-profile', action='store_true',
                        help='Import the retired WPF profile using the registered successor and return its export to WPF.')
    parser.add_argument('--check-upload-new-replacement', action='store_true',
                        help='Also verify a same-size, same-time replacement with the portable worker on NTFS.')
    parser.add_argument('--service-rdp-guard', action='store_true',
                        help='Also refuse the first import from a simultaneous RDP session of the same standard account.')
    parser.add_argument('--service-profile-guards', action='store_true',
                        help='Check a prior blank desktop, quarantined WPF history and explicit login repair during service migration.')
    parser.add_argument('--connected-service',action='store_true',help='Use one private Immich server for the running released service and installed Rust successor.')
    parser.add_argument('--minor-update', nargs=2, type=Path, metavar=('NEXT_ZIP', 'ARCHIVED_MSI_DIRECTORY'),
                        help='Update the installed and imported 3.0.5 Rust profile to the approved 3.0.6 package.')
    parser.add_argument('--minor-shortcut-starts', action='store_true',
                        help='Open the installed Start menu shortcut from the standard desktop during both normal installer transactions.')
    parser.add_argument('--minor-guard-client', type=Path, metavar='COMPILER_ZIP',
                        help='Bind the native update client to the exact 3.0.6 MSI and run it inside the guest.')
    parser.add_argument('--minor-guard-probe', action='store_true',
                        help='Qualify an NTFS directory admission guard on the private installed MSI update.')
    controls = parser.add_mutually_exclusive_group()
    controls.add_argument('--checkpoint-iso', type=Path,
                          help='Add the independent WPF return after transfer, deletion and date repair. '
                               'Use the pinned 77977c7 checkpoint reader DVD with guided-return.')
    controls.add_argument('--wpf-rdp-guard', action='store_true',
                          help='Run the packaged Rust worker opposite retained WPF in a second session of the same standard account.')
    controls.add_argument('--unlink-workspace', nargs=2, metavar=('WORKSPACE_ZIP','SHA256'),
                          help='Check NTFS unlink with the same-revision Windows workspace and its Actions digest.')
    controls.add_argument('--smb-workspace', nargs=2, metavar=('WORKSPACE_ZIP','SHA256'),
                          help='Check encrypted localhost UNC operations with the matching x64 workspace and Actions digest.')
    controls.add_argument('--upload-new-ntfs-inputs', nargs=2, type=Path, metavar=('MSI_KIT','INPUT_RECEIPT'),
                          help='Compare in-place changes on NTFS using the authenticated MSI inputs and portable ZIP.')
    controls.add_argument('--cutover-inputs', nargs=4, type=Path, metavar=('CLIENT_ZIP','WIX','UTIL','VC_REDIST'),
                          help='Exercise the bound native client with the actual shipping x64 MSI.')
    controls.add_argument('--rust-cutover-inputs', dest='cutover_inputs', nargs=3, type=Path,
                          metavar=('CLIENT', 'RECEIPT', 'TRIAL_MSI'),
                          help='Test the private Rust successor and its GNU LLVM client with the installed WPF profile.')
    controls.add_argument('--prototype-msi-inputs', nargs=4, type=Path, metavar=('OLD_ZIP','WIX','UTIL','VC_REDIST'),
                          help='Compare two locally built private prototype MSIs on the disposable desktop.')
    controls.add_argument('--prototype-candidate-inputs', nargs=5, type=Path,
                          metavar=('OLD_MSI','OLD_BUILD','NEW_MSI','NEW_BUILD','VC_REDIST'),
                          help='Exercise a pinned x64 MSI pair requiring the historical VC runtime.')
    controls.add_argument('--prototype-ucrt-inputs', dest='prototype_candidate_inputs', nargs=4, type=Path,
                          metavar=('OLD_MSI','OLD_BUILD','NEW_MSI','NEW_BUILD'),
                          help='Exercise a pinned LLVM-MinGW x64 MSI pair with the Windows system UCRT.')
    variant = parser.add_mutually_exclusive_group()
    variant.add_argument('--prototype-reboot', action='store_true',
                         help='Observe one 3010 upgrade and confirmed restart with --prototype-ucrt-inputs.')
    variant.add_argument('--prototype-clean', action='store_true',
                         help='Test a clean installation of the successor before the UCRT upgrade pair.')
    controls.add_argument('--prototype-event-update-inputs', nargs=7, type=Path,
                          metavar=('OLD_MSI','OLD_RECEIPT','WIX','UTIL','DLL','COMPILER','VC_REDIST'),
                          help='Update and repair the existing private event-log MSI from the verified x64 package.')
    controls.add_argument('--service-successor-inputs', nargs=5, metavar=('SERVICE_MSI','WIX','UTIL','VC_REDIST','RECEIPT_SHA256'),
                          help='Check a package-bound successor after the older service and a standard-user backup.')
    controls.add_argument('--service-portable-inputs', nargs=2, type=Path, metavar=('SERVICE_MSI','VC_REDIST'),
                          help='Check a portable service-profile migration after removal of the released 1.6.3 MSI.')
    controls.add_argument('--service-reference', nargs=2, type=Path, metavar=('SERVICE_MSI','WPF_MSI'),
                          help='Observe the two original Windows x64 installers and the explicit WPF service migration.')
    controls.add_argument('--prototype-event-log-inputs', nargs=6, type=Path,
                          metavar=('WIX','UTIL','VC_REDIST','MESSAGES_DLL','COMPILER_JSON','WPF_MSI'),
                          help='Check native installed messages, repair and WPF channel coexistence on the private guest.')
    parser.add_argument('--check-encoded-inventory', action='store_true',
                        help='exercise HTTP compression in the signed-in watcher and compare both packaged workers')
    parser.add_argument('--check-portable-login-peer', action='store_true',
                        help='Keep the isolated Immich server for a new upload by the signed-in portable watcher.')
    parser.add_argument('--check-launch-aliases', action='store_true',
                        help='Observe mixed-case hidden starts directly and through the portable starter after sign-in.')
    parser.add_argument('--check-realtime-history', action='store_true',
                        help='Compare the two packaged workers’ saved realtime activity before Windows signs out.')
    parser.add_argument('--check-cleanup-permissions', action='store_true',
                        help='Check upload cleanup permissions in separate profiles after portable Windows sign-in.')
    parser.add_argument('--check-build-language', action='store_true',
                        help='Read the offline build and saved language in the relocated editor after sign-in.')
    parser.add_argument('--check-login-connection', action='store_true',
                        help='After verifying portable sign-in, read the failed and recovered check in a separate empty profile.')
    controls.add_argument('--portable-update-from', nargs=3, type=Path, metavar=('OLD_ZIP','OLD_RECEIPT','VC_REDIST'),
                          help='Open a relocated portable update and start the same profile from its Windows login shortcut.')
    controls.add_argument('--system-ucrt', action='store_true',
                          help='Check the LLVM-MinGW portable starter on a fresh x64 desktop without a VC installation.')
    controls.add_argument('--runtime-control', nargs=3, type=Path, metavar=('OLD_ZIP','OLD_RECEIPT','VC_REDIST'),
                          help='Check first launch before and after the pinned x64 Microsoft runtime installation.')
    controls.add_argument('--first-start-control', nargs=2, type=Path, metavar=('PACKAGE','RECEIPT'),
                          help='Compare interrupted first startup on a separate 32 MiB NTFS volume.')
    controls.add_argument('--batch-control', nargs=2, type=Path, metavar=('PACKAGE','RECEIPT'),
                          help='Compare the former upload batch timer with the current worker, editor and installed WPF.')
    controls.add_argument('--album-control', nargs=2, type=Path, metavar=('PACKAGE','RECEIPT'),
                        help='Also exercise 512 and 513 album directories with 5b4bdbe and the current package')
    controls.add_argument('--sync-inventory-control', nargs=2, type=Path, metavar=('PACKAGE','RECEIPT'),
                          help='Compare 100,000 and 100,001 entries with 87319f0 and the current package on NTFS')
    controls.add_argument('--membership-control', nargs=2, type=Path, metavar=('PACKAGE','RECEIPT'),
                          help='Previous NTFS package, 76d04ef for membership or 5ec834d for process interruption')
    controls.add_argument('--connection-control', nargs=2, type=Path, metavar=('PACKAGE','RECEIPT'),
                          help='Compare the b6435a0 saved connection check with the current worker and editor')
    controls.add_argument('--hot-journal-control', nargs=3, type=Path, metavar=('PACKAGE','RECEIPT','CAPTURES'),
                          help='Compare 05fbacc and current startup on the imported profile and the four ea8b464 captures')
    parser.add_argument('--rollback-control', nargs=3, type=Path, metavar=('PACKAGE','RECEIPT','CAPTURE'),
                        help='Replay the recorded 7de7cdf NTFS journal with the old and current workers')
    parser.add_argument('--hot-space-control', nargs=2, type=Path, metavar=('PACKAGE', 'RECEIPT'),
                        help='Compare incomplete recovery copies with 1b217e4 on a separate 32 MiB NTFS test volume')
    parser.add_argument('--ram-cap-bytes', type=int, help='replay a previous ram-zstd budget if current resources permit')
    parser.add_argument('--ram-min-bytes', type=int, help='require a measured minimum backend budget before starting QEMU')
    parser.add_argument('--video', type=Path, help='Synthetic prototype-camera.mp4 next to its video.json receipt')
    args = parser.parse_args()
    if args.checkpoint_iso and (args.trial != 'guided-return' or args.storage != 'encrypted-local'):
        parser.error('Use --checkpoint-iso with --trial guided-return --storage encrypted-local.')
    if args.contrast and (args.trial != 'guided-handover' or args.storage != 'encrypted-local' or args.wpf_rdp_guard):
        parser.error('Use --contrast with --trial guided-handover --storage encrypted-local on the offline console.')
    if args.wpf_rdp_guard and (args.trial != 'guided-handover' or args.storage != 'encrypted-local'):
        parser.error('Use --wpf-rdp-guard with --trial guided-handover --storage encrypted-local.')
    if bool(args.smb_workspace) != (args.trial == 'smb-loopback') or (args.smb_workspace and args.storage != 'encrypted-local'):
        parser.error('Use --smb-workspace with --trial smb-loopback --storage encrypted-local.')
    if args.trial in (*PRODUCT_UI, 'paired-desktops') and args.storage != 'encrypted-local':
        parser.error('Use --trial ' + args.trial + ' with --storage encrypted-local.')
    if bool(args.unlink_workspace) != (args.trial == 'ntfs-unlink'):
        parser.error('Use --unlink-workspace with --trial ntfs-unlink.')
    if bool(args.upload_new_ntfs_inputs) != (args.trial == 'upload-new-in-place'):
        parser.error('Use --upload-new-ntfs-inputs with --trial upload-new-in-place.')
    if args.check_tray_restart and not args.portable_update_from:
        parser.error('Use --check-tray-restart with --portable-update-from.')
    if (args.check_launch_aliases or args.check_login_connection or args.check_cleanup_permissions or args.check_build_language or args.check_realtime_history or args.check_portable_login_peer) and not args.portable_update_from:
        parser.error('Use post-login checks with --portable-update-from.')
    if args.check_encoded_inventory and not args.check_portable_login_peer:
        parser.error('Use --check-encoded-inventory with --check-portable-login-peer.')
    if args.check_encoded_inventory:
        control = runpy.run_path(str(QA/'shipping-handover/windows/encoded_update.py'))['CONTROL']
        if json.loads(args.portable_update_from[1].read_bytes())['revision'] != control:
            parser.error('Use the 589014bd portable archive as the encoded-inventory control.')
    portable = args.runtime_control or args.portable_update_from
    if bool(args.cutover_inputs) != (args.trial == 'installed-cutover'):
        parser.error('Select the cutover inputs with --trial installed-cutover.')
    if args.cutover_inputs and len(args.cutover_inputs) == 3 and (
            not args.installed_profile or args.minor_update or args.storage != 'encrypted-local'):
        parser.error('The Rust successor requires --installed-profile --storage encrypted-local without a minor update.')
    if args.minor_shortcut_starts and not args.minor_guard_client:
        parser.error('Use --minor-shortcut-starts with --minor-guard-client.')
    if args.minor_guard_client and (not args.minor_update or args.minor_guard_probe):
        parser.error('Use --minor-guard-client with --minor-update as a separate native trial.')
    if args.minor_guard_probe and not args.minor_update:
        parser.error('Use --minor-guard-probe with --minor-update.')
    if args.minor_update and not args.installed_profile:
        parser.error('Use --minor-update with --installed-profile.')
    if args.installed_profile and not args.cutover_inputs:
        parser.error('Use --installed-profile with --trial installed-cutover and --cutover-inputs.')
    if args.service_rdp_guard and not (args.service_portable_inputs and args.service_profile_guards):
        parser.error('Use --service-rdp-guard with --service-portable-inputs and --service-profile-guards.')
    if args.check_upload_new_replacement and not args.service_portable_inputs:
        parser.error('Use --check-upload-new-replacement with --service-portable-inputs.')
    if args.service_profile_guards and not (args.service_successor_inputs or args.service_portable_inputs):
        parser.error('Use --service-profile-guards with --service-successor-inputs or --service-portable-inputs.')
    if args.connected_service and not args.service_successor_inputs:
        parser.error('Use --connected-service with --service-successor-inputs.')
    if args.service_successor_inputs:
        *paths, pin = args.service_successor_inputs
        if not re.fullmatch('[a-f0-9]{64}',pin):
            parser.error('Expected the verified portable receipt SHA-256 for the service successor.')
        args.service_successor_inputs = [*(Path(p) for p in paths), pin]
    if bool(args.prototype_msi_inputs or args.prototype_candidate_inputs or args.prototype_event_update_inputs or args.prototype_event_log_inputs or args.service_reference or args.service_successor_inputs or args.service_portable_inputs) != (args.trial == 'prototype-msi'):
        parser.error('Select the prototype or reference MSI inputs for --trial prototype-msi.')
    if (args.prototype_reboot or args.prototype_clean) and (
            args.trial != 'prototype-msi' or not args.prototype_candidate_inputs or len(args.prototype_candidate_inputs) != 4):
        option = '--prototype-clean' if args.prototype_clean else '--prototype-reboot'
        parser.error(f'Use {option} with --trial prototype-msi and --prototype-ucrt-inputs.')
    if args.prototype_candidate_inputs and args.storage != 'encrypted-local':
        parser.error('The candidate MSI verification requires --storage encrypted-local.')
    if args.system_ucrt and args.storage != 'encrypted-local':
        parser.error('Use --system-ucrt with --storage encrypted-local.')
    if (args.system_ucrt or portable) and args.trial != 'three-folders':
        parser.error('The portable package controls require the three-folder desktop trial.')
    if bool(args.video) != (args.trial == 'real-immich-video'):
        parser.error('Use --video with the real-immich-video trial.')
    if (args.trial == 'desktop-consumer' and not args.consumer_build
            or args.consumer_build and args.trial not in ('desktop-consumer','tray-restart') and not args.portable_update_from):
        parser.error('Use --consumer-build with desktop-consumer, tray-restart or --portable-update-from.')
    if (args.album_control or args.sync_inventory_control) and args.trial != 'guided-repeat':
        parser.error('The optional paired worker comparison requires --trial guided-repeat.')
    if args.trial in ('offline-membership','membership-interruption') and not args.membership_control:
        parser.error('The standalone membership comparison requires --membership-control.')
    if args.membership_control and args.trial not in ('offline-membership','membership-interruption','guided-handover'):
        parser.error('Use --membership-control with a membership comparison or the first guided handover.')
    if args.rollback_control and not (args.membership_control and args.trial == 'guided-handover'):
        parser.error('Use --rollback-control with the guided handover and its membership comparison.')
    if args.log_target_control and args.trial != 'log-target' and not args.portable_update_from:
        parser.error('Use --log-target-control with --trial log-target or --portable-update-from.')
    if bool(args.connection_control) != (args.trial == 'offline-connection'):
        parser.error('Use --connection-control with the offline-connection trial.')
    if args.first_start_control and args.trial != 'guided-handover':
        parser.error('Use --first-start-control with the guided handover.')
    if args.batch_control and args.trial != 'guided-handover':
        parser.error('Use --batch-control with the guided handover and installed WPF.')
    if args.hot_journal_control and args.trial != 'guided-handover':
        parser.error('The hot journal trial uses the first installed-WPF handover.')
    if args.hot_space_control and not args.hot_journal_control:
        parser.error('Use --hot-space-control with --hot-journal-control.')
    if args.trial == 'product-budget' and (not args.msi or args.powershell):
        parser.error('The product budget trial needs the pinned shipping --msi without --powershell.')
    if args.trial == 'product-budget' and args.guest_ram_mib != 3072:
        parser.error('Match the Windows performance reference with --guest-ram-mib 3072.')
    if args.trial in (*GUIDED_STAGES, 'installed-cutover'):
        storage = ('ram-zstd', 'encrypted-local')
        if not args.msi or not args.powershell or args.storage not in storage:
            parser.error('The guided test needs the pinned --msi and --powershell with --storage ' + ' or '.join(storage))
    if args.ram_cap_bytes is not None and (args.storage != 'ram-zstd' or not 4*GIB <= args.ram_cap_bytes <= 11.25*GIB):
        parser.error('The optional physical memory cap requires ram-zstd and a 4 to 11.25 GiB budget.')
    if args.ram_min_bytes is not None and (args.storage != 'ram-zstd' or
            not 4*GIB <= args.ram_min_bytes <= (args.ram_cap_bytes or 11.25*GIB)):
        parser.error('The minimum RAM budget must be between 4 GiB and the selected compressed-disk limit.')
    if subprocess.check_output(['stat','-f','-c','%T',TMP],text=True).strip() != 'tmpfs':
        parser.error('This recipe requires /tmp on tmpfs.')
    os.umask(0o077)
    requested = []
    def interrupt(signum, _frame):
        requested.append(signal.Signals(signum).name)
    signal.signal(signal.SIGTERM, interrupt)
    signal.signal(signal.SIGINT, interrupt)
    output = args.output.resolve()
    output.mkdir(parents=True,exist_ok=False)
    # Use keys common to German and US layouts for the disposable account's second console sign-in.
    console_login = secrets.token_hex(18) + 'Af91' if args.prototype_reboot or args.portable_update_from or args.service_rdp_guard or args.wpf_rdp_guard or args.trial == 'product-display' else None
    stats = {'completed':False, 'storage':args.storage, 'trial':args.trial, 'ramMiB':args.guest_ram_mib}
    try:
        with tempfile.TemporaryDirectory(dir=TMP,prefix='ifw-de-') as name:
            root = Path(name)
            print(f'New scratch: {root}', flush=True)
            stats['scratch'] = name
            iso = args.windows_iso.resolve(strict=True)
            if args.storage == 'encrypted-local':
                with zipfile.ZipFile(args.package) as archive:
                    application = sum(archive.getinfo('immich-folder-watch-windows-x64/'+n).file_size
                                      for n in PACKAGE_FILES)
                # Source files coexist with their generated DVDs. Scripts, firmware,
                # screenshots and the optional exchange volume use the margin.
                staging = 2*(args.python_zip.stat().st_size + application) + 128*1024**2
                if args.trial in ('screen-reader', 'device-recovery'):
                    staging += 2*product_observer(args.trial)['SIZE']
                if args.trial == 'product-ime':
                    staging += 2*IME_BYTES
                if args.unlink_workspace or args.smb_workspace:
                    with zipfile.ZipFile((args.unlink_workspace or args.smb_workspace)[0]) as workspace:
                        sizes = sorted(item.file_size for item in workspace.infolist() if item.filename.endswith('.exe'))
                        staging += 2*sum(sizes[-2:])
                if args.upload_new_ntfs_inputs:
                    kit, _ = args.upload_new_ntfs_inputs
                    staging += 2*(args.package.stat().st_size + (kit/'msi-worker.zip').stat().st_size + (kit/'runtime.zip').stat().st_size)
                if args.system_ucrt:
                    with zipfile.ZipFile(args.package) as current_zip:
                        staging += 2*(sum(inf.file_size for inf in current_zip.infolist()) - application)
                if portable:
                    old_zip, _, redist = portable
                    with zipfile.ZipFile(old_zip) as previous_zip, zipfile.ZipFile(args.package) as current_zip:
                        staging += 2*(redist.stat().st_size + sum(inf.file_size for inf in previous_zip.infolist())
                                      + sum(inf.file_size for inf in current_zip.infolist()) - application)
                if args.cutover_inputs:
                    staging += 160*MIB + 2*(args.package.stat().st_size + args.msi.stat().st_size + args.powershell.stat().st_size
                                             + sum(p.stat().st_size for p in args.cutover_inputs))
                msi_files = args.prototype_msi_inputs or args.prototype_candidate_inputs or args.prototype_event_update_inputs or args.prototype_event_log_inputs or args.service_reference or args.service_portable_inputs
                if args.service_successor_inputs:
                    msi_files = args.service_successor_inputs[:-1]
                if msi_files:
                    staging += 160*MIB + 2*(args.package.stat().st_size + sum(p.stat().st_size for p in msi_files))
                if args.consumer_build:
                    staging += 2*(args.consumer_build/'job-notebook.exe').stat().st_size
                if args.trial in GUIDED_STAGES:
                    staging += 2*(args.msi.stat().st_size + args.powershell.stat().st_size)
                if args.trial == 'product-budget':
                    staging += 2*args.msi.stat().st_size
                previous = args.first_start_control or args.batch_control or args.album_control or args.sync_inventory_control or args.membership_control or args.connection_control or args.hot_journal_control or args.log_target_control
                if args.hot_space_control or args.first_start_control:
                    staging += 32*1024**2
                for control in (previous, args.rollback_control, args.hot_space_control):
                    if not control:
                        continue
                    with zipfile.ZipFile(control[0]) as archive:
                        staging += 2*sum(archive.getinfo('immich-folder-watch-windows-x64/'+n).file_size
                                         for n in ('immich-folder-watch-worker.exe', 'REVISION.txt'))
                encrypted_headroom(root, staging, args.guest_ram_mib)
            else:
                starting_budget(root, args.guest_ram_mib)
            if args.video:
                runpy.run_path(str(HERE/'https_disc.py'))['stage_video'](QA, args.video, output)
                stats['videoSlot'] = runpy.run_path(str(HERE/'video_slot.py'))['create'](root)
            inputs = prepare(root,iso,args.python_zip,args.package,args.receipt,args.storage,args.trial,output,
                             args.msi,args.powershell,args.album_control,args.consumer_build,args.sync_inventory_control,
                             args.membership_control,args.rollback_control,args.connection_control,args.hot_journal_control,
                             args.hot_space_control,args.batch_control,args.first_start_control,args.runtime_control,args.portable_update_from,console_login,args.prototype_msi_inputs,args.cutover_inputs,args.installed_profile,args.check_launch_aliases,args.minor_update,args.minor_guard_probe,args.minor_guard_client,args.check_login_connection,args.minor_shortcut_starts,check_tray_restart=args.check_tray_restart,check_build_language=args.check_build_language,check_realtime_history=args.check_realtime_history,log_target_control=args.log_target_control,prototype_events=args.prototype_event_log_inputs,service_reference=args.service_reference,service_successor=args.service_successor_inputs,service_portable=args.service_portable_inputs,connected_service=args.connected_service,service_profile_guards=args.service_profile_guards,service_rdp_guard=args.service_rdp_guard,check_login_peer=args.check_portable_login_peer,check_upload_new_replacement=args.check_upload_new_replacement,ntfs_inputs=args.upload_new_ntfs_inputs,check_encoded_inventory=args.check_encoded_inventory,prototype_event_update=args.prototype_event_update_inputs,
                             prototype_candidate=args.prototype_candidate_inputs, system_ucrt=args.system_ucrt,
                             prototype_reboot=args.prototype_reboot, prototype_clean=args.prototype_clean,
                             check_cleanup_permissions=args.check_cleanup_permissions, unlink_workspace=args.unlink_workspace,
                             smb_workspace=args.smb_workspace, wpf_rdp_guard=args.wpf_rdp_guard, contrast=args.contrast)
            if args.checkpoint_iso:
                checkpoint = runpy.run_path(str(QA/'shipping-handover/windows/guided_checkpoint.py'))
                inputs['checkpointReturn'] = checkpoint['prepare'](args.checkpoint_iso, root)
            write_json(output/'inputs.json',inputs)
            if requested:
                raise InterruptedError(f'Supervisor received {requested[0]}.')
            backing = nullcontext(None)
            if args.storage == 'ram-zstd':
                from memory_disk import compressed_disk
                cap = compressed_budget(root, args.guest_ram_mib, args.ram_cap_bytes, args.ram_min_bytes or 4*GIB)
                stats['storageLimitBytes'] = cap
                stats['memoryBackend'] = {}
                backing = compressed_disk(root,cap,stats['memoryBackend'])
            elif args.storage == 'encrypted-local':
                from encrypted_disk import encrypted_disk
                stats['encryptedDisk'] = {}
                backing = encrypted_disk(root,stats['encryptedDisk'])
            try:
                with backing as backend:
                    observe(root,output,iso,inputs,stats,requested,backend,console_login)
            finally:
                if args.cutover_inputs:
                    runpy.run_path(str(HERE/'cutover_disc.py'))['retrieve'](root, output, stats.get('uiResultAccepted', False))
                if args.prototype_msi_inputs or args.prototype_candidate_inputs or args.prototype_event_update_inputs or args.prototype_event_log_inputs or args.service_reference or args.service_successor_inputs or args.service_portable_inputs:
                    name = 'prototype_msi_events.py' if args.prototype_event_log_inputs else 'prototype_msi_disc.py'
                    if args.service_successor_inputs:
                        name = 'service_migration_candidate.py'
                    if args.service_reference:
                        name = 'service_migration.py'
                    if args.service_portable_inputs:
                        name = 'service_migration_portable.py'
                    media = runpy.run_path(str(HERE/name))
                    media['retrieve'](root, output, stats.get('uiResultAccepted', False))
                    if stats.get('uiResultAccepted'):
                        stats['msiResults'] = media['verify_native_outputs'](output/'installer', inputs)
            require_combined_checks(inputs, stats)
            if (args.upload_new_ntfs_inputs or args.unlink_workspace) and not stats.get('ntfsComparisonAccepted'):
                raise RuntimeError(stats.get('ntfsComparisonError', 'Missing native NTFS comparison.'))
            if args.album_control and not stats.get('albumComparisonAccepted'):
                raise RuntimeError('The desktop did not return both verified album-directory results.')
            if args.sync_inventory_control and not stats.get('inventoryComparisonAccepted'):
                raise RuntimeError('The desktop did not return both verified sync inventory results.')
            if args.check_realtime_history and not stats.get('realtimeHistoryAccepted'):
                raise RuntimeError('The packaged workers did not confirm both realtime log histories.')
            if args.portable_update_from and args.log_target_control and not stats.get('logTargetAccepted'):
                raise RuntimeError('The log target comparison after the portable sign-in did not pass.')
            if args.check_cleanup_permissions and not stats.get('cleanupPermissionsAccepted'):
                raise RuntimeError('The permission trial after Windows sign-in did not pass. See cleanup-permissions-failure.json.')
            if args.check_build_language and not stats.get('buildLanguageAccepted'):
                raise RuntimeError('The signed-in desktop did not verify both local versions and language selections.')
            if args.check_tray_restart and not stats.get('trayRestartAccepted'):
                raise RuntimeError('The portable sign-in was verified, but the subsequent Explorer restart check failed.')
            stats['completed'] = True
    except (Exception, KeyboardInterrupt) as exc:
        stats['error'] = f'{type(exc).__name__}: {exc}'
    finally:
        stats['scratchRemoved'] = not Path(stats['scratch']).exists() if 'scratch' in stats else None
        write_json(output/'installation.json',stats)
    if not stats['completed']:
        raise SystemExit(stats.get('error', 'Trial interrupted.'))


if __name__ == '__main__':
    main()
