"""Boot one fresh offline Windows overlay, cut at a native receipt, or verify its recovery."""
import argparse
import json
import os
from pathlib import Path
import runpy
import shutil
import signal
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[5]
HOST = runpy.run_path(str(ROOT / 'tools/rust-qa/windows-local/publication-powercut/supervisor.py'))
QA, shared, qmp, save = (HOST[k] for k in ('QA', 'SHARED', 'qmp', 'save'))


def memory():
    available = int(next(row.split()[1] for row in Path('/proc/meminfo').read_text().splitlines() if row.startswith('MemAvailable:'))) // 1024
    pressure = {line.split()[0]: float(line.split()[1].split('=')[1]) for line in Path('/proc/pressure/memory').read_text().splitlines()}
    return dict(availableMiB=available, **pressure)


def arguments(iso, fd, upload_peer):
    args = ['qemu-system-x86_64', '-name', 'ifw-prototype-qa', '-nodefaults', '-no-user-config',
            '-machine','q35,accel=kvm', '-cpu','host,hv-relaxed=on,hv-vapic=on,hv-spinlocks=0x1fff,hv-time=on',
            '-smp','4', '-m','2048M', '-drive','if=pflash,unit=0,format=qcow2,readonly=on,file='+str(HOST['FIRMWARE']),
            '-drive','if=pflash,unit=1,format=qcow2,cache=none,file=uefi.qcow2',
            '-drive','if=none,id=windows,format=qcow2,cache=none,file=overlay.qcow2',
            '-device','ide-hd,drive=windows,bus=ide.0,bootindex=1',
            '-drive','if=none,id=qa,format=raw,media=cdrom,readonly=on,file='+str(iso), '-device','ide-cd,drive=qa,bus=ide.1',
            '-device','qemu-xhci,id=pointusb', '-device','usb-tablet,bus=pointusb.0', '-device','VGA,vgamem_mb=32,xres=1440,yres=900',
            '-device','pcie-root-port,id=rdpbridge,bus=pcie.0,chassis=7', '-display','none', '-nic','none', '-rtc','base=localtime',
            '-qmp','unix:monitor.sock,server=on,wait=off', '-serial','file:serial.log', '-D','qemu.log']
    if upload_peer:
        args += ['-serial','unix:peer.sock,server=on,wait=off']
    HOST['SLOT'].validate(args)
    return [*args, '-add-fd', f'fd={fd},set=0,opaque=ifw-guest-slot']


def cut(work, out, child, pidfd, receipt):
    arrival = time.monotonic_ns()
    stats, = [d['stats'] for d in qmp(work,'query-blockstats') if d.get('device') == 'windows']
    assert stats['flush_operations'] > 0 and stats['wr_bytes'] > 0
    save(out/'ack.json', receipt)
    signal.pidfd_send_signal(pidfd, signal.SIGKILL)
    sent = time.monotonic_ns()
    assert child.wait(timeout=15) == -signal.SIGKILL
    save(out/'cut.json', dict(signal=signal.SIGKILL, observedNs=arrival, sentNs=sent,
                              childPid=child.pid, diskFlushes=stats['flush_operations']))


