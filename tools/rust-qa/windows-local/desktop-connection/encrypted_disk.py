"""Use an encrypted, anonymous local file for a disposable Windows system disk."""
from contextlib import contextmanager, ExitStack
import fcntl
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile


GIB = 1024**3
STORE = Path('/var/tmp')
SECRET = 'ifw-disposable-key'
FIRMWARE_TEMPLATE = Path('/usr/share/edk2/ovmf/OVMF_VARS_4M.qcow2')


class _Disk:
    reserve_bytes = 8*GIB

    def __init__(self, image, key, size, reserve_fd, root):
        self.root = root.resolve(strict=True)
        self.image = image
        self.reserve_fd = reserve_fd
        self.size = size
        self.max_file_bytes = size + GIB
        # Both descriptors belong to the supervisor. Children can normally close
        # every inherited fd and still open these two exact Linux objects.
        proc = Path('/proc')/str(os.getpid())/'fd'
        self.image_path = proc/str(image.fileno())
        self.key_path = proc/str(key)
        self.secret = f'secret,id={SECRET},file={self.key_path}'
        self.qemu_args = ('-object', self.secret)
        self.drive = f'format=qcow2,encrypt.key-secret={SECRET},file={self.image_path},cache=none'
        self.image_opts = f'driver=qcow2,encrypt.key-secret={SECRET},file.driver=file,file.filename={self.image_path}'

    def sample(self):
        """Report allocated space and free space on the held image's filesystem."""
        disk = os.fstat(self.image.fileno())
        fs = os.fstatvfs(self.image.fileno())
        if disk.st_nlink or not stat.S_ISREG(disk.st_mode):
            raise RuntimeError('Expected an anonymous regular system disk.')
        return dict(allocatedBytes=disk.st_blocks*512, fileLength=disk.st_size,
                    freeDiskBytes=fs.f_bavail*fs.f_frsize)


@contextmanager
def encrypted_disk(root, stats, *, size=42*GIB):
    """Provide QEMU arguments and samples until the supervisor has stopped its guest."""
    root = Path(root)
    if not 0 < size <= 42*GIB:
        raise ValueError('The disposable disk must be at most 42 GiB.')
    if root.stat().st_uid != os.getuid() or root.stat().st_mode & 0o077:
        raise ValueError('Expected a private supervisor directory.')
    fs_type = subprocess.check_output(['stat', '-f', '-c', '%T', STORE], text=True).strip()
    if STORE.resolve() != STORE or fs_type not in {'btrfs', 'xfs', 'ext2/ext3'}:
        raise ValueError('Expected a local disk-backed /var/tmp directory.')
    disk = None
    directory = None
    try:
        with ExitStack() as stack:
            directory = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix='ifw-encrypted-', dir=STORE)))
            reserve_fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
            stack.callback(os.close, reserve_fd)
            image = stack.enter_context(tempfile.TemporaryFile(dir=directory))
            key = os.memfd_create(SECRET, os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING)
            stack.callback(os.close, key)
            passphrase = os.urandom(32).hex().encode('ascii')
            if os.write(key, passphrase) != len(passphrase):
                raise OSError('Incomplete disposable disk key.')
            del passphrase
            os.lseek(key, 0, os.SEEK_SET)
            fcntl.fcntl(key, fcntl.F_ADD_SEALS,
                        fcntl.F_SEAL_WRITE | fcntl.F_SEAL_GROW | fcntl.F_SEAL_SHRINK | fcntl.F_SEAL_SEAL)
            disk = _Disk(image, key, size, reserve_fd, root)
            stats.update(directory=str(directory), image=str(disk.image_path), filesystem=fs_type,
                         virtualBytes=size, maxFileBytes=disk.max_file_bytes, reserveBytes=disk.reserve_bytes,
                         keyStorage='sealed anonymous memfd')
            if disk.sample()['freeDiskBytes'] < disk.max_file_bytes + disk.reserve_bytes:
                raise RuntimeError('Insufficient local disk space for the disposable system disk and reserve.')
            obj = ['--object', disk.secret]
            subprocess.run(['qemu-img', 'create', '-q', *obj, '-f', 'qcow2', '-o',
                            f'encrypt.format=luks,encrypt.key-secret={SECRET}', disk.image_path, str(size)],
                           check=True, timeout=60)
            info = json.loads(subprocess.check_output(
                ['qemu-img', 'info', *obj, '--image-opts', '--output=json', disk.image_opts], timeout=60))
            if (info.get('format') != 'qcow2' or info.get('virtual-size') != size or 'backing-filename' in info
                    or info['format-specific']['data']['encrypt']['format'] != 'luks'):
                raise RuntimeError('Unexpected disposable image format, capacity or backing image.')
            stats.update(format='qcow2', encryption='luks', initial=disk.sample())
            try:
                yield disk
            finally:
                stats['lastSample'] = disk.sample()
    finally:
        if disk is not None:
            stats['keyDestroyed'] = not disk.key_path.exists()
            stats['removed'] = not disk.image_path.exists() and not directory.exists()


