"""Private e2845a6c worker shutdown and unbound upgrade client controls."""
from collections import Counter
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import threading

PROTOTYPE = Path(__file__).resolve().parents[2]
WORKER = '50b790e18bf073991ec3be8dd17e2b0de48bb82136e1e4f2c9edcf3f0f321994'
UPGRADE = 'bdf19cbc9d2c5a45efb3b7bb3897c72e6168a4e611fc827528e2ec306e8167f8'
SOURCES = {
    'connection_status.py': '6bb43bf569dcb2421ea6b7ed749be2f003f387879243cb4147f3c12bc871cde0',
    'connection_stop.py': '98147a83957445bf09c56fc787619fe723b8463ef348e66846d9cbcca0ff5644',
    'editor_disconnect.py': '36472ac8d44f1fdd705bfaef31c31a77e2e88afc67db6ae9d4e833211f30668a',
    'upload_new_stop.py': '66488c2da4d087b0cbad2968a86964607c30e104b733cb6a3c5a287099dbe84b',
    'worker_flow.py': '16ab8771efa15948372b298d6d04bf6e4717ebaf4751cc0be77ec2669b80becd',
    '../check-toolchain.py': '9631220cb23b3927d925b4fc9784c03a40c0fd756a05bc4d8d9de1ce9886a089',
}
# The arguments to the original observers are positional in the same order as their main functions.
STOP = {'batch': (False, False, False), 'temporarilyUnavailable': (True, False, False),
        'replacementsWhileStopped': (True, True, False), 'editedWhileRunning': (False, False, True)}
PIPES = {'stdinOnly': (False, False, False), 'bothPipes': (True, False, False),
         'logControl': (False, True, False), 'allPipes': (True, True, True)}
USAGE = 'Usage: immich-folder-watch-upgrade.exe [--rollback-trial] ABSOLUTE-MSI-PATH'
REFUSAL = 'Run this machine upgrade client as LocalSystem.'
CONTROL = {'noArgs': [], 'relative': ['relative.msi'], 'missing': ['--rollback-trial'],
           'property': ['{path}', 'TRANSFORMS=other.mst'], 'ordinary': ['{path}'],
           'rollback': ['--rollback-trial', '{path}']}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def observers():
    require({n: digest(PROTOTYPE / n) for n in SOURCES} == SOURCES, 'Different worker observers')
    sys.path.insert(0, str(PROTOTYPE))
    try:
        editor = runpy.run_path(str(PROTOTYPE / 'editor_disconnect.py'))
        for name in ('connection_stop', 'connection_status'):
            require(Path(sys.modules[name].__file__).resolve() == PROTOTYPE / (name + '.py'),
                    'Unexpected worker observer import')
        return editor, runpy.run_path(str(PROTOTYPE / 'upload_new_stop.py'))
    finally:
        sys.path.pop(0)


def check_refusal(name, row):
    expected = REFUSAL if name in ('ordinary', 'rollback') else USAGE
    require(row['exit'] == 1 and row['stdout'] == '' and row['stderr'] in (expected + '\n', expected + '\r\n'),
            'Wrong upgrade refusal')


def _refusals(upgrade, root):
    # No package is supplied. The standard user must be refused before any installer operation.
    marker = root / 'inert.msi'
    marker.write_bytes(b'synthetic non-package')
    results = {}
    for name, args in CONTROL.items():
        cmd = [upgrade, *(arg.format(path=marker) for arg in args)]
        trial = subprocess.run(cmd, cwd=root, stdin=subprocess.DEVNULL, capture_output=True, timeout=15)
        results[name] = dict(exit=trial.returncode, stdout=trial.stdout.decode(), stderr=trial.stderr.decode())
        check_refusal(name, results[name])
    require(marker.read_bytes() == b'synthetic non-package', 'Changed upgrade marker')
    return results


def _stop(worker, root, stop):
    with ThreadingHTTPServer(('127.0.0.1', 0), stop['UploadPeer']) as peer:
        peer.reject = threading.Event()
        peer.receipts = []
        thread = threading.Thread(target=peer.serve_forever)
        thread.start()
        try:
            return {name: stop['scenario'](worker, root / name, peer, *args) for name, args in STOP.items()}
        finally:
            peer.shutdown()
            thread.join()


