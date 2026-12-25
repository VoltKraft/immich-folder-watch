"""Record and replay the final ELF link of an archived ordinary Linux x64 build."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
from unittest.mock import patch

from rebuild import ARCHIVE, TARGET, digest, sandbox

PROGRAMS = {'desktop': ('immich-folder-watch-desktop', 'immich-folder-watch'),
            'worker': ('immich-folder-watch', 'immich-folder-watch-worker')}


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + '\n', encoding='utf-8')


def original(build, kit, archive_sha):
    verified = json.loads((build / 'result.json').read_bytes())
    manifest = json.loads((kit / 'kit.json').read_bytes())
    package = build / 'linux-x64'
    if (verified.get('changedMembers') != [] or manifest['target'] != TARGET or
            not archive_sha == manifest['linuxArchiveSha256'] == verified['archiveSha256'] == digest(package / ARCHIVE)):
        raise ValueError('The completed offline build must reproduce the selected archive exactly')
    files = {'compiler.json', *(p[1] for p in PROGRAMS.values())}
    packed = {}
    prefix = ARCHIVE.removesuffix('.tar.gz') + '/'
    with tarfile.open(package / ARCHIVE, 'r|gz') as archive:
        for member in archive:
            name = member.name.removeprefix(prefix)
            if member.name != prefix + name or name not in files:
                continue
            if name in packed or not member.isfile():
                raise ValueError('Unexpected packaged input: ' + name)
            with archive.extractfile(member) as stream:
                packed[name] = hashlib.file_digest(stream, 'sha256').hexdigest()
    for name in files:
        if not packed.get(name) == digest(package / name) == manifest['packageMembers'][name]:
            raise ValueError('Different portable program or compiler receipt: ' + name)
    compiler = json.loads((package / 'compiler.json').read_bytes())
    if not manifest['revision'] == compiler['revision'] == verified['revision']:
        raise ValueError('Different source revisions')
    return manifest, compiler


def force_final_link(target, package, program):
    release = target / TARGET / 'release'
    artifact, = (release / 'build' / package).glob('*/out/' + program.replace('-', '_'))
    published = release / program
    before = digest(published)
    if digest(artifact) != before:
        raise ValueError('The cached root program differs from its Cargo artifact')
    published.unlink()
    artifact.unlink()
    return before


def capture(args):
    build, kit, output = Path('/original'), Path('/kit'), Path('/evidence')
    manifest, receipt = original(build, kit, args.archive_sha256)
    repo = build / 'project'
    qa = repo / 'tools/rust-qa'
    sys.path[:0] = [str(qa / 'prototype'), str(qa)]
    import build_linux
    import ubuntu_build
    import portable_units
    from gui import source_profile
    from gui.startup import vendor

    cache = repo / 'artifacts/rust'
    registry = vendor.compiler_directory(cache / 'assessment-cache/registry')
    source_profile.validate()
    revision = manifest['revision']
    with tempfile.TemporaryDirectory(dir=output) as temp:
        work = Path(temp)
        source = work / 'source'
        if build_linux.stage_source(revision, source, work) != manifest['sourceArchiveSha256']:
            raise ValueError('The archived product source differs')
        shutil.copytree(cache / 'realtime-sources/hyper-util', source / 'artifacts/rust/realtime-sources/hyper-util')
        targets = work / 'targets'
        targets.mkdir()
        (work / 'cargo').mkdir()
        programs = []
        before = {}
        for role in PROGRAMS if args.program == 'both' else [args.program]:
            package, name = PROGRAMS[role]
            programs.append((role, name))
            target = targets / role
            subprocess.run(['cp', '--reflink=always', '-a', build / 'cargo-target' / role, target], check=True)
            before[name] = force_final_link(target, package, name)
            (output / name).mkdir()
        ordinary = portable_units.build

        def observe(command, target, binary):
            # LLD_REPRODUCE is diagnostic-only. Cargo and rustc receive their original build arguments.
            split = command.index('--')
            instrumented = [*command[:split], '--setenv', 'LLD_REPRODUCE', '/build/final-link.tar', *command[split:]]
            log = output / binary / 'cargo.jsonl'
            tee = ['/bin/sh', '-ec', 'log=$1; shift; "$@" > "$log"; cat "$log"', 'observe', log]
            return ordinary([*tee, *instrumented], target, binary)

        units = {}
        with patch.object(portable_units, 'build', observe):
            ubuntu_build.compile(cache, work, source, targets, registry, receipt['sources'],
                                 ['--frozen', '--release', '--target', TARGET, '--jobs', '1'], revision,
                                 programs=programs, units=units)
        results = {}
        for role, name in programs:
            folder = output / name
            target = targets / role
            if (units[name] != receipt['compilerUnits'][name] or
                    digest(target / TARGET / 'release' / name) != before[name]):
                raise ValueError('The observed link differs from the original Cargo build: ' + name)
            reproduction = folder / 'final-link.tar'
            (target / 'final-link.tar').rename(reproduction)
            results[name] = replay(folder, work, cache, name, before[name], manifest['packageMembers'][name])
        write_json(output / 'result.json', dict(revision=revision, target=TARGET, archiveSha256=args.archive_sha256,
                                                compilerReceiptSha256=manifest['packageMembers']['compiler.json'],
                                                programs=results))


def replay(folder, work, cache, name, unstripped_sha, shipped_sha):
    reproduction = folder / 'final-link.tar'
    replay_dir = work / (name + '-replay')
    replay_dir.mkdir()
    with tarfile.open(reproduction) as archive:
        archive.extractall(replay_dir, filter='data')
    root, = replay_dir.iterdir()
    linker = cache / 'toolchain/lib/rustlib' / TARGET / 'bin/rust-lld'
    replayed = root / 'replayed'
    cmd = [linker, '-flavor', 'gnu', '@response.txt', '-o', replayed,
           '-Map=' + str(folder / 'link.map'), '--why-extract=' + str(folder / 'why-extract.tsv'),
           '--print-archive-stats=' + str(folder / 'archive-stats.tsv')]
    # The reproducer records the original input paths relative to its root.
    subprocess.run(cmd, check=True, cwd=root)
    stripped = root / 'stripped'
    subprocess.run(['strip', '--strip-all', '-o', stripped, replayed], check=True)
    if digest(replayed) != unstripped_sha or digest(stripped) != shipped_sha:
        raise ValueError('Replayed final link differs from the original program: ' + name)
    for file in ('response.txt', 'version.txt'):
        shutil.copyfile(root / file, folder / file)
    return dict(preStripSha256=unstripped_sha, shippedSha256=shipped_sha, linkerSha256=digest(linker),
                linkerVersion=(root / 'version.txt').read_text().strip(),
                outputs={p.name: digest(p) for p in sorted(folder.iterdir())})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--kit', type=Path)
    parser.add_argument('--build-dir', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--archive-sha256', required=True)
    parser.add_argument('--program', choices=('both', *PROGRAMS), default='both')
    parser.add_argument('--inside', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.inside:
        capture(args)
        return
    if not (args.output and args.kit and args.build_dir):
        parser.error('Supply the extracted source kit, completed offline build and fresh output directory')
    output, source, build = args.output.resolve(), args.kit.resolve(strict=True), args.build_dir.resolve(strict=True)
    if any(output.is_relative_to(p) for p in [source, build]):
        parser.error('Choose an output outside the original source kit and build')
    output.mkdir(parents=True, exist_ok=False)
    here = Path(__file__).resolve().parent
    subprocess.run([*sandbox(), '--ro-bind', source, '/kit', '--ro-bind', build, '/original',
                    '--ro-bind', here, '/audit', '--bind', output, '/evidence', '--chdir', '/evidence', '--',
                    '/usr/bin/python3', '-B', '/audit/native_link.py', '--inside', '--archive-sha256',
                    args.archive_sha256, '--program', args.program], check=True)


if __name__ == '__main__':
    main()
