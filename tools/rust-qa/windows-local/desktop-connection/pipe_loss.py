"""Replay all four editor pipe-loss cases on a disposable standard Windows console."""
import argparse
from hashlib import file_digest, sha256
import json
from pathlib import Path
import re
import runpy
import shutil
import sys
import tempfile
import traceback


HERE = Path(__file__).resolve().parent
MODE = 'pipe-loss'
GUI, WORKER = 'immich-folder-watch.exe', 'immich-folder-watch-worker.exe'
WORK = Path('C:/ifw-ui')
HELPERS = ('editor_disconnect.py', 'connection_stop.py', 'connection_status.py')
# Close stdout, block the activity log, close stderr. Each case closes stdin.
CASES = {'stdinOnly': (False, False, False), 'bothPipes': (True, False, False),
         'logControl': (False, True, False), 'allPipes': (True, True, True)}
RESERVE = 256 * 1024 * 1024


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(path):
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


def check_package(revision, package, entries):
    runpy.run_path(str(HERE/'candidate_pair.py'))['check_package'](revision, package, entries)


def observer_sources():
    qa = HERE.parents[1]
    clock = runpy.run_path(str(HERE/'clock_notifications.py'))
    files = {name: (qa/'prototype'/name).read_bytes() for name in HELPERS}
    files['pipe_loss.py'] = Path(__file__).read_bytes()
    files['console_win32.py'] = (qa/'windows-desktop/win32.py').read_bytes()
    files['windows_guest.py'] = next(data for name, data in clock['observer_sources']() if name == 'windows_guest.py')
    return files


def stage(job):
    files = observer_sources()
    for name, data in files.items():
        with (job/name).open('xb') as stream:
            stream.write(data)
    return {name: sha256(data).hexdigest() for name, data in files.items()}


def load_probe(directory):
    # The embedded Python runs in isolated mode. Use only the staged copies
    # for the prototype's sibling imports and restore the host search path.
    sys.path.insert(0, str(directory))
    try:
        probe = runpy.run_path(str(directory/'editor_disconnect.py'))
        for name in HELPERS[1:]:
            require(Path(sys.modules[Path(name).stem].__file__).resolve() == directory/name,
                    'Unexpected pipe-loss helper location.')
        return probe
    finally:
        sys.path.pop(0)


def originals(probe):
    return {name: sha256(data).hexdigest() for name, data in probe['FILES'].items()}


def check_case(probe, case, observation):
    disconnect, blocked, closed = CASES[case]
    require(observation['stdoutClosed'] is disconnect and observation['logBlocked'] is blocked
            and observation['stderrClosed'] is closed and observation['logDiagnostic'] is (blocked and not closed)
            and observation['brokenPipe'] is False, f'{case}: incorrect pipe or activity log control.')
    size = observation['stderrBytes']
    if closed:
        require(size is None, f'{case}: unexpected diagnostic pipe.')
    else:
        require(type(size) is int and (size > 0 if blocked else size == 0),
                f'{case}: unexpected stderr observation.')
    require(type(observation['pid']) is int and observation['pid'] > 0
            and type(observation['nativeWatchSources']) is int and observation['nativeWatchSources'] == 1
            and observation['stopBeforeReply'] in ('EOF', 'TCP reset') and observation['passed'] is True
            and type(observation['watchExit']) is int and observation['watchExit'] == 0,
            f'{case}: missing native watcher, stop witness or clean exit.')
    for stage, count in (('afterExit', 1), ('firstRestart', 2), ('secondRestart', 2)):
        state = observation[stage]
        require(len(state['clocks']) == 1 and
                re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{7}\+00:00', state['clocks'][0])
                and len(state['rows']) == count
                and all(len(row) == 6 and all(type(row[i]) is int for i in (0, 3, 4, 5))
                        and row[0] == n for n, row in enumerate(state['rows'], 1)),
                f'{case}: incomplete {stage} mapping or clock.')
    require(all(type(n) is int for n in observation['restartUploads']) and probe['verdict'](observation),
            f'{case}: transfer history or replay differs from the two synthetic originals.')


