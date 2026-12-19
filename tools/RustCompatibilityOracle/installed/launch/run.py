"""Launch the native x64 or ARM64 Flatpak 3.0.4 twice on an offline private X11 desktop.

Run from the checkout with python3 -B tools/RustCompatibilityOracle/installed/launch/run.py.
Place the release bundle in artifacts/rust/legacy-installer-inputs/v3.0.4 and the public
Pages commit metadata in artifacts/rust/shipping-flatpak-launch/signature/3.0.4[-arm64].commitmeta.
On a hosted runner, pass --hosted-runtime PATH to its verified native Platform deployment.
Add --background-arguments to launch the signed application with a nonleading, mixed-case
--AuToStArT flag both with and without an available tray before the ordinary two-launch check.
"""

import argparse
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
APP = 'io.github.voltkraft.immich-folder-watch'
COMMIT = 'abeebe13b83cc4b8246fb4a8715daddce7f3dd4bf52861ae4ca33b06755104da'
SIGNATURE = '739b5ddb83a090eab38111bdeb5a7a55e7dbb803622bf883061136adbca8b426'
COMMITS = {'x86_64': COMMIT, 'aarch64': '762ff33e2a50f85a2ab670c4ad7463b2af288c2e512ac90d819619ddbc1a9f6a'}
SIGNATURES = {'x86_64': SIGNATURE, 'aarch64': '9987aa51fdaf0ffc9ee3ff8d35ad85b7fe246e6941ed5b22cee700c02dcef2d4'}
KEY = '4ED65AC1C14D559C721C7A8B44B33451708EAD7D'
NS = ('mnt', 'net', 'user', 'ipc', 'pid')


def sha(path):
    with path.open('rb') as file:
        return hashlib.file_digest(file, 'sha256').hexdigest()


def namespaces():
    return {n: os.readlink('/proc/self/ns/' + n) for n in NS}


def save(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + '\n')


def require(value, message):
    if not value:
        raise RuntimeError(message)


def native_elf_machine(path, arch):
    with path.open('rb') as stream:
        header = stream.read(64)
    require(len(header) == 64 and header[:7] == b'\x7fELF\x02\x01\x01'
            and int.from_bytes(header[18:20], 'little') == {'x86_64': 62, 'aarch64': 183}[arch],
            'The executable must be a 64-bit little-endian ELF for the native host')
    return int.from_bytes(header[18:20], 'little')


def require_original_reopen(report):
    first, launch, reopened = report['first'], report['secondLaunch'], report['second']
    require(report['firstHidden'] and report['outcome'] == 'existing-primary-reopened'
            and reopened['window']['xid'] == first['window']['xid']
            and reopened['gui'] == first['gui'] and reopened['instance'] == first['instance'],
            'The second ordinary launch did not reopen the original process and X window')
    require({'XDG_RUNTIME_DIR', 'XDG_CONFIG_HOME'} <= first['directoryIdentity'].keys()
            and first['directoryIdentity'] == launch['directoryIdentity'] == reopened['directoryIdentity'],
            'The observed runtime or configuration directory identity differs')
    require(report['firstExit'] == report['secondExit'] == 0 and report['originalGuiExited']
            and report['secondGuiExited'] and report['allInstancesExited'] and report['userInstallationEmpty'],
            'Both ordinary exits and removal of the private installation are required')


