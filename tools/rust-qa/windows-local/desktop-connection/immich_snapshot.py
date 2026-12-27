"""Run standard Windows editors with independent local Immich servers from one pre-login disk."""
import argparse
import base64
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import signal
import subprocess
import sys

import encrypted_disk
import https_disc
import immich_snapshot_verify as replay
from immich_snapshot_verify import CLIP, PEERS, TLS, VIDEO, digest, read, require
import install
import snapshot_batch as batch
import verify_snapshot_batch
import video_slot


def preflight(args):
    replay.check_trials(args.trials, args.video, args.controls, args.ntfs_inputs)
    offline = [t for t in args.trials if t in replay.OFFLINE]
    if offline:
        batch.check_offline(args, offline)
    verify_snapshot_batch.package(args.package, args.receipt)
    tools = ['docker', 'xorriso', 'objdump', 'qemu-system-x86_64', 'qemu-img']
    if any(trial in TLS for trial in args.trials):
        tools.append('openssl')
    if VIDEO in args.trials:
        tools.extend(('ffprobe', 'ffmpeg', 'mkfs.fat', 'mcopy', 'mshowfat'))
    if replay.ALBUM in args.trials:
        tools.append('curl')
    for tool in tools:
        require(shutil.which(tool), 'Missing local tool: '+tool)
    for trial in args.trials:
        if trial in PEERS:
            replay.sources(trial)
    if args.video:
        report = runpy.run_path(str(install.QA/'video_sample.py'))['inspect'](args.video)
        require(report == read(args.video.with_name('video.json')), 'The shared video receipt changed.')
    endpoint = subprocess.check_output(['docker', 'context', 'inspect', '--format', '{{.Endpoints.docker.Host}}'],
                                       text=True, timeout=30).strip()
    require(endpoint.startswith('unix:///') and os.environ.get('DOCKER_HOST', endpoint).startswith('unix:///'),
            'The disposable server requires a local Docker socket.')
    subprocess.run(['docker', 'compose', 'version'], check=True, timeout=30)
    images = [replay.SERVER[key] for key in ('SERVER', 'DATABASE', 'REDIS')]
    subprocess.run(['docker', 'image', 'inspect', *images], stdout=subprocess.DEVNULL, check=True, timeout=30)
    require(shutil.disk_usage(encrypted_disk.STORE).free >= 51*install.GIB,
            'Insufficient space for an encrypted desktop disk and reserve.')
    headroom(args.ram, install.TMP)


def headroom(ram, root):
    install.encrypted_headroom(root, install.GIB, ram)
    require(install.bootstrap.available() >= install.guest_and_host_reserve(ram) + sum(replay.CAPS.values())*install.MIB,
            'Insufficient memory for the guest, local Immich containers and host reserve.')


def prepare(args, trial, root, output, base, stats):
    headroom(args.ram, root)
    media = output
    if trial == VIDEO:
        # Keep the second copy in the same disposable tmpfs as the USB slot and DVDs.
        media = root/'video'
        media.mkdir()
        https_disc.stage_video(install.QA, args.video, media)
        require(digest(media/CLIP) == replay.CLIP_SHA, 'Changed synthetic clip.')
        shutil.copyfile(media/'video.json', output/'video.json')
        stats['videoSlot'] = video_slot.create(root)
    inputs = install.prepare(root, args.iso, args.python, args.package, args.receipt,
                             stats['storage'], trial, output, snapshot_files=base['files'])
    if trial in TLS:
        batch.preseal(root, media, inputs, allowed=TLS)
    replay.inventory(output, inputs, read(args.receipt)['entries'], args.video)
    return inputs


def confirm_cleanup(attempt):
    """The original peer owns compose down. Check its exact, randomly named project independently."""
    project = read(attempt/'ready.json')['composeProject']
    require(re.fullmatch(replay.PROJECT, project), 'Unexpected Immich project.')
    label = 'label=com.docker.compose.project='+project
    commands = {'containers': ['ps', '-aq'], 'volumes': ['volume', 'ls', '-q'], 'networks': ['network', 'ls', '-q']}
    left = {key: subprocess.check_output(['docker', *args, '--filter', label], text=True, timeout=30).splitlines()
            for key, args in commands.items()}
    path = attempt/'cleanup.json'
    if not path.exists():
        install.write_json(path, dict(project=project, **left))
    require(not any(left.values()) and read(path) == dict(project=project, **left),
            'Immich cleanup was incomplete for '+project)


