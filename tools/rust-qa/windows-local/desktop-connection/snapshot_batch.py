"""Run independent offline desktop observers from one cold, disposable Windows installation."""
import argparse
from contextlib import contextmanager
import importlib.util
import json
import os
from pathlib import Path
import secrets
import shutil
import signal
import subprocess
import tempfile

import candidate_pair
import device_recovery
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
DEVICE_COMPILERS = {
    candidate_pair.PUBLICATION_EDIT: device_recovery.PUBLICATION_RECEIPT,
    candidate_pair.HANDOFF_EDIT: device_recovery.HANDOFF_RECEIPT,
    candidate_pair.SEPARATION_EDIT: device_recovery.SEPARATION_RECEIPT,
    candidate_pair.WAL_EDIT: device_recovery.WAL_RECEIPT,
    candidate_pair.NTFS_EDIT: device_recovery.NTFS_RECEIPT,
    candidate_pair.CLOSE_EDIT: device_recovery.CLOSE_RECEIPT,
    candidate_pair.PARENT_EDIT: device_recovery.PARENT_RECEIPT,
    candidate_pair.BATCH_EDIT: device_recovery.BATCH_RECEIPT,
    candidate_pair.INCOMPLETE_EDIT: device_recovery.INCOMPLETE_RECEIPT,
    candidate_pair.MAPPING_EDIT: device_recovery.MAPPING_RECEIPT,
    candidate_pair.COMMIT_EDIT: device_recovery.COMMIT_RECEIPT,
    candidate_pair.QUEUED_EDIT: device_recovery.EDIT_RECEIPT,
    candidate_pair.LOCAL_RECOVERY: device_recovery.LOCAL_RECEIPT,
    device_recovery.FILTERED_REVISION: device_recovery.FILTERED_RECEIPT,
    '07e3a7efc245916cccf2236985b6cb91d56fd93c': '29046e1304a256d9eaba8261b22ae771ede7cb1d487de4da543063c6b7f090ce',
    'bc7b7918849bf5d16f182fd3b583315599b774b5': '26acdd3da7fb4739ffb49c422938b4f2c56764f21f7c5980e5612f19c4da09fc',
    'd0e8d92e854256ad7416fcade700aa41049c9293': '49a35fc05ef73e8338b7749af3a98b0deb0ea8c8a13265bf134f4b01fadbb088',
    'bcb582c189ec9a4f81e98ce75241614e716cdd5d': '22c8a5cfe7e1f21372319f25560a9b931f0cf33b24bfbe871ba42c81cfcf5699',
    '6db1b8ece884a478711654c55f791936b1730699': '44bf71f75a39e3bacd20549fa1e59dd31913703bfbc434dbda3cd2301d4e3613',
    '56a250079d0ebbe4f2751c9714648ad801ea706e': 'e2b63e5386e8f3bc894835a76ca373e5f8cdf1d00bdc234cfb143f617c179735',
}
EXTRA_OBSERVERS = ('clock-notifications', 'album-names', 'device-recovery')
STANDARD_OBSERVERS = ('no-tray', 'ntfs-unchanged', 'pipe-loss', 'session-end', *EXTRA_OBSERVERS)
CONSUMER = 'desktop-consumer'
NOTEBOOKS = {
    candidate_pair.REVISION: ('cloud-50667456778', '3290d66911c854baaeb355db29b06791b4e7ac07056546c50f149cf923f5b813',
                              '25cb3e929af912c3e64543623e9f7fe0a36d07faba73c52c225134448bef95b9'),
    candidate_pair.TEXT: ('cloud-50641816357', '3cbef59e5c237150e6e4a13b31b938373633be265ebb978e173b6f966945fdfa',
                          '278202ce75dcf1bf89ac9847416b5fb2c2a759569fbbedd86d3dfdc9ab01dd15'),
    candidate_pair.DIVISION: ('cloud-50623587776', 'f2f85b418edfea2efd4fe3ce984fad8477a95db4a781aeefac278b6c88be0a1f',
                              'de219df738a0651761d1de0ff751259030c827186873a83a9403cebc250050bc'),
    candidate_pair.RUNTIME_CREDITS: ('cloud-50553290308', '121f603eccb3889482b175c97c57325cdc7f4bc3dc2899f6867defe5c31570af',
                              '091e7db528a475291bed4dcd933a160e1b5d59317859288fd10dfb8a5a1fb4ca'),
    candidate_pair.FIRST_MINGW: ('cloud-50549451511', '204ffa1181c373c4d178e98a1e90a9401cec04977045f30141f2a3653d8e62c9',
                              '5a21621282224cf0c47fcaaaa41b966c1833b72b5e69098a521f6cb3f3823c8a'),
    candidate_pair.PREVIOUS_MSVC: ('cloud-1219', 'd717ff06ca21d248f78c1c1f562d2f07981fc78b1d13355e344adf4b36fb2bf1',
                                   'f7e9d3eec17d7073a458b2d02c909ec6b6b7ccccd574cb2e0629e10c640eec80'),
    candidate_pair.STOP_FIX: ('cloud-1219', '98658f1f926cc66956bb903067b50a23351ad55d32038edde45e45744b7478a7',
                              '7dfa210b0ae903c10aff898c7cc31a0c50706122a7a505e92ee2e8284f9e0ced'),
    candidate_pair.DISCONNECT: ('local-1217', '4c8a1cd41bbfc7434230107e984a03f3cfa80bbf6ca8676e9d4cd09922e2381a',
                                '7fc051200f720d6e8b9243430871d70e884ca31f856b38560f4efad2325d363e'),
    candidate_pair.SESSION_MONITOR: ('local-1218', '4810ad405a11ec35cccae39f4d9be39112e52cf811fd8e0fcaad5c5362f57e02',
                              'e30e4f27fb5bbff2325e07521b8330f285eba1b291a7d4d5fc97e1f747c4deb3'),
    candidate_pair.DIRECTORY_RECHECK: ('local-1218', 'c62b87fbd5ada60d3d927f98ee81b5e1fdc7c3a4ad8453f0bf3788ece4359dd1',
                              'ec249ac3e19ff7b4f58a9e964fb73b494a846a1188369377f73200a7fce6a123'),
    candidate_pair.STOP_CONTROL: ('local-1218', '35daa90379b211a21318c6c1f6e396c6fb59c671a53904c7a1c92abb20660cbc',
                                  'ef4b05d9d6c720ca1fd3ed9f74608258084a3cb3d0e778679fa39ae12b91e9ba'),
}
TRIALS = (CONSUMER, 'connection-history', 'connection-details', 'tray-restart',
          'cleanup-permissions', 'screen-reader', *STANDARD_OBSERVERS, *CONTROLS, 'build-language', ntfs.MODE)


