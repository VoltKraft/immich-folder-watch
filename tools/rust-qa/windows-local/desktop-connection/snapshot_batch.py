"""Run independent offline desktop observers from one cold, disposable Windows installation."""
import argparse
from contextlib import contextmanager
import importlib.util
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import tempfile

import encrypted_disk
import install

# Immich peers also import from prototype/, which has a different upload_new_in_place.py.
_ntfs_spec = importlib.util.spec_from_file_location('ifw_ntfs_trial', install.HERE/'upload_new_in_place.py')
ntfs = importlib.util.module_from_spec(_ntfs_spec)
_ntfs_spec.loader.exec_module(ntfs)

# These observers only change the job DVD. Never reuse an installed product,
# a signed-in profile, an RDP setup or an interrupted recovery volume.
CONTROLS = {
    'offline-membership': ('membership_control', 'membership-control'),
    'membership-interruption': ('membership_control', 'membership-interruption'),
    'log-target': ('log_target_control', 'log-target-control'),
    'offline-connection': ('connection_control', 'connection-control'),
}
PRESEAL = ('build-language', 'offline-connection')
STANDARD_OBSERVERS = ('no-tray', 'ntfs-unchanged', 'pipe-loss')
TRIALS = ('connection-history', 'connection-details', 'tray-restart',
          'cleanup-permissions', 'screen-reader', *STANDARD_OBSERVERS, *CONTROLS, 'build-language', ntfs.MODE)


def options(trial, controls, ntfs_inputs=None):
    if trial not in TRIALS:
        raise ValueError('This observer needs separate provisioning.')
    if trial == ntfs.MODE:
        if not ntfs_inputs or len(ntfs_inputs) != 2:
            raise ValueError('The in-place trial requires --upload-new-ntfs-inputs KIT RECEIPT.')
        return dict(ntfs_inputs=ntfs_inputs)
    if trial not in CONTROLS:
        return {}
    name, pin = CONTROLS[trial]
    folder = controls / install.CONTROL_REVISIONS[pin][:7]
    return {name: (folder / 'windows-x64/immich-folder-watch-windows-x64.zip',
                   folder / 'checks/windows-package.json')}


def package_pin(package, receipt):
    data = json.loads(receipt.read_bytes())
    if not (install.bootstrap.digest(package) == data['packageSha256'] == data['repeatSha256']):
        raise ValueError('The package differs from the repeated Windows x64 build.')
    return dict(revision=data['revision'], packageSha256=data['packageSha256'])


def ntfs_inventory(ntfs_inputs, pin, hashes):
    """Reconstruct the in-place input receipt from the pinned MSI inventory and original kit."""
    kit, preflight = ntfs_inputs
    files = {f'kit/{name}': ntfs.digest(kit/name) for name in ntfs.KIT_FILES}
    if (files['kit/shipping-worker.json'] != ntfs.MSI_INVENTORY
            or files['kit/queue-observer.json'] != ntfs.OBSERVER_INVENTORY):
        raise ValueError('Different shipping worker or queue observer inventory.')
    shipping = json.loads((kit/'shipping-worker.json').read_bytes())
    observer = json.loads((kit/'queue-observer.json').read_bytes())
    if (files['kit/msi-worker.zip'] != shipping['workerArchiveSha256']
            or files['kit/runtime.zip'] != shipping['runtimeSha256']
            or files['kit/QueueReference.dll'] != observer['assemblySha256']
            or ntfs.digest(install.QA/'dotnet/OverlapReference.cs') != observer['sourceSha256']
            or shipping['msiSha256'] != install.MSI_SHA or observer['msiSha256'] != install.MSI_SHA):
        raise ValueError('Different MSI comparison inputs.')
    msi = {k: shipping[k] for k in ('msiSha256', 'installRecordSha256', 'runtimeSha256')}
    msi.update(observer=observer, workerAssemblies={n: v for n, v in shipping['msiFiles'].items()
                                                   if n.startswith('ImmichFolderWatch.')})
    portable = dict(revision=pin['revision'], zipSha256=pin['packageSha256'], workerSha256=hashes[ntfs.WORKER])
    expected = dict(portable=portable, msiInputs=msi, inputsOnly=True)
    if json.loads(preflight.read_bytes()) != expected:
        raise ValueError('The in-place receipt differs from the original MSI kit or candidate.')
    return expected, files


