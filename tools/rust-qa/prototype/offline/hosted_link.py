"""Replay both final links inside the isolated native Linux x64 archive reconstruction."""
import argparse
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch


def messages(data, image):
    """Keep the Cargo records needed for attribution, omitting diagnostics and build-script env."""
    records, rebuilt = [], []
    for line in data.splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        reason = item['reason']
        if reason == 'compiler-artifact':
            row = {k: item[k] for k in ('reason', 'package_id', 'features', 'filenames', 'executable', 'fresh')}
            row['target'] = {k: item['target'][k] for k in ('name', 'kind')}
            row['profile'] = {'test': item['profile']['test']}
            if item['fresh'] is False:
                rebuilt.append(item['executable'])
            elif item['fresh'] is not True:
                raise ValueError('Invalid Cargo freshness flag')
        elif reason == 'build-script-executed':
            row = {k: item[k] for k in ('reason', 'package_id', 'linked_libs', 'linked_paths', 'out_dir')}
        elif reason == 'build-finished':
            row = dict(reason=reason, success=item['success'])
        elif reason == 'compiler-message':
            continue
        else:
            raise ValueError('Unexpected Cargo record during relink')
        records.append(json.dumps(row, sort_keys=True) + '\n')
    if rebuilt != [str(image)]:
        raise ValueError('Expected exactly one newly linked Cargo executable: ' + image.name)
    return ''.join(records)


def relink(link, units, cache, role, invocation, receipt, evidence):
    package, name = link.PROGRAMS[role]
    command, options = invocation
    target = cache / 'prototype-release-target' / role
    image = target / link.TARGET / 'release' / name
    folder = evidence / name
    folder.mkdir()
    before = link.force_final_link(target, package, name)
    env = {**options['env'], 'LLD_REPRODUCE': str(folder / 'final-link.tar')}

    def observe(argv, **kwargs):
        if argv != [*command, '--message-format=json-render-diagnostics']:
            raise ValueError('Unexpected command during final link')
        result = subprocess.run(argv, **kwargs)
        with (folder / 'cargo.jsonl').open('x', encoding='utf-8') as stream:
            stream.write(messages(result.stdout, image))
        return result

    # Keep the original parser and Cargo flags. Observe only its single child process.
    with patch.object(units, 'subprocess', SimpleNamespace(PIPE=subprocess.PIPE, run=observe)):
        observed = units.build(command, link.TARGET, name, **{**options, 'env': env})
    if observed != receipt['compilerUnits'][name] or link.digest(image) != before:
        raise ValueError('Different compiler units or pre-strip ELF after relink: ' + name)
    shipped = receipt['executables'][name]['sha256']
    with tempfile.TemporaryDirectory(dir=evidence) as temp:
        return link.replay(folder, Path(temp), cache, name, before, shipped)


def capture(builder, link, evidence, package, argv):
    units = builder.portable_units
    compile_unit, build = units.build, builder.build
    roles = {name: role for role, (_, name) in link.PROGRAMS.items()}
    calls, proofs = {}, {}
    receipt = None

    def remember(command, target, binary, **options):
        env = options['env']
        if (target != link.TARGET or binary not in roles or binary in calls or 'LLD_REPRODUCE' in env
                or Path(env['CARGO_TARGET_DIR']) != builder.CACHE / 'prototype-release-target' / roles[binary]):
            raise ValueError('Expected one ordinary native build per product executable')
        calls[binary] = command, options
        return compile_unit(command, target, binary, **options)

    def audited_build(*args):
        nonlocal receipt
        # Both ordinary builds and strip operations finish before any diagnostic.
        # Reuse the still-live staging paths and the builder's exclusive Cargo lock.
        with patch.object(units, 'build', remember):
            receipt = build(*args)
        if (calls.keys() != roles.keys() or receipt['compilerUnits'].keys() != roles.keys()
                or receipt['executables'].keys() != roles.keys() or receipt['revision'] != argv[0]
                or receipt['target'] != link.TARGET or receipt['userspace']['name'] != 'native host'
                or receipt['profile'] != 'release' or receipt['strip'] != '--strip-all'):
            raise ValueError('Expected the native x64 desktop and worker compiler receipt')
        for name, role in roles.items():
            proofs[name] = relink(link, units, builder.CACHE, role, calls[name], receipt, evidence)
        return receipt

    with patch.object(builder, 'build', audited_build), patch.object(sys, 'argv', [builder.__file__, *argv]):
        builder.main()
    compiler = package / 'compiler.json'
    if proofs.keys() != roles.keys() or json.loads(compiler.read_bytes()) != receipt:
        raise ValueError('Missing replay or changed portable compiler receipt')
    # index_hosted verifies these files against their actual archive members.
    return dict(revision=argv[0], target=link.TARGET, archiveSha256=link.digest(package / link.ARCHIVE),
                compilerReceiptSha256=link.digest(compiler), programs=proofs)


