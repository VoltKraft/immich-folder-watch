"""Account for the guarded MSI payload, its non-installed action and the companion-only sources."""
import json
from pathlib import PurePosixPath

import named_imports
import process_guard
from inventory import GUARD_STREAM, MESSAGE, VERBATIM, spdx_sha1
from license_review import (EDITOR, WORKER, STARTER, NOTICES, PROJECT, UNKNOWN, IMPORTS,
                            digest, receipt, require)
from rebuild_imports import GUARD, TARGETS

NAMED_REVISION = 'e2845a6cfe4b4f342c2170cfa41317ab2933a243'

STARTER_REPORT = '77170df439d08b5a4e7c2e754954b2bbb9c81c1a31587a14cdba42c34dfd7dff'
SUPPORT = {'Messages.mc', 'process_guard.rs', 'process_guard.py', 'process-guard.json'}
FACTS = {'SHA256SUMS', 'REVISION.txt', *(receipt(n) for n in (STARTER, EDITOR, WORKER))}
OPEN = {EDITOR, WORKER, NOTICES}
INSTALLED = {MESSAGE, STARTER, 'README.md', 'LICENSE'} | OPEN | FACTS


def checksum(row, kind):
    value, = [c['checksumValue'] for c in row['checksums'] if c['algorithm'] == kind]
    return value


def partition(document, installed, guard):
    """Only CONTAINS files contribute to the SPDX package verification code."""
    package, = document['packages']
    root = package['SPDXID']
    items = document['files']
    rows = {PurePosixPath(item['fileName']).name: item for item in items}
    require(installed.keys() == INSTALLED and rows.keys() == INSTALLED | SUPPORT | {GUARD_STREAM}
            and len(rows) == len(items) == len({row['SPDXID'] for row in items}),
            'Missing or duplicate installer file')
    contains = [link['relatedSpdxElement'] for link in document['relationships']
                if link['spdxElementId'] == root and link['relationshipType'] == 'CONTAINS']
    members = INSTALLED | {GUARD_STREAM}
    require(sorted(contains) == sorted(rows[key]['SPDXID'] for key in members),
            'Wrong installed or embedded SPDX membership')
    hashes = sorted(checksum(rows[key], 'SHA1') for key in members)
    code = spdx_sha1(''.join(hashes).encode())
    require(package['packageVerificationCode'] == dict(packageVerificationCodeValue=code),
            'Different SPDX package verification code')
    expected = {**{k: row['sha256'] for k, row in installed.items()}, GUARD_STREAM: guard}
    for key, row in rows.items():
        if key in expected:
            require(checksum(row, 'SHA256') == expected[key], 'Different package bytes for ' + key)
        decision = UNKNOWN if key in OPEN else 'NONE' if key in FACTS else VERBATIM if key == 'LICENSE' else PROJECT
        require(row['licenseConcluded'] == decision, 'Different file conclusion for ' + key)
    return rows, code


def combined_work(portable, name, revision, image_sha, units, decisions):
    """The project's grant for a program is distinct from licenses of incorporated portions."""
    record, = [p for p in portable['packages'] if p.get('packageFileName') == name]
    root = units['rootPackage']
    require(record['versionInfo'] == revision and record['licenseDeclared'] == PROJECT
            and record['licenseConcluded'] == UNKNOWN and checksum(record, 'SHA256') == image_sha
            and units['binary'] == name and decisions[root] == dict(basis='project', terms=PROJECT),
            'Missing or inconsistent application declaration')
    return dict(license=PROJECT, basis='AGPL sections 5(c), 6 and 7', componentConditionsRetained=True,
                rootPackage=root, declaration=record['SPDXID'], imageSha256=image_sha)


def named_guard(label, revision, raw, source):
    guard = json.loads(raw)
    image = named_imports.IMAGES[GUARD][label]
    require(guard == process_guard.named_receipt(label, revision, image, guard['codegen'])
            and guard['sourceSha256'] == digest(source), 'Different named process guard')
    process_guard.verify_codegen(guard['codegen'], TARGETS[label], named=True)
    return guard


def review(label, revision, document, inventory, companion, build, starter, imports):
    """Bind the files to two independent Linux links without transferring the old starter decision."""
    if revision == NAMED_REVISION:
        require(starter is None and imports is None, 'Unexpected historical link evidence')
        launcher = dict(sha256=named_imports.IMAGES[STARTER][label])
        guard = named_guard(label, revision, companion.read('project/process-guard.json'),
                            companion.read('project/process_guard.rs'))
    else:
        require(digest(starter) == STARTER_REPORT and digest(imports) == IMPORTS,
                'Different independent link reports')
        target = TARGETS[label]
        launcher = json.loads(starter)['targets'][target]['images'][STARTER]
        guard = json.loads(imports)['targets'][target]['images'][GUARD]
    action = inventory['installerAction']
    package, = document['packages']
    require(build['architecture'] == label and build['revision'] == inventory['revision'] == revision
            and build['sha256'] == build['repeatedSha256'] == inventory['msiSha256'] == checksum(package, 'SHA256')
            and build['version'] == package['versionInfo'] and package['licenseDeclared'] == PROJECT
            and package['licenseConcluded'] == UNKNOWN, 'Different installer or build')
    require(action['stream'] == GUARD_STREAM and action['license'] == PROJECT
            and action['entryPoints'] == ['IfwObserveProcesses'] and action['sourceCommit'] == revision
            and action['sha256'] == build['processGuard']['sha256'] == guard['sha256']
            and action['sourceSha256'] == guard['sourceSha256']
            and inventory['installed'][STARTER]['sha256'] == launcher['sha256'],
            'Different reconstructed guard or starter')
    rows, code = partition(document, inventory['installed'], guard['sha256'])
    for name in SUPPORT:
        path = 'project/' + name
        require(rows[name]['fileName'] == './' + path and checksum(rows[name], 'SHA256') == digest(companion.read(path)),
                'Different companion source or receipt ' + name)
    require(checksum(rows['process_guard.rs'], 'SHA256') == action['sourceSha256']
            and checksum(rows['process_guard.py'], 'SHA256') == action['builderSha256']
            and checksum(rows['process-guard.json'], 'SHA256') == action['receiptSha256'],
            'Different guard provenance')
    return dict(packageVerificationCode=code, installed={key: rows[key]['licenseConcluded'] for key in sorted(INSTALLED)},
                companionOnly=sorted(SUPPORT), generatedImports={STARTER: launcher['sha256'], GUARD_STREAM: guard['sha256']},
                installerOnly=dict(stream=GUARD_STREAM, licenseConcluded=PROJECT, source=action['sourceSha256']),
                projectPackaging=dict(license=PROJECT, templateSha256=build['templateSha256'],
                                      builderSha256=build['builderSha256'], baseBuilderSha256=build['baseBuilderSha256']),
                remainingFiles=sorted(OPEN), licenseConcluded=UNKNOWN, distributionApproved=False)