def check_stop(name, case, stop):
    unavailable, replace, edit = STOP[name]
    before, after = case['beforeStopReturned'], case['afterRestartRequests']
    first, settled = case['atStop'], case['afterRestart']
    require(case['firstObservation'] == dict(uploaded=0, failed=0, unchanged=1, pending=4)
            and 3 <= first['pending'] <= 4
            and first['failed'] == int(unavailable) and first['uploaded'] == int(not unavailable)
            and settled['pending'] == settled['failed'] == case['baselineRequests'] == 0,
            'Unexpected pending or failed uploads')
    require(case['firstExit'] == case['secondExit'] == 0 and case['allExpectedBytesReceivedOnce'] is True
            and case['laterUploadObserved'] is True, 'Missing clean stop or restart')
    fresh = [chr(65 + i) * len(b) if edit else b.decode() for i, b in enumerate(stop['NEW'])]
    later = stop['LATER'].decode()
    expected = [fresh[3]] if replace else fresh
    require(before and all(code == (503 if unavailable else 201) and body in fresh for code, body in before)
            and after and all(code == 201 for code, _ in after) and after[-1][1] == later
            and Counter(body for code, body in before + after if code == 201) == Counter([*expected, later]),
            'Different upload bytes or multiplicity')


def check_pipes(name, case, editor):
    disconnect, blocked, closed = PIPES[name]
    require(case['stdoutClosed'] is disconnect and case['stderrClosed'] is closed and case['logBlocked'] is blocked
            and case['logDiagnostic'] is (blocked and not closed) and case['brokenPipe'] is False
            and (case['stderrBytes'] is None if closed else case['stderrBytes'] >= int(blocked))
            and case['nativeWatchSources'] == 1 and case['stopBeforeReply'] in ('EOF', 'TCP reset'),
            'Wrong pipe or ping control')
    require(case['passed'] is True and editor['verdict'](case), 'Missing durable upload or quiet restart')


def verify(worker_sha, upgrade_sha, output):
    """Replay the observations on any host without launching either image."""
    require((worker_sha, upgrade_sha) == (WORKER, UPGRADE), 'Different VM binaries')
    editor, stop = observers()
    path = output / 'worker.json'
    record = json.loads(path.read_bytes())
    require(record['workerSha256'] == WORKER and record['upgradeSha256'] == UPGRADE
            and record['observerSha256'] == digest(Path(__file__)) and record['sources'] == SOURCES
            and set(record['stop']) == set(STOP) and set(record['pipes']) == set(PIPES)
            and set(record['upgrade']) == set(CONTROL), 'Different worker trial')
    for name, row in record['upgrade'].items():
        check_refusal(name, row)
    for name, case in record['stop'].items():
        check_stop(name, case, stop)
    for name, case in record['pipes'].items():
        check_pipes(name, case, editor)
    return dict(reportSha256=digest(path), workerSha256=WORKER, upgradeSha256=UPGRADE,
                stopCases=len(STOP), disconnectCases=len(PIPES), upgradeRefusals=len(CONTROL), installed=False)


def run(worker, upgrade, output):
    """Use the verified guest inputs in an isolated standard-user session with only synthetic media."""
    require(__debug__ and sys.platform == 'win32' and not os.getenv('GITHUB_ACTIONS')
            and os.environ.get('COMPUTERNAME', '').upper() == 'IFW-QA25'
            and os.environ.get('USERNAME', '').lower() == 'ifw-test', 'Local QA VM with assertions required')
    editor, stop = observers()
    native = runpy.run_path(str(PROTOTYPE.parent / 'check-toolchain.py'))['native_architecture']
    require(native() == 'x86_64' and sys.getwindowsversion().build == 26100
            and sys.getwindowsversion().product_type == 3, 'Local Windows Server 2025 x64 required')
    require(worker.is_absolute() and upgrade.is_absolute() and (digest(worker), digest(upgrade)) == (WORKER, UPGRADE),
            'Different VM binaries')
    output.mkdir()
    with tempfile.TemporaryDirectory(prefix='ifw-worker-') as tmp:
        root = Path(tmp).resolve()
        refusals = _refusals(upgrade, root)
        batches = _stop(worker, root, stop)
        pipes = {}
        for name, options in PIPES.items():
            area = root / name
            area.mkdir()
            with editor['serving']() as peer:
                pipes[name] = editor['trial'](worker, area, peer, *options)
    require(not root.exists(), 'Worker profiles remain')
    record = dict(workerSha256=digest(worker), upgradeSha256=digest(upgrade), observerSha256=digest(Path(__file__)),
                  sources=SOURCES, upgrade=refusals, stop=batches, pipes=pipes)
    encoded = json.dumps(record, sort_keys=True, indent=2) + '\n'
    require(all(key not in encoded for key in (editor['KEY'], stop['flow']['KEY'])), 'Unexpected key in report')
    with (output / 'worker.json').open('xb') as f:
        f.write(encoded.encode())
    return verify(WORKER, UPGRADE, output)
