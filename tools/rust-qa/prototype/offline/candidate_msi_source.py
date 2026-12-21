"""Keep exact project directions and the license beside each private Windows installer."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from candidate_receipt import PROJECT

ROOT = Path(__file__).resolve().parents[4]
LABELS = {'x64': 'x64', 'arm64': 'arm64-experimental'}
LINKED = ('prototype.msi', 'build.json', 'sdk.json', 'host.json')
ATTACHED = ('SOURCE.txt', 'LICENSE')
FINAL = ('prototype.msi', 'companion.zip', 'build.json', 'sdk.json', 'host.json', *ATTACHED)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def git(*args):
    return subprocess.check_output(['git', '--no-replace-objects', *args], cwd=ROOT,
                                   env=dict(os.environ, GIT_ALLOW_PROTOCOL='', GIT_NO_LAZY_FETCH='1'))


def files(revision, arch, source, build, hashes):
    require(re.fullmatch('[a-f0-9]{40}', revision) and arch in LABELS
            and all(type(source[key]) is int and source[key] > 0 for key in ('id', 'run'))
            and re.fullmatch('[a-f0-9]{64}', source['sha256']), 'Invalid MSI source reference')
    facts = json.loads(build)
    require(facts['revision'] == revision and facts['architecture'] == arch
            and facts['experimental'] is (arch == 'arm64')
            and facts['sha256'] == facts['repeatedSha256'] == hashes['prototype.msi'], 'Different MSI build')
    require(git('rev-parse', '--is-shallow-repository').strip() == b'false', 'Use full observer history')
    count = int(git('rev-list', '--first-parent', '--count', revision))
    require(0 < count <= 65535 and facts['version'] == f'0.2.{count}', 'Different MSI build number')
    kit = (f'For x64 also verify windows-x64-sources-{revision}.zip.'
           if arch == 'x64' else 'ARM64 is experimental. The separate x64 compiler kit targets x64 only.')
    text = f"""Immich Folder Watch private Windows installer for {LABELS[arch]}
Revision {revision}
Version {facts['version']} from first-parent count {count}
SHA-256 {hashes['prototype.msi']}  prototype.msi
SHA-256 {hashes['build.json']}  build.json
SHA-256 {hashes['sdk.json']}  sdk.json
SHA-256 {hashes['host.json']}  host.json

The project code uses GNU AGPL version 3 only. See LICENSE. No warranty.
Download the matching project and build instructions with the same account
https://github.com/VoltKraft/immich-folder-watch/actions/runs/{source['run']}/artifacts/{source['id']}
{PROJECT}-{revision}.zip
SHA-256 {source['sha256']}

Check the original ZIPs against the authenticated Actions listing before use.
Keep the sources and notices with this copy. The link expires. If access
fails, contact the provider of this copy for the matching materials.
Follow README.md in the project ZIP to verify and restore project.pack.
Use tools/rust-qa/prototype/msi/README.md in that tree with the same run's
windows-support-{arch}, windows-compiler-{arch} and windows-payload-{arch}
downloads for this commit. Verify the dependencies in inputs.json separately.
{kit}

The regular MSI builder requires full history for the build number.
For the modified WiX 6.0.2 compiler see docs/rust/wix-candidate-rebuild.md.
Obtain its matching sources and authorized Windows tools separately.
Check the installed third-party-notices.zip and the final companion.zip.
The final installer download is
private-rust-msi-{LABELS[arch]}-{revision}.zip
This record does not establish complete source delivery or redistribution rights.
"""
    return {'SOURCE.txt': text.encode(), 'LICENSE': git('cat-file', 'blob', revision + ':LICENSE')}


def stage(mode, arch, root):
    """Write once on the Windows binder and compare on Linux before inventory."""
    expected = set(LINKED)
    if mode == 'verify':
        expected.update(ATTACHED)
    require(mode in ('stage', 'verify') and {p.name for p in root.iterdir()} == expected
            and all(p.is_file() and not p.is_symlink() for p in root.iterdir()), 'Unexpected linked MSI files')
    source = dict(run=int(os.environ['GITHUB_RUN_ID']), id=int(os.environ['SOURCE_ID']),
                  sha256=os.environ['SOURCE_DIGEST'].removeprefix('sha256:'))
    hashes = {}
    for name in LINKED:
        with (root / name).open('rb') as stream:
            hashes[name] = hashlib.file_digest(stream, 'sha256').hexdigest()
    extra = files(os.environ['GITHUB_SHA'], arch, source, (root / 'build.json').read_bytes(), hashes)
    for name, data in extra.items():
        if mode == 'stage':
            with (root / name).open('xb') as out:
                out.write(data)
        else:
            require((root / name).read_bytes() == data, 'Different linked MSI ' + name)


def check(directory, records, revision):
    """Compare both stages to the verified early project from candidate_receipt."""
    from candidate_packs import archive, member

    source = records[PROJECT]
    with archive(directory, source) as project:
        license_text = project.read('LICENSE')
    result = {}
    for arch, label in LABELS.items():
        linked, final = records['windows-linked-' + arch], records['private-rust-msi-' + label]
        require(linked['run'] == final['run'] == source['run'], 'Different MSI workflow run')
        with archive(directory, linked) as first, archive(directory, final) as last:
            for package, names in ((first, {*LINKED, *ATTACHED}), (last, {*FINAL, 'SHA256SUMS'})):
                require(set(package.namelist()) == names and all(
                    item.orig_filename == item.filename and stat.S_IFMT(item.external_attr >> 16) in (0, stat.S_IFREG)
                    and not item.external_attr & (0x08 | 0x10 | 0x40 | 0x400) for item in package.infolist()),
                    'Unexpected MSI download members')
            hashes = {name: member(last, name) for name in FINAL}
            sums = ''.join(f'{value}  {name}\n' for name, value in hashes.items()).encode()
            require(last.read('SHA256SUMS') == sums, 'Different final MSI manifest')
            require(all(member(first, name) == hashes[name] for name in (*LINKED, *ATTACHED)),
                    'Different linked and final MSI files')
            build = first.read('build.json')
            extra = files(revision, arch, source, build, hashes)
            require(extra['LICENSE'] == license_text and all(digest(data) == hashes[name]
                                                             for name, data in extra.items()),
                    'Different MSI source directions or license')
            result[arch] = dict(revision=revision, sourceId=source['id'], msiSha256=hashes['prototype.msi'],
                                buildSha256=hashes['build.json'],
                                version=json.loads(build)['version'], directionsSha256=hashes['SOURCE.txt'],
                                licenseSha256=hashes['LICENSE'])
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('stage', 'verify'))
    parser.add_argument('arch', choices=LABELS)
    parser.add_argument('linked', type=Path)
    args = parser.parse_args()
    stage(args.mode, args.arch, args.linked)
