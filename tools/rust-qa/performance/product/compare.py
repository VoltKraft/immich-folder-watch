"""Pair the two pinned, installed x64 Flatpaks in one disposable GNOME session."""
import argparse
from hashlib import sha256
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

REVISION = '07e3a7efc245916cccf2236985b6cb91d56fd93c'
RECEIPT = '8cacbd4de654d40915e564479139d37e72978320c03aaf4eab11f8bade525009'
LOCAL_REVISION = '20c5c34db724969e0a8f744ecb28a091fcebbca8'
LOCAL_RECEIPT = '7e9804301ef77e32668bd184e74543f151357af35c12c1d1e313eb2f14ff5ff9'
RECOVERY_REVISION = '107e3955b6c62560ca9f5c94031367e427d46303'
RECOVERY_RECEIPT = 'ddf79d6c0ec4ecb031603ad774d40ad88ce2cf0163353e5c209fb27369bbb793'
MAPPING_REVISION = '38ed921dfec50b5d487bc96c90ce2124aba99f7a'
MAPPING_RECEIPT = 'a5d6b178a79cfac1afac05922807e3f92890c4e4cd84f3fcbaffa8c9f7c9f27a'
BUSY_REVISION = '0e2739813656741a71b6a1222638ae322f29e89a'
BUSY_RECEIPT = '2cc7864612de6bfad5a55b233047117986f40d421962c346e9147c09876f9084'
INCOMPLETE_REVISION = '98cc6afe2fbe5bb306585a733a246aff424912af'
INCOMPLETE_RECEIPT = 'a3f2fdc8bb60d5c2ae78c6c99bccd41a4cb7bf67e47f71fe4da5c7a239986169'
BATCH_REVISION = '44fb4fa42b348de1486359c37bc80fbe2d0d8920'
BATCH_RECEIPT = '66c60b206f866aee0ca0cf153835fa45f4c2422ac5d2b2739c0a30f95425bc55'
PROFILE_REVISION = 'd20952e97b6760df008c3c2ed99d5b7e6c6dc17d'
PROFILE_RECEIPT = '5942339a694ebc90b5c6e230133ff76c721d582259fc36e87d7d8eccb205d4d8'
HANDOFF_REVISION = '089b679d0bf7d2ad8dd049741880dc111fb9be71'
HANDOFF_RECEIPT = 'c796e22f12b890ab6da0a8f6f2bd825989dbd8184a06eeaa5afa61b2eaed4eff'
PUBLICATION_REVISION = '1e7ddbf0afe509286597cd4ccfcfa2b820c5948f'
PUBLICATION_RECEIPT = 'e8e9f0e226cddcb8226bc686e7c361250bcaf9d345b3574fa752841d4c00deae'
REGISTRATION_REVISION = '239ac522b75e520faef213caf4c8eb60f67006d4'
REGISTRATION_RECEIPT = '4c0d17fd05ff5f035cebbda1bffbf0889cd31955a4ae0f5516ccb46751562380'
DRAIN_REVISION = '55eead6822509b025979cf925052a50540d51928'
DRAIN_RECEIPT = '86b15ce8456c415ec9ce179b4798575a55acef9116d062942a43b02a29655ebd'
DEFAULT = ART / 'prototype' / REVISION / 'cloud-1219/rust-flatpak-x86_64/immich-folder-watch.flatpak'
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


def verified_build(candidate):
    raw = candidate.with_name('build.json').read_bytes()
    digest = sha256(raw).hexdigest()
    revision = {RECEIPT: REVISION, LOCAL_RECEIPT: LOCAL_REVISION,
                RECOVERY_RECEIPT: RECOVERY_REVISION, MAPPING_RECEIPT: MAPPING_REVISION,
                BUSY_RECEIPT: BUSY_REVISION,
                INCOMPLETE_RECEIPT: INCOMPLETE_REVISION,
                BATCH_RECEIPT: BATCH_REVISION, PROFILE_RECEIPT: PROFILE_REVISION,
                HANDOFF_RECEIPT: HANDOFF_REVISION,
                PUBLICATION_RECEIPT: PUBLICATION_REVISION,
                REGISTRATION_RECEIPT: REGISTRATION_REVISION,
                DRAIN_RECEIPT: DRAIN_REVISION}.get(digest)
    require(revision is not None, 'Wrong Rust build receipt')
    build = json.loads(raw)
    require(build['revision'] == revision and sha(candidate) == build['bundleSha256'], 'Wrong Rust package')
    return build, digest


def inputs(candidate):
    require(platform.system() == 'Linux' and platform.machine() == 'x86_64', 'Requires native Linux x64')
    build, digest = verified_build(candidate)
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
                signature=sha(meta), key=sha(key), candidate=build, receiptSha256=digest,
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
