"""Match the fourteen logged Linux replays to retained candidate sources and packages."""
import argparse
import csv
from io import BytesIO, StringIO
import json
import os
from pathlib import Path
import runpy
import subprocess
import tarfile
import tempfile
import tomllib
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
donors = runpy.run_path(str(HERE / 'candidate_donors.py'))
audit = runpy.run_path(str(HERE.parent / 'flatpak/verify_inventory.py'))
sha, require = audit['sha'], audit['require']
REPLAYS = 'ff51474aaf55147d7af1cac8d783abba5aad3c8c2ce692acd949cf537803d9b3'
SOURCE = 'rust-linux-inputs-x86_64'
TAR = 'portable/immich-folder-watch-linux-x64.tar.gz'
BUNDLE = 'flatpak/immich-folder-watch.flatpak'
BUILD = 'flatpak/build.json'
TRACKED = ('project.pack', 'originals.tar', 'native-packages.txt')
BLANKS = ('visibility_record delivery_record terms_record notice_record source_record '
          'recipient_trial_record remedy_record').split()


def checked(path, expected):
    data = path.read_bytes()
    require(sha(data) == expected, 'Changed input ' + path.name)
    return data


def check_cache(raw, pins):
    """Allow the same locked crate in two historical caches only when the bytes agree."""
    old = 'artifacts/rust/cargo-home/registry/cache/ifw-originals/'
    canonical = 'artifacts/rust/assessment-cache/registry/cache/reviewed/'
    seen = set()
    found = {}
    with tarfile.open(fileobj=BytesIO(raw), mode='r:') as archive:
        for member in archive:
            if member.isdir() and member.name == 'artifacts/rust/gui-source-inputs':
                continue
            name = member.name
            require(member.isfile() and name not in seen, 'Duplicate or non-file cache entry')
            seen.add(name)
            key = canonical + name[len(old):] if name.startswith(old) else name
            digest = sha(archive.extractfile(member).read())
            require(pins.get(key) == digest, 'Unexpected original input ' + name)
            found[key] = digest
    require(found == pins, 'Missing source input')
    return len(seen)


def check_pack(pack, revision):
    """Read the archived pack in an empty bare repository with no alternates or parent history."""
    tree = donors['git']('rev-parse', revision + '^{tree}').strip()
    objects = set(donors['git']('ls-tree', '-r', '-t', '--format=%(objectname)', revision).splitlines())
    objects.update((tree, revision.encode()))
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(PATH=os.environ['PATH'], HOME=tmp, GIT_CONFIG_NOSYSTEM='1', GIT_ALLOW_PROTOCOL='')

        def git(*args, data=None):
            return subprocess.check_output(['git', '--no-lazy-fetch', '--no-replace-objects', *args],
                                           cwd=tmp, env=env, input=data)

        git('init', '--quiet', '--template=', '--bare')
        Path(tmp, 'shallow').write_text(revision + '\n', encoding='ascii')
        git('index-pack', '--stdin', data=pack)
        git('update-ref', 'HEAD', revision)
        git('fsck', '--strict', '--no-reflogs')
        actual = git('cat-file', '--batch-all-objects', '--batch-check=%(objectname)').splitlines()
        require(len(actual) == len(objects) and set(actual) == objects and
                git('rev-parse', 'HEAD^{tree}').strip() == tree, 'Unexpected Git source set')
    return tree.decode()


def product_run(runs, row):
    # The workflow checkout and the product differ for twelve of the fourteen uploads.
    run, = (r for r in runs if r['workflow'] == 'linux' and r['id'] == row['source_run'])
    item, = (a for a in run['artifacts'] if a['name'] == SOURCE)
    require(run['revision'] == row['revision'] and item['id'] == row['source_id']
            and item['digest'] == 'sha256:' + row['source_sha256'], 'Wrong source listing')
    return run


def local_packages(revision):
    """Locate the eleven local packages in each verified historical tree."""
    def package(path):
        data = donors['git']('cat-file', 'blob', revision + ':' + path + '/Cargo.toml')
        return tomllib.loads(data.decode())

    workspace = package('rust')['workspace']['package']
    crates = donors['git']('ls-tree', '-d', '--name-only', revision, 'rust/crates/').decode().splitlines()
    names = set()
    for path in [*crates, 'rust/apps/immich-folder-watch', 'rust/desktop', 'rust/desktop-tray', 'tools/rust-qa/yaml']:
        entry = package(path)['package']
        version = entry['version']
        if version == {'workspace': True}:
            version = workspace['version']
        names.add(entry['name'] + ' v' + version)
    return names