def outer(hosted_runtime, *, background_arguments=False, changed_content_restart=False, local_runtime_update=False):
    root = HERE.parents[3]
    qa = root / 'tools/rust-qa'
    drivers = [HERE / 'run.py', HERE / 'observe.py', HERE / 'graphics.py', HERE.parent / 'release.json',
               root / 'packaging/flatpak/repository-signing-key.asc', qa / 'gui/watcher.py',
               *(qa / 'performance' / p for p in ('linux.py', 'session.py', 'observations.py', 'x11.py', 'worker/second_launch.py')),
               *(qa / 'portal-dialog' / p for p in ('runtime_pin.py', 'flatpak_fixture.py'))]
    if background_arguments:
        drivers.extend([HERE / 'background_arguments.py', qa / 'gui/native.py'])
    if changed_content_restart:
        drivers.extend(HERE.parent / 'interop' / n for n in ('changed_content_restart.py', 'shipping_upload.py'))
    dest = root / 'artifacts/rust/shipping-flatpak-launch'
    dest.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(dir=dest, prefix='x11-'))
    print(out, flush=True)
    with tempfile.TemporaryDirectory(prefix='ifw-shipping-launch-') as directory:
        frozen = Path(directory)
        sources = {}
        with ZipFile(out / 'observer-source.zip', 'x') as archive:
            for path in sorted(drivers):
                name = path.relative_to(root).as_posix()
                data = path.read_bytes()
                sources[name] = hashlib.sha256(data).hexdigest()
                archive.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED)
                copy = frozen / name
                copy.parent.mkdir(parents=True, exist_ok=True)
                copy.write_bytes(data)
        run_frozen(root, frozen, out, sources, hosted_runtime, background_arguments=background_arguments,
                   changed_content_restart=changed_content_restart, local_runtime_update=local_runtime_update)


def run_frozen(root, frozen, out, sources, hosted_runtime, *, background_arguments=False, changed_content_restart=False,
               local_runtime_update=False):
    qa = frozen / 'tools/rust-qa'
    launch = frozen / HERE.relative_to(root)
    sys.path[:0] = [str(launch), str(qa / 'portal-dialog'), str(qa / 'performance')]
    from linux import namespace
    from flatpak_fixture import SYS_DIRS
    from runtime_pin import deployment
    from graphics import graphics_deployment
    arch = platform.machine()
    require(arch in COMMITS, 'Expected a native Linux x64 or ARM64 host')
    release = json.loads((launch.parent / 'release.json').read_bytes())
    asset = release['assets']['linux-x64' if arch == 'x86_64' else 'linux-arm64']
    commit, signature = COMMITS[arch], SIGNATURES[arch]
    art = root / 'artifacts/rust'
    original = art / 'legacy-installer-inputs/v3.0.4' / asset['name']
    metadata = out.parent / 'signature' / ('3.0.4.commitmeta' if arch == 'x86_64' else '3.0.4-arm64.commitmeta')
    key = frozen / 'packaging/flatpak/repository-signing-key.asc'
    require(sha(original) == asset['sha256'] and original.stat().st_size == asset['bytes']
            and sha(metadata) == signature, 'Original release or detached signature differs from the source pins')
    runtime, runtime_receipt = deployment(hosted_runtime, local_refresh=local_runtime_update)
    gl, graphics = graphics_deployment(hosted_runtime, local_refresh=local_runtime_update)
    inputs = dict(revision=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip(),
                  sources=sources, observerArchive=sha(out / 'observer-source.zip'), architecture=arch,
                  release=release['commit'], tag=release['tag'], asset=asset, ostree=commit, outerNamespaces=namespaces(),
                  signatureUrl='https://voltkraft.github.io/immich-folder-watch/repo/objects/' + commit[:2] + '/' + commit[2:] + '.commitmeta',
                  signatureSha256=signature, publicKeySha256=sha(key), platform=runtime_receipt, graphics=graphics,
                  glRef=graphics['ref'], glCommit=graphics['commit'], glMetadata=graphics['metadata_sha256'])
    optional_mounts = []
    if local_runtime_update:
        inputs['localRuntimeUpdate'] = True
    if background_arguments:
        inputs['backgroundArguments'] = True
        optional_mounts = ['--ro-bind', str(qa / 'gui'), '/gui']
    if changed_content_restart:
        inputs['changedContentRestart'] = True
        optional_mounts = ['--ro-bind', str(launch.parent / 'interop'), '/interop']
    save(out / 'inputs.json', inputs)
    command = namespace(out, launch, None)
    (out / 'etc/passwd').write_text('root:x:0:0:Synthetic user:/tmp/home:/bin/false\n')
    (out / 'etc/group').write_text('root:x:0:\n')
    private = Path('/tmp/private-flatpak-system')
    command[command.index('--chdir'):] = ['--uid', '0', '--gid', '0', '--cap-add', 'CAP_SYS_ADMIN', '--cap-add', 'CAP_SETFCAP',
        '--cap-add', 'CAP_NET_ADMIN', '--dev-bind', '/dev/fuse', '/dev/fuse', '--tmpfs', '/sys', '--dir', '/var/tmp',
        *(arg for d in SYS_DIRS for arg in ('--dir', d)),
        '--ro-bind', str(runtime), str(private / runtime_receipt['ref'] / runtime_receipt['commit']),
        '--ro-bind', str(gl), str(private / graphics['ref'] / graphics['commit']), '--ro-bind', str(original), '/original.flatpak',
        '--ro-bind', str(metadata), '/original.commitmeta', '--ro-bind', str(key), '/public-key.asc',
        '--ro-bind', str(qa / 'gui/watcher.py'), '/watcher.py', '--ro-bind', str(qa / 'portal-dialog'), '/portal-fixture', '--setenv', 'FLATPAK_SYSTEM_DIR', str(private),
        '--setenv', 'FLATPAK_USER_DIR', '/tmp/home/.local/share/flatpak', '--dir', '/run/user/0',
        '--setenv', 'XDG_RUNTIME_DIR', '/run/user/0', *optional_mounts, '--chdir', '/qa', '--', '/usr/bin/python3', '-B', '/app/run.py', '--inside']
    try:
        subprocess.run(command, timeout=175, check=True)
    finally:
        (out / 'evidence.sha256').write_text(''.join(f'{sha(p)}  {p.name}\n' for p in sorted(out.iterdir()) if p.is_file()))


