"""Check and exercise the private six-program Windows VM comparison at e2845a6c."""
import argparse
import ctypes
import hashlib
import importlib
import json
import os
from pathlib import Path
import platform
import runpy
import subprocess
import sys
import tempfile
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
QA = HERE.parents[2]
sys.path.insert(0, str(HERE))
try:
    import vm_kit as kit
finally:
    sys.path.pop(0)

INPUTS = {'endpoint': 'c66c3f96ea5bb4b9d524e3b0d85cf158357ac82f85b46b9daeecc1d869aed1dd',
          'realtime': 'eefe98531e094e045f1afcce46d3f9ff0b7362737ed9faa1dd37b66689924e72'}
SUITES = {'transport': ('http', 'unit', 'probe'), 'system-proxy': ('probe',),
          'worker': ('worker', 'upgrade'), 'endpoint': ('endpoint',)}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def stage_sources(product, source, destination):
    files = {}
    for group, expected in INPUTS.items():
        subset = source['sources'][group]
        require(sha(json.dumps(subset, sort_keys=True).encode()) == expected, 'Changed ' + group + ' source selection')
        files.update(subset)
    changes = {}
    for name, expected in files.items():
        raw = (product / name).read_bytes()
        if sha(raw) != expected:
            changes[name] = sha(raw)
        if name.startswith('tools/rust-qa/realtime/') and name.endswith('.py'):
            with (destination / Path(name).name).open('xb') as f:
                f.write(raw)
    require(not changes or changes == source['filtered'], 'Mixed or unexpected VM sources')
    return 'filtered' if changes else 'original'


def prepare(archive, product, stage, suite=None):
    """Use one open ZIP and bind aliases to roles through the two separately pinned reports."""
    with archive.open('rb') as stream:
        require(hashlib.file_digest(stream, 'sha256').hexdigest() == kit.ARCHIVE, 'Wrong VM ZIP')
        stream.seek(0)
        with ZipFile(stream) as z:
            require(sorted(z.namelist()) == sorted([*kit.NAMES.values(), 'vm.json', 'source.json']),
                    'Unexpected VM members')
            raw, inputs = z.read('vm.json'), z.read('source.json')
            require(sha(raw) == kit.VM and sha(inputs) == kit.SOURCE, 'Changed VM receipt')
            report, source = json.loads(raw), json.loads(inputs)
            for record in (report, source):
                require(record['revision'] == kit.REVISION and record['target'] == kit.TARGET
                        and record['distributionApproved'] is False, 'Different build or distribution scope')
            require(source['format'] == kit.FORMAT and source['vmSha256'] == kit.VM
                    and source['names'] == kit.NAMES and report['programs'].keys() == kit.NAMES.keys(),
                    'Wrong VM alias or target selection')
            fixtures = stage / 'fixtures'
            fixtures.mkdir()
            form = stage_sources(product, source, fixtures)
            hashes = {}
            for role, name in kit.NAMES.items():
                row = report['programs'][role]
                data = z.read(name)
                hashes[role] = sha(data)
                require(row['current']['vc'] == 0 and row['current']['ucrt'] > 0
                        and hashes[role] == row['sha256'] != row['originalSha256'], 'Different VM image ' + role)
                if suite and role in SUITES[suite]:
                    with (stage / name).open('xb') as f:
                        f.write(data)
    return dict(revision=kit.REVISION, target=kit.TARGET, archiveSha256=kit.ARCHIVE,
                sourceForm=form, programs=hashes, distributionApproved=False)


def require_guest():
    require(__debug__ and sys.platform == 'win32' and not os.getenv('GITHUB_ACTIONS')
            and not os.getenv('RUNNER_ENVIRONMENT') and platform.node().lower() == 'ifw-qa25'
            and sys.getwindowsversion().build == 26100 and sys.getwindowsversion().product_type == 3
            and not ctypes.windll.shell32.IsUserAnAdmin(), 'Use the local non-elevated QA guest')
    runpy.run_path(str(QA / 'realtime/guest.py'))['verify_host']()
    ps = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
    facts = json.loads(subprocess.check_output([
        ps, '-NoProfile', '-NonInteractive', '-Command',
        '$ErrorActionPreference="Stop";'
        '@{user=[Security.Principal.WindowsIdentity]::GetCurrent().Name;'
        'vm=(Get-CimInstance Win32_ComputerSystem).HypervisorPresent} | ConvertTo-Json -Compress',
    ], timeout=30))
    require(facts['user'].casefold() == r'ifw-qa25\ifw-test' and facts['vm'] is True
            and Path(os.environ['USERPROFILE']) == Path(r'C:\Users\ifw-test'), 'Use the Server 2025 QA VM account')


def trial(stage, output, suite, inputs, execute):
    if execute:
        require_guest()
    module = 'vm_' + (suite if suite in ('worker', 'endpoint') else 'transport')
    sys.path.insert(0, str(HERE))
    try:
        runner = importlib.import_module(module)
    finally:
        sys.path.pop(0)
    observers = {p.name: digest(p) for p in (Path(__file__), HERE / 'vm_kit.py', HERE / (module + '.py'),
                                             QA / 'realtime/guest.py')}
    selected = SUITES[suite]
    paths = [stage / kit.NAMES[role] for role in selected]
    hashes = [inputs['programs'][role] for role in selected]
    folder = output / suite
    if execute:
        output.mkdir(parents=True, exist_ok=False)
        if module == 'vm_transport':
            result = runner.run(suite, stage / 'fixtures', paths, folder)
        else:
            result = runner.run(*paths, folder)
        require([digest(p) for p in paths] == hashes, 'Changed VM program during trial')
    if module == 'vm_transport':
        checked = runner.verify(suite, hashes, folder)
    else:
        checked = runner.verify(*hashes, folder)
    receipt = dict(inputs=inputs, suite=suite, observer=observers, host='IFW-QA25', result=checked,
                   evidence={p.relative_to(folder).as_posix(): digest(p) for p in sorted(folder.rglob('*')) if p.is_file()})
    path = output / 'result.json'
    if execute:
        require(checked == result, 'Different verification result')
        with path.open('xb') as f:
            f.write(kit.encode(receipt))
    require(path.read_bytes() == kit.encode(receipt), 'Changed VM evidence')
    print(json.dumps(checked, sort_keys=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest='mode', required=True)
    for mode in ('check', 'run', 'verify'):
        command = modes.add_parser(mode, allow_abbrev=False)
        command.add_argument('archive', type=Path)
        command.add_argument('product', type=Path)
        if mode != 'check':
            command.add_argument('output', type=Path)
            command.add_argument('--suite', choices=SUITES, required=True)
        if mode == 'run':
            command.add_argument('--disposable-windows-user', action='store_true', required=True)
    args = parser.parse_args()
    execute = args.mode == 'run'
    if execute and sys.platform != 'win32':
        parser.error('Use the dedicated Windows VM for run')
    with tempfile.TemporaryDirectory(prefix='ifw-vm-') as tmp:
        stage = Path(tmp).resolve()
        inputs = prepare(args.archive, args.product, stage, args.suite if execute else None)
        if args.mode == 'check':
            print('Checked six programs with', inputs['sourceForm'], 'sources. No Windows execution.')
        else:
            trial(stage, args.output.resolve(), args.suite, inputs, execute)


if __name__ == '__main__':
    main()
