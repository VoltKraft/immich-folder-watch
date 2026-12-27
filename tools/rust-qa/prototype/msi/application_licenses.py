"""Re-evaluate the installed application files after the LLVM-MinGW recipe and cabinet checks."""
import json
from pathlib import PurePosixPath
import re
import subprocess

import candidate
import build_windows_launcher as starter
import embedded_terms as embedded
import gnullvm_notices as native
import process_guard
from license_review import (COMPILERS, EDITOR, NOTICES, PROJECT, STARTER, UNKNOWN, WORKER, archive,
                            digest, find_grants, receipt, require)
from rebuild_imports import MIT, ROOT

# Locate the originals again in each build. Only complete, unique, digest-checked
# slices with the expected name records qualify as embedded font notices.
HEADERS = {
    'NotoSans-Regular.ttf': '00010000001201000004002047444546',
    'NotoSansMono-Regular.ttf': '00010000001101000004001047444546',
    'NotoSansSymbols2-Regular.ttf': '00010000000e00800003006044534947',
    'NotoSansArabic-Regular.ttf': '00010000001201000004002044534947',
    'NotoSansCJKjp-Regular.otf': '4f54544f001101000004001042415345',
}
DICTIONARY = b'timedownlifeleftbackcodedatashow'
FIELDS = {
    EDITOR: {'compilerUnits', 'gnullvm', 'executableSha256', 'registryReceiptSha256',
             'lockSha256', 'sourceSha256', 'sharedTraySha256'},
    WORKER: {'compilerUnits', 'gnullvm', 'sha256'},
    STARTER: {'sha256', 'sourceSha256', 'entryPoint', 'imports', 'rustc', 'linkerSha256',
              'windowsSdk', 'codegen', 'sdkImportLibrarySha256'},
}


def compiler_facts(exe, raw, target):
    """Only the generated build records checked by candidate.prepare qualify as facts."""
    data = json.loads(raw)
    expected = json.dumps(data, indent=2, sort_keys=exe != STARTER) + '\n'
    fields = FIELDS[exe]
    named = exe == STARTER and 'generatedImportSha256' in data
    if named:
        fields = fields - {'windowsSdk', 'sdkImportLibrarySha256'} | {'generatedImportSha256', 'importBuilderSha256'}
    require(raw.replace(b'\r\n', b'\n') == expected.encode()
            and data.keys() == fields | {'revision', 'target'}, 'Unexpected compiler record ' + exe)
    if named:
        process_guard.verify_codegen(data['codegen'], data['target'], named=True)
        starter.verify_named(data, starter.windows_codegen.ARCHITECTURES[data['target']])
        require(all(data[key] == data['codegen'][key] for key in ('rustc', 'linkerSha256')),
                'Different named starter compiler')
    elif exe == STARTER:
        process_guard.verify_codegen(data['codegen'], data['target'])
        require(all(data[key] == data['codegen'][key] for key in ('rustc', 'linkerSha256', 'windowsSdk'))
                and data['sdkImportLibrarySha256'].keys() == {'kernel32.lib', 'user32.lib'}
                and all(re.fullmatch('[a-f0-9]{64}', value) for value in data['sdkImportLibrarySha256'].values()),
                'Review changed starter facts')
    else:
        units = data['compilerUnits']
        link = data['gnullvm']
        require(units.keys() == {'binary', 'target', 'rootPackage', 'units', 'nativeBuildDirectives'}
                and units['binary'] == exe and units['target'] == data['target'] == target
                and link.keys() == {'inputs', 'objects', 'archiveEntriesChecked', 'replaySha256',
                                    'imports', 'linkerSha256', 'stdSha256', 'toolchainSha256'}
                and all(o.keys() == {'object', 'library', 'objectSha256', 'mappedBytes'} for o in link['objects']),
                'Review changed application facts')
        # The recipe checks the Cargo unit hash and PE imports. Restrict
        # additional, variable-length fields to build identifiers and digests.
        packages = {unit['package'] for unit in units['units']}
        directives = units['nativeBuildDirectives']
        require(units['rootPackage'] in packages and directives.keys() <= packages
                and all(re.fullmatch('[-a-zA-Z0-9_+=:.]+', lib) for libs in directives.values() for lib in libs)
                and all(re.fullmatch('[-a-zA-Z0-9_.]+', name) for name in link['inputs'])
                and all(re.fullmatch('[-a-zA-Z0-9_.]+', o['object']) for o in link['objects']),
                'Review compiler input names')
        if exe == EDITOR:
            require(all(re.fullmatch('[-a-zA-Z0-9_/]+[.]rs|Cargo[.]toml', name)
                        and re.fullmatch('[a-f0-9]{64}', value)
                        for field in ('sourceSha256', 'sharedTraySha256') for name, value in data[field].items())
                    and all(re.fullmatch('[a-f0-9]{64}', data[f]) for f in ('registryReceiptSha256', 'lockSha256')),
                    'Review editor source records')
    return dict(sha256=digest(raw), size=len(raw), fields=sorted(data))


