"""Pair the two pinned, installed x64 Flatpaks in one disposable GNOME session."""
import argparse
import json
import os
from pathlib import Path
import platform
import runpy
import subprocess
import sys

HERE = Path(__file__).resolve().parent
QA = HERE.parents[1]
ROOT = QA.parents[1]
ART = ROOT / 'artifacts/rust'
HOST = runpy.run_path(str(QA / 'instance/flatpak-apphost/check.py'))
from linux import system_identity
from run import sha, save, require
import paint

REVISION = '635d0c64ed1022f2ad0df6ce4316b3325ba34e7e'
RECEIPT = '3910206d602b70935ab7d9691fabe1cd90e394ca1a77055d8333c0d66c814c45'
DEFAULT = ART / 'prototype' / REVISION / 'local-1214/rust-flatpak-x86_64/immich-folder-watch.flatpak'
SYSTEM = Path('/tmp/private-flatpak-system')


def sources():
    paths = [*HERE.glob('*.py'), *[QA/'performance'/p for p in
             ('session.py', 'observations.py', 'x11.py', 'linux.py', 'worker/second_launch.py')],
             QA/'prototype/worker_flow.py', QA/'gui/watcher.py',
             QA/'portal-dialog/flatpak_fixture.py', QA/'portal-dialog/runtime_pin.py',
             QA/'instance/flatpak-apphost/check.py', QA/'instance/flatpak-apphost/observe_apphost.py',
             *[HOST['LAUNCH']/p for p in ('run.py', 'observe.py', 'graphics.py')]]
    return {str(p.relative_to(ROOT)): sha(p) for p in sorted(paths)}


def probes(directory, pins, mounts):
    from build_probes import SOURCES
    receipt = json.loads((directory/'probes.json').read_bytes())
    require(receipt['builder'] == sha(HERE/'build_probes.py') and receipt['sources'] == SOURCES
            and all(sha(HERE.parent/name) == digest for name, digest in SOURCES.items()),
            'Unexpected probe source or builder')
    for name, expected in paint.LIBRARIES.items():
        path = directory/name
        require(not path.is_symlink() and path.is_file() and sha(path) == receipt['outputs'][name] == expected,
                'Unexpected render counter '+name)
        mounts.append((path, '/probes/'+name))
    pins['probes'] = dict(receipt=receipt, receiptSha256=sha(directory/'probes.json'),
                         runtimeLoader=paint.LOADER_SHA)


def inputs(candidate):
    require(platform.system() == 'Linux' and platform.machine() == 'x86_64', 'Requires native Linux x64')
    receipt = candidate.with_name('build.json')
    require(sha(receipt) == RECEIPT, 'Wrong Rust build receipt')
    build = json.loads(receipt.read_bytes())
    require(build['revision'] == REVISION and sha(candidate) == build['bundleSha256'], 'Wrong Rust package')
    release = json.loads((HOST['LAUNCH'].parent/'release.json').read_bytes())['assets']['linux-x64']
    original = ART/'legacy-installer-inputs/v3.0.4'/release['name']
    meta = ART/'shipping-flatpak-launch/signature/3.0.4.commitmeta'
    key = ROOT/'packaging/flatpak/repository-signing-key.asc'
    require(sha(original) == release['sha256'] and sha(meta) == HOST['SIGNATURES']['x86_64'],
            'Original release or detached commit signature differs')
    runtime, pin = HOST['deployment'](None, local_refresh=True)
    gl, graphics = HOST['graphics_deployment'](None, local_refresh=True)
    mounts = [(runtime, SYSTEM/pin['ref']/pin['commit']), (gl, SYSTEM/graphics['ref']/graphics['commit']),
              (original, '/original.flatpak'), (meta, '/original.commitmeta'), (key, '/public-key.asc'),
              (candidate, '/candidate.flatpak'), (QA/'portal-dialog', '/portal-fixture'),
              (QA/'instance/flatpak-apphost', '/apphost-fixture'), (QA/'gui/watcher.py', '/watcher.py'),
              (QA/'prototype/worker_flow.py', '/fixture/worker_flow.py')]
    pins = dict(architecture='x86_64', platform=pin, glRef=graphics['ref'], glCommit=graphics['commit'],
                glMetadata=graphics['metadata_sha256'], ostree=HOST['COMMITS']['x86_64'], bundle=release,
                signature=sha(meta), key=sha(key), candidate=build, receiptSha256=RECEIPT,
                host=system_identity(), outerNamespaces=HOST['namespaces'](), observer=sources())
    return pins, mounts