def storage_counters():
    """Pin each local Btrfs device's counters, including historical checksum failures."""
    devices = {}
    for path in sorted(Path('/sys/fs/btrfs').glob('*/devinfo/*/error_stats')):
        values = {k: int(v) for k, v in (line.split() for line in path.read_text().splitlines())}
        if (not {'write_errs', 'read_errs', 'flush_errs', 'corruption_errs', 'generation_errs'} <= values.keys()
                or any(n for key, n in values.items() if key != 'corruption_errs')):
            raise RuntimeError('Check the local Btrfs error report before reusing a test disk.')
        devices[str(path)] = values
    if not devices:
        raise RuntimeError('No Btrfs device counters available for the test batch.')
    return devices


def _direct_digest(disk):
    """Bypass the page cache so a good buffered read cannot mask a storage failure."""
    with subprocess.Popen(['dd', 'if='+str(disk.image_path), 'iflag=direct', 'bs=1M', 'status=none'],
                          stdout=subprocess.PIPE) as stream:
        result = hashlib.file_digest(stream.stdout, 'sha256').hexdigest()
        if stream.wait() != 0:
            raise OSError('A direct read of the disposable disk failed.')
        return result


def _firmware(root):
    path = root/'uefi.qcow2'
    s = path.lstat()
    if not stat.S_ISREG(s.st_mode) or s.st_nlink != 1 or s.st_uid != os.getuid() or s.st_size > 16*1024**2:
        raise ValueError('Expected private UEFI variable storage.')
    return path


def _check_destination(root):
    """Only replace the unmodified copy of OVMF_VARS staged by install.prepare()."""
    if os.path.lexists(root/'uefi.qcow2') and _firmware(root).read_bytes() != FIRMWARE_TEMPLATE.read_bytes():
        raise ValueError('Refusing to overwrite an existing guest firmware image.')


def _inspect(disk, counters):
    """Check both standalone disks without repairs or following a backing chain."""
    sample = disk.sample()
    if sample['freeDiskBytes'] < disk.reserve_bytes or sample['fileLength'] > disk.max_file_bytes:
        raise RuntimeError('The snapshot disk or free space reached the reserve.')
    firmware = _firmware(disk.root)
    for args, encrypted in [(['--object', disk.secret, '--image-opts', disk.image_opts], True),
                            (['-f', 'qcow2', firmware], False)]:
        info = json.loads(subprocess.check_output(['qemu-img', 'info', '--output=json', *args], timeout=60))
        if (info.get('format') != 'qcow2' or 'backing-filename' in info or info.get('snapshots')
                or (encrypted and (info['virtual-size'] != disk.size or
                                   info['format-specific']['data']['encrypt']['format'] != 'luks'))):
            raise RuntimeError('Unexpected snapshot image format, capacity or backing image.')
        result = json.loads(subprocess.check_output(
            ['qemu-img', 'check', '--output=json', *args], timeout=180))
        if any(result.get(key) for key in ('check-errors', 'corruptions', 'leaks')):
            raise RuntimeError('An inconsistent disk cannot be used for a desktop batch.')
    checked = dict(encryptedSha256=_direct_digest(disk),
                   firmwareSha256=hashlib.sha256(firmware.read_bytes()).hexdigest(),
                   bytes=sample['fileLength'], inode=os.fstat(disk.image.fileno()).st_ino,
                   backing=False, healthy=True)
    if storage_counters() != counters:
        raise RuntimeError('Btrfs error counters changed during the desktop batch.')
    return checked