def check_trials(trials, controls, ntfs_inputs):
    if not trials or len(set(trials)) != len(trials):
        raise ValueError('Select distinct desktop comparisons.')
    if ntfs_inputs is not None and ntfs.MODE not in trials:
        raise ValueError('Use --upload-new-ntfs-inputs only with the in-place trial.')
    for trial in trials:
        options(trial, controls, ntfs_inputs)


def preseal(root, output, inputs, *, allowed=PRESEAL):
    """Replace the wait DVD before launch. The standard session accepts IFWGUIJOB immediately."""
    trial = inputs['trial']
    if trial not in allowed or 'observerDiscSha256' in inputs or not (root/'job.iso').is_file():
        raise ValueError('Expected a pending observer DVD for this batch.')
    inputs['files'].update(install.observer_files(root/'job', trial, output))
    install.seal_job(root, inputs, 'observer.iso')
    os.replace(root/'observer.iso', root/'job.iso')


def prepare_base(root, iso, python):
    if (install.bootstrap.digest(iso) != install.bootstrap.ISO_SHA or
            install.bootstrap.digest(python) != install.bootstrap.PYTHON_SHA):
        raise ValueError('Unexpected Windows DVD or Python runtime.')
    with tempfile.TemporaryDirectory(dir=root) as folder:
        seed = Path(folder)
        install.standard_seed(seed, python)
        files = {f.name: install.bootstrap.digest(f) for f in seed.iterdir()}
        if files['python.zip'] != install.bootstrap.PYTHON_SHA:
            raise ValueError('Unexpected staged Python runtime.')
        install.answer(seed, False)
        (seed / 'snapshot-before-login').touch()
        install.make_dvd(root / 'seed.iso', 'IFWGUISEED', seed)
    shutil.copyfile(install.bootstrap.FIRMWARE / 'OVMF_VARS_4M.qcow2', root / 'uefi.qcow2')
    return dict(trial='snapshot-base', files=files, isoSha256=install.bootstrap.ISO_SHA)


@contextmanager
def scratch(stats):
    with tempfile.TemporaryDirectory(dir=install.TMP, prefix='ifw-de-') as name:
        stats['scratch'] = name
        root = Path(name)
        if subprocess.check_output(['stat', '-f', '-c', '%T', root], text=True).strip() != 'tmpfs':
            raise RuntimeError('Desktop setup requires tmpfs.')
        install.encrypted_headroom(root, install.GIB, stats['ramMiB'])
        print('New scratch:', root, flush=True)
        yield root


def require_cleanup(stats):
    disk = stats['encryptedDisk']
    if not (disk.get('removed') and disk.get('keyDestroyed') and not Path(stats['scratch']).exists()):
        raise RuntimeError('The disposable Windows disk, key or temporary directory survived.')


def receipt(trial, ram):
    return dict(trial=trial, ramMiB=ram, storage='encrypted-local', completed=False, encryptedDisk={})


def finish(output, stats):
    stats['scratchRemoved'] = 'scratch' in stats and not Path(stats['scratch']).exists()
    install.write_json(output / 'installation.json', stats)


def prepare_offline(args, trial, root, output, base, stats):
    inputs = install.prepare(root, args.iso, args.python, args.package, args.receipt,
                             stats['storage'], trial, output, snapshot_files=base['files'],
                             **options(trial, args.controls, getattr(args, 'ntfs_inputs', None)))
    if trial in PRESEAL:
        preseal(root, output, inputs)
    return inputs


