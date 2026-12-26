"""Supervisor for the opt-in encrypted Server Core system disk."""
from contextlib import contextmanager, ExitStack
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import runpy
import shutil
import signal
import stat
import subprocess
import time

BASE = Path(__file__).resolve().parents[1]
STORAGE = runpy.run_path(str(BASE/'desktop-connection/encrypted_disk.py'))
SLOT = runpy.run_path(str(BASE/'guest_slot.py'))
GIB = 1024**3
STAGING = GIB//2
FILE_LIMIT = 11*GIB
FORMAT = 'ifw-encrypted-core-v1'


def headroom(root, available):
    # Desktop encrypted-local allowance for a fixed 2 GiB guest and Core DVDs.
    row = dict(availableHostBytes=available, freeTmpfsBytes=shutil.disk_usage(root).free,
               freeDiskBytes=shutil.disk_usage(STORAGE['STORE']).free)
    check_headroom(row)
    return row


def preflight(root, available):
    headroom(root, available)
    STORAGE['storage_counters']()


def check_headroom(row):
    minimum = dict(availableHostBytes=int(7.55*GIB)+STAGING, freeTmpfsBytes=int(3.45*GIB)+STAGING,
                   freeDiskBytes=51*GIB)
    if set(row) != set(minimum) or any(type(row[key]) is not int or row[key] < threshold for key, threshold in minimum.items()):
        raise RuntimeError('Insufficient memory, staging space or local storage for encrypted Core.')


def check_sample(row):
    if (set(row) != {'allocatedBytes', 'fileLength', 'freeDiskBytes'}
            or any(type(n) is not int for n in row.values())
            or not 0 < row['allocatedBytes'] <= 9.5*GIB or not 0 < row['fileLength'] <= FILE_LIMIT
            or row['freeDiskBytes'] < 8*GIB):
        raise RuntimeError('Encrypted Core disk reached the resource limit.')


def sample(disk):
    row = disk.sample()
    check_sample(row)
    return row


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, data):
    with path.open('x') as out:
        json.dump(data, out, sort_keys=True, indent=2)
        out.write('\n')


def command_sha(args):
    return hashlib.sha256(b'\0'.join(os.fsencode(arg) for arg in args)).hexdigest()


def verify_live(root, proc):
    """Match the exact generated command and both open handles to the same anonymous disk."""
    live = json.loads((root/'encrypted-live.json').read_bytes())
    owner = Path('/proc')/str(live['supervisor'])
    image = owner/'fd'/str(live['imageFd'])
    if (proc != Path('/proc')/str(live['pid']) or int((root/'qemu.pid').read_text()) != live['pid']
            or (proc/'exe').resolve() != Path(shutil.which('qemu-system-x86_64')).resolve()
            or owner.stat().st_uid != os.getuid() or proc.stat().st_uid != os.getuid()
            or (proc/'cwd').resolve() != root or os.path.lexists(root/'core.qcow2')
            or sha(root/'installation.json') != live['installationSha256']):
        raise RuntimeError('Unexpected encrypted Core process or installation.')
    args = os.fsdecode((proc/'cmdline').read_bytes()).rstrip('\0').split('\0')
    if (args[-2] != '-add-fd' or not re.fullmatch(r'fd=\d+,set=0,opaque=ifw-guest-slot', args[-1])
            or command_sha(args[:-2]) != live['commandSha256']
            or not any(arg.endswith(f',file={image},cache=none') for arg in args)):
        raise RuntimeError('Unexpected encrypted Core command.')
    disk = image.stat()
    if (not stat.S_ISREG(disk.st_mode) or disk.st_nlink or disk.st_uid != os.getuid()
            or (disk.st_dev, disk.st_ino) != (live['device'], live['inode'])):
        raise RuntimeError('The encrypted Core disk changed.')
    for file in (proc/'fd').iterdir():
        try:
            if os.path.samestat(file.stat(), disk):
                check_sample(dict(allocatedBytes=disk.st_blocks*512, fileLength=disk.st_size,
                                  freeDiskBytes=shutil.disk_usage(image).free))
                return
        except FileNotFoundError:
            continue
    raise RuntimeError('The encrypted Core guest does not hold its own disk.')


