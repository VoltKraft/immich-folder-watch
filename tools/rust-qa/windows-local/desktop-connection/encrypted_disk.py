"""Use an encrypted, anonymous local file for a disposable Windows system disk."""
from contextlib import contextmanager, ExitStack
import fcntl
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile


GIB = 1024**3
STORE = Path('/var/tmp')
SECRET = 'ifw-disposable-key'


class _Disk:
    reserve_bytes = 8*GIB

    def __init__(self, image, key, size, reserve_fd):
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
            disk = _Disk(image, key, size, reserve_fd)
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