def session_command(out, mounts):
    command = HOST['namespace'](out, HOST['LAUNCH'], None)
    (out/'etc/passwd').write_text('root:x:0:0:Synthetic user:/tmp/home:/bin/false\n')
    (out/'etc/group').write_text('root:x:0:\n')
    command[command.index('--chdir'):] = [
        '--uid', '0', '--gid', '0', '--cap-add', 'CAP_SYS_ADMIN', '--cap-add', 'CAP_SETFCAP',
        '--cap-add', 'CAP_NET_ADMIN', '--dev-bind', '/dev/fuse', '/dev/fuse', '--tmpfs', '/sys',
        '--dir', '/var/tmp', *(a for d in HOST['SYS_DIRS'] for a in ('--dir', d)),
        *(a for src, dst in mounts for a in ('--ro-bind', str(src), str(dst))),
        '--setenv', 'FLATPAK_SYSTEM_DIR', str(SYSTEM), '--setenv', 'FLATPAK_USER_DIR', '/tmp/home/.local/share/flatpak',
        '--dir', '/run/user/0', '--setenv', 'XDG_RUNTIME_DIR', '/run/user/0',
        '--unsetenv', 'DISPLAY', '--unsetenv', 'DBUS_SESSION_BUS_ADDRESS',
        '--setenv', 'XDG_CURRENT_DESKTOP', 'GNOME', '--setenv', 'XDG_SESSION_TYPE', 'wayland',
        '--setenv', 'GSETTINGS_BACKEND', 'keyfile', '--chdir', '/tmp', '--', 'dbus-run-session', '--',
        '/usr/bin/python3', '-B', '/driver/product/desktop.py']
    return command


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle', default=DEFAULT, type=Path)
    parser.add_argument('--probes', type=Path, help='Add separate paint launches with the pinned build_probes.py outputs')
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--check-inputs', action='store_true', help='Verify local pins without starting a session')
    mode.add_argument('--output', type=Path, help='Fresh private evidence directory')
    mode.add_argument('--smoke', type=Path, help='Check signed launch, watcher and tray in a fresh directory only')
    args = parser.parse_args()
    pins, mounts = inputs(args.bundle.resolve(strict=True))
    if args.probes:
        probes(args.probes.resolve(strict=True), pins, mounts)
    if args.check_inputs:
        print('Local inputs verified', pins['ostree'], pins['candidate']['commit'])
        return
    os.umask(0o077)
    pins['smoke'] = bool(args.smoke)
    out = (args.output or args.smoke).resolve()
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    save(out/'inputs.json', pins)
    command = session_command(out, mounts)
    with (out/'session.log').open('xb') as log:
        subprocess.run(command, check=True, stdout=log, stderr=subprocess.STDOUT, timeout=1600)
    require(sources() == pins['observer'] and json.loads((out/'inputs.json').read_bytes()) == pins,
            'Measurement inputs changed during this run')
    report = json.loads((out/'result.json').read_bytes())
    require(report['completed'] and (report['status'] == 'smoke-only' if args.smoke else
                                     sha(out/'reference-budget.json') == report['budgetSha256']),
            'Incomplete comparison or changed baseline')
    (out/'evidence.sha256').write_text(''.join(f'{sha(p)}  {p.name}\n' for p in sorted(out.iterdir()) if p.is_file()))
    print(out/'result.json', report['status'], flush=True)
    if not args.smoke and report['status'] != 'within-limits':
        sys.exit(1)


if __name__ == '__main__':
    main()