def exited(pid):
    # Keep the child reserved until its final status has been collected.
    return os.waitid(os.P_PID, pid, os.WEXITED | os.WNOHANG | os.WNOWAIT) is not None


def wait(pid, seconds):
    end = time.monotonic() + seconds
    while not exited(pid):
        if time.monotonic() >= end:
            return False
        time.sleep(0.1)
    return True


@contextmanager
def guest(root, disk, args):
    """Keep the original supervisor as parent, including if its QMP connection fails."""
    parent = os.getpid()
    pid = os.fork()
    if not pid:
        try:
            SLOT['bind_to_supervisor'](parent)
            signal.signal(signal.SIGTERM, signal.SIG_DFL)
            signal.signal(signal.SIGINT, signal.SIG_DFL)
            os.setsid()
            os.closerange(3, os.sysconf('SC_OPEN_MAX'))
            soft, hard = resource.getrlimit(resource.RLIMIT_FSIZE)
            limit = FILE_LIMIT if soft == resource.RLIM_INFINITY else min(soft, FILE_LIMIT)
            resource.setrlimit(resource.RLIMIT_FSIZE, (limit, hard))
            SLOT['exec_foreground'](args, cwd=root)
        finally:
            os._exit(1)
    guard = root/'encrypted-live.json'
    try:
        identity = os.fstat(disk.image.fileno())
        write(guard, dict(supervisor=parent, pid=pid, imageFd=disk.image.fileno(),
                          device=identity.st_dev, inode=identity.st_ino,
                          commandSha256=command_sha(args), installationSha256=sha(root/'installation.json')))
        yield pid
        status = os.waitid(os.P_PID, pid, os.WEXITED | os.WNOWAIT) if wait(pid, 15) else None
        if status is None or status.si_code != os.CLD_EXITED or status.si_status != 0:
            raise RuntimeError('Encrypted Core did not exit cleanly.')
    finally:
        if not exited(pid):
            os.kill(pid, signal.SIGTERM)
            if not wait(pid, 10):
                os.kill(pid, signal.SIGKILL)
                if not wait(pid, 5):
                    raise RuntimeError('Encrypted Core did not terminate.')
        os.waitpid(pid, 0)
        guard.unlink(missing_ok=True)


def observe(root, pid, disk, monitor, supervise, available, stopping):
    deadline = time.monotonic() + 60
    while not exited(pid) and time.monotonic() < deadline and not stopping():
        sample(disk)
        if available() < 4.25*GIB or shutil.disk_usage(root).free < 3*GIB:
            raise RuntimeError('Host resource reserve reached during encrypted Core startup.')
        if (root/'qemu.pid').exists() and (root/'monitor.sock').exists():
            with ExitStack() as stack:
                try:
                    channel = monitor(root, stack)
                except (ConnectionRefusedError, FileNotFoundError):
                    time.sleep(0.1)
                    continue
                verify_live(root, Path('/proc')/str(pid))
                supervise(root, channel, stopping, disk=disk, child=pid)
                return
        time.sleep(0.1)
    raise RuntimeError('Encrypted Core failed to reach the QMP supervisor.')


def counter_digest(counters):
    return hashlib.sha256(json.dumps(counters, sort_keys=True).encode()).hexdigest()


