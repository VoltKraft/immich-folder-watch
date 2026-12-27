"""Private offline comparison of the windows-rs libraries in the filtered e2845a6c source kit."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import tomllib

QA = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(QA / 'windows-imports'))
import inputs
import run

sys.path.insert(0, str(Path(__file__).resolve().parent))
from coff_inputs import archive_members

UPSTREAM = '892494b5b1e5f1f63b9cd229074c048f184b33c07d5dda87f015308261e44329'
KIT = 'da03ac19aaedfb1b821fef970c82ca291cce92cf0ee58268be81ef6ff894573a'
LLVM = '7f4e94c4c3a22644d55d161c15c3c0cb4aae2373a83af87e460bb8c0af7058be'
TARGETS = ('aarch64_gnullvm', 'aarch64_msvc', 'i686_gnu', 'i686_gnullvm', 'i686_msvc',
           'x86_64_gnu', 'x86_64_gnullvm', 'x86_64_msvc')
SELECTION = 'eb6b8f174f2ae0c49b54e54bd991c6a6997f7dbc9d94b3de0a956b354026fbda'
EXPECTED = {
    'aarch64_gnullvm': 'cd18bd02383f76d06385b08252519dc0244b56db48f40ac3f5a30dbc376156bc',
    'i686_gnullvm': '3c4f19addd23d359f1ec7664e902ce3cc587e526cd24c6e6f9ed183678295e1f',
    'x86_64_gnullvm': '7d7617eae9e20e8026c39861f3c59906772bc8370996b9de45d12f53e4c78465',
}
TOOL = 'crates/tools/gnu/'
GENERATOR = TOOL + 'src/main.rs'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def library(target):
    return 'lib/' + ('windows.0.52.0.lib' if target.endswith('_msvc') else 'libwindows.0.52.0.a')


def references(upstream):
    names = {TOOL + 'Cargo.toml', TOOL + 'readme.md', GENERATOR, 'license-mit', 'license-apache-2.0'}
    names.update(f'crates/targets/{target}/{library(target)}' for target in TARGETS)
    result = {}
    with tarfile.open(upstream, 'r|gz') as archive:
        for entry in archive:
            name = entry.name.removeprefix('windows-rs-' + inputs.REVISION + '/')
            if name in names:
                require(entry.isfile() and name not in result, 'Unexpected Microsoft source member')
                result[name] = archive.extractfile(entry).read()
    require(result.keys() == names, 'Incomplete Microsoft source')
    return result


def compare(target, files, reference):
    path = 'crates/targets/' + target
    require(json.loads(files['.cargo_vcs_info.json']) == dict(git=dict(sha1=inputs.REVISION), path_in_vcs=path),
            'Different repository or target')
    for notice in ('license-mit', 'license-apache-2.0'):
        require(files[notice] == reference[notice], 'Different Microsoft notice')
    name = library(target)
    require(files[name] == reference[path + '/' + name], 'Different import library')
    return sha(files[name])


def registry(kit, reference):
    digests = {}
    with tarfile.open(kit, 'r:') as source:
        for target in TARGETS:
            crate = f'windows_{target}-0.52.6'
            path = 'inputs/artifacts/rust/assessment-cache/registry/cache/reviewed/' + crate + '.crate'
            data = source.extractfile(path).read()
            with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as package:
                files = {item.name.removeprefix(crate + '/'): package.extractfile(item).read()
                         for item in package if item.isfile()}
            digests[target] = compare(target, files, reference)
        with tarfile.open(fileobj=source.extractfile('desktop-vendor.tar'), mode='r:') as desktop:
            for target in TARGETS:
                path = f'windows_{target}-0.52.6/'
                for name in (library(target), 'license-mit', 'license-apache-2.0'):
                    expected = digests[target] if name.startswith('lib/') else sha(reference[name])
                    require(sha(desktop.extractfile(path + name).read()) == expected, 'Changed desktop input')
    return digests


def ordered_members(path):
    return [entry for entry in archive_members(path) if entry['name'] not in ('/', '//')]


def gnu_format(folder, archiver):
    # LLVM 23 defaults to COFF. The original windows-rs build used the GNU archive index.
    script = b'CREATE rebuilt.a\nADDLIB libwindows.0.52.0.a\nSAVE\nEND\n'
    subprocess.run([archiver, '--format=gnu', '-M'], cwd=folder, input=script, check=True, timeout=60)
    original = ordered_members(folder / 'libwindows.0.52.0.a')
    rebuilt = folder / 'rebuilt.a'
    require(len(original) == 21664 and original == ordered_members(rebuilt), 'Changed import members')
    return inputs.sha(rebuilt)


def selection(upstream, reference, work):
    # Reuse the reviewed WinMD and baseline selection. Keep the two original generators separate.
    prior = inputs.BASE
    (work / 'input').mkdir()
    (work / 'input/windows-rs-db06b51.tar.gz').symlink_to(upstream)
    source = work / 'source'
    try:
        inputs.BASE = work
        inputs.upstream(source, False, None)
    finally:
        inputs.BASE = prior
    for name in (TOOL + 'Cargo.toml', TOOL + 'readme.md', GENERATOR):
        path = source / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(reference[name])
    bundle = work / 'sources.tar'
    inputs.source_bundle(source, bundle)
    require(inputs.sha(bundle) == SELECTION, 'Changed source selection')
    return bundle


def regenerate(bundle, llvm, work):
    require(inputs.sha(bundle) == SELECTION, 'Use the exact source selection')
    source = work / 'regenerate'
    source.mkdir()
    with tarfile.open(bundle, 'r:') as archive:
        archive.extractall(source, filter='data')
    manifest = source / TOOL / 'Cargo.toml'
    compiler, _, host = run.rust_tools(work)
    require(host == 'x86_64-unknown-linux-gnu', 'Use the Linux x64 build host')
    tools = work / 'llvm'
    tools.mkdir()
    subprocess.run(['tar', '-xJf', llvm, '--strip-components=1', '-C', tools], check=True)
    env = dict(PATH=f'{tools}/bin:/usr/bin:/bin', HOME=str(work), LC_ALL='C.UTF-8')
    tables, args = run.read_metadata(compiler, source, work)
    version = tomllib.loads(manifest.read_text(encoding='utf-8'))['package']['version']
    require(version == '0.52.0', 'Unexpected GNU import generator')
    generator = work / 'generator'
    run.run([compiler, *args, source / GENERATOR, '-o', generator], work,
            env=dict(env, CARGO_PKG_VERSION=version))
    selected = [target for target in TARGETS if target.endswith('_gnullvm')]
    run.run([generator, *selected], work, env=env)
    rebuilt = {target: gnu_format(work / 'crates/targets' / target / 'lib', tools / 'bin/llvm-ar')
               for target in selected}
    return dict(rebuilt=rebuilt, libraries=len(tables), signatures=sum(map(len, tables.values())),
                sourceTarSha256=inputs.sha(bundle))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest='mode', required=True)
    prepare = modes.add_parser('select', help='Compare all eight libraries and save only the reviewed sources')
    prepare.add_argument('kit', type=Path)
    prepare.add_argument('upstream', type=Path)
    build = modes.add_parser('rebuild', help='Recreate the three GNU LLVM libraries without the original binaries')
    build.add_argument('llvm', type=Path)
    for mode in (prepare, build):
        mode.add_argument('bundle', type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        if args.mode == 'select':
            require(inputs.sha(args.kit) == KIT and inputs.sha(args.upstream) == UPSTREAM, 'Changed source input')
            reference = references(args.upstream)
            digests = registry(args.kit, reference)
            require(all(digests[key] == value for key, value in EXPECTED.items()), 'Unexpected library reference')
            bundle = selection(args.upstream.resolve(), reference, Path(work))
            with args.bundle.open('xb') as stream:
                stream.write(bundle.read_bytes())
            print(json.dumps(digests, sort_keys=True))
        else:
            require(inputs.sha(args.llvm) == LLVM, 'Unexpected LLVM toolchain')
            result = regenerate(args.bundle, args.llvm, Path(work))
            require(result['rebuilt'] == EXPECTED, 'Different regenerated libraries')
            print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
