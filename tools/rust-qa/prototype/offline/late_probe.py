"""Read only the pinned late Windows ARM64 transport artifacts. Never execute a probe."""
import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
import struct
import subprocess
import sys
import tarfile
from zipfile import Path as ZipPath, ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / 'tools/rust-qa/windows-imports'))
try:
    from formats import pe_imports
finally:
    sys.path.pop(0)

REPORT = 'ce1c8abf23a35252081ca7d747b28e32a6edfeca4d0e23dcd2b6143c50a60a03'
GRAPH = '712496a7b86c7a2a6fbd58585ff8ac3caf7d5143db29dbbaf9c267c4b22db799'
TARGET = 'aarch64-pc-windows-msvc'
EXE = 'ifw-realtime-probe.exe'
LICENSE = '8486a10c4393cee1c25392769ddd3b2d6c242d6ec7928e1414efff7dfb2f07ef'
CRLF = {'tools/rust-qa/audit-graph.py', 'tools/rust-qa/check-toolchain.py'}
SCOPE = b"""Private notice inputs for nine historical ARM64 transport probes.
The project code is AGPL-3.0-only. See LICENSE. No warranty.
Keep the source, modifications and original credits with any authorized delivery.
The graph includes build dependencies. These files are not a complete notice
or source delivery. Check native runtimes, Rust, source credits, compiler
inputs and operator rights separately. No distribution approval.
"""


def check(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def verified(data, expected):
    check(sha(data) == expected, 'Different content for SHA-256 ' + expected)
    return data


def sources(revision, files):
    """Read exactly the recorded source paths at this run's Git commit."""
    verified(subprocess.check_output(['git', '--no-lazy-fetch', '--no-replace-objects', 'cat-file',
                                      'blob', revision + ':LICENSE'], cwd=ROOT), LICENSE)
    request = ''.join(revision + ':' + name + '\n' for name in files).encode()
    raw = BytesIO(subprocess.check_output(['git', '--no-lazy-fetch', '--no-replace-objects', 'cat-file', '--batch'],
                                          cwd=ROOT, input=request))
    for name, digest in files.items():
        _, kind, size = raw.readline().split()
        data = raw.read(int(size))
        check(kind == b'blob' and raw.read(1) == b'\n', 'Incomplete source object')
        if name in CRLF:
            data = data.replace(b'\n', b'\r\n')
        verified(data, digest)
    check(not raw.read(1), 'Trailing source data')


def crate_notices(graph, cache, hyper):
    result = {}
    for package in graph['packages']:
        if package['name'].startswith('ifw-'):
            continue
        name = package['name'] + '-' + package['version']
        data = hyper if name == 'hyper-util-0.1.21' else (cache / (name + '.crate')).read_bytes()
        verified(data, package['archiveSha256'])
        with tarfile.open(fileobj=BytesIO(data), mode='r:gz') as archive:
            for path, digest in package['notices'].items():
                member = name + '/' + path
                result['crates/' + member] = verified(archive.extractfile(member).read(), digest)
    return result


def inspect(archive, item):
    record = json.loads(archive.read('result.json'))
    check(record['passed'] is True and record['head'] == item['revision'] and record['target'] == TARGET
          and record['workflowRun'] == item['run'], 'Different probe run')
    check(len(archive.infolist()) == len(set(archive.namelist())) == 23, 'Different ZIP layout')
    for name, digest in record['outputs'].items():
        verified(archive.read(name), digest)
    graph = json.loads(archive.read('graph.json'))
    verified(json.dumps(graph, sort_keys=True, separators=(',', ':')).encode(), GRAPH)
    files = record['sourceFiles']
    check(len(files) == 103 and files['tools/rust-qa/realtime/Cargo.lock'] == graph['lockSha256']
          == record['lockSha256'], 'Different source selection')
    sources(item['revision'], files)
    exe = verified(archive.read(EXE), record['outputs'][EXE])
    imports = pe_imports(ZipPath(archive, EXE))
    pe, = struct.unpack_from('<I', exe, 60)
    check(struct.unpack_from('<II', exe, pe + 24 + 112 + 13*8) == (0, 0), 'Unexpected delay imports')
    check(not any(name.lower().endswith('.dll') for name in archive.namelist()), 'Unexpected DLL')
    notes = {'upstream-notices/' + k: verified(archive.read('upstream-notices/' + k), v)
             for k, v in record['decoderUpstreamNotices'].items()}
    patch = 'hyper-util-connect.patch'
    notes[patch] = verified(archive.read(patch), files['tools/rust-qa/realtime/' + patch])
    evidence = dict(sha256=sha(exe), run=item['run'], revision=item['revision'], created=item['created'],
                    expires=item['expiry'], files=files)
    return evidence, imports, notes, graph, archive.read('hyper-util-0.1.21.crate')


def review(report, directory, cache):
    items = json.loads(verified(report.read_bytes(), REPORT))['additional']
    images = {}
    common = None
    for uid, item in sorted(items.items()):
        if item['name'] != f"rust-realtime-{TARGET}-{item['revision']}":
            continue
        raw = verified((directory / (uid + '.zip')).read_bytes(), item['digest'].removeprefix('sha256:'))
        with ZipFile(BytesIO(raw)) as archive:
            evidence, imports, notes, graph, hyper = inspect(archive, item)
        if common is None:
            common = imports, notes, graph, hyper
        check(common == (imports, notes, graph, hyper), 'Different shared probe inputs')
        images[uid] = evidence
    check(len(images) == len({v['sha256'] for v in images.values()}) == 9, 'Expected nine distinct probes')
    texts = crate_notices(graph, cache, hyper)
    check(len(texts) == 212 and len(notes) == 3, 'Missing notices')
    texts.update(notes)
    texts['LICENSE'] = verified((ROOT / 'LICENSE').read_bytes(), LICENSE)
    texts['README.txt'] = SCOPE
    summary = dict(artifacts=images, imports=imports, target=TARGET, graphSha256=GRAPH,
                   distributionApproved=False, files={k: sha(v) for k, v in texts.items()})
    texts['evidence.json'] = (json.dumps(summary, indent=2, sort_keys=True) + '\n').encode()
    return texts


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('report', 'directory', 'cache', 'output'):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    files = review(args.report, args.directory, args.cache)
    with ZipFile(args.output, 'x', compression=ZIP_DEFLATED) as z:
        for name, data in sorted(files.items()):
            z.writestr(name, data)
    print(len(files), sha(files['evidence.json']))
