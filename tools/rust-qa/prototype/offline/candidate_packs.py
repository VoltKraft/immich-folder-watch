"""Check project objects and Linux build hashes inside authenticated candidate downloads."""
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
from zipfile import ZipFile

import candidate_project as project
import kit_fixtures
from candidate_project import require
from candidate_receipt import linux_input_pin


@contextmanager
def archive(directory, record):
    with (directory / record['archive']).open('rb') as stream:
        require(hashlib.file_digest(stream, 'sha256').hexdigest() == record['sha256'], 'Different source ZIP')
        stream.seek(0)
        with ZipFile(stream) as source:
            names = source.namelist()
            require(len(set(names)) == len(names), 'Repeated ZIP entry')
            yield source


def member(source, name):
    with source.open(name) as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def linux(source, pack, arch, directory, records, revision):
    label = 'x64' if arch == 'x86_64' else 'arm64'
    name = f'immich-folder-watch-linux-{label}.tar.gz'
    with source.open('candidate/project.pack') as stream, pack.open('xb') as out:
        shutil.copyfileobj(stream, out)
    with archive(directory, records['rust-portable-' + arch]) as portable:
        tar = member(portable, name)
    with archive(directory, records['rust-flatpak-' + arch]) as flatpak:
        bundle = member(flatpak, 'immich-folder-watch.flatpak')
        raw = flatpak.read('build.json')
        build = json.loads(raw)
        require(build['revision'] == revision and build['portableSha256'] == tar and build['bundleSha256'] == bundle
                and build['experimental'] is (label == 'arm64'), 'Different Flatpak build record')
    expected = {'project.pack': project.digest(pack.read_bytes()),
                'originals.tar': member(source, 'candidate/originals.tar'),
                'native-packages.txt': member(source, 'candidate/native-packages.txt'),
                'portable/' + name: tar, 'flatpak/immich-folder-watch.flatpak': bundle,
                'flatpak/build.json': project.digest(raw)}
    listing = source.read('candidate/SHA256SUMS').decode('ascii').splitlines()
    require(sorted(listing) == sorted(f'{value}  {key}' for key, value in expected.items()),
            'Different Linux inputs or product hashes')
    if label == 'x64':
        with archive(directory, records['desktop-consumer-linux-x64']) as notebook:
            compiler = json.loads(notebook.read('consumer-compiler.json'))
            image = member(notebook, 'job-notebook')
            require(compiler['revision'] == revision and compiler['target'] == 'x86_64-unknown-linux-gnu'
                    and compiler['executableSha256'] == image, 'Different Notebook build record')
            expected['job-notebook'] = image
    return expected


def delivery_paths(records, *, filtered_fixtures=False):
    """Derive both regular cache layouts from the independently pinned early project plan."""
    registry = project.inputs.REGISTRY
    sources = project.input_set.kit_sources
    base = project.input_set.kit_base64
    pins = {k + '.crate': v for k, v in sources.PINS.items()}
    filtered = {k + '.crate': v for k, v in sources.DERIVED.items()}
    pins[base.FILE] = base.ORIGINAL
    filtered[base.FILE] = base.FILTERED
    if filtered_fixtures:
        pins.update(kit_fixtures.ORIGINALS)
        filtered.update(kit_fixtures.REDUCED)
    linux = {name: digest for name, (_, digest) in records.items()}
    for key, original in pins.items():
        name = (registry / key).as_posix()
        require(linux.get(name) == original, 'Different original source plan for ' + key)
        linux[name] = filtered[key]
    windows = {}
    for name, digest in linux.items():
        path = Path(name)
        if path.parent == registry:
            path = project.input_set.REGISTRY / path.name
        windows['inputs/' + path.as_posix()] = digest
    return {k: project.digest(project.encoded(v)) for k, v in [('linux', linux), ('windows', windows)]}


