"""Stop a Linux x64 watch at the first blocked report after committing an upload."""
import argparse
from datetime import datetime
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import select
import signal
import struct
import subprocess
import sys
import tempfile
import termios
import time
import traceback

QA = Path(__file__).resolve().parent
sys.path.insert(0, str(QA))
import editor_disconnect as editor

# Reuse the read-only GDM observers without booting a desktop or importing guest state.
GUEST = QA / 'flatpak/login-guest/end_guest.py'
guest = runpy.run_path(str(GUEST))
END = b'{"transfer":null}\n'
BASELINE = dict(uploaded=0, downloaded=0, failed=0, pending=0, unchanged=1)
ROWS = [[i, name, editor.IDS[name], len(editor.FILES[name]), 0, 0]
        for i, name in enumerate((editor.FIRST, editor.LATE), 1)]
CASES = ('normal', 'drain', 'term', 'full')
TERMINATED = ('term', 'full')


class Missed(Exception):
    """The observer could not distinguish the required interruption point."""


def digest(path):
    with path.open('rb') as binary:
        return hashlib.file_digest(binary, 'sha256').hexdigest()


def source(worker, supplied):
    revision = worker.with_name('REVISION.txt')
    packaged = revision.is_file()
    value = revision.read_text().strip() if packaged else supplied
    if not value or not re.fullmatch('[a-f0-9]{40}', value):
        raise ValueError('Require a full commit in REVISION.txt or --revision for a development build')
    if supplied is not None and value != supplied:
        raise ValueError('The supplied revision differs from REVISION.txt')
    return dict(revision=value, revisionSource='REVISION.txt' if packaged else 'argument',
                workerSha256=digest(worker))


def queued(stream):
    return struct.unpack('I', fcntl.ioctl(stream, termios.FIONREAD, bytes(4)))[0]


def until_event(stream, condition):
    # The observer also holds a writer, so EOF cannot reveal an early child exit.
    deadline = time.monotonic() + 15
    line = bytearray()
    while time.monotonic() < deadline:
        if not select.select([stream], [], [], max(0, deadline - time.monotonic()))[0]:
            break
        line.extend(stream.read(1))
        assert len(line) <= 65536
        if line.endswith(b'\n'):
            event = json.loads(line)
            if condition(event):
                return event
            line.clear()
    raise Missed('Missing worker event before releasing the upload')


def in_write(pid):
    # A full pipe alone could precede the commit. If wchan is masked, use the
    # Linux x64 syscall numbers for write and writev, checking descriptor 1.
    proc = Path('/proc') / str(pid)
    try:
        if 'pipe_write' in (proc / 'wchan').read_text():
            return 'pipe_write'
    except OSError:
        pass
    try:
        fields = (proc / 'syscall').read_text().split()
        if len(fields) > 1 and fields[0] in ('1', '20') and int(fields[1], 0) == 1:
            return 'write-fd-1' if fields[0] == '1' else 'writev-fd-1'
    except OSError:
        pass
    return None


def wait_blocked(proc, stream, profile, peer, record, start):
    deadline = time.monotonic() + 6
    while proc.poll() is None and time.monotonic() < deadline:
        record['pipeBytes'] = queued(stream)
        if record['pipeBytes'] == record['pipeCapacity']:
            witness = in_write(proc.pid)
            if witness:
                state = editor.snapshot(profile, peer)
                if editor.matches(state, [editor.FIRST]) and proc.poll() is None and in_write(proc.pid):
                    record.update(witness=witness, committed=state, blockedNs=time.monotonic_ns() - start)
                    return
        time.sleep(0.005)
    raise Missed('Could not confirm a live blocked write with the committed first row')


def hold_upload(proc, stream, profile, media, peer, record):
    initial = until_event(stream, lambda msg: 'unchanged' in msg and (msg['failed'] or not msg['pending']))
    record['baseline'] = {key: initial[key] for key in BASELINE}
    assert record['baseline'] == BASELINE
    record['nativeWatchSources'] = initial['nativeWatchSources']
    (media / editor.FIRST).write_bytes(editor.FILES[editor.FIRST])
    assert peer.received.wait(15) and peer.ping_started.wait(5)
    assert not peer.ping_closed.is_set() and peer.posts == [editor.FIRST] and editor.database(profile) == ([], [])
    active = until_event(stream, lambda msg: msg.get('transfer'))['transfer']
    assert active['direction'] == 'upload' and Path(active['path']).name == editor.FIRST
    late = media / editor.LATE
    late.write_bytes(editor.FILES[editor.LATE])
    record.update(originals=guest['originals'](media, editor), lateCtimeNs=late.stat().st_ctime_ns)
    proc.stdin.close()
    assert peer.ping_closed.wait(8) and peer.closure in ('EOF', 'TCP reset')
    assert proc.poll() is None and not peer.release.is_set() and editor.database(profile) == ([], [])
    record['stopBeforeReply'] = peer.closure


