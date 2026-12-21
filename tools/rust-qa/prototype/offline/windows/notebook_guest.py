"""Check the alternative Notebook ZIP and the optional offline VM return without running any executable."""
import argparse
import hashlib
import io
import json
from pathlib import Path, PureWindowsPath
import re
from zipfile import ZipFile

ARCHIVE = 'f451a00caa627636daae1376867de14bc49beca330b6cac8528bfec47ae82d8c'
COMPILER = 'a0763859cb0210d5a803f3ed7fbaf03b3e87d5193e8901d58d485bcc97ddba0f'
IMAGE = '3b37b3429cf359380425830d85e24017df4e69cc7ee16c7e425bfa0e6700dd5c'
BINARY = 'job-notebook.exe'
FINISH = 'Job completed: long batches (40 batches, sum of squares 22140)'
START = 'Job started: long batches'
SAVED = b'long batches\n'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check(condition, message):
    if not condition:
        raise ValueError(message)


def verify_zip(path):
    data = path.read_bytes()
    check(sha(data) == ARCHIVE, 'Different test ZIP')
    with ZipFile(io.BytesIO(data)) as archive:
        raw = archive.read('compiler.json')
        check(sha(raw) == COMPILER, 'Different compiler receipt')
        receipt = json.loads(raw)
        files = dict(receipt['files'], **{'compiler.json': COMPILER})
        check(receipt['target'] == 'x86_64-pc-windows-gnullvm' and receipt['distributionApproved'] is False
              and files[BINARY] == IMAGE and sorted(archive.namelist()) == sorted(files), 'Different trial')
        for name, digest in files.items():
            check(sha(archive.read(name)) == digest, 'Different payload ' + name)
    return files


def messages(raw):
    result = []
    for line in raw.decode('utf-8').splitlines():
        match = re.fullmatch(r'[0-9]+\.[0-9]{3} UTC \[Information\] Job Notebook: (.+)', line)
        check(match, 'Unexpected activity record')
        result.append(match[1])
    return result


def verify_runs(raw, first):
    check(raw.startswith(first), 'First activity was overwritten')
    for data, events in [(first, ['Settings saved: long batches', START, 'Window hidden', FINISH, 'Window opened']),
                         (raw[len(first):], [START, FINISH])]:
        observed = messages(data)
        expected = ['Application started', *events, 'Application stopped']
        check(observed in (expected, [expected[0], 'Window opened', *expected[1:]]),
              'Unexpected activity or restored job')


def modules(run, system):
    check(run['exit'] == 0 and run['pid'] > 0 and run['settings'] == sha(SAVED), 'Unsuccessful session')
    names = [PureWindowsPath(p) for p in run['modules']]
    check(all(p.is_absolute() and '..' not in p.parts for p in names), 'Unexpected module path')
    check([p for p in names if p.name.lower() == BINARY] == [PureWindowsPath(run['exe'])],
          'Different process image')
    check([p for p in names if p.name.lower() == 'ucrtbase.dll'] == [system / 'ucrtbase.dll'],
          'Unexpected system UCRT')
    return [str(p) for p in names if re.match(r'(?i)(vcruntime|msvcp[0-9]|concrt[0-9]).*\.dll$', p.name)]


def verify_return(folder, files):
    evidence = json.loads((folder / 'runs.json').read_bytes())
    first, second = evidence['runs']
    check(evidence['archive'] == ARCHIVE and evidence['files'] == files and first['exe'] == second['exe']
          and evidence['standardUser'] is True and evidence['architecture'] == 'AMD64', 'Different VM trial')
    system = PureWindowsPath(evidence['windows']) / 'System32'
    check(system.is_absolute() and '..' not in system.parts, 'Invalid Windows location')
    paths = [modules(row, system) for row in (first, second)]
    raw = (folder / 'activity.log').read_bytes()
    initial = (folder / 'first.log').read_bytes()
    check(first['activity'] == sha(initial) and second['activity'] == sha(raw), 'Different activity files')
    check((folder / 'settings.txt').read_bytes() == SAVED, 'Different restored setting')
    verify_runs(raw, initial)
    return dict(jobResults=[22140, 22140], image=IMAGE, observedVCModules=paths,
                moduleReviewRequired=True, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--evidence', type=Path)
    args = parser.parse_args()
    files = verify_zip(args.archive)
    result = (verify_return(args.evidence, files) if args.evidence else
              dict(archive=ARCHIVE, files=files, distributionApproved=False))
    print(json.dumps(result, indent=2, sort_keys=True))
