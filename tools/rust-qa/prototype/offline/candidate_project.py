"""Prepare and independently check the early private Windows project download."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import tomllib
import zipfile

HERE = Path(__file__).resolve().parent
if __name__ == '__main__':
    sys.path.insert(0, str(HERE))
import public_inputs as inputs
from public_inputs import checked, digest, encoded, input_set, kit, require

PLAN = '168db92d7537aa04508c75c64dfe2247619aa9a99fcf1eb822d32b41c4eef80d'
GUIDE = 'tools/rust-qa/prototype/offline/candidate-project.md'
# SHA-256 of the sorted path → blob SHA-256 map at e2845a6c. Keep the
# historical observer byte-identical and require no ancestor in new trials.
DECLARATIONS = '30d8ae93f8775c7c6ecd9e88c9a2485e790b7ea820bfc4a51528451a2b321fd5'
PINS = (*input_set.LOCKS, 'tools/rust-qa/desktop-consumer/Cargo.lock',
        'tools/rust-qa/combined-profile/Cargo.lock', 'rust/apps/windows-portable-start/Cargo.lock',
        'rust/audit/gui-text-inputs.json', 'tools/rust-qa/realtime/inputs.json',
        'tools/rust-qa/kit-sources.json', inputs.PATCH)
FILES = ('LICENSE', 'README.md', 'REVISION.txt', 'inputs.json', 'project.pack')
PROJECT = 'windows-project-sources'


def head():
    return kit.git('rev-parse', 'HEAD').decode().strip()


def sums(root):
    return ''.join(f'{digest((root / name).read_bytes())}  {name}\n' for name in FILES).encode()


def inspect(root, revision=None, *, repository=None):
    require(not root.is_symlink() and root.is_dir()
            and {p.name for p in root.iterdir()} == {*FILES, 'SHA256SUMS'}
            and all(p.is_file() and not p.is_symlink() for p in root.iterdir()), 'Unexpected project files')
    require((root / 'SHA256SUMS').read_bytes() == sums(root), 'Different project manifest')
    if revision is None:
        revision = head()
    require(re.fullmatch('[a-f0-9]{40}', revision), 'Expected a full project revision')
    require((root / 'REVISION.txt').read_bytes() == (revision + '\n').encode(), 'Different project revision')
    for file, path in [('LICENSE', 'LICENSE'), ('README.md', GUIDE)]:
        expected = subprocess.check_output(['git', 'cat-file', 'blob', revision + ':' + path],
                                           cwd=repository if repository is not None else input_set.ROOT)
        require((root / file).read_bytes() == expected, 'Different ' + file)
    return json.loads(checked((root / 'inputs.json').read_bytes(), PLAN, 'source plan'))


def check_pack(pack, revision, repository):
    subprocess.run(['git', 'init', '-q', '--template=', '--bare', repository], check=True)
    (repository / 'shallow').write_bytes((revision + '\n').encode('ascii'))
    with pack.open('rb') as stream:
        subprocess.run(['git', 'index-pack', '--stdin'], cwd=repository, stdin=stream,
                       stdout=subprocess.DEVNULL, check=True)
    subprocess.run(['git', 'update-ref', 'refs/heads/rewrite/rust', revision], cwd=repository, check=True)
    subprocess.run(['git', 'symbolic-ref', 'HEAD', 'refs/heads/rewrite/rust'], cwd=repository, check=True)
    extra = subprocess.check_output(['git', 'fsck', '--full', '--unreachable'], cwd=repository)
    require(not extra, 'Unexpected additional objects in project pack')


def catalog(revision):
    """Derive the download plan from the authenticated candidate alone."""
    registry, _ = input_set.registry_pins(revision)
    gui = json.loads(input_set.git_blob(revision, 'rust/audit/gui-text-inputs.json'))
    urls = {file: row['url'] for group in ('originals', 'fonts') for file, row in gui[group].items()}
    urls['pr-8828.diff'] = inputs.PATCH
    for lock in input_set.LOCKS:
        for package in tomllib.loads(input_set.git_blob(revision, lock).decode())['package']:
            name = package['name']
            file = f"{name}-{package['version']}.crate"
            if file in registry or name in gui['baseCrates']:
                urls[file] = f'https://static.crates.io/crates/{name}/{file}'
    http = json.loads(input_set.git_blob(revision, 'tools/rust-qa/realtime/inputs.json'))
    hyper, = (row for row in http['packages'] if row['name'] == 'hyper-util')
    archive = 'hyper-util-' + hyper['version'] + '.crate'
    urls[archive] = 'https://static.crates.io/crates/hyper-util/' + archive
    groups = [(inputs.REGISTRY, registry), (input_set.GUI, input_set.gui_pins(revision, gui)),
              (input_set.REALTIME, {archive: hyper['archiveSha256']})]
    return {(directory / file).as_posix(): [urls[file], checksum]
            for directory, files in groups for file, checksum in files.items()}


def prepare(revision, destination):
    require(re.fullmatch('[a-f0-9]{40}', revision) and head() == revision, 'Expected the checked-out commit')
    require(not destination.exists() and not destination.is_symlink(), 'Use a fresh destination')
    declarations = {path: digest(input_set.git_blob(revision, path)) for path in PINS}
    require(digest(encoded(declarations)) == DECLARATIONS, 'Review the source plan for changed declarations')
    plan = checked(encoded(catalog(revision)), PLAN, 'source plan')
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        result = Path(tmp) / 'result'
        result.mkdir()
        (result / 'inputs.json').write_bytes(plan)
        (result / 'REVISION.txt').write_bytes((revision + '\n').encode())
        (result / 'LICENSE').write_bytes(input_set.git_blob(revision, 'LICENSE'))
        (result / 'README.md').write_bytes(input_set.git_blob(revision, GUIDE))
        kit.git_objects(result, revision)
        check_pack(result / 'project.pack', revision, Path(tmp) / 'restored')
        (result / 'SHA256SUMS').write_bytes(sums(result))
        inspect(result)
        result.rename(destination)


def restore(archive, revision, record, destination):
    """Import one original Actions ZIP using an independently authenticated receipt row."""
    require(re.fullmatch('[a-f0-9]{40}', revision), 'Expected a full project revision')
    require(not destination.exists() and not destination.is_symlink(), 'Use a fresh destination')
    require(isinstance(record, dict) and record.get('archive') == archive.name == f'{PROJECT}-{revision}.zip'
            and all(type(record.get(key)) is int and record[key] > 0 for key in ('id', 'run', 'bytes')),
            'Invalid project receipt')
    require(not archive.is_symlink() and archive.is_file(), 'Expected a regular project ZIP')
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        result = Path(tmp) / 'result'
        result.mkdir(mode=0o700)
        with archive.open('rb') as stream:
            require(stream.seek(0, 2) == record['bytes'], 'Different project ZIP size')
            stream.seek(0)
            require(hashlib.file_digest(stream, 'sha256').hexdigest() == record.get('sha256'),
                    'Different project ZIP digest')
            stream.seek(0)
            with zipfile.ZipFile(stream) as source:
                require(sorted(source.namelist()) == sorted((*FILES, 'SHA256SUMS')), 'Unexpected project ZIP entries')
                for item in source.infolist():
                    # Actions may omit the Unix file type. Reject special types and DOS
                    # volume labels, directories, devices and reparse points on all hosts.
                    require(item.orig_filename == item.filename and not item.flag_bits & 1
                            and stat.S_IFMT(item.external_attr >> 16) in (0, stat.S_IFREG)
                            and not item.external_attr & (0x08 | 0x10 | 0x40 | 0x400),
                            'Expected a regular project member')
                    with source.open(item) as incoming, (result / item.filename).open('xb') as out:
                        shutil.copyfileobj(incoming, out)
        repository = Path(tmp) / 'restored'
        check_pack(result / 'project.pack', revision, repository)
        inspect(result, revision, repository=repository)
        result.rename(destination)


def receipt_row(verified):
    """Read the project entry, allowing a recipient to have only that authenticated row."""
    def unique(pairs):
        result = dict(pairs)
        require(len(result) == len(pairs), 'Duplicate receipt key')
        return result

    records = json.loads(verified.read_bytes(), object_pairs_hook=unique)
    require(isinstance(records, dict) and isinstance(records.get(PROJECT), dict), 'Missing project receipt')
    project = records[PROJECT]
    for kind, row in records.items():
        if kind == PROJECT:
            continue
        require(isinstance(row, dict) and row.get('id') != project.get('id'), 'Repeated project artifact ID')
        if kind.startswith(('windows-', 'private-rust-msi-', 'desktop-consumer-windows-')):
            require(row.get('run') == project.get('run'), 'Different Windows workflow run')
    return project


def fetch(root, cache):
    records = inspect(root)
    cache.mkdir(mode=0o700)
    # A shallow recipient has only HEAD. Supply the Git input before the historical reader runs.
    name, = (name for name, (url, _) in records.items() if url == inputs.PATCH)
    patch = checked(input_set.git_blob(head(), inputs.PATCH), records[name][1], name)
    (cache / Path(name).name).write_bytes(patch)
    inputs.fetch(cache, records)


def verify(root, cache):
    records = inspect(root)
    require(not cache.is_symlink() and cache.is_dir(), 'Expected an acquisition directory')
    with tempfile.TemporaryDirectory() as tmp:
        scratch = Path(tmp)
        check_pack(root / 'project.pack', head(), scratch / 'repository')
        changed = inputs.reconstruct(cache, records, scratch, scratch / 'projected.tar')
        print(head(), len(records), len(changed), inputs.fixtures.REDUCED)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest='mode', required=True)
    stage = modes.add_parser('prepare')
    stage.add_argument('revision')
    stage.add_argument('destination', type=Path)
    importer = modes.add_parser('restore', help='Import the early ZIP offline using a verified receipt')
    importer.add_argument('revision')
    importer.add_argument('verified', type=Path)
    importer.add_argument('archive', type=Path)
    importer.add_argument('destination', type=Path)
    for mode in ('fetch', 'verify'):
        reader = modes.add_parser(mode)
        reader.add_argument('project', type=Path)
        reader.add_argument('cache', type=Path)
    args = parser.parse_args()
    if args.mode == 'prepare':
        prepare(args.revision, args.destination)
    elif args.mode == 'restore':
        restore(args.archive, args.revision, receipt_row(args.verified), args.destination)
    elif args.mode == 'fetch':
        fetch(args.project, args.cache)
    else:
        verify(args.project, args.cache)