class PeerSession:
    """Poll the existing supervisor's cancellation hook after QEMU has created its COM3 socket."""

    def __init__(self, root, output, trial, stats, requested):
        self.socket = root/'immich.sock'
        self.output = output
        self.trial = trial
        self.stats = stats
        self.requested = requested
        self.process = None

    def __getitem__(self, index):
        return self.requested[index]

    def __bool__(self):
        if self.requested:
            return True
        if self.stats.get('observerFailures'):
            raise RuntimeError('A failed desktop observation requires a new cold restore.')
        if self.process is None and self.socket.is_socket():
            sample = self.output/'sample.png'
            if self.trial == VIDEO:
                sample = self.socket.parent/'video'/CLIP
                shutil.copyfile(self.output/'inputs.json', sample.with_name('inputs.json'))
            command = [sys.executable, '-B', PEERS[self.trial], self.socket, sample, self.output/'immich']
            with (self.output/'peer.log').open('xb') as log:
                self.process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT,
                                                start_new_session=True, env=dict(os.environ, TMPDIR=str(self.socket.parent)))
        if self.process is not None and self.process.poll() not in (None, 0):
            raise RuntimeError('The private Immich peer failed. See peer.log.')
        return False

    def finish(self):
        if self.process is None:
            return
        # QEMU has closed COM3. Give any in-flight compose up --wait and down --volumes time to finish.
        try:
            status = self.process.wait(timeout=330)
        except subprocess.TimeoutExpired:
            self.process.terminate()  # Peers turn SIGTERM into a normal Python finally unwinding.
            status = self.process.wait()
        self.stats['peer']['exit'] = status
        for ready in (self.output/'immich').glob('attempt-*/ready.json'):
            confirm_cleanup(ready.parent)


def capture_com1(root, output, trial, stats):
    payload, = [base64.b64decode(value, validate=True) for phase, value in install.serial_records(root, trial)
                if phase == b'RESULT']
    native = output/'native-com1-result.json'
    require(json.loads(payload) == read(output/'result.json'), 'Different original COM1 result.')
    if trial == 'real-immich':
        # The standalone HTTP supervisor normally retains only the decoded result.
        with native.open('xb') as stream:
            stream.write(payload)
        stats['nativeDesktopSha256'] = digest(native)
    require(native.read_bytes() == payload and stats['nativeDesktopSha256'] == digest(native),
            'Different captured COM1 payload.')


def observe(root, output, iso, inputs, stats, requested, child):
    trial = inputs['trial']
    require(iso is None and trial in PEERS, 'Use a cold standard desktop without setup media.')
    headroom(stats['ramMiB'], root)
    stats['peer'] = dict(sources=replay.sources(trial))
    session = PeerSession(root, output, trial, stats, requested)
    try:
        install.observe(root, output, None, inputs, stats, session, child)
    finally:
        session.finish()
    require(stats['peer'].get('exit') == 0 and stats['peer']['sources'] == replay.sources(trial),
            'Missing or changed Immich peer. See peer.log.')
    capture_com1(root, output, trial, stats)
    stats['peer'].update(replay.evidence(output, inputs, stats))


def observe_child(args, trial, snapshot, base, requested):
    if trial in replay.OFFLINE:
        return batch.observe_copy(args, trial, snapshot, base, requested)
    return batch.observe_copy(args, trial, snapshot, base, requested, prepare=prepare, observe=observe)


def run(args, requested):
    preflight(args)
    batch.run_batch(args, requested, observe_child)
    return replay.verify(args.package, args.receipt, args.output, args.trials, ram=args.ram, video=args.video,
                         controls=args.controls, ntfs_inputs=args.ntfs_inputs)


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('iso', type=Path)
    parser.add_argument('python', type=Path)
    replay.arguments(parser)
    interrupted = []
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda signum, frame: interrupted.append(signal.Signals(signum).name))
    print(json.dumps(run(parser.parse_args(), interrupted), separators=(',', ':')))