def inputs(stream, pack=None):
    """Match logical filenames across cache roots. Preserve path counts separately."""
    paths, files = {}, {}
    prefix = 'inputs/artifacts/' if pack else 'artifacts/'
    with tarfile.open(fileobj=stream, mode='r|') as kit:
        for item in kit:
            if pack and item.name == 'project.pack':
                require(item.isfile() and not pack.exists(), 'Unexpected Windows project member')
                with kit.extractfile(item) as data, pack.open('xb') as out:
                    shutil.copyfileobj(data, out)
            elif not pack and not item.isdir() and not item.name.startswith(prefix):
                raise ValueError('Unexpected Linux source member')
            elif item.name.startswith(prefix) and not item.isdir():
                require(not {'', '.', '..'}.intersection(item.name.split('/')) and '\\' not in item.name,
                        'Unexpected source path')
                require(item.isfile() and item.name not in paths, 'Repeated or irregular source path')
                name = item.name.rsplit('/', 1)[-1]
                digest = project.digest(kit.extractfile(item).read())
                require(files.setdefault(name, digest) == digest, 'Conflicting source copies of ' + name)
                paths[item.name] = digest
    if pack:
        require(pack.exists(), 'Missing Windows project pack')
    require(files, 'Missing dependency inputs')
    return dict(paths=len(paths), names=len(files), pathsSha256=project.digest(project.encoded(paths)),
                filesSha256=project.digest(project.encoded(files)))


def audit(revision, directory, records):
    """Use only the original records returned by candidate_receipt.verify."""
    tree = project.kit.git('rev-parse', '--verify', revision + '^{tree}').decode().strip()
    report = {}
    inventories = {}
    kinds = ['windows-x64-sources', 'rust-linux-inputs-x86_64', 'rust-linux-inputs-aarch64-experimental']
    pin = None
    if project.PROJECT in records:
        pin = linux_input_pin(revision)
        kinds.append(project.PROJECT)
    for kind in kinds:
        record = records[kind]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            if kind == project.PROJECT:
                project.restore(directory / record['archive'], revision, record, root / 'early')
                hashes = {'project.pack': project.digest((root / 'early/project.pack').read_bytes())}
                if pin in (project.inputs.base.STAGED, kit_fixtures.STAGED):
                    expected = delivery_paths(project.inspect(root / 'early', revision),
                                              filtered_fixtures=pin == kit_fixtures.STAGED)
                    for name, inventory in inventories.items():
                        platform = 'windows' if name == 'windows-x64-sources' else 'linux'
                        require(inventory['pathsSha256'] == expected[platform],
                                'Different regular source archive paths or contents for ' + name)
            else:
                pack = root / 'project.pack'
                with archive(directory, record) as source:
                    if kind == 'windows-x64-sources':
                        with source.open('windows-x64-sources.tar') as stream:
                            inventories[kind] = inputs(stream, pack)
                        hashes = {'project.pack': project.digest(pack.read_bytes())}
                    else:
                        hashes = linux(source, pack, kind.removeprefix('rust-linux-inputs-'),
                                       directory, records, revision)
                        require(pin is None or hashes['originals.tar'] == pin,
                                'Different originals.tar from the Linux workflow for ' + kind)
                        with source.open('candidate/originals.tar') as stream:
                            inventories[kind] = inputs(stream)
                repository = root / 'restored'
                project.check_pack(pack, revision, repository)
                restored = subprocess.check_output(['git', 'rev-parse', 'HEAD^{tree}'], cwd=repository)
                require(restored.decode().strip() == tree, 'Different restored project tree')
            report[kind] = dict(id=record['id'], run=record['run'], sha256=hashes)
    require(len({item['filesSha256'] for item in inventories.values()}) == 1,
            'Different dependency inputs across systems')
    require(len({row['pathsSha256'] for kind, row in inventories.items() if kind.startswith('rust-')}) == 1,
            'Different Linux input paths')
    return dict(revision=revision, tree=tree, sources=report, dependencies=inventories)
