"""Private SQLite source trial with the original Jim Tcl bootstrap inputs."""
import argparse
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import zipfile

search = sys.path[:]
try:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import sqlite_recipient as sqlite
finally:
    sys.path[:] = search

JIM_ROOT = 'jimtcl-d5243a25c488dfe751ef218828f13516e04ea2ba/'
JIM = '9470df7904b132ee401b33e56ef318f66d991ca3f628b2de3df5b47fcb2b2575'
GPL = '3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986'
TCLTLS = '35e2ab3251f08fbf0ebd137dfb0557f67ed99d69f3dccace579e2f31e1a66d86'
TLS_TERMS = 'fb0e442cdcad8ddd79b8c7feda1aa426e70ae607d6f6fced879916da0342786a'
CREDITS = 'd2503461031a3811f11cd30ab4bbb70cdd7d5746ab33012cf3ea15b92f74818f'
BOOTSTRAP = sqlite.ROOT + 'autosetup/jimsh0.c'
GENERATED = 'd6ca32738df8d690b74c103d770661c689184333ea4ab21df03cf15bc2cc186d'
KIT = 'e7e8187691d6f27a5594aed4b71dd78def899432ea5df2960327fea126dd68c4'
# make-bootstrap-jim with the default regular expression extension.
INPUTS = """
make-bootstrap-jim auto.def
jim-win32compat.h utf8.h jim.h jim-subcmd.h jimregexp.h jim-signal.h jimiocompat.h
bootstrap.tcl initjimsh.tcl glob.tcl stdlib.tcl tclcompat.tcl
jim-aio.c jim-readdir.c jim-regexp.c jim-file.c jim-exec.c jim-clock.c jim-array.c
jim.c jim-subcmd.c utf8.c jim-format.c jimregexp.c jimiocompat.c jim-win32compat.c
jim-nosignal.c jim-interactive.c jimsh.c
""".split()
TERMS = ('LICENSE', 'tcl.license.terms')
COMMON = ('LICENSE', 'autosetup-config.guess', 'autosetup-config.sub', 'jimsh0.c')
SCOPE = b"""Private SQLite 3.54.1 source comparison

The upstream files remain unchanged. The SQLite directory omits the
generated autosetup/jimsh0.c. Keep the Jim Tcl 0.84 sources, file notices,
LICENSE and tcl.license.terms together. In the Jim directory run
/bin/sh -e ./make-bootstrap-jim to regenerate that file locally.
It contains an altered version of Henry Spencer's regular expression
code. See jimregexp.c for its origin, terms and changes. The generator
strips comments. Do not pass on the bare generated file.

Keep the WorkWare terms in autosetup/LICENSE. For the unmodified GNU
autosetup-config.guess and autosetup-config.sub use GPL version 3 or
later as stated in each file. COPYING supplies version 3.
The SQLite autoconf/tea/pkgIndex.tcl.in template credits TclTLS.
Keep TclTLS-license.terms verbatim with this adaptation.
Keep SQLite-notices.md and the matching original libsqlite3-sys crate
alongside this trial. No external distribution has been approved.
"""


def verify(raw, expected, label):
    if sqlite.sha(raw) != expected:
        raise ValueError(f'Unexpected {label}')
    return raw


def write_file(archive, name, data, executable=False):
    entry = zipfile.ZipInfo(name)
    entry.external_attr = (0o100755 if executable else 0o100644) << 16
    archive.writestr(entry, data)


def copy_sqlite(source, output):
    for entry in source.infolist():
        if entry.is_dir() or not entry.filename.startswith(sqlite.ROOT) or entry.filename == BOOTSTRAP:
            continue
        write_file(output, entry.filename, source.read(entry), bool(entry.external_attr >> 16 & 0o111))


def jim_file(archive, name):
    return archive.extractfile(JIM_ROOT + name).read()


