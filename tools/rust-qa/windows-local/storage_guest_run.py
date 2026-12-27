"""Standard-user entry point on the private, read-only Windows storage DVD."""
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import zipfile


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def run():
    if (os.name != 'nt' or platform.node().upper() != 'IFW-QA25'
            or os.environ['USERNAME'].lower() != 'ifw-ui' or os.environ.get('GITHUB_ACTIONS')):
        raise ValueError('Use the private local storage guest.')
    disc = Path(__file__).resolve().parent
    work = Path(r'C:\ifw-ui\storage')
    work.mkdir()
    manifest = disc/'inputs.json'
    if digest(manifest) != sys.argv[1]:
        raise ValueError('Unexpected storage media.')
    inputs = json.loads(manifest.read_bytes())
    for name in ('checkout.zip', 'storage.zip', 'dotnet.zip', 'sdk.zip', 'git.zip', 'runner.py'):
        if digest(disc/name) != inputs['files'][name]:
            raise ValueError('Unexpected storage input ' + name)
    for name in ('checkout', 'git', 'dotnet'):
        with zipfile.ZipFile(disc/(name+'.zip')) as archive:
            archive.extractall(work/name)

    # storage.py restricts the child PATH to the private runtime and System32.
    # Supply the runtime imported by the MSVC Rust examples without installing it.
    crt = Path(sys.executable).with_name('vcruntime140.dll')
    if digest(crt) != inputs['vcRuntime']:
        raise ValueError('Unexpected native runtime in the approved Python ZIP.')
    shutil.copyfile(crt, work/'dotnet/vcruntime140.dll')
    root = work/'checkout'
    os.environ.update(PATH=str(work/'git/cmd') + os.pathsep + os.environ['PATH'],
                      GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL='NUL')
    git = str(work/'git/cmd/git.exe')
    for ref, expected in (('HEAD', inputs['revision']), (inputs['baseline'], inputs['baseline'])):
        if subprocess.check_output([git, 'rev-parse', ref+'^{commit}'], cwd=root, text=True).strip() != expected:
            raise ValueError('Wrong Git commit.')
    subprocess.run([git, 'restore', '--source=HEAD', '--staged', '--worktree', '--', '.'], cwd=root, check=True)
    out = root/'artifacts/rust/workers'
    code = subprocess.run([sys.executable, '-X', 'utf8', '-IB', root/'tools/rust-qa/windows-local/storage.py',
                           disc/'storage.zip', inputs['files']['storage.zip'], out,
                           '--dotnet', work/'dotnet/dotnet.exe', '--worker-sdk', disc/'sdk.zip'], cwd=root).returncode
    with zipfile.ZipFile(work/'storage.zip', 'x', compression=zipfile.ZIP_DEFLATED) as result:
        for path in sorted(out.rglob('*')):
            if path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(out):
                result.write(path, 'storage/'+path.relative_to(out).as_posix())
    return code


if __name__ == '__main__':
    sys.exit(run())
