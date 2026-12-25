"""Reboot one fresh encrypted Windows installation across acknowledged power losses."""
import argparse
from contextlib import ExitStack
import json
import os
from pathlib import Path
import runpy
import secrets
import shutil
import signal
import tempfile
import time


HERE = Path(__file__).resolve().parent
MEDIA = runpy.run_path(str(HERE / 'media.py'))
install, read, save, RAM = (MEDIA[key] for key in ('install', 'read', 'save', 'RAM'))
encrypted_disk = MEDIA['module'](HERE.parent / 'encrypted_disk.py').encrypted_disk


def devices(monitor, pid, disk, root):
    """Match the live writable drives by open file identity before any test cut."""
    memory = monitor.call('query-memory-size-summary')
    assert memory == {'base-memory': RAM * install.MIB, 'plugged-memory': 0}
    writable = [d for d in monitor.call('query-block') if d.get('inserted') and not d['inserted']['ro']]
    assert len(writable) == 2 and sum(d['device'] == 'os' for d in writable) == 1
    files = set()
    for fd in (Path('/proc') / str(pid) / 'fd').iterdir():
        try:
            info = fd.stat()
        except FileNotFoundError:
            continue
        files.add((info.st_dev, info.st_ino))
    checked = []
    for drive in writable:
        data = drive['inserted']
        assert data['drv'] == 'qcow2' and data['cache']['direct'] and not data['cache']['no-flush']
        assert 'backing-filename' not in data['image'] and not data.get('backing_file_depth')
        path = disk.image_path if drive['device'] == 'os' else root / 'uefi.qcow2'
        info = path.stat()
        assert (info.st_dev, info.st_ino) in files
        checked.append(dict(device=drive['device'], inode=info.st_ino, cache=data['cache']))
    return dict(memory=memory, writable=checked)


def sample(root, disk, history, elapsed):
    measurement = disk.sample()
    free = shutil.disk_usage(root).free
    memory = install.bootstrap.available()
    history.write(json.dumps(dict(seconds=round(elapsed, 2), availableHost=memory,
                                  freeTmpfs=free, **measurement)) + '\n')
    history.flush()
    if (memory < 4.8 * install.GIB or free < 3.45 * install.GIB
            or measurement['freeDiskBytes'] < disk.reserve_bytes
            or measurement['fileLength'] > disk.max_file_bytes - 64 * install.MIB):
        raise RuntimeError('Reached the reserved host resources.')


def cut(phase, monitor, pid, pidfd, receipt):
    observed = time.monotonic_ns()
    assert receipt['stage'] == phase.name and receipt['event'] == 'ack'
    stats, = [d['stats'] for d in monitor.call('query-blockstats') if d.get('device') == 'os']
    assert stats['flush_operations'] > 0 and stats['wr_bytes'] > 0
    save(phase / 'ack.json', receipt)
    signal.pidfd_send_signal(pidfd, signal.SIGKILL)
    sent = time.monotonic_ns()
    assert install.group_stopped(pid, 15)
    stopped = os.waitid(os.P_PID, pid, os.WEXITED | os.WNOWAIT)
    assert stopped.si_code == os.CLD_KILLED and stopped.si_status == signal.SIGKILL
    save(phase / 'cut.json', dict(signal=stopped.si_status, observedNs=observed, sentNs=sent,
                                  childPid=pid, diskFlushes=stats['flush_operations'], written=stats['wr_bytes']))


def confirm_console(root, phase, monitor, login):
    # The operator must first see this guest's standard-user password field.
    # No screenshot or key sequence is written to the evidence directory.
    for marker, key in [('unlock-console', 'ctrl-alt-delete'), ('continue-windows', 'ret')]:
        path = root / marker
        if path.exists():
            path.unlink()
            monitor.call('send-key', {'keys': [dict(type='qcode', data=item) for item in key.split('-')]})
    confirm = root / 'enter-standard-login'
    if confirm.exists():
        confirm.unlink()
        (root / 'screen.ppm').unlink(missing_ok=True)
        install.send_standard_login(monitor, login)
        save(phase / 'console-confirmed.json', dict(stage=phase.name))
        return True
    return False


