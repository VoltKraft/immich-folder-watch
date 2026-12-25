"""Recheck the three reviewed MSI payload files against a separately verified Windows portable ZIP."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
search = sys.path[:]
try:
    sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parent / 'offline'), str(HERE.parent / 'offline/windows')]
    import candidate_binaries
    import gnullvm
    from mingw_grants import EMPTY
    from msi_decision import HOSTS, ROOT, SUCCESSOR, checksum, inputs, partition, remap_ranges, unpack
    from license_review import EDITOR, NOTICES, STARTER, UNKNOWN, WORKER, archive, checked, digest, encode, receipt, require
    from notice_inventory import check_fixture_notices
    from portable_sbom import encoded
    from worker_terms import BINDINGS_SHA, OBJECTS, SPANS, header_control, in_image
finally:
    sys.path[:] = search

DECISIONS = 'd061e31e801e996e17839865935b28979987acc88db36ae40a474496d6c92ee0'
FIXTURE = 'libloading v0.8.9'
IMPORTS = '218a5f939c6202934640aaede95d9d012e6a499a1ffa9b9b35979499a2ee55ea'


def reference(directory, arch):
    names = {*HOSTS, STARTER, receipt(STARTER), receipt(EDITOR), receipt(WORKER)}
    facts, old, original = inputs(directory, SUCCESSOR, arch, names=names)
    with archive(checked(directory / 'IFW-e2845a6c-msi-decisions.zip', DECISIONS)) as bundle:
        raw = bundle.read(f'spdx/e2845a6c/{arch}.spdx.json')
        headers = json.loads(bundle.read('link/worker-headers.json'))
    doc = json.loads(raw)
    rows, _ = partition(json.loads(original), facts['installed'], facts['installerAction']['sha256'])
    reviewed = {Path(row['fileName']).name: row for row in doc['files']}
    require(rows.keys() == reviewed.keys() and len(reviewed) == len(doc['files'])
            and all(checksum(row, 'SHA256') == checksum(rows[key], 'SHA256')
                    and row['SPDXID'] == rows[key]['SPDXID'] for key, row in reviewed.items())
            and checksum(doc['packages'][0], 'SHA256') == facts['msiSha256']
            and all(checksum(rows[k], 'SHA256') == digest(old[k]) for k in names), 'Different reference')
    hosts = {rows[k]['SPDXID']: k for k in HOSTS}
    prior = headers['targets'][arch]
    header_control(arch, json.loads(old[receipt(WORKER)])['gnullvm']['objects'], prior['compiled'])
    return old, doc['snippets'], hosts, prior, dict(msiSha256=facts['msiSha256'], spdxSha256=digest(raw))


def control(report, revision, arch, prior):
    require(report['revision'] == revision and report['distributionApproved'] is False
            and report['omitted'] == 'generic-w64-mingw32/include/stdarg.h'
            and report['replacedWithEmpty'] == sorted(EMPTY), 'Different header control')
    target = report['targets'][arch]
    require(target == dict(prior, compiled=target['compiled'])
            and target['compiled'].keys() == prior['compiled'].keys()
            and [v for k, v in target['compiled'].items() if k.endswith('-sqlite3.o')] == [OBJECTS[arch]]
            and target['bindingsSha256'] == BINDINGS_SHA and target['memberSha256'] == OBJECTS[arch]
            and target['verifiedSections'] == len(SPANS[arch])
            and target['defaultSha256'] != target['withRbuSha256'], 'Different SQLite control')
    return target['compiled']


def objects(image, arch, before, after, compiled):
    """Only compiled worker contributions have a second source of object hashes."""
    rebuilt = header_control(arch, after, compiled) if image == WORKER else 0
    changes = []
    for old, new in zip(before, after, strict=True):
        if old == new:
            continue
        name = new['object']
        require(image == WORKER and (new['library'] or '').endswith('.rlib') and not name.endswith('-nasm.o')
                and compiled.get(name) == new['objectSha256'] and old == dict(new, objectSha256=old['objectSha256']),
                'Different native contribution ' + name)
        changes.append(name)
    return dict(retained=len(after), compiledMatches=rebuilt, changedObjects=changes)


def windows_imports(before, after, rebuilt):
    key = 'libwindows.0.52.0.a'
    target = before['target'].split('-')[0] + '_gnullvm'
    expected = rebuilt[target] if key in before['gnullvm']['inputs'] else None
    require(all(record['gnullvm']['inputs'].get(key) == expected for record in (before, after)),
            'Different regenerated windows-rs input')
    return expected


def links(files, revision, arch, old_compilers, compiled, rebuilt):
    results = {}
    for image in (EDITOR, WORKER):
        before = json.loads(old_compilers[receipt(image)])
        after = json.loads(files[receipt(image)])
        require(after['revision'] == revision and before['compilerUnits'] == after['compilerUnits'],
                'Changed Cargo compilation')
        if image == EDITOR:
            require(after['registryReceiptSha256'] == gnullvm.GUI
                    and all(before[k] == after[k] for k in ('lockSha256', 'sourceSha256', 'sharedTraySha256')),
                    'Changed editor inputs')
        gnullvm.validate(after, before['target'], files[image])
        results[image] = objects(image, arch, before['gnullvm']['objects'], after['gnullvm']['objects'], compiled)
        results[image]['windowsRsLibrarySha256'] = windows_imports(before, after, rebuilt)
    results[WORKER]['sqliteSpans'] = in_image(files[WORKER], SPANS[arch])
    return results


def project_fixture(original, current):
    old = original['packages'][FIXTURE]
    new = current['packages'][FIXTURE]
    info = new['verifiedReconstruction']
    require(info['removedTestFiles'] == old.pop('retainedNativeInputs'), 'Different test files')
    old.update(compilerTree=new['compilerTree'], verifiedReconstruction=info,
               sourceInfo=old['sourceInfo'] + ' with reviewed changes; ' +
               json.dumps(info, sort_keys=True, separators=(',', ':')))


def expected_spdx(original, manifest, created):
    """Replay only the revision, commit time, fixture projection and program identities."""
    doc = json.loads(original.replace(SUCCESSOR.encode(), manifest['revision'].encode()))
    doc['creationInfo']['created'] = created
    base = doc.pop('documentNamespace').rsplit('-', 1)[0]
    for entry in doc['packages']:
        name = entry.get('packageFileName')
        if name in manifest['programs']:
            program = manifest['programs'][name]
            entry.update(checksums=[dict(algorithm='SHA256', checksumValue=program['sha256'])],
                         sourceInfo=f"Compiler receipt {receipt(name)}, SHA-256 {program['compilerReceiptSha256']}.")
        if entry['name'] == 'libloading' and entry.get('versionInfo') == '0.8.9':
            del entry['checksums']
            entry.update(downloadLocation=UNKNOWN, sourceInfo=manifest['packages'][FIXTURE]['sourceInfo'])
    doc['documentNamespace'] = base + '-' + digest(encoded(doc))
    return encoded(doc)


def inventory(old, new, files, revision):
    before, _, previous = unpack(old)
    after, _, current = unpack(new)
    check_fixture_notices(current['packages'], after)
    project_fixture(previous, current)
    previous = json.loads(encoded(previous).replace(SUCCESSOR.encode(), revision.encode()))
    for name, program in previous['programs'].items():
        program.update(sha256=digest(files[name]), compilerReceiptSha256=digest(files[receipt(name)]))
    require(encoded(previous) == after['manifest.json'], 'Changed notice manifest')
    epoch = subprocess.check_output(['git', '--no-replace-objects', 'show', '-s', '--format=%ct', revision], cwd=ROOT)
    created = datetime.fromtimestamp(int(epoch), timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    require(expected_spdx(before['portable.spdx.json'], previous, created) == after['portable.spdx.json'],
            'Changed portable SPDX inventory')
    return len(current['notices'])


def compare(directory, revision, arch, portable, headers, imports):
    require(re.fullmatch('[a-f0-9]{40}', revision), 'Expected full revision')
    require(digest(imports) == IMPORTS, 'Different Microsoft source rebuild')
    old, items, hosts, prior, source = reference(directory, arch)
    prefix = f'immich-folder-watch-windows-{arch}/'
    with archive(portable) as package:
        files = {name.removeprefix(prefix): package.read(name) for name in package.namelist()}
        compiled = {'LICENSE': (ROOT / 'LICENSE').read_bytes()}
        for path, record in candidate_binaries.PROGRAMS.items():
            name = Path(path).name
            compiled[path] = files[name]
            compiled[record] = files[receipt(name)]
        candidate_binaries.notices(package, revision, arch, compiled.__getitem__)
    require(old[STARTER] == files[STARTER] and json.loads(old[receipt(STARTER)].replace(
        SUCCESSOR.encode(), revision.encode())) == json.loads(files[receipt(STARTER)]), 'Changed starter')
    compiled = control(json.loads(headers), revision, arch, prior)
    native = links(files, revision, arch, old, compiled, json.loads(imports)['rebuilt'])
    notices = inventory(old[NOTICES], files[NOTICES], files, revision)
    ranges = remap_ranges(items, old, files, hosts, source=SUCCESSOR, revision=revision)
    summaries = {}
    for host, name in hosts.items():
        pairs = [(a, b) for a, b in zip(items, ranges, strict=True) if a['snippetFromFile'] == host]
        summaries[name] = dict(sha256=digest(files[name]), ranges=len(pairs),
                               detectionsOnly=sum(a['licenseConcluded'] == UNKNOWN for a, _ in pairs),
                               moved=sum(a['ranges'] != b['ranges'] for a, b in pairs))
    return dict(revision=revision, architecture=arch, portableSha256=digest(portable), reference=source,
                headerControlSha256=digest(headers), importRebuildSha256=digest(imports),
                unchangedNoticeTexts=notices, files=summaries, native=native,
                mappedRangesSha256=digest(encode(ranges)), distributionApproved=False, msiVerified=False,
                independentRecipient=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('transfer', type=Path)
    parser.add_argument('revision')
    parser.add_argument('arch', choices=('x64', 'arm64'))
    for name in ('portable', 'headers'):
        parser.add_argument(name, type=Path)
        parser.add_argument(name + '_sha256')
    parser.add_argument('imports', type=Path, help='Original recipient_imports.py rebuild JSON')
    args = parser.parse_args()
    result = compare(args.transfer, args.revision, args.arch, checked(args.portable, args.portable_sha256),
                     checked(args.headers, args.headers_sha256), args.imports.read_bytes())
    sys.stdout.buffer.write(encode(result))


if __name__ == '__main__':
    main()