def observe(work, out, cfg, child, pidfd, upload_peer, paired_gnome=None):
    deadline = time.monotonic() + 1000
    while not (work / 'monitor.sock').is_socket():
        assert child.poll() is None and time.monotonic() < deadline
        time.sleep(.05)
    disks = qmp(work, 'query-block')
    writable = [d['inserted'] for d in disks if 'inserted' in d and not d['inserted']['ro']]
    assert len(writable) == 2 and {(work / d['image']['filename']).resolve() for d in writable} == {work/'uefi.qcow2',work/'overlay.qcow2'}
    assert all(d['cache']['direct'] and not d['cache']['no-flush'] for d in writable)
    ram = qmp(work, 'query-memory-size-summary')
    assert ram == {'base-memory': 2147483648, 'plugged-memory': 0}
    save(out/'devices.json', dict(disks=disks, memory=ram))
    print('Ready for the disconnected standard-user console', flush=True)
    if cfg['stage'] == 'real-immich':
        trial = runpy.run_path(str(Path(__file__).with_name('real_immich.py')))
        return trial['observe'](work, out, cfg, child, qmp, save, memory, paired_gnome)
    offset = 0
    ready = None
    baseline = None
    peer = None
    if upload_peer:
        cls = runpy.run_path(str(Path(__file__).with_name('accepted_peer.py')))['HostPeer']
        peer = cls(work, out, cfg, save)
    last_sample = 0
    pressure_samples = 0
    while time.monotonic() < deadline:
        assert child.poll() is None, 'Guest exited before the native result'
        if time.monotonic() - last_sample >= 4:
            sample = memory()
            pressure_samples = pressure_samples + 1 if sample['some'] >= 6 or sample['full'] >= 3 else 0
            assert sample['availableMiB'] >= 2048 and pressure_samples < 2, sample
            last_sample = time.monotonic()
        with (work/'serial.log').open('rb') as port:
            port.seek(offset)
            data = port.read()
        complete = data.rfind(b'\n') + 1
        offset += complete
        for line in data[:complete].splitlines():
            if not line.startswith(b'IFW-POWER '):
                continue
            receipt = json.loads(line.removeprefix(b'IFW-POWER '))
            if receipt['event'] == 'error':
                raise RuntimeError(receipt['error'])
            assert receipt['stage'] == cfg['stage'] and receipt['manifestSha256'] == cfg['manifestSha256']
            assert receipt['revision'] == cfg['revision']
            if receipt['event'] == 'ready':
                assert not ready
                ready = receipt
                save(out/'ready.json', ready)
                continue
            assert ready and ready['boot'] == receipt['boot'] and ready['seedSha256'] == receipt['seedSha256']
            if cfg['stage'] in ('guided-installed','guided-retired','guided-old-stage'):
                assert receipt['event'] == 'guided'
                save(out/'guided.json', receipt)
                qmp(work,'system_powerdown')
                assert child.wait(timeout=120) == 0
                shutil.copyfile(work/'serial.log',out/'guided-serial.log')
                return
            if cfg['stage'] == 'ordinary-launch':
                if receipt['event'] == 'step':
                    assert receipt['step'] in ('selected','healthy','missing','damaged')
                    save(out/(receipt['step']+'.json'),receipt)
                    continue
                assert receipt['event'] == 'launched' and receipt['repeatedUploads'] == 0
                save(out/'launched.json',receipt)
                qmp(work,'system_powerdown')
                assert child.wait(timeout=120) == 0
                return
            if cfg['stage'] == 'open-logs':
                assert receipt['event'] == 'opened' and receipt['history']['quitExit'] == receipt['explorer']['quitExit'] == 0
                save(out/'opened.json',receipt)
                qmp(work,'system_powerdown')
                assert child.wait(timeout=120) == 0
                return
            if peer and receipt['event'] == 'baseline':
                assert baseline is None
                baseline = receipt
                save(out/'baseline.json', baseline)
                continue
            if cfg['stage'] == 'recover-accepted':
                assert receipt['event'] == 'recovered' and peer.count == 1 and receipt['laterUploadRequests'] == 0
                assert json.loads((out/'peer-response.json').read_bytes()) == receipt['replies'][0]
            if cfg['stage'] in ('recover-transfer', 'recover-accepted'):
                assert receipt['event'] == 'recovered'
                if not peer:
                    assert receipt['repeatedUploads'] == 0
                save(out/'recovered.json', receipt)
                qmp(work, 'system_powerdown')
                assert child.wait(timeout=120) == 0
                return
            assert receipt['event'] == 'ack' and receipt['imported']['alreadyImported'] == (cfg['stage'] == 'cut-transfer')
            if cfg['stage'] == 'cut-transfer':
                assert receipt['scan']['uploaded'] == 1 and receipt['checkpoint']['sequence']
            cut(work,out,child,pidfd,receipt)
            return
        if peer:
            accepted = peer.poll(baseline)
            if accepted:
                cut(work,out,child,pidfd,accepted)
                return
        time.sleep(.01)
    raise TimeoutError('Private Windows console trial timed out')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage_dir', type=Path, help='Fresh phase directory containing inputs.json and inputs.iso')
    parser.add_argument('parent_control', type=Path, help='Runtime control directory of the preceding, stopped test overlay')
    parser.add_argument('--paired-gnome', type=Path, help='Run the Linux desktop from the same package revision alongside the Windows mirror')
    args = parser.parse_args()
    out, parent = args.stage_dir.resolve(strict=True), args.parent_control.resolve(strict=True)
    cfg = json.loads((out/'inputs.json').read_bytes())
    if args.paired_gnome and not (cfg['stage'] == 'real-immich' and cfg.get('mirror')):
        parser.error('--paired-gnome requires the real Immich mirror DVD')
    upload_peer = cfg['stage'] in ('cut-accepted','recover-accepted','real-immich')
    assert upload_peer or cfg['stage'] in ('cut-import','cut-transfer','recover-transfer','open-logs','ordinary-launch',
                                          'guided-installed','guided-retired','guided-old-stage')
    assert HOST['digest'](out/'inputs.iso') == cfg['dvdSha256']
    base = Path((parent/'disk-location').read_text()).resolve(strict=True)
    assert base.parent == QA and base.name.startswith('prototype-')
    control = out/'runtime-control'
    assert not control.exists() and Path('/dev/kvm').is_char_device()
    os.umask(0o077)
    with shared['shared_slot'](HOST['SLOT']) as fd:
        samples = []
        for i in range(3):
            if i:
                time.sleep(2)
            sample = memory()
            assert sample['availableMiB'] >= 5120 and sample['some'] < 1 and sample['full'] < .3, sample
            samples.append(sample)
        assert shutil.disk_usage(QA).free > 10 * 1024**3
        control.mkdir()
        save(control/'host-before-boot.json', samples)
        chain = json.loads(subprocess.check_output(['qemu-img','info','--backing-chain','--output=json',base/'overlay.qcow2']))
        paths = [Path(row['filename']).resolve(strict=True) for row in chain]
        assert paths[0] == base/'overlay.qcow2' and paths[-1] == QA/'windows.qcow2' and all(p.is_relative_to(QA) for p in paths)
        paths += [base/'uefi.qcow2', HOST['FIRMWARE']]
        before = {str(p): HOST['metadata'](p) for p in paths}
        save(control/'backings.json', before)
        work = Path(tempfile.mkdtemp(prefix='prototype-', dir=QA))
        (control/'disk-location').write_text(str(work))
        shutil.copyfile(parent/'console.py', control/'console.py')
        subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',str(paths[0]),work/'overlay.qcow2'],check=True)
        shutil.copyfile(base/'uefi.qcow2',work/'uefi.qcow2')
        command = arguments(out/'inputs.iso',fd,upload_peer)
        save(control/'command.json', command)
        with HOST['supervised_guest'](command,work,cfg['stage'],fd) as (child,pidfd):
            observe(work,out,cfg,child,pidfd,upload_peer,args.paired_gnome)
        assert before == {str(p): HOST['metadata'](p) for p in paths}
        save(out/'stopped.json',dict(backingsPreserved=True, parent=str(base), observation=cfg['stage']))


if __name__ == '__main__':
    main()
