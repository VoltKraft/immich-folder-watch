"""Run independent offline desktop observers from one cold, disposable Windows installation."""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import tempfile

import encrypted_disk
import install


# These observers only change the job DVD. Never reuse an installed product,
# a signed-in profile, an RDP setup or an interrupted recovery volume.
CONTROLS = {
    'offline-membership': ('membership_control', 'membership-control'),
    'membership-interruption': ('membership_control', 'membership-interruption'),
    'log-target': ('log_target_control', 'log-target-control'),
}
TRIALS = ('connection-history', 'connection-details', 'tray-restart',
          'cleanup-permissions', 'screen-reader', *CONTROLS)


def options(trial, controls):
    if trial not in TRIALS:
        raise ValueError('This observer needs separate provisioning.')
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


def observe_copy(args, trial, snapshot, base, requested):
    output = args.output / trial
    output.mkdir()
    stats = receipt(trial, args.ram)
    try:
        with scratch(stats) as root:
            inputs = install.prepare(root, args.iso, args.python, args.package, args.receipt,
                                     stats['storage'], trial, output, snapshot_files=base['files'],
                                     **options(trial, args.controls))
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
                install.observe(root, output, None, inputs, stats, requested, child)
            snapshot.check()
            install.require_combined_checks(inputs, stats)
            if not stats.get('uiResultAccepted') or not stats.get('shutdownAcknowledged'):
                raise RuntimeError('Missing desktop observation or acknowledged guest shutdown.')
        require_cleanup(stats)
        stats['completed'] = True
    except Exception as exc:
        stats['error'] = f'{type(exc).__name__}: {exc}'
        raise
    finally:
        finish(output, stats)


def run(args, requested):
    if not args.trials or len(set(args.trials)) != len(args.trials):
        raise ValueError('Select distinct desktop comparisons.')
    for trial in args.trials:
        options(trial, args.controls)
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
                        observe_copy(args, trial, baseline, base, requested)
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
    interrupted = []
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda signum, frame: interrupted.append(signal.Signals(signum).name))
    run(parser.parse_args(), interrupted)