def fill_pipe(stream, writer, record, *, full=False):
    if queued(stream):
        raise Missed('Unexpected output before the held reply')
    capacity = fcntl.fcntl(writer, fcntl.F_SETPIPE_SZ, os.sysconf('SC_PAGESIZE'))
    assert capacity == os.sysconf('SC_PAGESIZE') and capacity > len(END)
    padding = b' ' * (capacity if full else capacity - len(END))
    assert writer.write(padding) == len(padding) and queued(stream) == len(padding)
    record.update(pipeCapacity=capacity, observerPadding=len(padding))
    return padding


def watch(argv, env, profile, media, peer, case, record):
    read, write = os.pipe()
    with os.fdopen(read, 'rb', buffering=0) as stream, os.fdopen(write, 'wb', buffering=0) as writer, \
            subprocess.Popen([*argv, *editor.WATCH], env=env, stdin=subprocess.PIPE, stdout=writer,
                             stderr=subprocess.PIPE) as proc:
        pidfd = None
        try:
            pidfd = os.pidfd_open(proc.pid)
            assert Path(f'/proc/{proc.pid}/exe').samefile(argv[0])
            record.update(pid=proc.pid, signalSent=False)
            hold_upload(proc, stream, profile, media, peer, record)
            if case != 'normal':
                padding = fill_pipe(stream, writer, record, full=case == 'full')
            writer.close()
            start = time.monotonic_ns()
            peer.release.set()
            if case != 'normal':
                wait_blocked(proc, stream, profile, peer, record, start)
                if case in TERMINATED:
                    # Target only our pinned child. Keep stdout full until its signal exit.
                    signal.pidfd_send_signal(pidfd, signal.SIGTERM)
                    record['signalSent'] = True
                    if proc.wait(timeout=5) != -signal.SIGTERM:
                        raise Missed('The worker did not exit on SIGTERM')
                expected = padding if case == 'full' else padding + END
                if stream.read(record['pipeCapacity']) != expected:
                    raise Missed('Unexpected bytes before the blocked write')
                record['exactTransferEnd'] = case != 'full'
            record['watchExit'] = proc.wait(timeout=25)
            tail, errors = stream.read(), proc.stderr.read()
            assert editor.KEY.encode() not in tail and editor.KEY.encode() not in errors
            record['stderrBytes'] = len(errors)
            summaries = [json.loads(line) for line in tail.splitlines()]
            record['summaryObserved'] = any(msg.get('uploaded') == 1 and not msg['failed'] for msg in summaries)
            if case in TERMINATED and tail:
                raise Missed('Unexpected output after termination')
        finally:
            peer.release.set()
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=10)
            if pidfd is not None:
                os.close(pidfd)


def observe(worker, area, peer, case, record):
    profile, media = area / 'profile', area / 'media'
    media.mkdir()
    (media / editor.EXISTING).write_bytes(editor.FILES[editor.EXISTING])
    argv = [str(worker), '--profile', str(profile)]
    env = dict(PATH='/usr/bin:/bin', LANG='C.UTF-8', NO_PROXY='127.0.0.1', HOME=str(area), TMPDIR=str(area),
               XDG_CONFIG_HOME=str(area / 'config'), XDG_DATA_HOME=str(area / 'data'),
               XDG_STATE_HOME=str(area / 'state'), XDG_CACHE_HOME=str(area / 'cache'))

    def call(verb, draft=None):
        output = subprocess.run([*argv, verb], env=env, input=json.dumps(draft) if draft else '',
                                capture_output=True, text=True, encoding='utf-8', timeout=30, check=True)
        return json.loads(output.stdout)

    def snapshot():
        state = guest['snapshot'](profile, media, editor)
        return dict(state, posts=peer.posts.copy(), slots=guest['pending_state'](profile, media, editor),
                    lateCtimeNs=(media / editor.LATE).stat().st_ctime_ns)

    draft = call('describe')
    draft.update(serverUrl=f'http://127.0.0.1:{peer.server_port}/api', allowInsecureHttp=True, apiKey=editor.KEY,
                 batchIntervalSeconds=1, maxBatchSize=1, fileReadyTimeoutSeconds=5,
                 sources=[dict(mode='uploadNew', path=str(media), albumName='', extensions=['.png'])])
    assert call('save', draft)['sources'][0]['mode'] == 'uploadNew'
    watch(argv, env, profile, media, peer, case, record)
    record.update(afterExit=snapshot(), restartUploads=[], reports=[])
    for key in ('firstRestart', 'secondRestart'):
        report = call('scan')
        record['reports'].append({k: report[k] for k in BASELINE})
        record['restartUploads'].append(report['uploaded'])
        record[key] = snapshot()
    record['requests'] = peer.requests.copy()