class _Snapshot:
    def __init__(self, disk, counters, original):
        self.disk = disk
        self.counters = counters
        self.original = original
        self.active = True
        self.busy = False

    def check(self):
        if _inspect(self.disk, self.counters) != self.original:
            raise RuntimeError('The desktop baseline disk or its UEFI variables changed.')

    @contextmanager
    def clone(self, root, stats):
        """Create an independent encrypted cold copy. The caller owns the temporary UEFI directory."""
        root = Path(root)
        if not self.active or self.busy or root.resolve(strict=True) == self.disk.root:
            raise ValueError('Expected one active batch and a separate private child directory.')
        self.busy = True
        try:
            self.check()
            with encrypted_disk(root, stats, size=self.disk.size) as child:
                # The destination was just created, has no backing, and has its own new key.
                base_id = 'ifw-base-key'
                source = self.disk.image_opts.replace(SECRET, base_id)
                objects = ['--object', self.disk.secret.replace(SECRET, base_id), '--object', child.secret]
                subprocess.run(['qemu-img', 'convert', '-n', '--target-is-zero', '-T', 'none', '-t', 'none',
                                '--image-opts', '--target-image-opts', *objects, source, child.image_opts],
                               check=True, timeout=600)
                subprocess.run(['qemu-img', 'compare', '-q', '-T', 'none', '--image-opts',
                                *objects, source, child.image_opts], check=True, timeout=600)
                with tempfile.TemporaryDirectory(dir=root) as staging:
                    replacement = Path(staging)/'variables'
                    replacement.write_bytes(_firmware(self.disk.root).read_bytes())
                    replacement.chmod(0o600)
                    _check_destination(root)
                    os.replace(replacement, root/'uefi.qcow2')
                copy = _inspect(child, self.counters)
                if (copy['firmwareSha256'] != self.original['firmwareSha256']
                        or copy['encryptedSha256'] == self.original['encryptedSha256']
                        or copy['inode'] == self.original['inode']):
                    raise RuntimeError('Expected matching firmware and a separately encrypted disk.')
                self.check()
                stats['snapshot'] = dict(source=self.original.copy(), child=copy, compared=True)
                yield child
        finally:
            self.busy = False


@contextmanager
def verified_snapshot(root, disk, stats, *, counters=None):
    """Hold one freshly provisioned, shut-down anonymous disk for isolated sequential cold clones.

    Enter inside encrypted_disk() and after confirmed shutdown. Pass storage_counters()
    from before provisioning to cover setup. No named system image or running guest is accepted.
    """
    root = Path(root)
    if (not isinstance(disk, _Disk) or disk.image.closed or disk.root != root.resolve(strict=True)
            or disk.image_path.stat().st_ino != os.fstat(disk.image.fileno()).st_ino):
        raise ValueError('Expected a live batch disk from this supervisor.')
    current = storage_counters()
    if counters is not None and current != counters:
        raise RuntimeError('Btrfs error counters changed during provisioning.')
    baseline = _Snapshot(disk, current, _inspect(disk, current))
    stats.update(original=baseline.original.copy(), storageCounters=current, verifiedAfterBatch=False)
    try:
        yield baseline
    finally:
        baseline.active = False
        baseline.check()
        stats.update(verifiedAfterBatch=True)


def self_test():
    """Write and reread opposite ends of a small encrypted image using independent QEMU processes."""
    report = {}
    with tempfile.TemporaryDirectory(dir='/tmp', prefix='ifw-disk-probe-') as root:
        try:
            with encrypted_disk(root, report, size=32*1024**2) as disk:
                for name, offset, pattern in [('first', 0, 90), ('last', disk.size - 4096, 37)]:
                    io = ['qemu-io', '--object', disk.secret, '--nocache', '--image-opts']
                    subprocess.run([*io, '-c', f'write -P {pattern} {offset} 4096', '-c', 'flush', disk.image_opts],
                                   check=True, stdout=subprocess.DEVNULL, timeout=60)
                    subprocess.run([*io, '-r', '-c', f'read -P {pattern} {offset} 4096', disk.image_opts],
                                   check=True, stdout=subprocess.DEVNULL, timeout=60)
                    report[name+'PatternRead'] = True
                without_key = f'driver=qcow2,file.driver=file,file.filename={disk.image_path}'
                refusal = subprocess.run(['qemu-io', '--image-opts', '-r', '-c', 'read 0 4096', without_key],
                                         capture_output=True, timeout=20)
                assert refusal.returncode and b'key-secret' in refusal.stderr, refusal.stderr
                report['refusedWithoutKey'] = True
                assert not list(Path(report['directory']).iterdir())
                raise InterruptedError('Exercise cleanup after the observer exits.')
        except InterruptedError as exc:
            if exc.args != ('Exercise cleanup after the observer exits.',):
                raise
        assert report['removed'] and report['keyDestroyed'] and not list(Path(root).iterdir())
    return report


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--self-test', action='store_true', required=True)
    parser.parse_args()
    print(json.dumps(self_test(), indent=2))