def prepare(source, jim, gpl, notices, tcltls):
    verify(source, sqlite.UPSTREAM, 'SQLite source')
    verify(jim, JIM, 'Jim Tcl archive')
    verify(gpl, GPL, 'GPL text')
    verify(tcltls, TCLTLS, 'TclTLS archive')
    with zipfile.ZipFile(io.BytesIO(tcltls)) as tls:
        terms = verify(tls.read('tcltls/license.terms'), TLS_TERMS, 'TclTLS notice')
    credits = verify(b''.join(notices.splitlines(keepends=True)[106:205]), CREDITS, 'SQLite notices')
    output = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(source)) as tree, tarfile.open(fileobj=io.BytesIO(jim)) as upstream:
        for name in COMMON:
            path = 'autosetup/' + name
            if tree.read(sqlite.ROOT + path) != jim_file(upstream, path):
                raise ValueError(f'Autosetup mismatch for {name}')
        with zipfile.ZipFile(output, 'w') as archive:
            write_file(archive, 'README.txt', SCOPE)
            write_file(archive, 'COPYING', gpl)
            write_file(archive, 'TclTLS-license.terms', terms)
            write_file(archive, 'SQLite-notices.md', credits)
            copy_sqlite(tree, archive)
            for name in [*INPUTS, *TERMS]:
                write_file(archive, JIM_ROOT + name, jim_file(upstream, name), name == 'make-bootstrap-jim')
    return output.getvalue()


def bootstrap(data):
    # The generator sees only its checked inputs. No checked-in bootstrap,
    # product source, Cargo archive or writable host directory is available.
    command = [
        '/usr/bin/bwrap', '--unshare-all', '--die-with-parent', '--new-session',
        '--clearenv', '--setenv', 'PATH', '/usr/bin:/bin', '--setenv', 'LC_ALL', 'C',
        '--ro-bind', '/usr', '/usr', '--symlink', 'usr/bin', '/bin',
        '--symlink', 'usr/lib', '/lib', '--symlink', 'usr/lib64', '/lib64',
        '--tmpfs', '/tmp', '--ro-bind-data', '0', '/jim.zip', '--chdir', '/tmp',
        '--', '/bin/sh', '-ec', 'unzip -q /jim.zip && exec /bin/sh -e ./make-bootstrap-jim',
    ]
    return subprocess.run(command, input=data, check=True, stdout=subprocess.PIPE,
                          env={}, timeout=60).stdout


def restore(archive):
    inputs = io.BytesIO()
    with zipfile.ZipFile(inputs, 'w') as output:
        for name in INPUTS:
            write_file(output, name, archive.read(JIM_ROOT + name))
    generated = verify(bootstrap(inputs.getvalue()), GENERATED, 'Jim bootstrap')
    result = io.BytesIO()
    with zipfile.ZipFile(result, 'w') as output:
        copy_sqlite(archive, output)
        write_file(output, BOOTSTRAP, generated)
    return result.getvalue()


def replay(data, crate):
    verify(data, KIT, 'SQLite helper kit')
    files = sqlite.crate_files(crate)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        restored = restore(archive)
    with zipfile.ZipFile(io.BytesIO(restored)) as tree:
        count, _ = sqlite.verify_manifest(tree, False)
    hashes = {name: sqlite.sha(files[name]) for name in sqlite.FILES}
    if sqlite.regenerate(restored) != ''.join(f'{hashes[name]}  {name}\n' for name in sqlite.FILES).encode():
        raise ValueError('SQLite generator output differs from crate')
    return dict(kitSha256=KIT, jimInputs=len(INPUTS), bootstrapSha256=GENERATED,
                fossilFiles=count, crateMatch=hashes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kit', type=Path)
    parser.add_argument('crate', type=Path)
    parser.add_argument('--prepare', type=Path, nargs=5,
                        metavar=('SQLITE', 'JIM', 'GPL', 'NOTICES', 'TCLTLS'))
    args = parser.parse_args()
    data = prepare(*(path.read_bytes() for path in args.prepare)) if args.prepare else args.kit.read_bytes()
    report = replay(data, args.crate.read_bytes())
    if args.prepare:
        with args.kit.open('xb') as output:
            output.write(data)
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
