"""Reconcile both private Rust MSI downloads with the product and its portable inputs."""
from contextlib import contextmanager
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import uuid

import candidate_binaries as binaries
from candidate_msi_source import LABELS, PROJECT, build_number, digest, git, members, require
from candidate_packs import archive, member


@contextmanager
def observer():
    # Import the local reader only. No downloaded implementation or writer runs here.
    saved = sys.path[:]
    directory = Path(__file__).resolve().parents[1] / 'msi'
    try:
        sys.path.insert(0, str(directory))
        import linux as driver
        require(Path(driver.__file__).resolve() == directory / 'linux.py', 'Different MSI observer')
        yield driver
    finally:
        sys.path[:] = saved


def identity(candidate, revision, arch, count):
    # The observer may be newer than the product. Use the product's full history.
    family = candidate.FAMILIES[arch]
    code = uuid.uuid5(family, 'product ' + revision)
    return dict(revision=revision, architecture=arch, experimental=arch == 'arm64',
                target=candidate.TARGETS[arch], version=f'0.2.{count}',
                upgradeCode=str(family), productCode='{' + str(code).upper() + '}')


def stage(package, names, root):
    members(package, names)
    for name in sorted(names):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with package.open(name) as original, path.open('xb') as copy:
            shutil.copyfileobj(original, copy)


def inspect(driver, product, source, license_text, linked, final, payload):
    arch, revision = product['architecture'], product['revision']
    names = {*driver.MEMBERS, 'SHA256SUMS'}
    for package in (linked, final):
        members(package, names)
    hashes = {name: member(final, name) for name in names}
    require(all(member(linked, name) == value for name, value in hashes.items()),
            'Different linked and final Rust MSI files')
    require(final.read('LICENSE') == license_text, 'Different early project license')
    with TemporaryDirectory() as work:
        inputs, output = Path(work) / 'payload', Path(work) / 'linked'
        stage(payload, binaries.payload_files(arch) | set(binaries.ATTACHED), inputs)
        stage(final, names, output)
        # Recompute the package code, read both embedded streams, compare every installed
        # file and regenerate the companion, build record, directions and checksums.
        facts = driver.verify_product(product, inputs, None, output, source)
    for path, checksum in facts['writerSources'].items():
        require(digest(git('cat-file', 'blob', revision + ':' + path)) == checksum,
                'Different committed Rust MSI source ' + path)
    return dict(revision=revision, sourceId=source['id'], msiSha256=hashes['prototype.msi'],
                container=facts['readback'], buildSha256=hashes['build.json'],
                companionSha256=hashes['companion.zip'], portableSha256=facts['archiveSha256'],
                version=facts['version'], directionsSha256=hashes['SOURCE.txt'],
                licenseSha256=hashes['LICENSE'])


def check(directory, records, revision):
    count = build_number(revision)
    source = records[PROJECT]
    with archive(directory, source) as project:
        license_text = project.read('LICENSE')
    result = {}
    with observer() as driver:
        for arch, label in LABELS.items():
            product = identity(driver.candidate, revision, arch, count)
            linked = records['windows-linked-' + arch]
            final = records['private-rust-msi-' + label]
            payload = records['windows-payload-' + arch]
            require(linked['run'] == final['run'] == payload['run'] == source['run'],
                    'Different Rust MSI workflow run')
            with archive(directory, linked) as first, archive(directory, final) as last, \
                    archive(directory, payload) as inputs:
                result[arch] = inspect(driver, product, source, license_text, first, last, inputs)
    return result
