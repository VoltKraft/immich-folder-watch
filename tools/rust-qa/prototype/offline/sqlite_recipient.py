"""Rebuild SQLite 3.54.1 offline from the upstream ZIP or the filtered source copy."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tarfile
import zipfile


ROOT = 'sqlite-src-3540100/'
UPSTREAM = '387e7f6cad4797b17848c07d453dc6606917bb356a6cfe5a3abafd38c240c71b'
FILTERED = '7d0dd12b98a389b50852a42164d95b8a61c6203f8b4daed17e8975e9bce65c75'
CRATE = 'b06e69070b7e12262b0cd90832f0a7396f142a2b330181255562decf9f0c6215'
CHECKIN = b'555e07ef33f69a0957d24d8e555b702464a131d6f1607f4c3c1e4551e8e6ca76'
TRAILER = b'# Remove this line to create a well-formed Fossil manifest.\n'
AMALGAMATION = 'e2b869d3003b33c942b7dd7063604fbc53553e1b66609570df39b9b7b558ee81'
FILES = ('sqlite3.c', 'sqlite3.h', 'sqlite3ext.h')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def excluded(name):
    # The source release's LICENSE.md lists exactly these configuration paths.
    return name == 'configure' or name.startswith(('autosetup/', 'autoconf/'))


def verify_manifest(source, filtered):
    manifest = source.read(ROOT + 'manifest')
    if (not manifest.endswith(TRAILER)
            or hashlib.sha3_256(manifest.removesuffix(TRAILER)).hexdigest().encode() != CHECKIN
            or source.read(ROOT + 'manifest.uuid').strip() != CHECKIN):
        raise ValueError('SQLite Fossil check-in mismatch')
    # The pinned release uses simple filenames and both Fossil digest formats.
    cards = dict(line.split()[1:3] for line in manifest.decode().splitlines() if line.startswith('F '))
    omitted = sorted(name for name in cards if filtered and excluded(name))
    retained = cards.keys() - set(omitted)
    expected = retained | {'manifest', 'manifest.uuid', 'manifest.tags'}
    names = [entry.filename for entry in source.infolist() if not entry.is_dir()]
    if sorted(names) != sorted(ROOT + name for name in expected):
        raise ValueError('SQLite source member mismatch')
    for name in retained:
        digest = hashlib.sha1 if len(cards[name]) == 40 else hashlib.sha3_256
        if digest(source.read(ROOT + name)).hexdigest() != cards[name]:
            raise ValueError(f'Fossil file mismatch for {name}')
    return len(retained), omitted


def filter_sources(source):
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w') as archive:
        for entry in sorted(source.infolist(), key=lambda item: item.filename):
            if entry.is_dir() or excluded(entry.filename.removeprefix(ROOT)):
                continue
            info = zipfile.ZipInfo(entry.filename)
            info.external_attr = entry.external_attr
            archive.writestr(info, source.read(entry))
    return output.getvalue()


def crate_files(data):
    if sha(data) != CRATE:
        raise ValueError('Unexpected libsqlite3-sys crate')
    with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as archive:
        files = {name: archive.extractfile('libsqlite3-sys-0.40.0/sqlite3/' + name).read()
                 for name in FILES}
    if hashlib.sha3_256(files['sqlite3.c']).hexdigest() != AMALGAMATION:
        raise ValueError('Unexpected SQLite release digest')
    return files


def expected_files(files, omitted):
    if not omitted:
        return files
    # Predict only the generator's recorded metadata delta on a comparison
    # copy. Never edit generated output or suppress SQLite's source checks.
    result = files.copy()
    marker = b' with changes in files:\n**\n'
    changes = b''.join(b'**    ' + name.encode() + b'\n' for name in omitted)
    result['sqlite3.c'] = result['sqlite3.c'].replace(marker, marker + changes, 1)
    for name in ('sqlite3.c', 'sqlite3.h'):
        result[name] = result[name].replace(CHECKIN, CHECKIN[:-4] + b'alt1', 1)
    return result


BUILD = """
unzip -q /input.zip
mkdir build
cd build
make -f ../sqlite-src-3540100/Makefile.linux-generic TOP=/tmp/sqlite-src-3540100 \
    B.tclsh=/usr/bin/tclsh -j2 sqlite3.c >&2
sha256sum sqlite3.c sqlite3.h sqlite3ext.h
"""


def regenerate(data):
    # Only the verified input bytes go into the isolated build. The crate and
    # expected hashes stay outside. Use the Debian 13 merged /usr layout.
    command = [
        '/usr/bin/bwrap', '--unshare-all', '--die-with-parent', '--new-session',
        '--clearenv', '--setenv', 'HOME', '/tmp', '--setenv', 'PATH', '/usr/bin:/bin',
        '--setenv', 'LC_ALL', 'C', '--ro-bind', '/usr', '/usr',
        '--ro-bind', '/etc/alternatives', '/etc/alternatives',
        '--ro-bind', '/etc/ld.so.cache', '/etc/ld.so.cache',
        '--symlink', 'usr/bin', '/bin', '--symlink', 'usr/lib', '/lib',
        '--symlink', 'usr/lib64', '/lib64', '--proc', '/proc', '--dev', '/dev',
        '--tmpfs', '/tmp', '--ro-bind-data', '0', '/input.zip', '--chdir', '/tmp',
        '--', '/bin/bash', '-euo', 'pipefail', '-c', BUILD,
    ]
    return subprocess.run(command, input=data, check=True, stdout=subprocess.PIPE,
                          env={}, timeout=180).stdout


def compare(data, files):
    digest = sha(data)
    if digest not in (UPSTREAM, FILTERED):
        raise ValueError('Unexpected SQLite source ZIP')
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        count, omitted = verify_manifest(archive, digest == FILTERED)
    expected = expected_files(files, omitted)
    hashes = {name: sha(expected[name]) for name in FILES}
    if regenerate(data) != ''.join(f'{hashes[name]}  {name}\n' for name in FILES).encode():
        raise ValueError('Unexpected SQLite generator output')
    return dict(sourceSha256=digest, fossilFiles=count, omitted=omitted,
                crateMatch=[name for name in FILES if expected[name] == files[name]],
                generatedSha256=hashes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('crate', type=Path)
    parser.add_argument('--write-filtered', type=Path, help='Also test and save a new filtered ZIP')
    args = parser.parse_args()
    files = crate_files(args.crate.read_bytes())
    data = args.source.read_bytes()
    reports = [compare(data, files)]
    if args.write_filtered:
        if sha(data) != UPSTREAM:
            raise ValueError('Filtering requires the original SQLite source')
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            filtered = filter_sources(archive)
        if sha(filtered) != FILTERED:
            raise ValueError('Filtered ZIP mismatch')
        reports.append(compare(filtered, files))
        with args.write_filtered.open('xb') as output:
            output.write(filtered)
    print(json.dumps(reports, indent=2))


if __name__ == '__main__':
    main()