def verify(inputs, desktop, result):
    """Recompute the guest verdict from raw rows and request order, including both restarts."""
    pair = {name: inputs['files']['app/'+name] for name in (GUI, WORKER)}
    check_package(inputs['revision'], inputs['packageSha256'], pair)
    require(inputs['trial'] == MODE and result['sourceRevision'] == inputs['revision']
            and result['packageSha256'] == inputs['packageSha256'] and result['sha256'] == pair
            and result['standardUser'] is True and result['architecture'] == 'AMD64'
            and result['profilesRemoved'] is True and 'error' not in result,
            'Incomplete Windows pipe-loss result.')
    require(all(inputs['files'].get(name) == sha256(data).hexdigest() for name, data in observer_sources().items()),
            'Unexpected staged pipe-loss observer.')
    native = runpy.run_path(str(HERE.parents[1]/'windows-desktop/win32.py'))
    require(result['explorerBefore'] == desktop['explorer'] == result['explorerAfter'] > 0
            and result['freeBytes'] >= RESERVE, 'Explorer or guest reserve changed.')
    for state in (result['before'], result['after']):
        require(native['ordinary_console'](state, 'Default') and state['session'] == desktop['session'],
                'Expected the original unlocked console.')
    probe = load_probe(HERE.parents[1]/'prototype')
    require(result['watchArguments'] == probe['WATCH'] and result['originals'] == originals(probe)
            and set(result['cases']) == set(CASES), 'Incomplete pipe-loss observations or different originals.')
    for case in CASES:
        check_case(probe, case, result['cases'][case])


def observe(worker, report):
    native = runpy.run_path(str(HERE/'console_win32.py'))
    api = native['Desktop']()
    probe = load_probe(HERE)
    report.update(before=api.context(), explorerBefore=api.window(api.shell())['pid'],
                  watchArguments=probe['WATCH'], originals=originals(probe), cases={},
                  freeBytes=shutil.disk_usage(WORK).free)
    require(native['ordinary_console'](report['before'], 'Default') and report['freeBytes'] >= RESERVE,
            'Expected an active standard console with spare NTFS capacity.')
    for case, options in CASES.items():
        with tempfile.TemporaryDirectory(dir=WORK, prefix='pipe-loss-') as name, probe['serving']() as peer:
            report['cases'][case] = probe['trial'](worker, Path(name), peer, *options)
        require(not Path(name).exists(), 'Private worker profile still present.')
    report.update(profilesRemoved=True, after=api.context(), explorerAfter=api.window(api.shell())['pid'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('editor', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    require(sys.platform == 'win32' and __debug__ and sys.flags.isolated and args.editor == WORK/'app'/GUI
            and args.output == WORK/'result-1.json' and not args.output.exists(), 'Expected a fresh console trial.')
    job = json.loads((HERE/'manifest.json').read_bytes())
    pair = {name: digest(args.editor.parent/name) for name in (GUI, WORKER)}
    require(job['mode'] == MODE and job['packageExecutables'] == pair
            and args.editor.with_name('REVISION.txt').read_text('ascii').strip() == job['sourceRevision'],
            'Unexpected guest input.')
    runpy.run_path(str(HERE/'windows_guest.py'))['preflight']()
    report = dict(standardUser=True, architecture='AMD64', sourceRevision=job['sourceRevision'],
                  sha256=pair, packageSha256=job['packageSha256'])
    try:
        observe(args.editor.with_name(WORKER), report)
    except Exception as error:
        report['error'] = dict(kind=type(error).__name__, winerror=getattr(error, 'winerror', None),
                               frames=[(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(error.__traceback__)[-5:]])
    with args.output.open('x', encoding='utf-8') as stream:
        json.dump(report, stream, allow_nan=False, separators=(',', ':'))


if __name__ == '__main__':
    main()
