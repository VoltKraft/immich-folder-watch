"""Reconstruct the regular private Linux originals.tar from the early project and public inputs."""
import argparse
import os
from pathlib import Path
import sys
import tempfile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import candidate_project as project
import candidate_receipt
import kit_base64
import kit_fixtures
from candidate_project import require


def populate(records, cache, root, *, filtered_base64, filtered_fixtures=False):
    """Apply exactly the projections for the authenticated workflow generation."""
    require(not filtered_fixtures or filtered_base64, 'Unexpected Linux source generation')
    sources = project.input_set.kit_sources
    changed = set()
    for member, (_, pin) in records.items():
        name = Path(member).name
        path = cache / name
        require(not path.is_symlink() and path.is_file(), 'Missing regular input ' + name)
        data = project.checked(path.read_bytes(), pin, name)
        crate = name.removesuffix('.crate')
        if filtered_base64 and name == kit_base64.FILE:
            data = kit_base64.archive(path, pin)
            changed.add(crate)
        elif filtered_fixtures and name in kit_fixtures.ORIGINALS:
            require(pin == kit_fixtures.ORIGINALS[name], 'Different fixture crate source plan for ' + name)
            data = kit_fixtures.archive(name, data)
            changed.add(crate)
        elif crate in sources.PINS:
            data = sources.archive(crate, data)
            changed.add(crate)
        target = root / member
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('xb') as stream:
            stream.write(data)
    expected = set(sources.PINS)
    if filtered_base64:
        expected.add(kit_base64.NAME)
    if filtered_fixtures:
        expected.update(name.removesuffix('.crate') for name in kit_fixtures.ORIGINALS)
    require(changed == expected, 'Missing Linux source transformations')


def reconstruct(revision, early, cache, output):
    require(not cache.is_symlink() and cache.is_dir(), 'Use a private input directory')
    require(not output.exists() and not output.is_symlink(), 'Use a fresh output file')
    expected = candidate_receipt.linux_input_pin(revision)
    records = project.inspect(early, revision)
    # inspect binds the catalog bytes to PLAN, including the complete list of member paths.
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        work = Path(tmp)
        project.check_pack(early / 'project.pack', revision, work / 'repo')
        root = work / 'tree'
        fixtures = expected == kit_fixtures.STAGED
        populate(records, cache, root, filtered_base64=fixtures or expected == project.inputs.base.STAGED,
                 filtered_fixtures=fixtures)
        tar = work / 'originals.tar'
        project.kit.archive(root, tar)
        require(project.kit.digest(tar) == expected, 'Different regular Linux source archive')
        os.link(tar, output)
    return expected


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    for argument in ('early', 'downloads', 'output'):
        parser.add_argument(argument, type=Path)
    args = parser.parse_args()
    print(reconstruct(args.revision, args.early, args.downloads, args.output), ' ', args.output, sep='')