def current(state):
    slots = state['slots']
    assert 1 <= len(slots) <= 2 and all(slot['valid'] for slot in slots)
    assert len({slot['generation'] % 2 for slot in slots}) == len(slots)
    for slot in slots:
        assert slot['generation'] > 0
        assert len({row['name'] for row in slot['rows']}) == len(slot['rows'])
        assert all(row['name'] in editor.IDS and row['root'] and row['stamp'] for row in slot['rows'])
    return [row['name'] for row in max(slots, key=lambda slot: slot['generation'])['rows']]


def validate(case, record):
    """Classify a completed case. A missed barrier or invalid control cannot prove omission."""
    assert case in CASES and record['scratchRemoved'] and record['pid'] > 0
    assert record['baseline'] == BASELINE and record['stopBeforeReply'] in ('EOF', 'TCP reset')
    assert record['watchExit'] == (-signal.SIGTERM if case in TERMINATED else 0)
    assert record['signalSent'] == (case in TERMINATED) and record['summaryObserved'] == (case not in TERMINATED)
    original = record['originals']
    assert len({value['inode'] for value in original.values()}) == 3
    assert {k: v['sha256'] for k, v in original.items()} == {
        name: hashlib.sha256(data).hexdigest() for name, data in editor.FILES.items()}
    before, after, repeat = (record[k] for k in ('afterExit', 'firstRestart', 'secondRestart'))
    if case != 'normal':
        assert record['witness'] in ('pipe_write', 'write-fd-1', 'writev-fd-1') and record['blockedNs'] > 0
        free = 0 if case == 'full' else len(END)
        assert record['pipeBytes'] == record['pipeCapacity'] == record['observerPadding'] + free
        assert record['exactTransferEnd'] is (case != 'full')
        assert record['committed'] == {key: before[key] for key in ('rows', 'clocks', 'posts')}
    for state in (before, after, repeat):
        assert state['originals'] == original and state['lateCtimeNs'] == record['lateCtimeNs']
        assert state['database'] == before['database'] and state['database'] > 0
    assert editor.matches(before, [editor.FIRST]) and list(before['rows'][0]) == ROWS[0] and after == repeat
    assert len(record['reports']) == 2 and record['restartUploads'] == [v['uploaded'] for v in record['reports']]
    assert all(not any(v[k] for k in ('pending', 'failed', 'downloaded')) for v in record['reports'])
    assert sorted(record['requests']) == sorted([['GET', editor.ROUTES[0]]] +
                                                [['POST', '/api/assets']] * len(repeat['posts']))
    if case == 'term' and after == before and record['restartUploads'] == [0, 0] and not current(before):
        return 'late-unmapped'
    assert editor.matches(after, [editor.FIRST, editor.LATE]) and [list(row) for row in after['rows']] == ROWS
    assert before['rows'][0] == after['rows'][0] and record['restartUploads'] == [1, 0]
    assert datetime.fromisoformat(before['clocks'][0]) < datetime.fromisoformat(after['clocks'][0])
    assert current(before) == [editor.LATE] and not current(after)
    if case not in TERMINATED:
        assert editor.verdict(record)
    return 'recovered'


def run(worker, result):
    for case in CASES:
        record = result['cases'][case] = {}
        with tempfile.TemporaryDirectory(prefix='ifw-stop-') as name, editor.serving() as peer:
            observe(worker, Path(name).resolve(), peer, case, record)
        record['scratchRemoved'] = not Path(name).exists()
        record['outcome'] = validate(case, record)
        if record['outcome'] == 'late-unmapped':
            break
    assert len({item['pid'] for item in result['cases'].values()}) == len(result['cases'])
    assert digest(worker) == result['workerSha256']
    return record['outcome']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--revision', help='Full source commit for a debug worker without REVISION.txt')
    args = parser.parse_args()
    if not __debug__ or sys.platform != 'linux' or os.uname().machine != 'x86_64':
        parser.error('Linux x64 with assertions enabled is required')
    if not hasattr(os, 'pidfd_open') or not hasattr(signal, 'pidfd_send_signal'):
        parser.error('Python and Linux must support pidfds')
    try:
        worker = args.worker.resolve(strict=True)
        result = source(worker, args.revision)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    drivers = [Path(__file__), QA / 'editor_disconnect.py', QA / 'connection_stop.py',
               QA / 'connection_status.py', GUEST]
    result.update(watchArguments=editor.WATCH, cases={}, drivers={p.name: digest(p) for p in drivers})
    try:
        result['status'] = run(worker, result)
    except Missed as exc:
        result.update(status='target-missed', reason=str(exc))
    except Exception as exc:
        # Keep worker output, command arguments, profile paths and test credentials private.
        result.update(status='invalid-trial', exception=type(exc).__name__,
                      frames=[[Path(f.filename).name, f.lineno] for f in traceback.extract_tb(exc.__traceback__)])
    print(json.dumps(result, indent=2, sort_keys=True))
    return {'recovered': 0, 'late-unmapped': 1, 'target-missed': 2, 'invalid-trial': 3}[result['status']]


if __name__ == '__main__':
    raise SystemExit(main())
