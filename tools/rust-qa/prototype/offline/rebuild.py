"""Replay a portable x64 build in a new directory, without a network or developer cache."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tarfile
import tempfile

KIT = Path(__file__).resolve().parent
TARGET = 'x86_64-unknown-linux-gnu'
ARCHIVE = 'immich-folder-watch-linux-x64.tar.gz'


def digest(path):
    with path.open('rb') as data:
        return hashlib.file_digest(data, 'sha256').hexdigest()


def run(argv, **kwargs):
    subprocess.run(argv, check=True, **kwargs)


def checked_manifest():
    data = json.loads((KIT / 'kit.json').read_bytes())
    files = data['files']
    actual = set()
    for path in KIT.rglob('*'):
        if path.is_symlink():
            raise ValueError(f'Unexpected symlink in the input kit: {path.name}')
        if path.is_file() and path != KIT / 'kit.json':
            key = path.relative_to(KIT).as_posix()
            if key not in files or digest(path) != files[key]:
                raise ValueError(f'Unexpected or changed input: {key}')
            actual.add(key)
        elif not path.is_dir() and path != KIT / 'kit.json':
            raise ValueError(f'Unexpected file type in the input kit: {path.name}')
    if actual != files.keys() or data['target'] != TARGET:
        raise ValueError('An original input is missing, or the kit is for a different platform')
    return data


def prepare(repo, manifest):
    revision = manifest['revision']
    repo.mkdir()
    run(['git', 'init', '--quiet', '--template=', str(repo)])
    (repo / '.git/shallow').write_text(revision + '\n')
    with (KIT / 'project.pack').open('rb') as pack:
        run(['git', 'index-pack', '--stdin'], cwd=repo, stdin=pack)
    run(['git', 'checkout', '--quiet', '--detach', revision], cwd=repo)
    projection = repo / 'tools/rust-qa/prototype/offline/projection.py'
    if projection.is_file():
        runpy.run_path(str(projection))['verify'](manifest)
    elif 'projectedArchives' in manifest['inputs']:
        raise ValueError('Unexpected projection in a historical source kit')
    # The restored checkout owns its generated trees. Only the original input
    # kit is mounted read-only and can be reused for another independent build.
    cache = repo / 'artifacts/rust'
    shutil.copytree(KIT / 'inputs/artifacts', repo / 'artifacts')
    origin = KIT / 'inputs' / manifest['toolchainArchive']
    dist_root = origin.name.removesuffix('.tar.xz')
    components = ['install.sh', 'rust-installer-version', 'components', 'rustc', 'cargo', 'rust-std-' + TARGET]
    with tempfile.TemporaryDirectory() as work:
        run(['tar', '-xf', origin, '-C', work, *[dist_root + '/' + part for part in components]])
        run(['sh', str(Path(work) / dist_root / 'install.sh'), '--prefix=' + str(cache / 'toolchain'),
             '--disable-ldconfig', '--components=rustc,cargo,rust-std-' + TARGET])
    os.environ['PATH'] = str(cache / 'toolchain/bin') + os.pathsep + os.environ['PATH']
    os.environ['CARGO_NET_OFFLINE'] = 'true'
    qa = repo / 'tools/rust-qa'
    env = {**os.environ, 'PYTHONPATH': str(qa)}
    run([sys.executable, '-B', '-c', 'from gui import source_profile; from gui.startup import vendor; '
         'source_profile.prepare(fetch=False); source_profile.validate(); '
         'vendor.compiler_directory(source_profile.ROOT / "artifacts/rust/assessment-cache/registry")'], cwd=repo, env=env)
    run([sys.executable, '-B', qa / 'workspace_sources.py', TARGET, '--archive-home', cache / 'assessment-cache',
         '--output', '/work/worker-inputs.json'], cwd=repo / 'rust', stdout=subprocess.DEVNULL)


def notice_args(repo, manifest):
    inputs = manifest['inputs']
    if inputs['notices']:
        return []  # Historical packagers use their original defaults.
    return ['--notices', repo / inputs['noticeInventory']]


def rebuild_flatpak(repo, archive, manifest, work):
    from bundle_time import bundle_time

    original = manifest['flatpak']
    with tempfile.TemporaryDirectory(dir=work) as temporary:
        stage = Path(temporary) / 'flatpak'
        run([sys.executable, '-B', repo / 'tools/rust-qa/prototype/flatpak/build.py',
             '--archive', archive, '--sha256', manifest['linuxArchiveSha256'],
             '--revision', manifest['revision'], '--output', stage, *notice_args(repo, manifest)], cwd=repo)
        package = stage / 'immich-folder-watch.flatpak'
        # Older Flatpak packagers recorded the wall clock in the outer bundle.
        # Reproduce that exact field without changing the commit or payload.
        bundle_time(package, original['ref'], expected_commit=original['commit'],
                    timestamp=original['timestamp'])
        if digest(package) != original['sha256']:
            raise ValueError('The rebuilt Flatpak differs from the original bundle')
        imported = Path(temporary) / 'reimport'
        run(['ostree', f'--repo={imported}', 'init', '--mode=archive'])
        run(['flatpak', 'build-import-bundle', imported, package])
        commit = subprocess.check_output(['ostree', f'--repo={imported}', 'rev-parse', original['ref']],
                                         text=True).strip()
        if commit != original['commit']:
            raise ValueError('The rebuilt Flatpak imported a different commit')
        receipt = json.loads((stage / 'build.json').read_bytes())
        receipt['bundleSha256'] = original['sha256']
        receipt['bundleTimestamp'] = original['timestamp']
        receipt['flatpakVersion'] = subprocess.check_output(['flatpak', '--version'], text=True).strip()
        receipt['ostreeVersion'] = subprocess.check_output(['ostree', '--version'], text=True).strip()
        (stage / 'build.json').write_text(json.dumps(receipt, indent=2) + '\n')
        stage.rename(work / 'flatpak-linux-x64')
        return original['sha256']


def rebuild(jobs):
    manifest = checked_manifest()
    work = Path('/work')
    repo = work / 'project'
    prepare(repo, manifest)
    target = work / 'cargo-target'
    if target.exists():
        raise ValueError('The compiler target directory must be new')
    output = work / 'linux-x64'
    run([sys.executable, '-B', repo / 'tools/rust-qa/prototype/build_linux.py', manifest['revision'],
         '--ubuntu', '--target-dir', target, '--output', output, '--jobs', str(jobs),
         *notice_args(repo, manifest)], cwd=repo)
    image = output / ARCHIVE
    with tarfile.open(image, mode='r:gz') as package:
        members = {Path(m.name).name: hashlib.sha256(package.extractfile(m).read()).hexdigest()
                   for m in package if m.isfile()}
    result = dict(revision=manifest['revision'], target=manifest['target'], archiveSha256=digest(image),
                  archiveExpected=manifest['linuxArchiveSha256'], members=members,
                  changedMembers=sorted(k for k in members.keys() | manifest['packageMembers'].keys()
                                        if members.get(k) != manifest['packageMembers'].get(k)),
                  cleanCargoTarget=True, sizeofArchive=image.stat().st_size)
    (work / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
    if result['changedMembers'] or result['archiveSha256'] != result['archiveExpected']:
        raise ValueError('Clean rebuild differs from the original package. See result.json.')
    print('Reproduced', image.name, result['archiveSha256'])
    if 'flatpak' in manifest:
        result['flatpakSha256'] = rebuild_flatpak(repo, image, manifest, work)
        (work / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
        print('Reproduced immich-folder-watch.flatpak', result['flatpakSha256'])


def sandbox():
    # Restrict the entire replay, including preparation and packaging. Cargo's
    # offline flag alone would still allow arbitrary access by build helpers.
    cmd = ['bwrap', '--unshare-all', '--die-with-parent', '--new-session', '--clearenv',
           '--ro-bind', '/usr', '/usr', '--ro-bind', '/etc', '/etc', '--proc', '/proc', '--dev', '/dev',
           '--tmpfs', '/tmp', '--tmpfs', '/run', '--dir', '/home/builder',
           # Flatpak uses an anonymous file in /var/tmp when importing the bundle.
           '--dir', '/var', '--tmpfs', '/var/tmp']
    for path in ('/bin', '/lib', '/lib64', '/sbin'):
        if Path(path).exists():
            cmd.extend(['--ro-bind', path, path])
    env = {'HOME': '/home/builder', 'LANG': 'C.UTF-8', 'PATH': '/usr/bin:/bin',
           'GIT_CONFIG_NOSYSTEM': '1', 'GIT_CONFIG_GLOBAL': '/dev/null', 'PYTHONDONTWRITEBYTECODE': '1',
           'CARGO_HOME': '/work/preparation-cargo', 'CARGO_INCREMENTAL': '0'}
    for key, value in env.items():
        cmd.extend(['--setenv', key, value])
    return cmd


def isolated(output, jobs):
    if output.resolve().is_relative_to(KIT):
        raise ValueError('Choose a build directory outside the reusable source kit')
    output.mkdir(parents=True, exist_ok=False)
    run([*sandbox(), '--ro-bind', KIT, '/kit', '--bind', output.resolve(), '/work', '--chdir', '/work',
         '--', '/usr/bin/python3', '-B', '/kit/rebuild.py', '--inside', '--jobs', str(jobs)])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--output', type=Path, help='new build directory on a disk with at least 8 GiB free')
    group.add_argument('--inside', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--jobs', type=int, default=2)
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error('Choose a positive number of parallel compiler jobs')
    if args.inside:
        rebuild(args.jobs)
    else:
        isolated(args.output, args.jobs)
