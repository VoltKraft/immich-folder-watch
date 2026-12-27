"""Fresh media and read-only continuity checks for the encrypted Windows trial."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile
import zipfile


HERE = Path(__file__).resolve().parent
DRIVER = HERE.parent


def module(path):
    spec = importlib.util.spec_from_file_location('ifw_' + path.stem, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


install = module(DRIVER / 'install.py')
bundle = module(HERE / 'bundle.py')
peer = module(install.QA / 'shipping-handover/windows/accepted_peer.py')
digest, read = bundle.digest, bundle.read
RAM = 3072
PHASES = {'checkpoint': ('prepare', 'cut-import', 'cut-transfer', 'recover-transfer'),
          'accepted': ('prepare', 'cut-accepted', 'recover-accepted')}


def save(path, data):
    """Write a single immutable observation before acknowledging a phase."""
    with path.open('x') as stream:
        json.dump(data, stream, indent=2)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())


def storage_counters():
    files = sorted(Path('/sys/fs/btrfs').glob('*/devinfo/*/error_stats'))
    values = [dict((k, int(v)) for k, v in (line.split() for line in p.read_text().splitlines())) for p in files]
    if not values or any(any(n for key, n in item.items() if key != 'corruption_errs') for item in values):
        raise RuntimeError('Check the local Btrfs error report before using the installation media.')
    return values


def direct(path):
    with subprocess.Popen(['dd', 'if=' + str(path), 'iflag=direct', 'bs=1M', 'status=none'],
                          stdout=subprocess.PIPE) as stream:
        result = hashlib.file_digest(stream.stdout, 'sha256').hexdigest()
        if stream.wait() != 0:
            raise OSError('A direct read of a disposable test input failed.')
        return result


def continuity(root, disk, counters):
    """Reject damaged, backed or changed disks before a cold boot. Never run repair."""
    if disk.sample()['freeDiskBytes'] < disk.reserve_bytes:
        raise RuntimeError('Insufficient local disk reserve.')
    args = ['--object', disk.secret, '--image-opts', '--output=json', disk.image_opts]
    info = json.loads(subprocess.check_output(['qemu-img', 'info', *args], timeout=60))
    assert info['format'] == 'qcow2' and 'backing-filename' not in info
    assert info['virtual-size'] == 42 * install.GIB and info['format-specific']['data']['encrypt']['format'] == 'luks'
    checked = json.loads(subprocess.check_output(['qemu-img', 'check', *args], timeout=180))
    assert not any(checked.get(key) for key in ('check-errors', 'corruptions', 'leaks'))
    firmware = root / 'uefi.qcow2'
    efi = json.loads(subprocess.check_output(['qemu-img', 'info', '--output=json', firmware], timeout=30))
    assert efi['format'] == 'qcow2' and 'backing-filename' not in efi
    subprocess.run(['qemu-img', 'check', '-q', firmware], check=True, timeout=30)
    value = direct(disk.image_path)
    assert storage_counters() == counters
    return dict(encryptedSha256=value, firmwareSha256=digest(firmware), bytes=disk.sample()['fileLength'],
                inode=os.fstat(disk.image.fileno()).st_ino, backing=False, healthy=True)


def provision(args, root, login):
    """Prepare a fresh desktop and the pinned shipping release without retaining the seed."""
    if subprocess.check_output(['stat', '-f', '-c', '%T', root], text=True).strip() != 'tmpfs':
        raise RuntimeError('The setup directory requires tmpfs.')
    if root.parent != Path('/tmp') or root.stat().st_uid != os.getuid() or stat.S_IMODE(root.stat().st_mode) != 0o700:
        raise RuntimeError('Expected the private test directory.')
    staging = 2 * sum(path.stat().st_size for path in (args.python_zip, args.msi, args.powershell, args.package))
    install.encrypted_headroom(root, staging + 256 * install.MIB, RAM)
    counters = storage_counters()
    if sum(d['corruption_errs'] for d in counters) != args.known_corruptions:
        raise RuntimeError('Btrfs counters differ from the previously reviewed host state.')
    for path in (args.iso, args.python_zip, args.msi, args.powershell, args.package, args.receipt):
        if not path.is_file() or path.is_symlink() or ',' in str(path.resolve()):
            raise ValueError('Expected regular input files.')
    assert direct(args.iso) == digest(args.iso) == install.bootstrap.ISO_SHA
    assert digest(args.python_zip) == install.bootstrap.PYTHON_SHA
    assert digest(args.powershell) == install.PWSH_SHA
    release = read(install.REPO / 'tools/RustCompatibilityOracle/installed/release.json')['assets']['windows-x64']
    assert release['sha256'] == install.MSI_SHA == digest(args.msi)
    assert release['bytes'] == args.msi.stat().st_size
    with zipfile.ZipFile(args.python_zip) as zipped:
        assert zipped.testzip() is None
    bundle.check(args.package, read(args.receipt), args.revision, args.package_sha256)
    with tempfile.TemporaryDirectory(dir=root) as temp:
        seed = Path(temp)
        install.answer(seed, False, login)
        shutil.copyfile(args.python_zip, seed / 'python.zip')
        for script in ('provision.ps1', 'clear-logon.ps1', 'shipping_msi.ps1'):
            shutil.copyfile(DRIVER / script, seed / script)
        shutil.copyfile(HERE / 'session.ps1', seed / 'session.ps1')
        shutil.copyfile(install.CORE / 'finish.ps1', seed / 'finish.ps1')
        (seed / 'powercut-retire-only').touch()
        scripts = {f.name: digest(f) for f in seed.glob('*.ps1')}
        install.make_dvd(root / 'seed.iso', 'IFWGUISEED', seed)
    with tempfile.TemporaryDirectory(dir=root) as temp:
        shutil.copyfile(args.msi, Path(temp) / 'shipping.msi')
        assert digest(Path(temp) / 'shipping.msi') == install.MSI_SHA
        install.make_dvd(root / 'shipping.iso', 'IFWMSI304', Path(temp))
    shutil.copyfile(install.bootstrap.FIRMWARE / 'OVMF_VARS_4M.qcow2', root / 'uefi.qcow2')
    assert counters == storage_counters()
    return dict(counters=counters, revision=args.revision, packageSha256=args.package_sha256,
                receiptSha256=digest(args.receipt), isoSha256=install.bootstrap.ISO_SHA, scripts=scripts,
                pythonSha256=install.bootstrap.PYTHON_SHA, powershellSha256=install.PWSH_SHA,
                shippingDiscSha256=digest(root / 'shipping.iso'), msiSha256=install.MSI_SHA)


def observer(args, root, phase, original, preceding):
    """Bind the host-selected receipt and both candidate programs to this boot."""
    raw = args.receipt.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == original['receiptSha256']
    receipt = json.loads(raw)
    assert digest(args.package) == original['packageSha256']
    with tempfile.TemporaryDirectory(dir=root) as temp:
        job = Path(temp)
        install.observer_files(job, 'guided-handover', phase)
        for name in ('powercut_guest.py', 'accepted_guest.py', 'album_receipt.py', 'upload_new_stop.py'):
            path = install.QA / ('' if name == 'upload_new_stop.py' else 'shipping-handover/windows') / name
            shutil.copyfile(path, job / path.relative_to(install.REPO))
        for name in ('guest.py', 'bundle.py'):
            shutil.copyfile(HERE / name, job / name)
        with zipfile.ZipFile(args.package) as archive:
            for name in (bundle.WORKER, bundle.EDITOR):
                (job / name).write_bytes(archive.read(bundle.ROOT + name))
                assert digest(job / name) == receipt['entries'][name]
        manifest = dict(revision=args.revision, packageSha256=args.package_sha256, stage=phase.name)
        if phase.name == 'prepare':
            shutil.copyfile(args.powershell, job / 'powershell.zip')
            assert digest(job / 'powershell.zip') == install.PWSH_SHA
        else:
            manifest['seedSha256'] = read(phase.parent / 'prepare/seeded.json')['seedSha256']
            if preceding.name == 'prepare':
                shutil.copyfile(args.package, job / 'prototype.zip')
                (job / 'windows-package.json').write_bytes(raw)
                assert digest(job / 'prototype.zip') == args.package_sha256
                assert digest(job / 'windows-package.json') == original['receiptSha256']
            else:
                shutil.copyfile(preceding / 'ack.json', job / 'previous.json')
        manifest['files'] = {p.relative_to(job).as_posix(): digest(p) for p in sorted(job.rglob('*')) if p.is_file()}
        save(job / 'manifest.json', manifest)
        shutil.copyfile(job / 'manifest.json', phase / 'manifest.json')
        install.make_dvd(phase / 'inputs.iso', 'IFWGUIJOB', job)
    shutil.copyfile(phase / 'inputs.iso', root / 'job.iso')
    assert digest(root / 'job.iso') == digest(phase / 'inputs.iso')
    assert digest(root / 'shipping.iso') == original['shippingDiscSha256']
    save(phase / 'inputs.json', dict(manifest, dvdSha256=digest(root / 'job.iso'),
                                     manifestSha256=digest(phase / 'manifest.json')))