def options(trial, controls, ntfs_inputs=None, *, revision=candidate_pair.REVISION):
    if trial == CONSUMER:
        if revision not in NOTEBOOKS:
            raise ValueError('Expected a candidate with a pinned Windows Job Notebook build.')
        return dict(consumer_build=controls/revision/NOTEBOOKS[revision][0]/'desktop-consumer-windows-x64')
    if trial not in TRIALS:
        raise ValueError('This observer needs separate provisioning.')
    if trial == ntfs.MODE:
        if not ntfs_inputs or len(ntfs_inputs) != 2:
            raise ValueError('The in-place trial requires --upload-new-ntfs-inputs KIT RECEIPT.')
        return dict(ntfs_inputs=ntfs_inputs)
    if trial == 'clock-notifications':
        return dict(clock_control=install.product_observer(trial)['control_archive'](controls))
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


def consumer_build(controls, pin, hashes):
    candidate_pair.check_package(pin['revision'], pin['packageSha256'], hashes)
    if not __debug__:
        raise ValueError('Job Notebook requires enabled observer assertions.')
    folder = options(CONSUMER, controls, revision=pin['revision'])['consumer_build']
    _, notebook, receipt = NOTEBOOKS[pin['revision']]
    for name, checksum in (('compiler.json', receipt), ('job-notebook.exe', notebook)):
        path = folder/name
        if folder.is_symlink() or path.is_symlink() or not path.is_file() or install.bootstrap.digest(path) != checksum:
            raise ValueError('Unexpected independent desktop input: ' + name)
    compiler = json.loads((folder/'compiler.json').read_bytes())
    if (compiler['revision'] != pin['revision'] or compiler['target'] != 'x86_64-pc-windows-msvc'
            or compiler['dependencies']['root'] != 'job-notebook' or compiler['executableSha256'] != notebook):
        raise ValueError('Different Job Notebook compiler receipt.')
    return notebook


def consumer_staged(output, inputs):
    compiler = output/'consumer-compiler.json'
    _, notebook, receipt = NOTEBOOKS[inputs['revision']]
    if (compiler.is_symlink() or not compiler.is_file() or install.bootstrap.digest(compiler) != receipt
            or inputs['consumerSha256'] != notebook or inputs['files']['app/job-notebook.exe'] != notebook):
        raise ValueError('Changed Job Notebook executable or compiler receipt.')


def consumer_activity(stats, result):
    # Recheck the recorded event order from windows_trial.py after COM1 transport.
    if stats.get('observerFailures') or stats.get('retryInputs') or 'peer' in stats:
        raise ValueError('Expected one offline Job Notebook trial.')
    lines = result['activity']
    log = iter(lines)
    for label in ('Application started', 'Settings saved: long batches', 'Job started: long batches', 'Window hidden',
                  'Job completed: long batches (40 batches, sum of squares 22140)', 'Window opened',
                  'Application stopped', 'Application started', 'Window opened', 'Application stopped'):
        if not any(line.endswith(label) for line in log):
            raise ValueError('Missing or out-of-order Job Notebook event: ' + label)
    if (sum('Job completed:' in line for line in lines) != 1
            or any(sum(line.endswith(event) for line in lines) != 2 for event in ('Application started', 'Application stopped'))):
        raise ValueError('Unexpected Job Notebook activity count.')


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


