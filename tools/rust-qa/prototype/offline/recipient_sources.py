"""Stage filtered e2845a6c source inputs privately. No distribution or product execution."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import tarfile
import tempfile
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
windows = runpy.run_path(str(HERE / 'windows/filtered_sources.py'))
linux = windows['trial']
require = linux['require']
REVISION = 'e2845a6cfe4b4f342c2170cfa41317ab2933a243'
TRANSFER = '30439a05c06c14941f9eb3b329af3eb25344e02a55a3e286b74d4d3b589c3983'
PACK = 'c9362f7900073ea3c9831a36e040575d1704c58735600c3a1982d3ae09d594ca'
CLI = 'e52099d7133a925ddc0265bb5a6331b2c5f8a57d08f1f7ae63d5373fb36fa4da'
MANIFEST = '1013c387e6cf3ac2d9b33e4a43fdbe02770bfea659062d1b3f28514e717a5037'
EXPECTED = {
    'LICENSE': '8486a10c4393cee1c25392769ddd3b2d6c242d6ec7928e1414efff7dfb2f07ef',
    'project.pack': PACK,
    'base64-recipient.patch': windows['PATCH'],
    'projected.tar': linux['STAGED'],
    'filtered.tar': windows['OUT'],
    'native-x86_64.txt': '1b3e9c8e521f95bd4265dd1f93029e635aa5407b666a7e33333c7ca7b713cd41',
    'native-aarch64-experimental.txt': 'a837c51d6fe00bd490331b0b133c3795e71baebb0a34cf4615f312dc77e81e1b',
    'recipient_msi.py': '387916b2ef0f3353af63afe6c4e01b3bea7955cb122d045477e05376da5c3d40',
    'cli.zip': CLI,
}


def digest(stream):
    return hashlib.file_digest(stream, 'sha256').hexdigest()


def check(path, expected):
    require(not path.is_symlink() and path.is_file(), f'Expected regular {path.name}')
    with path.open('rb') as stream:
        require(digest(stream) == expected, f'Changed {path.name}')


def copy_member(archive, name, path):
    with archive.open(name) as src, path.open('xb') as dst:
        shutil.copyfileobj(src, dst)


def stage_linux(qa, tmp, result):
    inputs = {'candidate/project.pack': PACK, 'candidate/originals.tar': linux['ORIGINALS'],
              'combined-profile/runs/candidate/inventory.json': linux['INVENTORY']}
    for arch in ('x86_64', 'aarch64-experimental'):
        with qa.open(f'archives/rust-linux-inputs-{arch}-{REVISION}.zip') as inner, ZipFile(inner) as kit:
            for name, expected in inputs.items():
                with kit.open(name) as src:
                    require(digest(src) == expected, f'Different {arch} input {name}')
                if arch == 'x86_64':
                    copy_member(kit, name, tmp / Path(name).name)
            copy_member(kit, 'candidate/native-packages.txt', result / f'native-{arch}.txt')
    (tmp / 'project.pack').rename(result / 'project.pack')
    return linux['stage'](tmp / 'originals.tar', tmp / 'inventory.json', result / 'projected.tar')


def stage_windows(qa, tmp, result):
    with qa.open(f'archives/windows-x64-sources-{REVISION}.zip') as inner, ZipFile(inner) as kit:
        copy_member(kit, 'windows-x64-sources.tar', tmp / 'original.tar')
    report = windows['stage'](tmp / 'original.tar', result / 'filtered.tar')
    with tarfile.open(result / 'filtered.tar', 'r:') as kit:
        for name, expected in [('project.pack', PACK), ('base64-recipient.patch', windows['PATCH']),
                               ('inputs/' + windows['CRATE'], linux['CRATE'])]:
            with kit.extractfile(name) as src:
                require(digest(src) == expected, f'Different Windows input {name}')
    return report


def finish_private(result, destination, reports):
    """Only materialize the reviewed files. A manifest is written last as the completion marker."""
    require({p.name for p in result.iterdir()} == set(EXPECTED), 'Unreviewed source layout')
    for name, expected in EXPECTED.items():
        check(result / name, expected)
    record = dict(revision=REVISION, transferSha256=TRANSFER, inputs=EXPECTED, projections=reports,
                  distributionApproved=False, independentRecipient=False, nativeMsiRebuilt=False)
    data = (json.dumps(record, indent=2, sort_keys=True) + '\n').encode()
    (result / 'sources.json').write_bytes(data)
    files = EXPECTED | {'sources.json': hashlib.sha256(data).hexdigest()}
    manifest = ''.join(f'{value}  {name}\n' for name, value in sorted(files.items())).encode()
    require(hashlib.sha256(manifest).hexdigest() == MANIFEST, "Unexpected source manifest")
    destination.mkdir(mode=0o700, exist_ok=False)
    for name, value in files.items():
        (result / name).rename(destination / name)
        check(destination / name, value)
    with (destination / 'SHA256SUMS').open('xb') as out:
        out.write(manifest)
    return hashlib.sha256(manifest).hexdigest()


def stage(transfer, cli, destination):
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    check(cli, CLI)
    with tempfile.TemporaryDirectory(dir=destination.parent) as work:
        tmp = Path(work)
        result = tmp / 'filtered'
        result.mkdir()
        with transfer.open('rb') as stream:
            require(digest(stream) == TRANSFER, 'Unexpected QA transfer')
            stream.seek(0)
            with ZipFile(stream) as qa:
                reports = dict(linux=stage_linux(qa, tmp, result), windows=stage_windows(qa, tmp, result))
        for path in (HERE.parents[3] / 'LICENSE', HERE / 'base64-recipient.patch',
                     HERE.parent / 'msi/recipient_msi.py', cli):
            shutil.copyfile(path, result / ('cli.zip' if path == cli else path.name))
        return finish_private(result, destination, reports)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('transfer', type=Path, help='verified e2845a6c QA transfer ZIP')
    parser.add_argument('cli', type=Path, help='verified WiX direct compiler source selection')
    parser.add_argument('destination', type=Path, help='new private directory with 3 GiB free')
    args = parser.parse_args()
    print(stage(**vars(args)), ' SHA256SUMS')