def observe(root, phase, disk, login, requested, pid, pidfd, guard, stack):
    began = time.monotonic()
    while not (root / 'monitor.sock').is_socket():
        if requested or install.exited(pid) or time.monotonic() - began > 20:
            raise RuntimeError('QEMU startup interrupted.')
        time.sleep(.1)
    monitor = install.Monitor(root, phase, stack)
    save(phase / 'devices.json', devices(monitor, pid, disk, root))
    initial = phase.name == 'prepare'
    peer = None
    if phase.name.endswith('accepted'):
        (root / 'peer.sock').symlink_to('immich.sock')
        peer = MEDIA['peer'].HostPeer(root, phase, dict(stage=phase.name), save)
        stack.callback(peer.socket.close)
    history = stack.enter_context((phase / 'resources.jsonl').open('x'))
    manifest = read(phase / 'inputs.json')
    processed = 0
    next_sample = next_screen = 0
    baseline = desktop = None
    seed_ejected = not initial
    login_entered = initial
    while time.monotonic() - began < (2400 if initial else 1000):
        elapsed = time.monotonic() - began
        if requested or guard.poll() is not None or install.exited(pid):
            raise RuntimeError('Supervisor, resource guard or guest stopped before the receipt.')
        if elapsed >= next_sample:
            sample(root, disk, history, elapsed)
            next_sample = elapsed + 2
        records = list(install.serial_records(root))
        for kind, data in records[processed:]:
            processed += 1
            if kind == b'ERROR':
                raise RuntimeError('Windows provisioning or session observer failed.')
            if kind == b'MSI':
                assert initial
                save(phase / 'install.json', json.loads(data))
            if kind == b'RELEASE-SEED':
                assert initial and not seed_ejected
                monitor.call('eject', {'id': 'seed-disc', 'force': True})
                (root / 'seed.iso').unlink()
                seed_ejected = True
                save(phase / 'ejected.json', dict(seedEjected=True))
            if kind == b'READY':
                assert login_entered and seed_ejected and desktop is None
                desktop = json.loads(data)
                assert desktop['manifestSha256'] == manifest['manifestSha256'] and desktop['stage'] == phase.name
                assert desktop['user'].lower() == 'ifw-ui' and not desktop['administrator'] and desktop['fs'] == 'NTFS'
                assert desktop['preparationMediumAbsent'] and desktop['logonCleanup'] and not desktop['hasNetworkAdapter']
                save(phase / 'desktop-ready.json', desktop)
                (root / 'screen.ppm').unlink(missing_ok=True)
            if kind != b'OBSERVATION':
                continue
            receipt = json.loads(data)
            event = receipt['event']
            if event == 'failure':
                save(phase / 'failure.json', receipt)
                raise RuntimeError('The observer failed. See the sanitized stack in failure.json.')
            assert desktop and receipt['stage'] == phase.name and receipt['boot'] == desktop['boot']
            assert receipt['manifestSha256'] == desktop['manifestSha256'] and receipt['revision'] == manifest['revision']
            if event == 'ack':
                assert phase.name in ('cut-import', 'cut-transfer') and (phase / 'ready.json').is_file()
                cut(phase, monitor, pid, pidfd, receipt)
                return
            assert event in ('ready', 'seeded', 'baseline', 'recovered')
            save(phase / (event + '.json'), receipt)
            if event == 'baseline':
                assert peer and baseline is None
                baseline = receipt
            if event in ('seeded', 'recovered'):
                assert (event == 'seeded' and initial) or (event == 'recovered' and phase.name.startswith('recover-'))
                if peer:
                    assert peer.count == 1
                shutdown(root, phase, monitor, pid)
                return
        if peer and baseline:
            accepted = peer.poll(baseline)
            if accepted:
                assert phase.name == 'cut-accepted'
                cut(phase, monitor, pid, pidfd, accepted)
                return
        if initial and not desktop:
            if (root / 'continue-setup').exists() or elapsed < 9:
                (root / 'continue-setup').unlink(missing_ok=True)
                monitor.call('send-key', {'keys': [dict(type='qcode', data='spc' if elapsed < 9 else 'ret')]})
        if not login_entered:
            login_entered = confirm_console(root, phase, monitor, login)
        if elapsed >= next_screen and not desktop and (not login_entered or initial and elapsed < 180):
            monitor.call('screendump', {'filename': str(root / 'frame.ppm')})
            (root / 'frame.ppm').replace(root / 'screen.ppm')
            next_screen = elapsed + 5
        time.sleep(.5 if not desktop else .025)
    raise TimeoutError('No verified Windows receipt within the phase deadline.')


def shutdown(root, phase, monitor, pid):
    if not install.bootstrap.request_guest_shutdown(root):
        raise RuntimeError('The Windows shutdown agent did not acknowledge the request.')
    deadline = time.monotonic() + 105
    while not install.exited(pid) and time.monotonic() < deadline:
        try:
            monitor.drain()
        except (ConnectionResetError, BrokenPipeError):
            break
        time.sleep(.1)
    assert install.group_stopped(pid, max(0, deadline - time.monotonic()))
    try:
        monitor.drain()
    except (ConnectionResetError, BrokenPipeError):
        pass
    stopped = os.waitid(os.P_PID, pid, os.WEXITED | os.WNOWAIT)
    assert stopped.si_code == os.CLD_EXITED and stopped.si_status == 0
    save(phase / 'shutdown.json', dict(acknowledged=True, exit=stopped.si_status))