def check_packages(packages, pins, local):
    """Require the crate name and version as well as the SHA-256 in the source inventory."""
    sources = {(Path(path).name, value) for path, value in pins.items()}
    external = 0
    for label, info in packages.items():
        if info.get('archiveSha256'):
            name, version = label.rsplit(' v', 1)
            require((f'{name}-{version}.crate', info['archiveSha256']) in sources,
                    'Different source archive for ' + label)
            external += 1
        else:
            require(label in local, 'Unknown local package ' + label)
    return external


def compare(run, inputs, products):
    def archive(name, directory):
        item, = (a for a in run['artifacts'] if a['name'] == name)
        raw = checked(directory / (item['id'] + '.zip'), item['digest'].removeprefix('sha256:'))
        require(len(raw) == item['bytes'], 'Wrong ZIP size')
        return item['id'], raw

    revision = run['revision']
    source_id, data = archive(SOURCE, inputs)
    with ZipFile(BytesIO(data)) as kit:
        require(len(set(kit.namelist())) == len(kit.namelist()) == 20 and kit.testzip() is None,
                'Unexpected source ZIP contents')
        originals = {name: kit.read('candidate/' + name) for name in TRACKED}
        sums = kit.read('candidate/SHA256SUMS')
    portable_id, portable = archive('rust-portable-x86_64', products)
    flatpak_id, flatpak = archive('rust-flatpak-x86_64', products)
    tar = audit['members'](portable)[Path(TAR).name]
    files = audit['members'](flatpak)
    receipt, bundle = files['build.json'], files[Path(BUNDLE).name]
    outputs = {TAR: tar, BUILD: receipt, BUNDLE: bundle}
    expected = ''.join(f'{sha(raw)}  {name}\n' for name, raw in (originals | outputs).items())
    require(sums == expected.encode(), 'Source and product checksums differ')
    tree = check_pack(originals['project.pack'], revision)
    _, pins = donors['pins'](revision)
    count = check_cache(originals['originals.tar'], pins)
    result = audit['verify_payload'](revision, tar, receipt, bundle, reject_critical=True)
    notes = audit['unpack_portable'](tar)[audit['NOTICE']]
    manifest = json.loads(audit['members'](notes)['manifest.json'])
    archives = check_packages(manifest['packages'], pins, local_packages(revision))
    return dict(source_id=source_id, portable_id=portable_id, flatpak_id=flatpak_id, tree=tree,
                cache_files=count, inputs=len(pins), archive_references=archives,
                receipt_sha256=sha(receipt), notices_sha256=sha(notes), spdx_sha256=result['notices']['spdxSha256'],
                original_notices=result['notices']['originalNotices']), outputs


def verify_report(row, raw, outputs):
    require(sha(raw) == row['report_sha256'], 'Changed replay report')
    files = audit['members'](raw)
    require(files == {'SHA256SUMS': ''.join(f'{sha(v)}  {k}\n' for k, v in outputs.items()).encode(),
                      BUILD: outputs[BUILD]} and row['portable_sha256'] == sha(outputs[TAR])
            and row['bundle_sha256'] == sha(outputs[BUNDLE]), 'Different replay outputs')


def worksheet(inventory, replays, reports, inputs, products):
    runs = json.loads(checked(inventory, donors['SNAPSHOT']))['runs']
    rows = list(csv.DictReader(StringIO(checked(replays, REPLAYS).decode()), delimiter='\t'))
    for revision in sorted({r['revision'] for r in rows}):
        group = [r for r in rows if r['revision'] == revision]
        run = product_run(runs, group[0])
        extra, outputs = compare(run, inputs, products)
        for row in group:
            require(product_run(runs, row) == run, 'Different candidate run')
            verify_report(row, (reports / (row['report_id'] + '.zip')).read_bytes(), outputs)
            row.update(extra)
    result = StringIO()
    writer = csv.DictWriter(result, list(rows[0]) + BLANKS, delimiter='\t', lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    return result.getvalue().encode()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('inventory', 'replays', 'reports', 'inputs', 'products', 'output'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    data = worksheet(args.inventory, args.replays, args.reports, args.inputs, args.products)
    with args.output.open('xb') as stream:
        stream.write(data)
    print(sha(data), len(data.splitlines()) - 1)
