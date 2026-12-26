"""Recreate verified.json offline from two authenticated Actions listings and the original ZIPs."""
import argparse
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[4]
REPOSITORY = 1152889808  # VoltKraft/immich-folder-watch


SUPPORT = {'windows-support-x64', 'windows-support-arm64'}
PROJECT = 'windows-project-sources'
WINDOWS = {PROJECT, 'windows-x64-sources', 'desktop-consumer-windows-x64',
           'private-rust-msi-x64', 'private-rust-msi-arm64-experimental'} | {
    f'windows-{kind}-{arch}' for kind in ('support', 'compiler', 'payload', 'linked') for arch in ('x64', 'arm64')}
LINUX = {'desktop-consumer-linux-x64', 'rust-immich-linux-x64', 'rust-gnome-flatpak', 'rust-gnome-portable'} | {
    f'rust-{kind}-{arch}' for kind in ('linux-inputs', 'portable', 'flatpak')
    for arch in ('x86_64', 'aarch64-experimental')}


def interval(entry):
    values = []
    for key in ('created_at', 'expires_at'):
        value = entry.get(key)
        if not isinstance(value, str) or not re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?Z', value):
            raise ValueError('Missing or invalid Actions timestamp')
        values.append(datetime.fromisoformat(value))
    if values[0] >= values[1]:
        raise ValueError('Empty artifact interval')
    return values


def check_windows(entries, revision):
    times = {row['name'].removesuffix('-' + revision): interval(row) for row in entries}
    if set(times) != WINDOWS:
        raise ValueError('Expected the project and all Windows artifacts')
    start, end = times.pop(PROJECT)
    if any(created < start or expires >= end for created, expires in times.values()):
        raise ValueError('Windows program outside the project retention window')


def check_linux(entries, revision):
    times = {row['name'].removesuffix('-' + revision): interval(row) for row in entries}
    if set(times) != LINUX:
        raise ValueError('Expected all Linux artifacts')
    for arch in ('x86_64', 'aarch64-experimental'):
        start, end = times['rust-linux-inputs-' + arch]
        programs = ['rust-portable-' + arch, 'rust-flatpak-' + arch]
        if arch == 'x86_64':
            programs.append('desktop-consumer-linux-x64')
        for name in programs:
            created, expires = times[name]
            if created < start or expires >= end:
                raise ValueError(name + ' outside its Linux input retention window')


def workflow(revision, *, linux=False):
    if not re.fullmatch('[a-f0-9]{40}', revision):
        raise ValueError('Use the full candidate commit')
    platform = 'linux' if linux else 'windows'
    try:
        return subprocess.check_output(
            ['git', '--no-replace-objects', 'cat-file', 'blob',
             f'{revision}:.github/workflows/rust-candidate-{platform}.yaml'], cwd=ROOT, stderr=subprocess.PIPE,
            env=dict(os.environ, GIT_ALLOW_PROTOCOL='', GIT_NO_LAZY_FETCH='1'))
    except subprocess.CalledProcessError as error:
        raise ValueError('Verify the candidate in a checkout containing its original workflow') from error


def linux_input_pin(revision):
    """Both target jobs use the same reviewed TAR. Require review if the guard changes shape."""
    pins = re.findall(rb'^ *if kit\.digest\(out / "originals\.tar"\) != "([0-9a-f]{64})": *$',
                      workflow(revision, linux=True), re.MULTILINE)
    if len(pins) != 1:
        raise ValueError('Expected exactly one reviewed originals.tar check in the Linux workflow')
    return pins[0].decode('ascii')


def expected_names(revision):
    # The independent project history determines the layout, never the number of supplied ZIPs.
    definition = workflow(revision)
    names = WINDOWS | LINUX
    if b'name: windows-project-sources-' in definition:
        return names
    names.remove(PROJECT)
    if b'name: windows-support-' not in definition:
        names -= SUPPORT
    return names


def complete(records, revision):
    expected = expected_names(revision)
    return len(records) == len(expected) and set(records) == expected