def inside():
    sys.path[:0] = ['/driver', '/portal-fixture']
    from gi.repository import Gio, GLib
    from flatpak_fixture import prepare_runtime, setup_command, start_launch_bus, LAUNCH_BUS
    from session import private_session
    import observe

    out = Path('/qa')
    inputs = json.loads((out / 'inputs.json').read_bytes())
    report = dict(passed=False, inputs=sha(out / 'inputs.json'), namespaces=namespaces())
    try:
        arch = platform.machine()
        require(arch in COMMITS and inputs['architecture'] == arch and inputs['ostree'] == COMMITS[arch]
                and inputs['signatureSha256'] == SIGNATURES[arch], 'Private host or release pins differ')
        release_commit = COMMITS[arch]
        report['nativeMachine'] = arch
        require(os.getuid() == 0 and Path.home() == Path('/tmp/home') and not Path.home().exists()
                and not Path('/var/lib/flatpak').exists() and all(report['namespaces'][k] != inputs['outerNamespaces'][k] for k in NS)
                and not Path('/proc/net/route').read_text().splitlines()[1:], 'A fresh offline private namespace is required')
        os.umask(0o077)
        Path.home().mkdir()
        Path('/run/user/0').chmod(0o700)
        prepare_runtime(inputs['platform']['commit'], local_refresh=inputs.get('localRuntimeUpdate', False))
        gl = Path('/tmp/private-flatpak-system') / inputs['glRef'] / inputs['glCommit']
        require(sha(gl / 'metadata') == inputs['glMetadata'], 'Unexpected private GL runtime')
        (gl.parent / 'active').symlink_to(gl.name)
        require(sha(Path('/original.flatpak')) == inputs['asset']['sha256'] and sha(Path('/original.commitmeta')) == SIGNATURES[arch]
                and sha(Path('/public-key.asc')) == inputs['publicKeySha256'], 'Unexpected mounted input')
        with ExitStack() as stack:
            display, report['xserver'] = private_session(stack)
            bus = Gio.bus_get_sync(Gio.BusType.SESSION)
            report['launchBus'] = start_launch_bus(stack, bus)
            os.environ['DBUS_SYSTEM_BUS_ADDRESS'] = LAUNCH_BUS
            setup_command(['flatpak', '--user', 'install', '--noninteractive', '--no-deps', '--no-related', '--bundle', '/original.flatpak'])
            try:
                ref = f'app/{APP}/{arch}/master'
                result = subprocess.check_output(['flatpak', '--user', 'info', '--show-commit', ref], text=True).strip()
                require(result == release_commit, 'Installed commit differs from the published release')
                repo = Path(os.environ['FLATPAK_USER_DIR']) / 'repo/objects' / release_commit[:2]
                commit = repo / (release_commit[2:] + '.commit')
                require(sha(commit) == release_commit, 'The installed commit object differs')
                signed = GLib.Variant.new_from_bytes(GLib.VariantType.new('a{sv}'), GLib.Bytes.new(Path('/original.commitmeta').read_bytes()), False)
                signature, = signed.unpack()['ostree.gpgsigs']
                (out / 'commit.sig').write_bytes(bytes(signature))
                (out / 'original.commit').write_bytes(commit.read_bytes())
                setup_command(['gpg', '--batch', '--dearmor', '--output', '/tmp/keyring.gpg', '/public-key.asc'])
                status = subprocess.check_output(['gpgv', '--status-fd=1', '--keyring', '/tmp/keyring.gpg', str(out / 'commit.sig'), str(commit)], stderr=subprocess.STDOUT, text=True)
                (out / 'signature.log').write_text(status)
                signatures = [line.split() for line in status.splitlines() if line.startswith('[GNUPG:] VALIDSIG ')]
                require(len(signatures) == 1 and len(signatures[0]) == 12 and signatures[0][2] == signatures[0][-1] == KEY,
                        'Expected the original repository key as signer and primary key')
                report['verifiedSigningKey'] = signatures[0][2]
                files = Path(subprocess.check_output(['flatpak', '--user', 'info', '--show-location', ref], text=True).strip()) / 'files'
                apphost = files / 'lib/immich-folder-watch/immich-folder-watch'
                report['apphostElfMachine'] = native_elf_machine(apphost, arch)
                report['apphost'] = sha(apphost)
                report['managedAssembly'] = sha(files / 'lib/immich-folder-watch/immich-folder-watch.dll')
                if inputs.get('backgroundArguments'):
                    sys.path.insert(0, '/gui')
                    from background_arguments import observe_startup
                    report['shippingAliasTrials'] = observe_startup(display, bus, inputs, report, out)
                if inputs.get('changedContentRestart'):
                    sys.path.insert(0, '/interop')
                    from changed_content_restart import run
                    run(display, inputs, report, out)
                else:
                    observe.run(display, bus, inputs, report, out)
            finally:
                setup_command(['flatpak', '--user', 'uninstall', '--noninteractive', ref])
                remaining = subprocess.check_output(['flatpak', '--user', 'list', '--app', '--columns=ref'], text=True).strip()
                report['userInstallationEmpty'] = not remaining
                require(not remaining, 'Application remains after uninstall')
        if not inputs.get('changedContentRestart'):
            require_original_reopen(report)
        report['passed'] = True
    except Exception as error:
        report['error'] = f'{type(error).__name__}: {error}'
        raise
    finally:
        save(out / 'result.json', report)


if __name__ == '__main__':
    if sys.argv[1:] == ['--inside']:
        inside()
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        runtime = parser.add_mutually_exclusive_group()
        runtime.add_argument('--hosted-runtime', type=Path, help='verified native Platform deployment on a disposable runner')
        runtime.add_argument('--local-runtime-update', action='store_true',
                             help='use the reviewed updated local x64 Platform and GL deployments')
        mode = parser.add_mutually_exclusive_group()
        mode.add_argument('--background-arguments', action='store_true',
                            help='check the signed app with --unrelated-launch-option --AuToStArT with and without a tray')
        mode.add_argument('--changed-content-restart', action='store_true',
                          help='restart the signed worker after changing one file at equal size with a later timestamp')
        args = parser.parse_args()
        outer(args.hosted_runtime, background_arguments=args.background_arguments,
              changed_content_restart=args.changed_content_restart, local_runtime_update=args.local_runtime_update)