def runtimes(notices, manifest, doc, target):
    prefix = 'crates/' + native.crate_name(target) + '-0.52.6/'
    originals = {prefix + name: notices.read(prefix + name) for name in native.LICENSES}
    expected = native.add(originals, target, lambda path: notices.read('repository/' + path))
    rows = [p for p in doc['packages'] if p['SPDXID'].startswith('SPDXRef-Native-')]
    require(manifest['nativeComponents'] == expected and len(rows) == len(expected), 'Different runtime inventory')
    for name, info in expected.items():
        row, = [p for p in rows if p['name'] == name]
        require(row['sourceInfo'] == info['source'] and row['versionInfo'] == info['version']
                and row['licenseConcluded'] == info['licenseConcluded']
                and row['licenseComments'] == 'See the original notices in ' + ', '.join(info['notices']),
                'Different runtime evidence for ' + name)
    credits = notices.read('repository/rust/audit/notices/portable-source-credits.md')
    grant = credits.partition(MIT.encode())[2].partition(b'```text\n')[2].partition(b'```')[0]
    require(digest(grant) == MIT, 'Missing Rust MIT permission and attribution')
    return expected


def inspect(portable, facts, files, grant):
    arch = facts['architecture']
    revision = facts['revision']
    target = facts['applicationTarget']
    pins = starter.IMAGE_SHA256 if 'generatedImportSha256' in facts.get('processGuard', {}) else starter.SDK_IMAGE_SHA256
    return inspect_portable(portable, revision, arch, target, files, grant, pins)


def inspect_portable(portable, revision, arch, target, files, grant, pins):
    """Compare against caller-verified portable or cabinet hashes without inferring installation."""
    source = subprocess.check_output(['git', 'show', revision + ':' + starter.SOURCE.as_posix()], cwd=ROOT)
    require(candidate.APPLICATION_TARGETS[arch] == target and digest(source) == starter.SOURCE_SHA256
            and files[STARTER]['sha256'] == pins[arch], 'Different starter source or image')
    prefix = 'immich-folder-watch-windows-' + arch + '/'
    names = {NOTICES, *COMPILERS, *map(receipt, COMPILERS)}
    with archive(portable.read_bytes()) as package:
        members = {name: package.read(prefix + name) for name in names}
    require(all(files[n]['sha256'] == digest(data) for n, data in members.items()), 'Different installed files')
    with archive(members[NOTICES]) as notices:
        doc = json.loads(notices.read('portable.spdx.json'))
        manifest, matches, _ = find_grants(notices, doc, grant)
        components = runtimes(notices, manifest, doc, target)
    packages = doc['packages']
    root, = [p for p in packages if p['SPDXID'] == 'SPDXRef-PortablePackage']
    require(root['versionInfo'] == revision and root['licenseDeclared'] == PROJECT
            and doc['documentDescribes'] == [root['SPDXID']], 'Different portable project')
    records = {}
    for exe in COMPILERS:
        row, = [p for p in packages if p.get('packageFileName') == exe]
        require(row['licenseDeclared'] == PROJECT and row['versionInfo'] == revision
                and row['licenseConcluded'] == (PROJECT if exe == STARTER else UNKNOWN)
                and row['checksums'] == [dict(algorithm='SHA256', checksumValue=files[exe]['sha256'])],
                'Different portable program ' + exe)
        records[receipt(exe)] = compiler_facts(exe, members[receipt(exe)], target)
    positions = {name: members[EDITOR].find(bytes.fromhex(value)) for name, value in HEADERS.items()}
    fonts = embedded.fonts(members[EDITOR], arch, packages, positions=positions)
    dictionary = embedded.dictionary(members[WORKER], arch, packages, position=members[WORKER].find(DICTIONARY))
    return dict(target=target, sha256={n: files[n]['sha256'] for n in names}, compilerFacts=records,
                starterSourceSha256=digest(source), rustMitSha256=MIT, nativeComponents=components,
                embedded={EDITOR: fonts, WORKER: dictionary}, selectedNoticeGrants=matches)


def conclude(document, evidence):
    package, = document['packages']
    files = [f for f in document['files'] if f['licenseConcluded'] == UNKNOWN]
    rows = {PurePosixPath(row['fileName']).name: row for row in files}
    require(len(rows) == len(files) and rows.keys() == evidence['sha256'].keys()
            and all([c['checksumValue'] for c in row['checksums'] if c['algorithm'] == 'SHA256']
                    == [evidence['sha256'][name]] for name, row in rows.items()),
            'Different unresolved installer files')
    for exe in COMPILERS:
        row = rows[receipt(exe)]
        row.update(licenseConcluded='NONE', licenseInfoInFiles=['NONE'], copyrightText='NONE',
                   licenseComments='Generated build facts. This decision covers only the compiler record.')
        document['relationships'].append(dict(spdxElementId=row['SPDXID'], relationshipType='DOCUMENTATION_OF',
                                               relatedSpdxElement=rows[exe]['SPDXID']))
    rows[STARTER].update(licenseConcluded=PROJECT, licenseComments=(
        'First-party starter matching the independent single-object build with generated OS imports. '
        'Preserve the Rust MIT attribution and permission. Review original SDK use separately.'))
    rows[EDITOR].update(licenseInfoInFiles=['OFL-1.1'], licenseComments=(
        'OFL-1.1 identifies five embedded Noto font notices. Review linked Rust and native contributions separately.'))
    rows[WORKER]['licenseComments'] = (
        'License words in the RFC 7932 dictionary confer no permission for the linked application.')
    rows[NOTICES]['licenseComments'] = (
        'Mixed grants for notices, source excerpts, license texts and a patch. See selectedNoticeGrants '
        'and nativeComponents in inventory.json. CC0-1.0 covers the SPDX data.')
    package.update(licenseDeclared=PROJECT, licenseInfoFromFiles=[UNKNOWN], licenseComments=(
        'The project and portable package declare AGPL-3.0-only. The editor, worker and notice archive '
        'remain open, including the review of MinGW contributions and third-party excerpts.'))
