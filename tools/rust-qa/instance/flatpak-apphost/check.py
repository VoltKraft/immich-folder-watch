"""Run the ordinary shipping Flatpak apphost trial in a new offline desktop."""

import argparse
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys
from zipfile import ZipFile, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
QA = ROOT / 'tools/rust-qa'
LAUNCH = ROOT / 'tools/RustCompatibilityOracle/installed/launch'
sys.path[:0] = [str(LAUNCH), str(QA / 'portal-dialog'), str(QA / 'performance')]
from flatpak_fixture import SYS_DIRS
from graphics import graphics_deployment
from linux import namespace
from run import COMMITS, SIGNATURES, namespaces, require, save, sha
from runtime_pin import deployment


def run(out, hosted_runtime):
    arch = platform.machine()
    release = json.loads((LAUNCH.parent / 'release.json').read_bytes())
    asset = release['assets'][{'x86_64': 'linux-x64', 'aarch64': 'linux-arm64'}[arch]]
    art = ROOT / 'artifacts/rust'
    bundle = art / 'legacy-installer-inputs/v3.0.4' / asset['name']
    meta = art / 'shipping-flatpak-launch/signature' / ('3.0.4.commitmeta' if arch == 'x86_64' else '3.0.4-arm64.commitmeta')
    key = ROOT / 'packaging/flatpak/repository-signing-key.asc'
    require(bundle.stat().st_size == asset['bytes'] and sha(bundle) == asset['sha256']
            and sha(meta) == SIGNATURES[arch], 'Original release or metadata differs')
    runtime, platform_receipt = deployment(hosted_runtime)
    gl, graphics = graphics_deployment(hosted_runtime)
    out.mkdir(parents=True, exist_ok=False, mode=0o700)
    drivers = [*HERE.glob('*.py'), LAUNCH.parent / 'release.json', key,
               *(LAUNCH / n for n in ('run.py', 'observe.py', 'graphics.py')),
               *(QA / 'portal-dialog' / n for n in ('flatpak_fixture.py', 'runtime_pin.py')),
               *(QA / 'performance' / n for n in ('linux.py', 'session.py', 'observations.py', 'x11.py', 'worker/second_launch.py'))]
    with ZipFile(out / 'source.zip', 'x', compression=ZIP_DEFLATED) as archive:
        for path in sorted(drivers):
            archive.write(path, path.relative_to(ROOT))
    pins = dict(architecture=arch, kernel=platform.release(), ostree=COMMITS[arch],
                platform=platform_receipt, glRef=graphics['ref'], glCommit=graphics['commit'],
                glMetadata=graphics['metadata_sha256'], bundle=asset, signature=sha(meta), key=sha(key),
                sourceArchive=sha(out / 'source.zip'), outerNamespaces=namespaces())
    save(out / 'inputs.json', pins)
    cmd = namespace(out, LAUNCH, None)
    (out / 'etc/passwd').write_text('root:x:0:0:Synthetic user:/tmp/home:/bin/false\n')
    (out / 'etc/group').write_text('root:x:0:\n')
    private = Path('/tmp/private-flatpak-system')
    cmd[cmd.index('--chdir'):] = [
        '--uid', '0', '--gid', '0', '--cap-add', 'CAP_SYS_ADMIN', '--cap-add', 'CAP_SETFCAP',
        '--cap-add', 'CAP_NET_ADMIN', '--dev-bind', '/dev/fuse', '/dev/fuse', '--tmpfs', '/sys',
        '--dir', '/var/tmp', *(a for d in SYS_DIRS for a in ('--dir', d)),
        '--ro-bind', str(runtime), str(private / platform_receipt['ref'] / platform_receipt['commit']),
        '--ro-bind', str(gl), str(private / graphics['ref'] / graphics['commit']),
        '--ro-bind', str(bundle), '/original.flatpak', '--ro-bind', str(meta), '/original.commitmeta',
        '--ro-bind', str(key), '/public-key.asc', '--ro-bind', str(QA / 'portal-dialog'), '/portal-fixture',
        '--ro-bind', str(HERE), '/trial', '--setenv', 'FLATPAK_SYSTEM_DIR', str(private),
        '--setenv', 'FLATPAK_USER_DIR', '/tmp/home/.local/share/flatpak', '--dir', '/run/user/0',
        '--setenv', 'XDG_RUNTIME_DIR', '/run/user/0', '--chdir', '/qa', '--', '/usr/bin/python3', '-B', '/trial/observe_apphost.py']
    with (out / 'namespace.log').open('xb') as log:
        subprocess.run(cmd, check=True, stdout=log, stderr=subprocess.STDOUT, timeout=160)
    with ZipFile(out / 'source.zip') as archive:
        require(all(hashlib.sha256(archive.read(str(p.relative_to(ROOT)))).hexdigest() == sha(p)
                    for p in drivers), 'Observer changed during the trial')
    report = json.loads((out / 'result.json').read_bytes())
    files = sorted(p for p in out.iterdir() if p.is_file())
    (out / 'evidence.sha256').write_text(''.join(f'{sha(p)}  {p.name}\n' for p in files))
    print(out, report['outcome'], sha(out / 'result.json'), flush=True)
    require(report['qualified'], 'This kernel and deployment did not qualify the executable guard')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--hosted-runtime', type=Path)
    args = parser.parse_args()
    run(args.output.resolve(), args.hosted_runtime)
