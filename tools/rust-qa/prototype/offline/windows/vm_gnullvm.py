"""Check six Windows VM tools built under isolated Linux against the archived e2845a6c files."""
import argparse
import json
from pathlib import Path
import sys
import tempfile
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1]))
try:
    import workspace_gnullvm as suite
    import portable_units
finally:
    del sys.path[:2]

EXTRA = ('immich_folder_watch_worker', 'immich_folder_watch_upgrade', 'msi_session_endpoint',
         'ifw_realtime_probe')

check = suite.check
sha = suite.probe.sha
MSVC = 'x86_64-pc-windows-msvc'
ORIGINALS = {
    '17383396239.zip': 'df54fc11899f524de274dc92bb23b12378dfd7e7b9d2f44fa3ceaf6bb82b68c5',
    '17383112566.zip': 'd13af7d5e5bff0b4edff99a60742d80949eeb0ae9c8a56ca139169cb534bc02d',
    '17382982861.zip': 'b21323f92f9ede24f4aeb44f48718effb6677b64f5253a96fa18527689bc11b5',
    '17382219864.zip': 'e275e6ceb5902267a6a35a04dd4a1d03b29dd768783317fc5412e16cb4e9b0a1',
}
PROGRAMS = {
    'worker': ('17383396239.zip', 'immich-folder-watch-worker'),
    'upgrade': ('17383112566.zip', 'immich-folder-watch-upgrade'),
    'endpoint': ('17382219864.zip', 'msi-session-endpoint'),
    'http': ('17382982861.zip', 'ifw-http-unit'),
    'unit': ('17382982861.zip', 'ifw-realtime-unit'),
    'probe': ('17382982861.zip', 'ifw-realtime-probe'),
}
FILTERED = {
    'tools/rust-qa/audit-graph.py': '2555014d81090f4ce590edca8ab3337f6bbfd95159d3ae53fcf32b93c42d3a68',
    'tools/rust-qa/check-toolchain.py': '9631220cb23b3927d925b4fc9784c03a40c0fd756a05bc4d8d9de1ce9886a089',
    'tools/rust-qa/yaml/prepare.py': '39eafa9ff05a4508bfe3bd7ce103b8c7dbe563e24e98b0629c28f52652942733',
}


def sources(project, reference, changes):
    differences = {}
    for path, digest in reference.items():
        fresh = sha(project / path)
        if fresh != digest:
            differences[path] = fresh
    check(differences == changes, 'Different VM source projection')
    return len(reference) - len(changes)


def original(extra, role, project, dest):
    archive, name = PROGRAMS[role]
    filename = name + '.exe'
    with ZipFile(extra / archive) as z:
        dest.write_bytes(z.read(filename))
        if role in ('unit', 'http', 'probe'):
            report = json.loads(z.read('result.json'))
            check(report['passed'] and report['mode'] == 'build-only' and report['head'] == suite.REVISION
                  and report['target'] == MSVC and report['outputs'][filename] == sha(dest),
                  'Different realtime reference')
            check(sources(project, report['sourceFiles'], FILTERED) == 105, 'Missing realtime inputs')
            if role != 'probe':
                key = 'unit-build.txt' if role == 'unit' else 'http-unit-build.txt'
                return b'\n'.join(line for line in z.read(key).splitlines() if line.startswith(b'{'))
        else:
            report = json.loads(z.read('build.json'))
            check(report['revision'] == suite.REVISION and report['target'] == MSVC and
                  report.get('sha256', report.get('executableSha256')) == sha(dest), 'Different VM reference')
            if role == 'endpoint':
                check(sources(project, report['sources'], {}) == 5, 'Missing endpoint sources')
            if role == 'worker':
                return report['compilerUnits']


def worker_units(stream, receipt):
    current = portable_units.from_messages(stream, suite.TARGET, receipt['binary'])
    expected = [dict(unit, compiledFor=[suite.TARGET if t == MSVC else t for t in unit['compiledFor']])
                for unit in receipt['units']]
    check(current == dict(receipt, units=expected, target=suite.TARGET), 'Different VM worker units')
    return len(expected)


def executable(work, role, reference):
    if role == 'endpoint':
        return work / 'msi_session_endpoint.exe', None
    stream = (work / (role + '.jsonl')).read_bytes()
    if role in ('unit', 'http'):
        count, pairs = suite.compare(reference, stream)
        (_, path), = pairs.values()
        return suite.check_executable(work, path, 'debug'), count
    name = PROGRAMS[role][1] + '.exe'
    if role == 'worker':
        count = worker_units(stream, reference)
    else:
        count = len(portable_units.from_messages(stream, suite.TARGET, name)['units'])
    return suite.check_executable(work, suite.WORK / 'target' / suite.TARGET / 'release' / name, 'release'), count


def verify(plain, observed, kit, extra):
    for name, digest in ORIGINALS.items():
        check(sha(extra / name) == digest, 'Different VM archive ' + name)
    check(sha(kit / 'kit.json') == '2edaf65c083701c8d0131296abd40e3a4882fcb09459d0a41ca527b64cac2afa',
          'Different filtered kit')
    rebuild = kit.parent / 'rebuild'
    check(sha(rebuild / 'sources.json') == 'd0efedc6a35d7a83a1bed3f2c8af908e699875de4c197dd8573056a6c6fa7c81',
          'Different source projection')
    inputs, objects = suite.static_inputs(kit)
    captures = {}
    for path in (observed / 'captures').iterdir():
        record = json.loads(path.read_bytes())
        check(record['sha256'] not in captures and path.name.endswith('.exe.json'), 'Duplicate VM capture')
        captures[record['sha256']] = record
    programs = {}
    with tempfile.TemporaryDirectory() as tmp:
        old = Path(tmp) / 'reference.exe'
        for role in PROGRAMS:
            reference = original(extra, role, rebuild / 'project', old)
            bare, count = executable(plain, role, reference)
            traced, repeated = executable(observed, role, reference)
            digest = sha(bare)
            check(count == repeated and bare.name == traced.name and digest == sha(traced), 'Different VM builds')
            check(digest in captures, 'Missing matching VM capture')
            capture = captures.pop(digest)
            extra_math = suite.check_capture(capture, digest, inputs, objects)
            check(not extra_math, 'Unexpected extra VM math object')
            programs[role] = dict(name=bare.name, sha256=digest, original=suite.imports(old, False),
                                  originalSha256=sha(old), current=suite.imports(bare, True), cargoArtifacts=count,
                                  files=capture['files'], entries=capture['entries'], isnan=extra_math,
                                  nativeInputs=len(capture['inputs']), objectNames=len(capture['objects']))
    check(not captures, 'Unexpected VM capture')
    return dict(revision=suite.REVISION, target=suite.TARGET, programs=programs, distributionApproved=False)


if __name__ == '__main__':
    if sys.argv[1:2] == ['capture']:
        suite.capture(sys.argv[2:], EXTRA)
        raise SystemExit()
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('plain', 'observed', 'kit', 'extra'):
        parser.add_argument(name, type=Path)
    print(json.dumps(verify(**vars(parser.parse_args())), indent=2, sort_keys=True))