def observe_copy(args, trial, snapshot, base, requested, *, prepare=prepare_offline, observe=None):
    output = args.output / trial
    output.mkdir()
    stats = receipt(trial, args.ram)
    try:
        with scratch(stats) as root:
            inputs = prepare(args, trial, root, output, base, stats)
            if any(inputs[k] != base[k] for k in ('revision', 'packageSha256')):
                raise ValueError('The Windows candidate changed during the batch.')
            if (root / 'seed.iso').exists() or 'observerDiscSha256' not in inputs:
                raise RuntimeError('A cold clone requires only its own sealed observer disc.')
            install.write_json(output / 'inputs.json', inputs)
            if requested:
                raise InterruptedError(requested[0])
            with snapshot.clone(root, stats['encryptedDisk']) as child:
                if requested:
                    raise InterruptedError(requested[0])
                if install.bootstrap.digest(root / 'job.iso') != inputs['observerDiscSha256']:
                    raise ValueError('The observer DVD changed before launch.')
                (observe or install.observe)(root, output, None, inputs, stats, requested, child)
            snapshot.check()
            install.require_combined_checks(inputs, stats)
            if trial == ntfs.MODE and stats.get('ntfsComparisonAccepted') is not True:
                raise RuntimeError(stats.get('ntfsComparisonError', 'Missing native NTFS comparison.'))
            if not stats.get('uiResultAccepted') or not stats.get('shutdownAcknowledged'):
                raise RuntimeError('Missing desktop observation or acknowledged guest shutdown.')
        require_cleanup(stats)
        stats['completed'] = True
    except Exception as exc:
        stats['error'] = f'{type(exc).__name__}: {exc}'
        raise
    finally:
        finish(output, stats)


def check_offline(args, trials):
    check_trials(trials, args.controls, getattr(args, 'ntfs_inputs', None))
    if ntfs.MODE in trials:
        ntfs_inventory(args.ntfs_inputs, package_pin(args.package, args.receipt),
                       json.loads(args.receipt.read_bytes())['entries'])
    if 'offline-connection' in trials:
        previous = package_pin(*options('offline-connection', args.controls)['connection_control'])
        if (previous['revision'] != install.CONTROL_REVISIONS['connection-control']
                or previous['packageSha256'] != install.CONTROL_PACKAGES['connection-control']):
            raise ValueError('Expected the original detached-folder control.')


def run(args, requested):
    check_offline(args, args.trials)
    run_batch(args, requested, observe_copy)


def run_batch(args, requested, observe_child):
    """Provision one cold standard-user installation and verify it after every child."""
    args.iso = args.iso.resolve(strict=True)
    args.output = args.output.resolve()
    args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
    stats = receipt('snapshot-base', args.ram)
    stats.update(snapshot={}, trials=args.trials, passed=[])
    try:
        pin = package_pin(args.package, args.receipt)
        counters = encrypted_disk.storage_counters()
        with scratch(stats) as root:
            base = prepare_base(root, args.iso, args.python)
            base.update(pin)
            install.write_json(args.output / 'inputs.json', base)
            if requested:
                raise InterruptedError(requested[0])
            with encrypted_disk.encrypted_disk(root, stats['encryptedDisk']) as disk:
                install.observe(root, args.output, args.iso, base, stats, requested, disk)
                if not stats.get('snapshotRequested') or not stats.get('seedEjected') or (root / 'seed.iso').exists():
                    raise RuntimeError('The guest did not shut down at the pre-login checkpoint.')
                with encrypted_disk.verified_snapshot(root, disk, stats['snapshot'], counters=counters) as baseline:
                    for trial in args.trials:
                        if requested:
                            raise InterruptedError(requested[0])
                        print('Restoring', trial, flush=True)
                        observe_child(args, trial, baseline, base, requested)
                        stats['passed'].append(trial)
        require_cleanup(stats)
        stats['completed'] = True
    except Exception as exc:
        stats['error'] = f'{type(exc).__name__}: {exc}'
        raise
    finally:
        finish(args.output, stats)


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('iso', 'python', 'package', 'receipt', 'output'):
        parser.add_argument(name, type=Path)
    parser.add_argument('trials', nargs='+', choices=TRIALS)
    parser.add_argument('--ram', type=int, choices=(2048, 3072, 4096), default=3072)
    parser.add_argument('--controls', type=Path, default=install.REPO / 'artifacts/rust/prototype')
    parser.add_argument('--upload-new-ntfs-inputs', dest='ntfs_inputs', type=Path, nargs=2, metavar=('KIT', 'RECEIPT'))
    interrupted = []
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda signum, frame: interrupted.append(signal.Signals(signum).name))
    run(parser.parse_args(), interrupted)
