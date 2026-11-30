"""Execute the writable .NET handover inside a disposable Linux desktop and network."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import runpy
import ssl
import subprocess
from zipfile import ZIP_DEFLATED, ZipFile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
QA = ROOT / 'tools/rust-qa'
HOST = runpy.run_path(str(QA / 'instance/flatpak-apphost/check.py'))


def run(args):
    if platform.machine() != 'x86_64':
        raise RuntimeError('The local prototype requires a native x64 host')
    release = json.loads((HOST['LAUNCH'].parent / 'release.json').read_bytes())['assets']['linux-x64']
    bundle = ROOT / 'artifacts/rust/legacy-installer-inputs/v3.0.4' / release['name']
    signature = ROOT / 'artifacts/rust/shipping-flatpak-launch/signature/3.0.4.commitmeta'
    key = ROOT / 'packaging/flatpak/repository-signing-key.asc'
    sha = HOST['sha']
    if sha(bundle) != release['sha256'] or sha(signature) != HOST['SIGNATURES']['x86_64']:
        raise ValueError('The release or detached signature differs from its pin')
    runtime, platform_pin = HOST['deployment'](None)
    gl, gl_pin = HOST['graphics_deployment'](None)
    area = args.output.resolve()
    area.mkdir(mode=0o700, parents=True)
    worker, dotnet, reader = [p.resolve(strict=True) for p in (args.worker, args.dotnet, args.reader)]
    test_sources = [HERE / name for name in ('handover.py', 'linux.py', 'linux_desktop.py')]
    test_sources += [HERE.parent / name for name in ('checkpoint.py', 'checkpoint_dates.py', 'checkpoint_deletion.py', 'sync_flow.py')]
    test_sources += [QA / 'instance/flatpak-apphost' / name for name in ('check.py', 'observe_apphost.py')]
    test_sources += [HOST['LAUNCH'] / name for name in ('run.py', 'observe.py', 'graphics.py')]
    test_sources += [QA / 'portal-dialog' / name for name in ('flatpak_fixture.py', 'runtime_pin.py')]
    test_sources += [QA / 'performance' / name for name in ('linux.py', 'observations.py', 'session.py', 'x11.py', 'worker/second_launch.py')]
    test_sources += [key, HOST['LAUNCH'].parent / 'release.json']
    with ZipFile(area / 'source.zip', 'x', compression=ZIP_DEFLATED) as archive:
        for path in sorted(test_sources):
            archive.write(path, path.relative_to(ROOT))
    public_roots = next(Path(path).resolve(strict=True) for path in
                        (ssl.get_default_verify_paths().cafile, '/etc/ssl/cert.pem', '/etc/ssl/certs/ca-certificates.crt')
                        if path and Path(path).is_file())
    inputs = dict(architecture='x86_64', ostree=HOST['COMMITS']['x86_64'], platform=platform_pin,
                  bundle=release, signature=sha(signature), key=sha(key), glRef=gl_pin['ref'],
                  glCommit=gl_pin['commit'], glMetadata=gl_pin['metadata_sha256'],
                  workerSha256=sha(worker), readerSha256=sha(reader), dotnetSha256=sha(dotnet),
                  outerNamespaces=HOST['namespaces'](), sourceArchiveSha256=sha(area / 'source.zip'),
                  publicRootsSha256=sha(public_roots))
    HOST['save'](area / 'inputs.json', inputs)
    cmd = HOST['namespace'](area, HOST['LAUNCH'], None)
    (area / 'etc/passwd').write_text('root:x:0:0:Synthetic user:/tmp/home:/bin/false\n')
    (area / 'etc/group').write_text('root:x:0:\n')
    private = Path('/tmp/private-flatpak-system')
    mounts = [(runtime, private / platform_pin['ref'] / platform_pin['commit']),
              (gl, private / gl_pin['ref'] / gl_pin['commit']), (bundle, '/original.flatpak'),
              (public_roots, '/trust.pem'), (signature, '/original.commitmeta'), (key, '/public-key.asc'),
              (QA / 'portal-dialog', '/portal-fixture'), (QA / 'instance/flatpak-apphost', '/apphost-fixture'),
              (HERE.parent, '/prototype'), (worker, '/worker'), (reader.parent, '/reader'),
              (dotnet, '/runtime/dotnet'), (dotnet.parent / 'host', '/runtime/host'), (dotnet.parent / 'shared', '/runtime/shared')]
    cmd[cmd.index('--chdir'):] = [
        '--uid', '0', '--gid', '0', '--cap-add', 'CAP_SYS_ADMIN', '--cap-add', 'CAP_SETFCAP',
        '--cap-add', 'CAP_NET_ADMIN', '--dev-bind', '/dev/fuse', '/dev/fuse', '--tmpfs', '/sys',
        '--dir', '/var/tmp', '--dir', '/tmp/empty-certs', '--setenv', 'SSL_CERT_DIR', '/tmp/empty-certs', '--setenv', 'SSL_CERT_FILE', '/trust.pem', *(a for d in HOST['SYS_DIRS'] for a in ('--dir', d)),
        *(a for src, dst in mounts for a in ('--ro-bind', str(src), str(dst))),
        '--setenv', 'FLATPAK_SYSTEM_DIR', str(private), '--setenv', 'FLATPAK_USER_DIR', '/tmp/home/.local/share/flatpak',
        '--dir', '/run/user/0', '--setenv', 'XDG_RUNTIME_DIR', '/run/user/0', '--chdir', '/qa',
        '--', '/usr/bin/python3', '-B', '/prototype/shipping-handover/linux_desktop.py']
    with (area / 'namespace.log').open('xb') as log:
        subprocess.run(cmd, check=True, timeout=250, stdout=log, stderr=subprocess.STDOUT)
    with ZipFile(area / 'source.zip') as archive:
        assert all(hashlib.sha256(archive.read(str(p.relative_to(ROOT)))).hexdigest() == sha(p) for p in test_sources)
    result = json.loads((area / 'result.json').read_bytes())
    assert result['completed'] and len(result['desktopSessions']) == 2
    print(f'{area}: {sha(area / "result.json")}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    for flag in ('dotnet', 'reader', 'output'):
        parser.add_argument('--' + flag, type=Path, required=True)
    run(parser.parse_args())