def inspect(root, disk, counters):
    events = [json.loads(line) for line in (root/'qmp.jsonl').read_bytes().splitlines()]
    if (json.loads((root/'shutdown-request.json').read_bytes()).get('windowsReceived') is not True
            or [e['data'] for e in events if e['event'] == 'SHUTDOWN'] != [dict(guest=True, reason='guest-shutdown')]
            or any('ERROR' in e['event'] for e in events)):
        raise RuntimeError('The ordered encrypted guest shutdown was not observed.')
    sample(disk)
    # Includes qemu-img info/check for both disks, a direct digest and comparison of Btrfs counters.
    checked = STORAGE['_inspect'](disk, counters)
    report = subprocess.run(['qemu-img', 'check', '--object', disk.secret, '--image-opts', disk.image_opts],
                            text=True, capture_output=True, check=True, timeout=180)
    after = STORAGE['storage_counters']()
    if after != counters or not report.stdout.startswith('No errors') or report.stderr:
        raise RuntimeError('The encrypted disk did not pass the final consistency check.')
    return dict(integrity=checked, countersAfter=counter_digest(after),
                imageCheck=dict(code=report.returncode, output=report.stdout))


def run(root, iso, arguments, monitor, supervise, available, stopping):
    stats = {}
    receipt = dict(format=FORMAT, completed=False, imageCheck=None, installationSha256=sha(root/'installation.json'))
    counters = STORAGE['storage_counters']()
    try:
        with STORAGE['encrypted_disk'](root, stats) as disk:
            receipt['admission'] = headroom(root, available())
            sample(disk)
            if stopping():
                raise RuntimeError('Encrypted Core stopped before startup.')
            with guest(root, disk, arguments(iso, disk)) as pid:
                observe(root, pid, disk, monitor, supervise, available, stopping)
            receipt.update(inspect(root, disk, counters), countersBefore=counter_digest(counters))
        receipt.update(completed=True, initial=stats['initial'], lastSample=stats['lastSample'],
                       virtualBytes=stats['virtualBytes'], encryption=stats['encryption'],
                       keyStorage=stats['keyStorage'], reserveBytes=stats['reserveBytes'])
    finally:
        # Keep process descriptors, host paths and all key material out of durable evidence.
        receipt.update(removed=stats.get('removed'), keyDestroyed=stats.get('keyDestroyed'))
        write(root/'encrypted-core.json', receipt)
    verify_closed(root)


def verify_receipt(data, *, allow_failed=False):
    if (data.get('format') != FORMAT or not re.fullmatch('[a-f0-9]{64}', data['installationSha256'])
            or data.get('removed') is not True or data.get('keyDestroyed') is not True):
        raise ValueError('Missing encrypted Core storage release evidence.')
    if allow_failed and data.get('completed') is False and data['imageCheck'] is None:
        return data
    if data.get('completed') is not True:
        raise ValueError('The encrypted Core trial was interrupted.')
    proof = data['integrity']
    check = data['imageCheck']
    check_headroom(data['admission'])
    check_sample(data['initial'])
    check_sample(data['lastSample'])
    if (data['virtualBytes'] != 42*GIB or data['reserveBytes'] != 8*GIB
            or data['keyStorage'] != 'sealed anonymous memfd' or data['encryption'] != 'luks'
            or data['countersBefore'] != data['countersAfter'] or proof['healthy'] is not True
            or proof['backing'] is not False or proof['bytes'] != data['lastSample']['fileLength']
            or type(proof['inode']) is not int or proof['inode'] <= 0
            or any(not re.fullmatch('[a-f0-9]{64}', digest) for digest in
                   (data['countersBefore'], proof['encryptedSha256'], proof['firmwareSha256']))
            or type(check['code']) is not int or check['code'] != 0 or not check['output'].startswith('No errors')):
        raise ValueError('Invalid encrypted Core integrity evidence.')
    return data


def verify_closed(root, *, allow_failed=False):
    if os.path.lexists(root/'core.qcow2') or os.path.lexists(root/'encrypted-live.json'):
        raise RuntimeError('Unexpected named disk or live encrypted Core guest.')
    data = verify_receipt(json.loads((root/'encrypted-core.json').read_bytes()), allow_failed=allow_failed)
    if (sha(root/'installation.json') != data['installationSha256']
            or data['completed'] and sha(STORAGE['_firmware'](root)) != data['integrity']['firmwareSha256']):
        raise RuntimeError('Encrypted Core installation or firmware changed before cleanup.')
    return data
