"""Install and supervise one ephemeral Server Core worker guest with private tmpfs staging."""
import argparse
from contextlib import ExitStack
from functools import cache
import hashlib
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
import time

HERE = Path(__file__).resolve().parent
GIB = 1024**3
ISO_SHA = '64bd88c4cc99068ffc9727cc08f2e56ddc5707d175323f5aa0a8ab1d63d0815f'
PYTHON_SHA = '9e35319bffedab8b36ad44d8f377cb4f1733bcec257a0b6d04d94f01486ddb38'
FIRMWARE = Path('/usr/share/edk2/ovmf')


def digest(path):
    with path.open('rb') as data:
        return hashlib.file_digest(data, 'sha256').hexdigest()


def available():
    for line in Path('/proc/meminfo').read_text().splitlines():
        if line.startswith('MemAvailable:'):
            return int(line.split()[1]) * 1024
    raise RuntimeError('Host available memory is unknown.')


MEMORY_MIB = 2048
VCPUS = 2


@cache
def encrypted():
    return runpy.run_path(str(HERE/'encrypted_core.py'))


def verify_encrypted_live(root, proc):
    encrypted()['verify_live'](root, proc)


def record_installation(root, iso_sha, python_sha, provenance='created-before-installation', *, local=False):
    identity = root.stat()
    receipt = dict(format='ifw-ephemeral-core-v1', provenance=provenance, directoryDevice=identity.st_dev,
                   directoryInode=identity.st_ino, directoryOwner=identity.st_uid, isoSha256=iso_sha,
                   pythonSha256=python_sha, ramMiB=MEMORY_MIB, vcpus=VCPUS, network='none',
                   virtualDiskBytes=42*GIB, machine='q35,accel=kvm')
    if local:
        receipt['storage'] = 'encrypted-local'
    with (root / 'installation.json').open('x') as out:
        json.dump(receipt, out, indent=2)
        out.write('\n')


def prepare(root, iso, python, *, local=False):
    if (root.parent != Path('/tmp') or not re.fullmatch(r'ifw-core-[A-Za-z0-9_-]+', root.name)
            or subprocess.check_output(['stat', '-f', '-c', '%T', root.parent], text=True).strip() != 'tmpfs'):
        raise ValueError('Use a new ifw-core-* directory immediately below the host tmpfs /tmp.')
    if local:
        encrypted()['preflight'](root.parent, available())
    elif available() < 12*GIB or shutil.disk_usage(root.parent).free < 10*GIB:
        raise RuntimeError('Insufficient free host memory or tmpfs space for a fresh installation.')
    iso_sha, python_sha = digest(iso), digest(python)
    if iso_sha != ISO_SHA or python_sha != PYTHON_SHA:
        raise ValueError('The local installation medium or embedded Python differs from the verified input.')
    root.mkdir(mode=0o700)  # Reject any existing directory, including old disk images.
    record_installation(root, iso_sha, python_sha, local=local)
    seed = root / 'seed'
    seed.mkdir()
    template = (HERE / 'unattend.xml').read_text()
    credential = secrets.token_urlsafe(27) + 'aA1!'
    assert template.count('@GENERATED@') == 2
    (seed / 'Autounattend.xml').write_text(template.replace('@GENERATED@', credential))
    for script in ('provision.ps1', 'run_worker.ps1', 'finish.ps1'):
        shutil.copyfile(HERE / script, seed / script)
    shutil.copyfile(python, seed / 'python.zip')
    subprocess.run(['xorriso', '-as', 'mkisofs', '-quiet', '-J', '-R', '-V', 'IFWCORESEED',
                    '-o', root / 'seed.iso', seed], check=True)
    if not local:
        subprocess.run(['qemu-img', 'create', '-f', 'qcow2', root / 'core.qcow2', '42G'], check=True)
    shutil.copyfile(FIRMWARE / 'OVMF_VARS_4M.qcow2', root / 'uefi.qcow2')
    (root / 'jobs').mkdir()


def guest_slot_path():
    slot = Path.home() / '.local/share/ifw-qa/server2025-x64/guest-slot.lock'
    old_mask = os.umask(0o077)
    try:
        slot.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    finally:
        os.umask(old_mask)
    return slot


