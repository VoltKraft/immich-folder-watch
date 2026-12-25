"""Attach the authenticated Linux source download to both private package ZIPs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re

LABELS = {'x86_64': 'x64', 'aarch64-experimental': 'arm64'}
BUNDLE = 'immich-folder-watch.flatpak'
GUIDE = 'SOURCE.txt'
SOURCE_FORMAT = 2
FIRST_READER = 'dc694832abb17dff0e1fa61e516c4ca258d44437b90b211b65b6390ea4fb1d5f'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def portable_name(label):
    return f'immich-folder-watch-linux-{LABELS[label]}.tar.gz'


def source_format(revision):
    """Select the text from the committed staging recipe, never from a supplied ZIP."""
    from candidate_msi_source import git

    raw = git('cat-file', 'blob', revision + ':tools/rust-qa/prototype/offline/candidate_linux_source.py')
    if hashlib.sha256(raw).hexdigest() == FIRST_READER:
        return 1
    require(b'SOURCE_FORMAT = 2' in raw.splitlines(), 'Review the Linux source directions format')
    return SOURCE_FORMAT


def restoration(revision, version):
    if version == 1:  # Preserve the exact directions issued with 4e5c443e.
        return f"""From the extracted candidate directory restore the project with Git in Bash.

revision={revision}
git init -q --template= project
printf '%s\\n' "$revision" > project/.git/shallow
git -C project index-pack --stdin < project.pack
git -C project -c core.autocrlf=false checkout --detach "$revision"
git -C project fsck --full --no-dangling

In the restored project see .github/workflows/rust-candidate-linux.yaml
for this architecture and docs/rust/regular-fixtures.md for source changes,
build inputs and the x64 relinking procedure. Use the actual build revision
and its native package versions. ARM64 is experimental."""
    require(version == SOURCE_FORMAT, 'Unknown Linux source directions format')
    return f"""In a fresh offline Linux guest start Bash at the extracted source ZIP root.
Use Git, GNU coreutils, grep and cmp. Both program downloads may be absent.
Check the three required source entries in SHA256SUMS in any order.

set -euo pipefail
umask 077
export REVISION={revision} LC_ALL=C
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 GIT_ALLOW_PROTOCOL='' GIT_NO_LAZY_FETCH=1
[[ -d candidate && ! -L candidate ]]
cd candidate
for file in SHA256SUMS project.pack originals.tar native-packages.txt; do
    [[ -f "$file" && ! -L "$file" ]]
done
sha256sum project.pack originals.tar native-packages.txt | sort |
    cmp - <(grep -E '  (project[.]pack|originals[.]tar|native-packages[.]txt)$' SHA256SUMS | sort)
mkdir project
git -C project init -q --template= -b rewrite/rust
printf '%s\\n' "$REVISION" > project/.git/shallow
git -C project index-pack --stdin < project.pack
git -C project -c core.autocrlf=false checkout --detach "$REVISION"
git -C project fsck --full --no-dangling

Use "Standalone Linux source download" in project/docs/rust/regular-fixtures.md
to continue to "Linux x64 build and relinking" with this checkout and
originals.tar. Match the toolchain and native package versions for the
selected architecture in project/.github/workflows/rust-candidate-linux.yaml.
ARM64 is experimental."""


def directions(revision, label, source, build, portable, bundle, *, version=SOURCE_FORMAT):
    require(re.fullmatch('[a-f0-9]{40}', revision) and label in LABELS
            and all(type(source[k]) is int and source[k] > 0 for k in ('id', 'run'))
            and all(re.fullmatch('[a-f0-9]{64}', value) for value in (source['sha256'], portable, bundle)),
            'Invalid Linux source reference')
    arch = label.removesuffix('-experimental')
    require(build['revision'] == revision and build['portableSha256'] == portable
            and build['bundleSha256'] == bundle and build['experimental'] is (arch == 'aarch64')
            and build['ref'] == f'app/io.github.voltkraft.immich-folder-watch/{arch}/master',
            'Different Linux package identity')
    return f"""Immich Folder Watch private Linux packages for {label}
Revision {revision}
SHA-256 {portable}  {portable_name(label)}
SHA-256 {bundle}  {BUNDLE}

Download the matching sources and build instructions with the same account
https://github.com/VoltKraft/immich-folder-watch/actions/runs/{source['run']}/artifacts/{source['id']}
rust-linux-inputs-{label}-{revision}.zip
SHA-256 {source['sha256']}

Check each ZIP against its authenticated Actions listing before extraction.
The link expires. If access fails, contact the provider of this copy for
the matching materials. Keep this file and the notices with the program.

Verify candidate/project.pack, candidate/originals.tar and
candidate/native-packages.txt against candidate/SHA256SUMS. The portable/
and flatpak/ entries refer to the two separate program downloads.
{restoration(revision, version)}

The project code uses GNU AGPL version 3 only. No warranty. Find LICENSE
and third-party-notices.zip in the portable folder or inside the Flatpak
under /app/share/licenses/io.github.voltkraft.immich-folder-watch/.
""".encode()


def stage(label, root):
    """Run after the matching source artifact was uploaded, before either program upload."""
    source = dict(run=int(os.environ['GITHUB_RUN_ID']), id=int(os.environ['SOURCE_ID']),
                  sha256=os.environ['SOURCE_DIGEST'].removeprefix('sha256:'))
    portable, flatpak = root / 'portable', root / 'flatpak'
    outputs = [portable / GUIDE, flatpak / GUIDE]
    require(all(not p.exists() and not p.is_symlink() and not p.parent.is_symlink() for p in outputs),
            'Use fresh Linux source directions')

    def digest(directory, pattern, expected):
        path = directory / expected
        require(list(directory.glob(pattern)) == [path] and path.is_file() and not path.is_symlink(),
                'Unexpected Linux package selection')
        with path.open('rb') as stream:
            return hashlib.file_digest(stream, 'sha256').hexdigest()

    text = directions(os.environ['GITHUB_SHA'], label, source, json.loads((flatpak / 'build.json').read_bytes()),
                      digest(portable, '*.tar.gz', portable_name(label)), digest(flatpak, '*.flatpak', BUNDLE))
    for path in outputs:
        with path.open('xb') as stream:
            stream.write(text)


def check(directory, records, revision):
    """Use verified listings after candidate_packs.audit has checked the actual source ZIPs."""
    from candidate_msi_source import members
    from candidate_packs import archive, member

    version = source_format(revision)
    results = {}
    for label in LABELS:
        source = records['rust-linux-inputs-' + label]
        portable = records['rust-portable-' + label]
        flatpak = records['rust-flatpak-' + label]
        require(source['run'] == portable['run'] == flatpak['run'], 'Different Linux workflow run')
        name = portable_name(label)
        with archive(directory, portable) as tar, archive(directory, flatpak) as bundle:
            members(tar, {name, GUIDE}, 'Unexpected Linux portable ZIP members')
            members(bundle, {BUNDLE, 'build.json', GUIDE}, 'Unexpected Linux Flatpak ZIP members')
            text = directions(revision, label, source, json.loads(bundle.read('build.json')),
                              member(tar, name), member(bundle, BUNDLE), version=version)
            require(tar.read(GUIDE) == bundle.read(GUIDE) == text, 'Different Linux source directions')
            results[label] = dict(run=source['run'], sourceId=source['id'], sourceSha256=source['sha256'],
                                  directionsSha256=hashlib.sha256(text).hexdigest())
    return results


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['stage'])
    parser.add_argument('label', choices=LABELS)
    parser.add_argument('root', type=Path)
    args = parser.parse_args()
    stage(args.label, args.root)
