"""Record Cargo's actual release build for one portable executable, including build-host tools."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import subprocess
from urllib.parse import unquote


def build(command, target, binary, **options):
    process = subprocess.run([*command, '--message-format=json-render-diagnostics'],
                             stdout=subprocess.PIPE, check=True, **options)
    return from_messages(process.stdout, target, binary)


def from_messages(output, target, binary):
    """Apply the same checks to a captured cargo rustc stream from a cross-link."""
    name = binary.removesuffix('.exe')
    units = []
    native = {}
    executables = []
    messages = [json.loads(line) for line in output.splitlines() if line.strip()]
    if not messages or messages[-1] != {'reason': 'build-finished', 'success': True}:
        raise ValueError(f'Cargo did not finish building {binary}')
    for msg in messages:
        if msg['reason'] not in ('compiler-artifact', 'build-script-executed'):
            continue
        location, identity = msg['package_id'].rsplit('#', 1)
        if '@' in identity:
            package, version = identity.rsplit('@', 1)
        else:
            package, version = PurePosixPath(unquote(location)).name, identity
        key = f'{package} v{version}'
        if msg['reason'] == 'build-script-executed':
            if msg['linked_libs']:
                native[key] = sorted(msg['linked_libs'])
            continue
        if msg['profile']['test'] or not msg['filenames']:
            raise ValueError(f'Unexpected compiler artifact while building {binary}')
        filenames = [p.replace('\\', '/') for p in msg['filenames']]
        units.append(dict(package=key, targetName=msg['target']['name'], kinds=sorted(msg['target']['kind']),
                          features=sorted(msg['features']), compiledFor=sorted({
                              target if f'/{target}/release/' in p else 'host' for p in filenames})))
        if msg.get('executable'):
            path = msg['executable'].replace('\\', '/')
            if (path.rsplit('/', 1)[-1] != binary or f'/{target}/release/' not in path
                    or msg['target']['name'] != name or msg['target']['kind'] != ['bin']):
                raise ValueError(f'The compiler emitted an unexpected executable for {binary}')
            executables.append(key)
    if len(executables) != 1:
        raise ValueError(f'Expected the compiler output for {binary} exactly once')
    units.sort(key=lambda u: (u['package'], u['targetName'], u['kinds'], u['features'], u['compiledFor']))
    return dict(binary=binary, target=target, rootPackage=executables[0], units=units, nativeBuildDirectives=native)


def windows_worker(output, revision, target='x86_64-pc-windows-msvc'):
    name = 'immich-folder-watch-worker'
    import os
    import shutil
    import windows_codegen
    target_dir = Path(os.environ['CARGO_TARGET_DIR'])
    env, codegen, roots, _ = windows_codegen.release(os.environ, target=target, target_dir=target_dir)
    image = target_dir / target / 'release' / (name + '.exe')
    report = build(['cargo', 'build', '--frozen', '--release', '-p', 'immich-folder-watch', '--bin', name,
                    '--target', target], target, image.name, env=env)
    codegen.update(windows_codegen.verify_image(image, roots, target))
    shutil.copyfile(image, output / image.name)
    with (output / image.name).open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    receipt = dict(revision=revision, target=target, sha256=digest, compilerUnits=report, codegen=codegen)
    (output / 'build.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--windows-worker', type=Path, required=True)
    parser.add_argument('--revision', required=True)
    import windows_codegen
    parser.add_argument('--target', choices=windows_codegen.ARCHITECTURES, default=windows_codegen.TARGET)
    args = parser.parse_args()
    windows_worker(args.windows_worker, args.revision, args.target)