def arguments(iso, disk=None):
    drive = (['-drive', 'if=none,id=core,format=qcow2,discard=unmap,detect-zeroes=unmap,file=core.qcow2']
             if disk is None else [*disk.qemu_args, '-drive', 'if=none,id=core,discard=unmap,detect-zeroes=unmap,' + disk.drive])
    return ['qemu-system-x86_64', '-name', 'ifw-core-worker', '-nodefaults', '-no-user-config',
            '-machine', 'q35,accel=kvm', '-cpu', 'host,hv-relaxed=on,hv-vapic=on,hv-time=on',
            '-smp', str(VCPUS), '-m', f'{MEMORY_MIB}M', '-nic', 'none', '-display', 'none', '-device', 'VGA,vgamem_mb=16',
            '-drive', f'if=pflash,unit=0,format=qcow2,readonly=on,file={FIRMWARE}/OVMF_CODE_4M.qcow2',
            '-drive', 'if=pflash,unit=1,format=qcow2,file=uefi.qcow2',
            *drive,
            '-device', 'ide-hd,drive=core,bus=ide.0,bootindex=1',
            '-drive', f'if=none,id=install,format=raw,media=cdrom,readonly=on,file={iso}',
            '-device', 'ide-cd,drive=install,bus=ide.1,bootindex=2',
            '-drive', 'if=none,id=seed,format=raw,media=cdrom,readonly=on,file=seed.iso',
            '-device', 'ide-cd,drive=seed,bus=ide.2',
            '-drive', 'if=none,id=tests,media=cdrom,readonly=on',
            '-device', 'ide-cd,id=test-disc,drive=tests,bus=ide.3',
            '-qmp', 'unix:monitor.sock,server=on,wait=off', '-serial', 'file:serial.log',
            '-serial', 'unix:finish.sock,server=on,wait=off',
            '-pidfile', 'qemu.pid', '-D', 'qemu.log']


def start(root, iso):
    args = [*arguments(iso), '-daemonize']
    guest_slot_path()
    soft, hard = resource.getrlimit(resource.RLIMIT_FSIZE)
    maximum = 11 * GIB if soft == resource.RLIM_INFINITY else min(soft, 11 * GIB)
    resource.setrlimit(resource.RLIMIT_FSIZE, (maximum, hard))
    try:
        runpy.run_path(str(HERE.parent / 'guest_slot.py'))['run'](args, cwd=root)
    finally:
        resource.setrlimit(resource.RLIMIT_FSIZE, (soft, hard))


class Monitor:
    def __init__(self, root, stack):
        self.sock = stack.enter_context(socket.socket(socket.AF_UNIX))
        self.sock.settimeout(8)
        self.sock.connect(str(root / 'monitor.sock'))
        self.stream = stack.enter_context(self.sock.makefile('rwb', buffering=0))
        self.events = stack.enter_context((root / 'qmp.jsonl').open('a'))
        assert 'QMP' in json.loads(self.stream.readline())
        self.call('qmp_capabilities')
        assert self.call('query-name') == {'name': 'ifw-core-worker'}

    def receive(self):
        line = self.stream.readline()
        if not line:
            return None
        msg = json.loads(line)
        if 'event' in msg:
            self.events.write(json.dumps(msg) + '\n')
            self.events.flush()
        return msg

    def call(self, cmd, args=None):
        self.stream.write((json.dumps({'execute': cmd, 'arguments': args or {}}) + '\n').encode())
        while (event := self.receive()) is not None:
            if 'return' in event:
                return event['return']
            if 'error' in event:
                raise RuntimeError(event['error'])
        raise EOFError('QEMU stopped.')

    def drain(self):
        while select.select([self.sock], [], [], 0)[0]:
            if self.receive() is None:
                break


def owned_pidfds(root):
    """Pin each live QEMU process that owns the exact scratch disk, even without a PID file."""
    native = Path(shutil.which('qemu-system-x86_64')).resolve()
    disk = (root / 'core.qcow2').stat()
    found = []
    for proc in Path('/proc').glob('[0-9]*'):
        pid = int(proc.name)
        try:
            if proc.stat().st_uid != os.getuid():
                continue
            pidfd = os.pidfd_open(pid)
        except (FileNotFoundError, ProcessLookupError):
            continue
        try:
            if (proc / 'exe').resolve() != native:
                continue
            args = (proc / 'cmdline').read_bytes().split(b'\0')
            if not all(name in args and args[args.index(name)+1] == value for name,value in (
                    (b'-name', b'ifw-core-worker'), (b'-m', b'2048M'), (b'-nic', b'none'))):
                continue
            for fd in (proc / 'fd').iterdir():
                try:
                    same = os.path.samestat(disk, fd.stat())
                except FileNotFoundError:
                    continue
                if same:
                    found.append(pidfd)
                    break
        except (FileNotFoundError, ProcessLookupError):
            pass
        finally:
            if pidfd not in found:
                os.close(pidfd)
    return found


def stop_remaining(root):
    """Terminate only a positively identified process, including when QMP startup failed."""
    for pidfd in owned_pidfds(root):
        try:
            for sig, timeout in [(signal.SIGTERM, 10), (signal.SIGKILL, 5)]:
                try:
                    signal.pidfd_send_signal(pidfd, sig)
                except ProcessLookupError:
                    break
                if select.select([pidfd], [], [], timeout)[0]:
                    break
            else:
                raise RuntimeError('The identified guest process has not exited.')
        finally:
            os.close(pidfd)