def boot(root, phase, disk, login, requested, iso, before):
    """Run exactly one bounded foreground QEMU process under the existing guest slot."""
    install.encrypted_headroom(root, guest_ram_mib=RAM)
    for name in ('monitor.sock', 'console.sock', 'finish.sock', 'immich.sock', 'peer.sock', 'serial.log',
                 'screen.ppm', 'continue-setup', 'unlock-console', 'continue-windows', 'enter-standard-login'):
        (root / name).unlink(missing_ok=True)
    save(phase / 'before.json', before)
    print(f'Starting {phase.name}', flush=True)
    if requested:
        raise InterruptedError('Stop requested.')
    pid, channel, release = install.launch(root, iso, disk.max_file_bytes, disk.drive, 'guided-handover',
                                           disk.qemu_args, guest_ram_mib=RAM, direct_firmware=True,
                                           service_peer=phase.name.endswith('accepted'))
    with ExitStack() as lifetime:
        try:
            with os.fdopen(release, 'wb', buffering=0) as start, os.fdopen(channel, 'rb') as handoff:
                if handoff.read(1) != b'1':
                    raise RuntimeError('No launch helper process group.')
                guard = lifetime.enter_context(install.independent_guard(root, phase, pid, disk))
                pidfd = os.pidfd_open(pid)
                lifetime.callback(os.close, pidfd)
                start.write(b'1')
            with ExitStack() as stack:
                observe(root, phase, disk, login, requested, pid, pidfd, guard, stack)
        finally:
            install.stop_group(pid)
    assert guard.returncode == 0 and not (phase / 'resource-watcher-stop.json').exists()
    save(phase / 'guard.json', dict(pid=pid, reserveWatcherExit=guard.returncode))


def campaign(args, root, report, requested):
    verifier = MEDIA['module'](HERE / 'verify.py')
    login = secrets.token_hex(18) + 'Af91'
    original = MEDIA['provision'](args, root, login)
    save(args.output / 'inputs.json', original)
    previous = None
    with encrypted_disk(root, report['encryptedDisk']) as disk:
        for name in MEDIA['PHASES'][args.mode]:
            phase = args.output / name
            phase.mkdir()
            MEDIA['observer'](args, root, phase, original, previous)
            if name != 'prepare' and not (root / 'seed.iso').exists():
                # Keep the virtual hardware unchanged without reintroducing setup data.
                with tempfile.TemporaryDirectory(dir=root) as temp:
                    (Path(temp) / 'empty.txt').touch()
                    install.make_dvd(root / 'seed.iso', 'IFWEMPTY', Path(temp))
            before = MEDIA['continuity'](root, disk, original['counters'])
            if previous:
                assert before == read(previous / 'after.json')
            # Only provisioning sees the installation ISO. All later boots use
            # the already installed Windows system and blank read-only media.
            iso = args.iso.resolve() if name == 'prepare' else root / 'seed.iso'
            boot(root, phase, disk, login, requested, iso, before)
            after = MEDIA['continuity'](root, disk, original['counters'])
            save(phase / 'after.json', after)
            verifier.check_transition(phase, previous, report['encryptedDisk'])
            previous = phase


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=MEDIA['PHASES'])
    for name in ('iso', 'python_zip', 'package', 'receipt', 'msi', 'powershell', 'output'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--package-sha256', required=True)
    parser.add_argument('--known-corruptions', type=int, required=True,
                        help='Previously reviewed cumulative Btrfs corruption count. Stop if it changes.')
    args = parser.parse_args()
    if not __debug__ or os.getuid() == 0 or os.getenv('GITHUB_ACTIONS'):
        parser.error('Use the unprivileged local host with assertions enabled.')
    requested = []
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda signum, frame: requested.append(signum))
    os.umask(0o077)
    args.output = args.output.resolve()
    args.output.mkdir(parents=True, exist_ok=False)
    report = dict(completed=False, mode=args.mode, ramMiB=RAM, encryptedDisk={}, network='none')
    try:
        with tempfile.TemporaryDirectory(dir='/tmp', prefix='ifw-de-') as name:
            print(f'New scratch: {name}', flush=True)
            report['scratch'] = name
            campaign(args, Path(name), report, requested)
            report['completed'] = True
    finally:
        report['scratchRemoved'] = 'scratch' in report and not Path(report['scratch']).exists()
        save(args.output / 'installation.json', report)
    verifier = MEDIA['module'](HERE / 'verify.py')
    checked = verifier.verify(args.output, args.package, args.receipt, args.revision, args.package_sha256)
    save(args.output / 'verified.json', checked)
    print(json.dumps(checked, indent=2))


if __name__ == '__main__':
    main()