def verify(revision, manifest, directory, listings, *, require_unexpired=False, manifest_sha256=None):
    names = expected_names(revision)
    raw = manifest.read_bytes()
    if manifest_sha256 is not None and hashlib.sha256(raw).hexdigest() != manifest_sha256:
        raise ValueError('Different external manifest SHA-256')
    expected = raw.decode('ascii').splitlines()
    if len(expected) != len(names) or len(listings) != 2:
        raise ValueError('Expected the complete four-target candidate')
    records = {}
    seen = set()
    runs = set()
    families = set()
    for listing in listings:
        entries = listing['artifacts']
        if (type(listing['total_count']) is not int or listing['total_count'] != len(entries)
                or len(entries) not in (10, 12, 13)):
            raise ValueError('Incomplete candidate workflow listing')
        run = entries[0]['workflow_run']['id']
        if type(run) is not int or run <= 0 or run in runs:
            raise ValueError('Expected two distinct Actions runs')
        runs.add(run)
        platforms = set()
        for entry in entries:
            if require_unexpired and entry.get('expired') is not False:
                raise ValueError('Listing not confirmed unexpired')
            workflow = entry['workflow_run']
            name = entry['name']
            index = entry['id']
            if (workflow['head_sha'] != revision or workflow['head_branch'] != 'rewrite/rust'
                    or workflow['repository_id'] != REPOSITORY or workflow['head_repository_id'] != REPOSITORY
                    or type(workflow['id']) is not int or workflow['id'] != run
                    or type(index) is not int or index <= 0 or index in seen
                    or not re.fullmatch('[a-z0-9_-]+-' + revision, name)):
                raise ValueError('Different source or repeated Actions artifact')
            seen.add(index)
            kind = name.removesuffix('-' + revision)
            linux = kind.startswith('rust-') or kind == 'desktop-consumer-linux-x64'
            platforms.add('linux' if linux else 'windows')
            archive = name + '.zip'
            with (directory / archive).open('rb') as stream:
                size = stream.seek(0, 2)
                stream.seek(0)
                digest = hashlib.file_digest(stream, 'sha256').hexdigest()
            if (kind in records or type(entry['size_in_bytes']) is not int or size != entry['size_in_bytes']
                    or entry['digest'] != 'sha256:' + digest or digest + '  ' + archive not in expected):
                raise ValueError('Unexpected archive, byte count or digest for ' + archive)
            records[kind] = dict(id=index, run=run, archive=archive, sha256=digest, bytes=size)
        if len(platforms) != 1 or platforms & families:
            raise ValueError('Linux and Windows archives must come from separate runs')
        count = len(expected) - 10 if platforms == {'windows'} else 10
        if len(entries) != count:
            raise ValueError('Unexpected number of platform artifacts')
        if PROJECT in names:
            if platforms == {'windows'}:
                check_windows(entries, revision)
            else:
                check_linux(entries, revision)
        families.update(platforms)
    if set(records) != names:
        raise ValueError('Different artifact names for this workflow revision')
    return {key: records[key] for key in sorted(records)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('archives', type=Path)
    parser.add_argument('listings', nargs=2, type=Path)
    parser.add_argument('--manifest', type=Path, help='First private import only, before a repository manifest exists')
    parser.add_argument('--manifest-sha256', help='Independently authenticated SHA-256 of the external manifest')
    parser.add_argument('--project-report', type=Path, help='Also verify embedded project packs for historical runs')
    parser.add_argument('--notebook-report', type=Path, help='Also verify historical standalone Notebook ZIPs')
    parser.add_argument('--require-unexpired', action='store_true',
                        help='Require expired=false in both fresh listings. This cannot prove access.')
    args = parser.parse_args()
    manifest = ROOT / 'docs/rust' / f'candidate-{args.revision[:8]}.sha256'
    if (args.manifest is None) != (args.manifest_sha256 is None):
        raise ValueError('Supply --manifest and --manifest-sha256 together')
    if args.manifest is not None:
        if manifest.exists():
            raise ValueError('Use the existing repository manifest without external manifest options')
        manifest = args.manifest
    records = verify(args.revision, manifest, args.archives, [json.loads(p.read_bytes()) for p in args.listings],
                     require_unexpired=args.require_unexpired, manifest_sha256=args.manifest_sha256)
    definition = workflow(args.revision)
    llvm = b'offline/windows/notebook_build.py ' in definition
    modern = llvm or b'notebook_sources.py windows' in definition
    if modern or args.notebook_report:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import notebook_receipt
        notebooks = notebook_receipt.check(args.archives, records, args.revision, modern, llvm=llvm,
                                           windows_notices=b'--windows-cache ' in definition)
    if PROJECT in records or args.project_report:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import candidate_packs
        report = candidate_packs.audit(args.revision, args.archives, records)
        if b'candidate_linux_source.py stage' in workflow(args.revision, linux=True):
            import candidate_linux_source
            report['linuxDirections'] = candidate_linux_source.check(args.archives, records, args.revision)
        if modern or args.notebook_report:
            linux = report['sources']['rust-linux-inputs-x86_64']
            if (notebooks['linux']['run'] != linux['run']
                    or notebooks['linux']['executableSha256'] != linux['sha256']['job-notebook']):
                raise ValueError('Different Linux Notebook download')
            linux['sha256']['consumer-compiler.json'] = notebooks['linux']['compilerSha256']
        rust_msi = b'prototype/msi/linux.py ' in definition
        wix_msi = b'candidate_msi_source.py stage' in definition
        if rust_msi and wix_msi:
            raise ValueError('Conflicting Windows installer recipes')
        if rust_msi or wix_msi:
            if rust_msi:
                import candidate_rust_msi as installers
            else:
                import candidate_msi_source as installers
            report['installers'] = installers.check(args.archives, records, args.revision)
            for arch, entry in report['installers'].items():
                entry['payloadSha256'] = records['windows-payload-' + arch]['sha256']
        if b'candidate_binaries.py applications' in definition:
            import candidate_binaries
            report['windowsBinaries'] = candidate_binaries.check(args.archives, records, args.revision)
            if b'artifacts/compiled/third-party-notices.zip' in definition:
                report['windowsKit'] = candidate_binaries.check_kit(args.archives, records, args.revision)
                import candidate_windows_kit
                report['windowsKitContents'] = candidate_windows_kit.check(args.archives, records, report)
        if args.project_report:
            with args.project_report.open('x', encoding='utf-8', newline='\n') as stream:
                print(json.dumps(report, indent=2, sort_keys=True), file=stream)
    if args.notebook_report:
        with args.notebook_report.open('x', encoding='utf-8', newline='\n') as stream:
            print(json.dumps(notebooks, indent=2, sort_keys=True), file=stream)
    print(json.dumps(records, indent=2))


if __name__ == '__main__':
    main()