def prepare_base(root, iso, python, console_login=None, *, wpf=None):
    if (install.bootstrap.digest(iso) != install.bootstrap.ISO_SHA or
            install.bootstrap.digest(python) != install.bootstrap.PYTHON_SHA):
        raise ValueError('Unexpected Windows DVD or Python runtime.')
    with tempfile.TemporaryDirectory(dir=root) as folder:
        seed = Path(folder)
        install.standard_seed(seed, python)
        extra = {} if wpf is None else dict(wpfSetup=wpf.stage(root, seed))
        files = {f.name: install.bootstrap.digest(f) for f in seed.iterdir()}
        if files['python.zip'] != install.bootstrap.PYTHON_SHA:
            raise ValueError('Unexpected staged Python runtime.')
        install.answer(seed, False, console_login)
        (seed / 'snapshot-before-login').touch()
        install.make_dvd(root / 'seed.iso', 'IFWGUISEED', seed)
    shutil.copyfile(install.bootstrap.FIRMWARE / 'OVMF_VARS_4M.qcow2', root / 'uefi.qcow2')
    return dict(trial='snapshot-base', files=files, isoSha256=install.bootstrap.ISO_SHA, **extra)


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
                             **options(trial, args.controls, getattr(args, 'ntfs_inputs', None), revision=base['revision']))
    if trial == CONSUMER:
        consumer_staged(output, inputs)
    if trial in PRESEAL:
        preseal(root, output, inputs)
    return inputs


def observe_copy(args, trial, snapshot, base, requested, *, prepare=prepare_offline, observe=None, console_login=None, guest_trial=None):
    output = args.output / trial
    output.mkdir()
    stats = receipt(guest_trial or trial, args.ram)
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
                if trial == 'session-end':
                    if not console_login or observe is not None:
                        raise ValueError('Session changes require the isolated offline console.')
                    install.observe(root, output, None, inputs, stats, requested, child, console_login)
                else:
                    (observe or install.observe)(root, output, None, inputs, stats, requested, child)
            snapshot.check()
            install.require_combined_checks(inputs, stats)
            if trial == CONSUMER:
                consumer_activity(stats, json.loads((output/'native-com1-result.json').read_bytes()))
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
    if 'screen-reader' in trials:
        reader = install.product_observer('screen-reader')
        reader['check_installer'](reader['ROOT']/'artifacts/rust/windows-reader/input'/reader['ASSET'])
    if any(t in (*STANDARD_OBSERVERS, CONSUMER) for t in trials):
        pin = package_pin(args.package, args.receipt)
        entries = json.loads(args.receipt.read_bytes())['entries']
        if CONSUMER in trials:
            consumer_build(args.controls, pin, entries)
        for trial in trials:
            if trial not in STANDARD_OBSERVERS:
                continue
            observer = install.product_observer(trial)
            observer['check_package'](pin['revision'], pin['packageSha256'], entries)
            if trial == 'clock-notifications':
                observer['control_worker'](options(trial, args.controls)['clock_control'])
            if trial == 'device-recovery':
                receipt, _, _ = observer['diagnostic'](pin['revision'])
                if install.bootstrap.digest(receipt) != DEVICE_COMPILERS[pin['revision']]:
                    raise ValueError('Different device recovery build.')
    if ntfs.MODE in trials:
        ntfs_inventory(args.ntfs_inputs, package_pin(args.package, args.receipt),
                       json.loads(args.receipt.read_bytes())['entries'])
    for trial in trials:
        if trial in CONTROLS:
            argument, selection = CONTROLS[trial]
            install.read_worker_control(selection, *options(trial, args.controls)[argument])


def run(args, requested):
    check_offline(args, args.trials)
    run_batch(args, requested, observe_copy)


def run_batch(args, requested, observe_child, *, wpf=None):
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
            # The second sign-in uses the same transient test account as a portable update.
            login = secrets.token_hex(18) + 'Af91' if 'session-end' in args.trials else None
            base = prepare_base(root, args.iso, args.python, login, wpf=wpf)
            base.update(pin)
            install.write_json(args.output / 'inputs.json', base)
            if requested:
                raise InterruptedError(requested[0])
            with encrypted_disk.encrypted_disk(root, stats['encryptedDisk']) as disk:
                install.observe(root, args.output, args.iso, base, stats, requested, disk)
                if not stats.get('snapshotRequested') or not stats.get('seedEjected') or (root / 'seed.iso').exists():
                    raise RuntimeError('The guest did not shut down at the pre-login checkpoint.')
                if wpf is not None:
                    wpf.confirm(root, base, stats)
                with encrypted_disk.verified_snapshot(root, disk, stats['snapshot'], counters=counters) as baseline:
                    for trial in args.trials:
                        if requested:
                            raise InterruptedError(requested[0])
                        print('Restoring', trial, flush=True)
                        if trial == 'session-end':
                            observe_copy(args, trial, baseline, base, requested, console_login=login)
                        else:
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
