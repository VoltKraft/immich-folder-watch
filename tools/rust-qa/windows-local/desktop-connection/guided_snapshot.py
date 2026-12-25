"""Run independent installed-WPF handovers from one disposable pre-login installation."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import signal
import tempfile

import candidate_pair
import install
import snapshot_batch as batch
import verify_guided_recovery as recovery
import verify_snapshot_batch as replay
from verify_snapshot_batch import digest, read, require


MODES = {'return': 'guided-return', 'rollback': 'guided-handover', 'batch': 'guided-handover',
         'contrast': 'guided-handover', 'albums': 'guided-repeat', 'sync': 'guided-repeat'}
CONTROLS = {'rollback': ('membership-interruption', 'rollback-control'), 'batch': ('batch-control',),
            'albums': ('album-control',), 'sync': ('sync-inventory-control',)}
ALBUM = '02a6987b07d44f0d8dde9b211c2f86bed022a590e29999dc6b97c1a5e4da1eea'
HANDOVER = recovery.HANDOVER
CHECKPOINT = runpy.run_path(str(install.QA/'shipping-handover/windows/guided_checkpoint.py'))
INSTALL = 'native-com1-install.json'


def repeat_mode(trials):
    require(trials and len(set(trials)) == len(trials) and set(trials) <= MODES.keys(),
            'Select distinct console WPF comparisons.')
    modes = {MODES[t] == 'guided-repeat' for t in trials}
    require(len(modes) == 1, 'Repeat import requires a separate scheduled task and snapshot.')
    return modes.pop()


def control(root, name):
    revision = install.CONTROL_REVISIONS[name]
    folder = root/'prototype'/revision[:7]
    receipt = 'windows-connection-history-package.json' if name == 'album-control' else 'windows-package.json'
    return folder/'windows-x64'/recovery.ZIP, folder/'checks'/receipt


def options(args, case):
    pairs = [control(args.artifacts, key) for key in CONTROLS.get(case, ())]
    if case == 'rollback':
        family = args.artifacts/'prototype/7de7cdf/checks/windows-guided-handover/native-after-move-sqlite'
        return dict(membership_control=pairs[0], rollback_control=(*pairs[1], family))
    if pairs:
        return {{'batch': 'batch_control', 'albums': 'album_control', 'sync': 'inventory_control'}[case]: pairs[0]}
    return dict(contrast=case == 'contrast')


def release(args):
    record = read(HANDOVER['RELEASE'])['assets']['windows-x64']
    require(digest(args.msi) == record['sha256'] == install.MSI_SHA
            and args.msi.stat().st_size == record['bytes']
            and digest(args.powershell) == install.PWSH_SHA, 'Unexpected WPF release or observer runtime.')
    return dict(msiSha256=install.MSI_SHA, bytes=record['bytes'], asset=record['id'],
                powershellSha256=install.PWSH_SHA)


def preflight(args):
    require(__debug__, 'The observer assertions must be enabled.')
    repeat_mode(args.trials)
    require(('return' in args.trials) == bool(args.checkpoint_iso), 'Supply the checkpoint ISO only for return.')
    if args.checkpoint_iso:
        require(digest(args.checkpoint_iso) == CHECKPOINT['ISO'], 'Different checkpoint reader.')
    release(args)
    pin, hashes = replay.package(args.package, args.receipt)
    candidate_pair.check_package(pin['revision'], pin['packageSha256'], hashes)
    for case in args.trials:
        for key in CONTROLS.get(case, ()):
            old, _ = replay.package(*control(args.artifacts, key))
            expected = ALBUM if key == 'album-control' else install.CONTROL_PACKAGES[key]
            require(old['packageSha256'] == expected and old['revision'] == install.CONTROL_REVISIONS[key]
                    and old['revision'] != pin['revision'], 'Unexpected previous worker.')
    return pin


def check_install(row):
    require(row['stage'] == 'install' and row['exitCode'] == 0 and row['imagePresent'] is True
            and row['productState'] == 5 and row['wpfSha256'] == HANDOVER['WPF']
            and row['productCode'].upper() == '{50554B02-DB63-4388-A959-8F0B25856F5A}'
            and row['msiSha256'] == install.MSI_SHA and 'rdpAdapter' not in row
            and re.fullmatch('S-1-5-21-[0-9]+-[0-9]+-[0-9]+-500', row['actorSid'])
            and re.fullmatch('[a-f0-9]{64}', row['logSha256']), 'Unexpected provisioning MSI receipt.')


def check_setup(args, base, stats):
    repeat = repeat_mode(args.trials)
    seed = {name: digest(install.HERE/name)
            for name in ('provision.ps1', 'session.ps1', 'clear-logon.ps1', 'shipping_msi.ps1')}
    seed.update({'finish.ps1': digest(install.CORE/'finish.ps1'), 'python.zip': install.bootstrap.PYTHON_SHA})
    if repeat:
        seed['repeat-import'] = hashlib.sha256(b'').hexdigest()
    setup = base['wpfSetup']
    disc = setup['shipping']['discSha256']
    require(base['files'] == seed and re.fullmatch('[a-f0-9]{64}', disc)
            and setup == dict(repeat=repeat, shipping=dict(release(args), discSha256=disc)),
            'Different shipping media, seed or scheduled-task mode.')
    path = args.output/INSTALL
    require(digest(path) == stats['installSha256'] and stats['seedEjected'] is True
            and stats['snapshotRequested'] is True and 'desktop' not in stats, 'Missing pre-login evidence.')
    row = read(path)
    check_install(row)
    return row


class ShippingSetup:
    def __init__(self, args):
        self.args = args

    def stage(self, root, seed):
        repeat = repeat_mode(self.args.trials)
        shipping = release(self.args)
        shutil.copyfile(install.HERE/'shipping_msi.ps1', seed/'shipping_msi.ps1')
        if repeat:
            (seed/'repeat-import').touch(exist_ok=False)
        self.dvd = root/'shipping.iso'
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            msi = Path(tmp)/'shipping.msi'
            shutil.copyfile(self.args.msi, msi)
            require(digest(msi) == install.MSI_SHA, 'Unexpected WPF release copy.')
            install.make_dvd(self.dvd, 'IFWMSI304', Path(tmp))
        shipping['discSha256'] = digest(self.dvd)
        return dict(repeat=repeat, shipping=shipping)

    def confirm(self, root, base, stats):
        packets = list(install.serial_records(root))
        require([phase for phase, _ in packets] == [b'PROVISION', b'MSI', b'RELEASE-SEED', b'SNAPSHOT'],
                'Expected one native MSI receipt before the first login.')
        path = self.args.output/INSTALL
        with path.open('xb') as stream:
            stream.write(packets[1][1])
        stats['installSha256'] = digest(path)
        self.row = check_setup(self.args, base, stats)
        self.shipping = base['wpfSetup']['shipping']
        self.disc = self.shipping['discSha256']
        require(digest(self.dvd) == self.disc, 'Shipping DVD changed during setup.')

    def prepare(self, args, case, root, output, base, stats):
        require((MODES[case] == 'guided-repeat') == base['wpfSetup']['repeat'],
                'Different scheduled task in this snapshot.')
        inputs = install.prepare(root, args.iso, args.python, args.package, args.receipt, stats['storage'],
                                 MODES[case], output, msi=args.msi, powershell=args.powershell,
                                 snapshot_files=base['files'], **options(args, case))
        # Restore the same DVD image, including ISO metadata, for every native reinstall.
        shutil.copyfile(self.dvd, root/'shipping.iso')
        inputs['shipping']['discSha256'] = digest(root/'shipping.iso')
        require(inputs['shipping'] == base['wpfSetup']['shipping'], 'Different WPF DVD on a clone.')
        if case == 'return':
            inputs['checkpointReturn'] = CHECKPOINT['prepare'](args.checkpoint_iso, root)
        inputs['files'].update(observers(root, output, case))
        install.seal_job(root, inputs, 'guided.iso')
        # Retain guided.iso for the normal retry path until the child exits.
        shutil.copyfile(root/'guided.iso', root/'job.iso')
        return inputs

    def observe(self, root, output, iso, inputs, stats, requested, child):
        require(iso is None and digest(root/'shipping.iso') == self.disc == digest(self.dvd)
                and digest(root/'guided.iso') == inputs['observerDiscSha256'], 'Changed restore media.')
        install.observe(root, output, None, inputs, stats, requested, child)
        check_child(output.name, inputs, stats, self.row, self.shipping)
        require(digest(root/'shipping.iso') == self.disc == digest(self.dvd), 'Changed shipping disc.')

    def run_copy(self, args, case, snapshot, base, requested):
        batch.observe_copy(args, case, snapshot, base, requested, prepare=self.prepare, observe=self.observe,
                           guest_trial=MODES[case])
        verify_case(args, args.output/case, base, self.row)


def observers(root, output, case):
    return install.observer_files(
        root/'job', MODES[case], output, checkpoint_return=case == 'return', contrast=case == 'contrast',
        compare_albums=case == 'albums', compare_inventory=case == 'sync', compare_batch=case == 'batch',
        compare_membership=case == 'rollback', compare_rollback=case == 'rollback')


def check_observers(args, case, files):
    with tempfile.TemporaryDirectory(dir=install.TMP) as tmp:
        root = Path(tmp)
        (root/'job').mkdir()
        if case == 'return':
            CHECKPOINT['prepare'](args.checkpoint_iso, root)
        expected = observers(root, root, case)
    names = {'app/'+k for k in install.PACKAGE_FILES} | {'powershell.zip'}
    for control_name in CONTROLS.get(case, ()):
        prefix = 'membership-control' if control_name == 'membership-interruption' else control_name
        names.update(prefix+'/'+k for k in (replay.WORKER, 'REVISION.txt'))
    if case == 'rollback':
        names.update('rollback-control/family/'+k for k in ('sync-state.db', 'sync-state.db-journal', 'evidence.json'))
    require(set(files) == names | expected.keys() and all(files[k] == v for k, v in expected.items()),
            'Different guided observer sources or file inventory.')


def check_child(case, inputs, stats, original, shipping):
    controls = {'batch': {'batchControl'}, 'albums': {'albumControl'}, 'sync': {'syncInventoryControl'},
                'rollback': {'membershipControl', 'rollbackControl'}}
    require(inputs['trial'] == MODES[case] and inputs['shipping'] == shipping
            and inputs['files']['powershell.zip'] == install.PWSH_SHA
            and ('checkpointReturn' in inputs) == (case == 'return')
            and ('contrast' in inputs) == (case == 'contrast')
            and {k for k in inputs if k.endswith('Control')} == controls.get(case, set())
            and not {'wpfRdpGuard', 'serviceRdpGuard', 'serviceProfileGuards'} & inputs.keys(),
            'Different WPF trial or comparison controls.')
    require(stats['shippingReceipts']['install'] == original
            and set(stats['shippingReceipts']) == set(install.GUIDED_STAGES[MODES[case]])
            and 'seedEjected' not in stats and stats['desktop']['preparationMediumAbsent'] is True
            and stats['desktop']['logonCleanup'] is True and stats['desktop']['administrator'] is False
            and stats['desktop']['user'].lower() == 'ifw-ui' and stats['desktop']['fs'] == 'NTFS',
            'Restored guest does not match the pre-login WPF installation.')


def replay_comparison(folder, inputs, stats):
    inventory = 'syncInventoryControl' in inputs
    packet = folder/('native-com1-inventory.json' if inventory else 'native-com1-albums.json')
    save = install.save_inventory_results if inventory else install.save_album_results
    expected = {}
    with tempfile.TemporaryDirectory(dir=install.TMP) as tmp:
        save(Path(tmp), inputs, expected, base64.b64encode(packet.read_bytes()))
        for path in Path(tmp).iterdir():
            require(read(path) == read(folder/path.name), 'Different archived worker results.')
    require(all(stats[k] == v for k, v in expected.items()), 'Unexpected worker comparison receipt.')
    if inventory:
        require(stats['inventoryComparisonAccepted'] is True
                and stats['inventoryGuidedSha256'] == stats['nativeDesktopSha256'],
                'The inventory comparison belongs to another import.')
    return digest(packet)


def verify_case(args, folder, base, original):
    case = folder.name
    inputs, stats = read(folder/'inputs.json'), read(folder/'installation.json')
    check_child(case, inputs, stats, original, base['wpfSetup']['shipping'])
    check_observers(args, case, inputs['files'])
    manifest = json.dumps(install.manifest(inputs, inputs['files']), indent=2) + '\n'
    require(hashlib.sha256(manifest.encode()).hexdigest() == inputs['manifestSha256'],
            'Changed guided observer manifest.')
    desktop = read(folder/'native-com1-result.json')
    require(stats['shippingReceipts'] == desktop['msi'], 'Different desktop and native MSI receipts.')
    summary = HANDOVER['verify'](folder, args.msi, args.package, guest_ram_mib=args.ram,
                                 require_checkpoint_return=case == 'return')
    if case == 'return':
        require(inputs['checkpointReturn'] == dict(isoSha256=CHECKPOINT['ISO'], archives=CHECKPOINT['ZIPS']),
                'Different checkpoint archive set.')
    if case == 'rollback':
        summary['membership'] = recovery.check_membership(args.artifacts, folder, inputs, stats, desktop)
    if case in ('albums', 'sync', 'batch'):
        key = CONTROLS[case][0]
        record = inputs[{'albums': 'albumControl', 'sync': 'syncInventoryControl', 'batch': 'batchControl'}[case]]
        pin, hashes = replay.package(*control(args.artifacts, key))
        require(record['revision'] == pin['revision'] and record['packageSha256'] == pin['packageSha256']
                and record['workerSha256'] == hashes[replay.WORKER]
                and all(inputs['files'][key+'/'+leaf] == hashes[leaf] for leaf in (replay.WORKER, 'REVISION.txt')),
                'Different control worker in the comparison.')
    if case in ('albums', 'sync'):
        summary['comparisonSha256'] = replay_comparison(folder, inputs, stats)
    return dict(guided=summary)


def verify(args):
    preflight(args)
    base = read(args.output/'inputs.json')
    row = check_setup(args, base, read(args.output/'installation.json'))

    def child(folder, inputs, stats, pin, hashes):
        return verify_case(args, folder, base, row)

    result = replay.verify_batch(args.package, args.receipt, args.output, args.trials, args.ram,
                                 child, guest_modes=MODES)
    result['shippingInstallationSha256'] = digest(args.output/INSTALL)
    return result


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('iso', 'python', 'package', 'receipt', 'msi', 'powershell', 'output'):
        parser.add_argument(name, type=Path)
    parser.add_argument('trials', nargs='+', choices=MODES)
    parser.add_argument('--checkpoint-iso', type=Path)
    parser.add_argument('--artifacts', type=Path, default=recovery.ARTIFACTS)
    parser.add_argument('--ram', type=int, choices=(2048, 3072, 4096), default=3072)
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    if not args.verify:
        preflight(args)
        interrupted = []
        for sig in (signal.SIGTERM, signal.SIGINT):
            signal.signal(sig, lambda signum, frame: interrupted.append(signal.Signals(signum).name))
        setup = ShippingSetup(args)
        batch.run_batch(args, interrupted, setup.run_copy, wpf=setup)
    print(json.dumps(verify(args), indent=2))