def arguments(argv):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--evidence', required=True, type=Path)
    parser.add_argument('args', nargs=argparse.REMAINDER)
    wrapper = parser.parse_args(argv)
    if wrapper.args[:1] != ['--']:
        parser.error('Separate the original build_linux.py arguments with --')
    original = argparse.ArgumentParser(allow_abbrev=False)
    original.add_argument('revision')
    original.add_argument('--arch', choices=('x86_64',), required=True)
    original.add_argument('--consumer', action='store_true', required=True)
    original.add_argument('--replay-stage', required=True)
    original.add_argument('--notices', type=Path, required=True)
    original.add_argument('--output', type=Path, required=True)
    original.add_argument('--jobs', type=int)
    args = wrapper.args[1:]
    build = original.parse_args(args)
    if (args[0] != build.revision or not re.fullmatch('[0-9a-f]{40}', build.revision)
            or build.replay_stage != 'ifw-prototype-build-' + build.revision[:8]):
        parser.error('Expected the full candidate revision and its original staging directory')
    return wrapper.evidence.resolve(), build.output.resolve(), args


def preflight(evidence, package, targets):
    if (os.getenv('CARGO_NET_OFFLINE') != 'true' or 'LLD_REPRODUCE' in os.environ
            or {name for _, name in socket.if_nameindex()} != {'lo'}):
        raise ValueError('Run in the offline replay namespace')
    paths = {evidence, package, targets}
    if len(paths) != 3 or any(os.path.lexists(p) or paths.intersection(p.parents) for p in paths):
        raise ValueError('Expected separate fresh replay, evidence and output directories')


def main():
    evidence, package, argv = arguments(sys.argv[1:])
    project = Path.cwd()
    proto = project / 'tools/rust-qa/prototype'
    audit = Path(__file__).resolve().parent
    cache = project / 'artifacts/rust'
    targets = cache / 'prototype-release-target'
    preflight(evidence, package, targets)
    # Only the three audit scripts are mounted beside this file. Resolve all original
    # compiler and linker helpers against the restored candidate checkout.
    sys.path[:0] = [str(proto), str(audit), str(proto / 'offline')]
    import build_linux
    import native_link
    import native_link_map
    import linked_objects

    if (build_linux.CACHE != cache or Path(native_link.__file__).parent != proto / 'offline'
            or any(Path(m.__file__).parent != audit for m in (native_link_map, linked_objects))):
        raise ValueError('Unexpected candidate or audit helper location')
    evidence.mkdir(mode=0o700, parents=True)
    result = capture(build_linux, native_link, evidence, package, argv)
    native_link.write_json(evidence / 'result.json', result)
    native_link_map.index_hosted(evidence, targets, cache / 'toolchain', package)
    checked = linked_objects.verify_hosted(evidence, targets, project, package)
    native_link.write_json(evidence / 'linked-objects.json', checked)


if __name__ == '__main__':
    main()
