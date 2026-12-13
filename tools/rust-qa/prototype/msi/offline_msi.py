"""Prepare and check a disconnected x64 MSI build from the authenticated Windows payload."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile


HERE = Path(__file__).resolve().parent
REVISION = '77569b9fdd139e4f13fece40d4d0cf8a87a6ce1e'
PAYLOAD = '10a13a4794d2808f1283666db3a417b0af14e90e99a97aabcf1c84a0c920134f'
PORTABLE = 'immich-folder-watch-windows-x64.zip'
MESSAGE = 'message-resource/ImmichFolderWatchMessages.dll'
COMPILER = 'message-resource/compiler.json'
REFERENCE = {
    'prototype.msi': 'dddad1ebb502ba5a7a04de39d2ae3803ab03faa85c19eb9f78692c53c6523cf7',
    'build.json': '6393ef9dac0f482902bc1364aca449f07ff4fb53fff5a84b0b1605523702886a',
}

# This subprocess imports from the detached candidate tree rather than the
# checkout containing this later verification driver.
REPLAY = """
import inventory, json, sys
from pathlib import Path
facts = json.loads(Path(sys.argv[1]).read_bytes())
recipe = inventory.windows_recipe(Path(sys.argv[2]), 'x64', facts['revision'], facts['processGuard'])
if recipe != {k: v for k, v in facts.items() if k not in ('sha256', 'repeatedSha256')}:
    raise ValueError('The restored Windows packaging recipe differs')