def request_guest_shutdown(root):
    """Ask the provisioned guest to call Windows shutdown using only its second serial port."""
    try:
        with socket.socket(socket.AF_UNIX) as channel:
            channel.settimeout(4)
            channel.connect(str(root / 'finish.sock'))
            channel.sendall(b'IFW-CORE SHUTDOWN\n')
            with channel.makefile('rb') as reply:
                return reply.readline(80).strip() == b'IFW-CORE SHUTDOWN RECEIVED'
    except OSError:
        return False


def supervise(root, monitor, stop_requested, *, boot=True, disk=None, child=None):
    pidfile = root / 'qemu.pid'
    started = time.monotonic()
    stop_at = None
    acpi_sent = False
    current = None
    last_log = -30
    with (root / 'resources.jsonl').open('a') as log:
        while pidfile.exists():
            if child is not None and encrypted()['exited'](child):
                break
            elapsed = time.monotonic() - started
            free = available()
            storage = encrypted()['sample'](disk).copy() if disk is not None else {}
            allocated = storage.pop('allocatedBytes') if storage else (root / 'core.qcow2').stat().st_blocks * 512
            tmp_free = shutil.disk_usage(root).free
            if free < 4.25*GIB or tmp_free < 3*GIB or allocated > 9.5*GIB:
                raise RuntimeError('Host resource reserve reached.')
            if elapsed - last_log >= 20:
                log.write(json.dumps(dict(seconds=round(elapsed), availableHostBytes=free,
                                         allocatedDiskBytes=allocated, freeTmpfsBytes=tmp_free, **storage)) + '\n')
                log.flush()
                last_log = elapsed
                if not (root / 'guest-ready').exists():
                    if 'IFW-CORE READY' in (root / 'serial.log').read_text(errors='replace'):
                        (root / 'guest-ready').touch()
                    else:
                        monitor.call('screendump', {'filename': str(root / 'setup-screen.ppm')})
            if (root / 'continue-setup').exists():
                (root / 'continue-setup').unlink()
                monitor.call('send-key', {'keys': [{'type': 'qcode', 'data': 'ret'}]})
            if boot and elapsed < 12:
                monitor.call('send-key', {'keys': [{'type': 'qcode', 'data': 'spc'}]})
            if stop_requested() or elapsed > 7200 or (root / 'finish').exists():
                if stop_at is None:
                    stop_at = time.monotonic()
                    requested = (root / 'guest-ready').exists() and request_guest_shutdown(root)
                    (root / 'shutdown-request.json').write_text(json.dumps({'windowsReceived': requested}) + '\n')
                    if not requested and pidfile.exists():
                        monitor.call('system_powerdown')
                        acpi_sent = True
                elif not acpi_sent and time.monotonic() - stop_at > 45:
                    monitor.call('system_powerdown')
                    acpi_sent = True
                elif time.monotonic() - stop_at > 240:
                    raise RuntimeError('Windows did not finish shutting down in 240 seconds.')
            if stop_at is None and (root / 'insert').exists():
                filehash = (root / 'insert').read_text().strip()
                if not re.fullmatch(r'[0-9a-f]{64}', filehash):
                    raise ValueError('Invalid test DVD digest.')
                if current != filehash:
                    media = root / 'jobs' / (filehash + '.iso')
                    if media.is_symlink() or digest(media) != filehash:
                        raise ValueError('Test DVD digest mismatch.')
                    monitor.call('blockdev-change-medium', {'id': 'test-disc', 'filename': str(media),
                                                            'format': 'raw', 'read-only-mode': 'read-only'})
                    current = filehash
            monitor.drain()
            time.sleep(1)
    monitor.drain()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('scratch', type=Path)
    parser.add_argument('windows_iso', type=Path)
    parser.add_argument('python_zip', type=Path)
    parser.add_argument('--storage', choices=['tmpfs', 'encrypted-local'], default='tmpfs')
    args = parser.parse_args()
    os.umask(0o077)
    iso = args.windows_iso.resolve(strict=True)
    local = args.storage == 'encrypted-local'
    prepare(args.scratch, iso, args.python_zip.resolve(strict=True), local=local)
    stopping = False

    def request_stop(_signum, _frame):
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGTERM, request_stop)
    signal.signal(signal.SIGINT, request_stop)
    if local:
        guest_slot_path()
        encrypted()['run'](args.scratch, iso, arguments, Monitor, supervise, available, lambda: stopping)
        return
    try:
        start(args.scratch, iso)
        with ExitStack() as stack:
            monitor = Monitor(args.scratch, stack)
            supervise(args.scratch, monitor, lambda: stopping)
    finally:
        stop_remaining(args.scratch)


if __name__ == '__main__':
    main()
