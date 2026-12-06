"""Stage whole portable archives and the pinned Microsoft installer for the clean-guest trial."""
import hashlib
import json
from pathlib import Path
import shutil
import zipfile


OLD_REVISION = '232be0d66636c77c5d8ce756a8c21a63bbc0bd8b'
OLD_ZIP = 'c938d7a057c181399c029331218758768685f7d3cb42443260909367a35d2c42'
REDIST = '9c02c9ed120f671b900e6b9471d890e3b2414117a7e53f4ae2e855466fa2b7c9'
START = 'Start-Immich-Folder-Watch.exe'
PAIR = ('immich-folder-watch.exe', 'immich-folder-watch-worker.exe')


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def stage_seed(seed, redist):
    if sha(redist) != REDIST:
        raise ValueError('Expected the verified Microsoft x64 v14 Redistributable.')
    shutil.copyfile(redist, seed/'VC_redist.x64.exe')
    shutil.copyfile(Path(__file__).with_name('install_vc_runtime.ps1'), seed/'install_vc_runtime.ps1')


def unpack(package, receipt, dest, files, *, launcher):
    members = {'README.md', 'LICENSE', 'REVISION.txt', 'third-party-notices.zip', *PAIR,
               'immich-folder-watch-compiler.json', 'immich-folder-watch-worker-compiler.json'}
    if launcher:
        members.update((START, Path(START).stem + '-compiler.json'))
    prefix = 'immich-folder-watch-windows-x64/'
    if set(receipt['entries']) != members:
        raise ValueError('Unexpected portable Windows package contents.')
    dest.mkdir(exist_ok=True)
    with zipfile.ZipFile(package) as archive:
        names = {prefix + name for name in members | {'SHA256SUMS'}}
        if set(archive.namelist()) != names or len(archive.namelist()) != len(names):
            raise ValueError('Unexpected portable Windows archive entries.')
        sums = archive.read(prefix+'SHA256SUMS').decode('ascii').splitlines()
        if {name: digest for digest,name in (s.split('  ', 1) for s in sums)} != receipt['entries']:
            raise ValueError('Portable Windows archive checksum list differs from the package receipt.')
        for name in sorted(members | {'SHA256SUMS'}):
            path = dest/name
            with archive.open(prefix+name) as source, path.open('wb') as out:
                shutil.copyfileobj(source, out)
            digest = sha(path)
            if name in members and digest != receipt['entries'][name]:
                raise ValueError(f'Portable archive digest differs for {name}.')
            files[dest.name + '/' + name] = digest


def stage_packages(job, control, package, receipt, files):
    previous, receipt_file, _ = control
    old = json.loads(receipt_file.read_bytes())
    if (old['revision'] != OLD_REVISION or not sha(previous) == old['packageSha256'] == old['repeatSha256'] == OLD_ZIP
            or receipt['revision'] == OLD_REVISION):
        raise ValueError('Expected the archived 232be0d runtime control and a newer candidate.')
    unpack(previous, old, job/'runtime-control', files, launcher=False)
    unpack(package, receipt, job/'app', files, launcher=True)
    return dict(controlRevision=OLD_REVISION, controlPackageSha256=OLD_ZIP,
                controlExecutables={n: old['entries'][n] for n in PAIR},
                launcherSha256=receipt['entries'][START], redistributableSha256=REDIST)
