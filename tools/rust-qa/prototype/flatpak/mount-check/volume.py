"""A synthetic drive available only in the observer's private Linux namespace."""
from contextlib import contextmanager
import errno
import fcntl
import hashlib
import os
from pathlib import Path
import subprocess


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def identity(path):
    info = path.stat()
    return [info.st_dev, info.st_ino]


def mount_id(path):
    fd = os.open(path, os.O_DIRECTORY | os.O_PATH | os.O_NOFOLLOW)
    try:
        lines = Path(f'/proc/self/fdinfo/{fd}').read_text().splitlines()
        value, = [int(line.split()[1]) for line in lines if line.startswith('mnt_id:')]
        return value
    finally:
        os.close(fd)


def require_private():
    own = Path('/proc/self')
    for ns in ('mnt', 'user'):
        if (own/'ns'/ns).readlink() == Path(os.environ['IFW_BEFORE_' + ns.upper()]):
            raise RuntimeError('Refusing to run outside an isolated namespace')
    if (own/'uid_map').read_text().split() != [str(os.getuid()), str(os.getuid()), '1'] or not os.getuid():
        raise RuntimeError('Expected an unprivileged --map-current-user namespace')
    if any('shared:' in line.split(' - ', 1)[0] for line in (own/'mountinfo').read_text().splitlines()):
        raise RuntimeError('Mount propagation must be private')


def lock_errno(photo):
    with photo.open('rb') as file:
        try:
            fcntl.flock(file, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except OSError as error:
            if error.errno != errno.ENOSYS:
                raise
            return error.errno
    return 0


def require_absent(folder):
    try:
        folder.lstat()
    except FileNotFoundError:
        return
    raise AssertionError('The unmounted camera directory is still accessible')


class Drive:
    def __init__(self, work):
        require_private()
        assert work.resolve(strict=True) == work and work.stat().st_uid == os.getuid()
        self.medium, self.export = work/'medium', work/'export'
        self.slot = self.export/'slot'
        self.camera = self.medium/'Camera'
        for path in (self.medium, self.export, self.slot, self.camera):
            path.mkdir(mode=0o700)
        self.base = mount_id(self.slot)
        self.bound = None

    def attach(self):
        require_private()
        assert self.bound is None and mount_id(self.slot) == self.base and not list(self.slot.iterdir())
        # util-linux's newer mount API can reject a bind inside a private user namespace.
        subprocess.run(['mount', '-n', '--bind', self.medium, self.slot], check=True,
                       env={**os.environ, 'LIBMOUNT_FORCE_MOUNT2': 'always'})
        self.bound = mount_id(self.slot)
        assert self.bound != self.base and (self.slot/'Camera').samefile(self.camera)
        return self.bound

    def detach(self):
        # The watcher and FUSE daemon may both hold descriptors on this bind.
        # Remove the name from this namespace and leave the medium itself intact.
        require_private()
        assert self.bound is not None and mount_id(self.slot) == self.bound and self.slot.samefile(self.medium)
        subprocess.run(['umount', '-n', '--internal-only', '--lazy', self.slot], check=True)
        self.bound = None
        assert mount_id(self.slot) == self.base and not list(self.slot.iterdir())
        require_absent(self.slot/'Camera')

    @contextmanager
    def mounted(self):
        try:
            yield self.attach()
        finally:
            if self.bound is not None:
                self.detach()
