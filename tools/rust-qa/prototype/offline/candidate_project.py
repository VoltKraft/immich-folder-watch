"""Prepare and independently check the early private Windows project download."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
if __name__ == '__main__':
    sys.path.insert(0, str(HERE))
import public_inputs as inputs
from public_inputs import checked, digest, encoded, input_set, kit, require

PLAN = '168db92d7537aa04508c75c64dfe2247619aa9a99fcf1eb822d32b41c4eef80d'
GUIDE = 'tools/rust-qa/prototype/offline/candidate-project.md'
PINS = (*input_set.LOCKS, 'tools/rust-qa/desktop-consumer/Cargo.lock',
        'tools/rust-qa/combined-profile/Cargo.lock', 'rust/apps/windows-portable-start/Cargo.lock',
        'rust/audit/gui-text-inputs.json', 'tools/rust-qa/realtime/inputs.json',
        'tools/rust-qa/kit-sources.json', inputs.PATCH)
FILES = ('LICENSE', 'README.md', 'REVISION.txt', 'inputs.json', 'project.pack')


def head():
    return kit.git('rev-parse', 'HEAD').decode().strip()


def sums(root):
    return ''.join(f'{digest((root / name).read_bytes())}  {name}\n' for name in FILES).encode()


def inspect(root, revision=None):
    require(not root.is_symlink() and root.is_dir()
            and {p.name for p in root.iterdir()} == {*FILES, 'SHA256SUMS'}
            and all(p.is_file() and not p.is_symlink() for p in root.iterdir()), 'Unexpected project files')
    require((root / 'SHA256SUMS').read_bytes() == sums(root), 'Different project manifest')
    if revision is None:
        revision = head()
    require(re.fullmatch('[a-f0-9]{40}', revision), 'Expected a full project revision')
    require((root / 'REVISION.txt').read_bytes() == (revision + '\n').encode(), 'Different project revision')
    for file, path in [('LICENSE', 'LICENSE'), ('README.md', GUIDE)]:
        require((root / file).read_bytes() == input_set.git_blob(revision, path), 'Different ' + file)
    return json.loads(checked((root / 'inputs.json').read_bytes(), PLAN, 'source plan'))


def check_pack(pack, revision, repository):
    subprocess.run(['git', 'init', '-q', '--template=', '--bare', repository], check=True)
    (repository / 'shallow').write_text(revision + '\n', encoding='ascii')
    with pack.open('rb') as stream:
        subprocess.run(['git', 'index-pack', '--stdin'], cwd=repository, stdin=stream,
                       stdout=subprocess.DEVNULL, check=True)
    subprocess.run(['git', 'update-ref', 'refs/heads/rewrite/rust', revision], cwd=repository, check=True)
    subprocess.run(['git', 'symbolic-ref', 'HEAD', 'refs/heads/rewrite/rust'], cwd=repository, check=True)
    extra = subprocess.check_output(['git', 'fsck', '--full', '--unreachable'], cwd=repository)
    require(not extra, 'Unexpected additional objects in project pack')


def prepare(revision, destination):
    require(re.fullmatch('[a-f0-9]{40}', revision) and head() == revision, 'Expected the checked-out commit')
    require(not destination.exists() and not destination.is_symlink(), 'Use a fresh destination')
    # Reuse the frozen catalog only while all the selected input declarations still match.
    for path in PINS:
        require(input_set.git_blob(revision, path) == input_set.git_blob(inputs.REVISION, path),
                'Review the source plan for ' + path)
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        result = Path(tmp) / 'result'
        result.mkdir()
        (result / 'inputs.json').write_bytes(encoded(inputs.plan()))
        (result / 'REVISION.txt').write_bytes((revision + '\n').encode())
        (result / 'LICENSE').write_bytes(input_set.git_blob(revision, 'LICENSE'))
        (result / 'README.md').write_bytes(input_set.git_blob(revision, GUIDE))
        kit.git_objects(result, revision)
        check_pack(result / 'project.pack', revision, Path(tmp) / 'restored')
        (result / 'SHA256SUMS').write_bytes(sums(result))
        inspect(result)
        result.rename(destination)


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
    for mode in ('fetch', 'verify'):
        reader = modes.add_parser(mode)
        reader.add_argument('project', type=Path)
        reader.add_argument('cache', type=Path)
    args = parser.parse_args()
    if args.mode == 'prepare':
        prepare(args.revision, args.destination)
    elif args.mode == 'fetch':
        fetch(args.project, args.cache)
    else:
        verify(args.project, args.cache)
