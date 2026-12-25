"""Compile in a private Ubuntu 24.04 x64 userspace reconstructed from the local reviewed packages."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import portable_units


BASE = 'e77b6f10c2590cef872b33ee9f635a0e3fd1f57fb074c0e52b5c7f56147a0c86'
PACKAGES = 'ec71399ab21f40b918b414853d7878cfbff96353f326076a07beab64162d40db'


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def command(root, bindings, cwd, argv):
    args = ['bwrap', '--unshare-all', '--die-with-parent', '--new-session', '--clearenv',
            '--ro-bind', str(root), '/', '--proc', '/proc', '--dev', '/dev',
            '--tmpfs', '/tmp', '--tmpfs', '/run', '--dir', '/tmp/home']
    for host, guest, writable in bindings:
        (root / guest.lstrip('/')).mkdir(parents=True, exist_ok=True)
        args += ['--bind' if writable else '--ro-bind', str(host), str(guest)]
    for name, value in {'HOME': '/tmp/home', 'LANG': 'C.UTF-8', 'PATH': '/toolchain/bin:/usr/bin:/bin',
                        'CARGO_HOME': '/cargo', 'CARGO_NET_OFFLINE': 'true', 'CARGO_TARGET_DIR': '/build',
                        'CARGO_INCREMENTAL': '0'}.items():
        args += ['--setenv', name, value]
    return [*args, '--chdir', cwd, '--', *argv]


def compile(cache, work, source, target_dir, registry, source_inputs, options, revision, *, programs, consumer=False,
            units=None, consumer_units=None):
    origin = cache / 'gui-noble-native'
    archive = origin / 'ubuntu-base-24.04.5-amd64.tar.gz'
    packages = origin / 'root/var/cache/apt/compiler'
    hashes = {p.name: sha(p) for p in packages.glob('*.deb')}
    if (sha(archive) != BASE or len(hashes) != 108
            or hashlib.sha256(json.dumps(hashes, sort_keys=True, separators=(',', ':')).encode()).hexdigest() != PACKAGES):
        raise ValueError('The local Ubuntu base image or native compiler package set changed')
    root = work / 'ubuntu'
    root.mkdir()
    subprocess.run(['tar', '--no-same-owner', '--no-same-permissions', '--exclude=dev/*', '--exclude=./dev/*',
                    '-xzf', str(archive), '-C', str(root)], check=True)
    # Extract original packages into the disposable tree. The outer container only admits that tree for writing.
    unpack = command(root, [(root, '/build', True), (packages, '/debs', False)], '/tmp',
                     ['/bin/sh', '-ec', 'for p in /debs/*.deb; do dpkg-deb -x "$p" /build; done'])
    subprocess.run(unpack, check=True)
    if not (root / 'usr/bin/cc').exists():
        os.symlink('gcc', root / 'usr/bin/cc')
    workspace_hash = source_inputs['workerRegistry']
    vendor = cache / 'workspace-sources' / workspace_hash
    project = '/project/' + revision
    binds = [(source / 'rust', project + '/rust', False), (source / 'tools', project + '/tools', False),
             (vendor, project + '/artifacts/rust/workspace-sources/' + workspace_hash, False),
             (source / 'artifacts/rust/realtime-sources', project + '/artifacts/rust/realtime-sources', False),
             (cache / 'toolchain', '/toolchain', False), (registry, '/registry', False),
             (vendor / 'vendor', '/worker-registry', False),
             (source / 'artifacts/rust/realtime-sources/hyper-util', '/hyper-util', False),
             (source / 'tools/rust-qa/gui/artifacts/text', '/gui-text', False), (work / 'cargo', '/cargo', True)]
    cargo = ['/toolchain/bin/cargo', 'build', *options]
    manifests = ['rust/desktop/Cargo.toml'] if any(unit == 'desktop' for unit, _ in programs) else []
    if consumer:
        manifests.append('tools/rust-qa/desktop-consumer/Cargo.toml')
    for manifest in manifests:
        # Cargo runs in a cleared environment. Bind the desktop label to the
        # commit of the read-only source tree, including during an offline relink.
        compiler = cargo
        if manifest == 'rust/desktop/Cargo.toml':
            compiler = ['/usr/bin/env', 'IFW_BUILD_REVISION=' + revision, *cargo]
        desktop = command(root, [*binds, (target_dir / 'desktop', '/build', True)], project,
                          [*compiler, '--manifest-path', project + '/' + manifest,
                           '--config', 'source.crates-io.replace-with="reviewed-gui"',
                           '--config', 'source.reviewed-gui.directory="/registry"',
                           '--config', 'patch.crates-io.egui.path="/gui-text/egui"',
                           '--config', 'patch.crates-io.epaint.path="/gui-text/epaint"'])
        if units is not None and manifest == 'rust/desktop/Cargo.toml':
            units['immich-folder-watch'] = portable_units.build(desktop, 'x86_64-unknown-linux-gnu', 'immich-folder-watch')
        elif consumer_units is not None and manifest == 'tools/rust-qa/desktop-consumer/Cargo.toml':
            consumer_units.update(portable_units.build(desktop, 'x86_64-unknown-linux-gnu', 'job-notebook'))
        else:
            subprocess.run(desktop, check=True)
    worker_bins = []
    for unit, name in programs:
        if unit == 'worker':
            worker_bins.extend(['--bin', name])
    worker_binds = [*binds, (target_dir / 'worker', '/build', True)]
    worker = [*cargo, '-p', 'immich-folder-watch', '--config', 'source.reviewed-workspace.directory="/worker-registry"',
              '--config', 'patch.crates-io.hyper-util.path="/hyper-util"']
    if units is None:
        subprocess.run(command(root, worker_binds, project + '/rust', [*worker, *worker_bins]), check=True)
    else:
        for kind, name in programs:
            if kind == 'worker':
                cmd = command(root, worker_binds, project + '/rust', [*worker, '--bin', name])
                if name == 'immich-folder-watch-worker':
                    units[name] = portable_units.build(cmd, 'x86_64-unknown-linux-gnu', name)
                else:
                    subprocess.run(cmd, check=True)
    return {'name': 'Ubuntu 24.04.5 x64', 'baseSha256': BASE, 'compilerPackages': len(hashes),
            'compilerPackagesSha256': PACKAGES}