"""


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def check(path, expected):
    if digest(path) != expected:
        raise ValueError(f'Unexpected SHA-256 for {path.name}')


def git(where, *args, **kwargs):
    return subprocess.run(['git', '--no-replace-objects', '-c', 'pack.threads=1', '-c', 'index.threads=1',
                           *args], cwd=where, check=True, **kwargs)


def restore(pack, project):
    """Preserve the complete first-parent history required by candidate.identity()."""
    git(project.parent, 'init', '--quiet', '--template=', str(project))
    with pack.open('rb') as stream:
        git(project, 'index-pack', '--stdin', stdin=stream, stdout=subprocess.DEVNULL)
    git(project, '-c', 'core.autocrlf=false', '-c', 'core.longpaths=true', 'checkout',
        '--quiet', '--detach', REVISION)
    if git(project, 'rev-list', '--first-parent', '--count', 'HEAD', capture_output=True).stdout.strip() != b'1948':
        raise ValueError('Wrong first-parent MSI version')


def validate_payload(directory, facts):
    metadata = json.loads((directory / 'windows-package.json').read_bytes())
    if (facts['revision'] != REVISION or facts['architecture'] != 'x64'
            or facts['sha256'] != facts['repeatedSha256'] or facts['sha256'] != REFERENCE['prototype.msi']
            or metadata['revision'] != REVISION or facts['archiveSha256'] != metadata['packageSha256']
            or metadata['repeatSha256'] != metadata['packageSha256']):
        raise ValueError('The portable package and native receipt do not identify the same build')
    check(directory / PORTABLE, facts['archiveSha256'])
    check(directory / COMPILER, facts['eventMessages']['compilerSha256'])
    check(directory / MESSAGE, facts['eventMessages']['sha256'])


def prepare(payload, receipt, tools, wix, output):
    import build
    import process_guard
    sys.path.insert(0, str(HERE.parent / 'offline/windows'))
    import guest_media
    check(payload, PAYLOAD)
    check(receipt, REFERENCE['build.json'])
    facts = json.loads(receipt.read_bytes())
    check(tools / 'inputs.json', guest_media.UPDATE_INPUTS)
    files = json.loads((tools / 'inputs.json').read_bytes())['files']
    check(wix, build.WIX)
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    for name in ('python.zip', 'tools.zip'):
        check(tools / name, files[name])
        shutil.copyfile(tools / name, output / name)
        check(output / name, files[name])
    with zipfile.ZipFile(output / 'tools.zip') as archive:
        members = {n.lower(): n for n in archive.namelist()}
        for name, expected in process_guard.LIBRARIES['x64'].items():
            data = archive.read(members[f'sdk/lib/{process_guard.SDK}/um/x64/{name}'])
            if hashlib.sha256(data).hexdigest() != expected:
                raise ValueError('Unexpected SDK library: ' + name)
    shutil.copyfile(wix, output / 'wix.nupkg')
    check(output / 'wix.nupkg', build.WIX)
    with zipfile.ZipFile(payload) as archive:
        names = [PORTABLE, MESSAGE, COMPILER, 'windows-package.json']
        if sorted(archive.namelist()) != sorted(names):
            raise ValueError('Unexpected candidate payload members')
        for name in names:
            archive.extract(name, output / 'payload')
    validate_payload(output / 'payload', facts)
    pack = output / 'project.pack'
    with pack.open('xb') as stream:
        git(HERE, '-c', 'pack.windowMemory=96m', 'pack-objects', '--stdout', '--revs',
            input=(REVISION + '\n').encode(), stdout=stream)
    with tempfile.TemporaryDirectory(dir=output) as temp:
        project = Path(temp) / 'project'
        restore(pack, project)
        # Rerun the exact packaging recipe from the restored checkout on Linux.
        # Only the native Windows build below can reproduce the MSI.
        subprocess.run([sys.executable, '-B', '-c', REPLAY, receipt, output / 'payload'],
                       cwd=project / 'tools/rust-qa/prototype/msi', check=True)
    for driver in ('offline_msi.ps1', 'offline_msi.py'):
        shutil.copyfile(HERE / driver, output / driver)
    hashes = {p.relative_to(output).as_posix(): digest(p) for p in sorted(output.rglob('*')) if p.is_file()}
    manifest = dict(revision=REVISION, expectedOutputs=REFERENCE, files=hashes, originalPayloadSha256=PAYLOAD,
                    compilerInputsSha256=guest_media.UPDATE_INPUTS, packagingRecipeMatched=True)
    path = output / 'inputs.json'
    path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    print(path, digest(path))


def rebuild(work):
    """Run only after the guest bootstrap checked the original read-only inputs."""
    if sys.platform != 'win32' or {p.name for p in work.iterdir()} != {'python'}:
        raise ValueError('Use the native Windows x64 bootstrap and a new work directory')
    tools = work / 'tools'
    with zipfile.ZipFile(HERE / 'tools.zip') as archive:
        archive.extractall(tools)
    system = Path(os.environ['SystemRoot'])
    programs = (tools / 'rust/bin', tools / 'vc/bin/Hostx64/x64', tools / 'sdk/bin/10.0.26100.0/x64',
                tools / 'git/cmd', work / 'python', system / 'System32', system)
    os.environ.update(PATH=os.pathsep.join(map(str, programs)),
                      GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL='NUL', CARGO_NET_OFFLINE='true',
                      WINDOWSSDKDIR=str(tools / 'sdk'), WINDOWSSDKVERSION='10.0.26100.0',
                      VCTOOLSVERSION='14.52.37025', TMP=str(work), TEMP=str(work))
    project = work / 'project'
    restore(HERE / 'project.pack', project)
    result = work / 'rebuilt'
    subprocess.run([sys.executable, '-B', 'tools/rust-qa/prototype/msi/candidate.py', 'x64',
                    REVISION, HERE / 'payload', HERE / 'wix.nupkg', result], cwd=project, check=True)
    for name, expected in REFERENCE.items():
        check(result / name, expected)
    print('Independent offline MSI and build receipt match', REVISION)


if __name__ == '__main__':
    if sys.argv[1:2] == ['--rebuild'] and len(sys.argv) == 3:
        rebuild(Path(sys.argv[2]).resolve(strict=True))
        sys.exit(0)
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('payload', 'receipt', 'tools', 'wix', 'output'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    prepare(*(p.resolve() for p in vars(args).values()))
