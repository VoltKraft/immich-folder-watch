"""Conclude both 6860e960 editor files from the reviewed target libraries and independent embedded works."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import struct
import sys

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from archive_rights import payload
from editor_obligations import PXFM, anchors, bound, pins, readback
from editor_portions import code_symbols
from editor_scope import REVISION, indirect
from editor_terms import GUI, ROOT, compiler_receipt, section
from license_review import EDITOR, NOTICES, archive, checked, digest, encode, receipt, require
from worker_literals import EVIDENCE

OBLIGATIONS = '188ec22f4407774f275aac595a68565994b95e525e39a8361e72118d4912860d'
PROJECT = 'AGPL-3.0-only'
LLVM = 'Apache-2.0 WITH LLVM-exception'
SUN = 'LicenseRef-Sun-2004'
# Only differences capable of adding a distinct identifier to the two target files.
SEPARATE = {
    'arboard v3.7.0': 'CC-BY-SA-3.0',
    'eframe v0.37.0': 'CC-BY-SA-4.0',
    'winit v0.30.13': 'CC-BY-SA-4.0',
    'image v0.25.10': 'IJG',
    'png v0.18.1': 'libpng-2.0',
}
COMMENTS = (
    'AGPL-3.0-only governs the combined program. The file expression also covers the reviewed target '
    'library selections, runtime, embedded portions and five independent OFL fonts. Keep the notice '
    'archive, specific donor credits, changes and applicable Adobe patent terms. Preserve the full '
    'pxfm permissions. No additional identifier depends on deciding which arithmetic constants survive. '
    'The selection does not assign each library grant to every instruction. Copyright text is partial.'
)


def grants(expression):
    """Only flat conjunctions with the reviewed LLVM exception may enter this comparison."""
    terms = expression.replace('(' + LLVM + ')', LLVM).split(' AND ')
    require(all(t == LLVM or re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9.-]*', t)
                and t not in ('NOASSERTION', 'NONE', 'OR', 'AND', 'WITH') for t in terms),
            'Unsupported editor expression ' + expression)
    return set(terms)


def cubic(arch, code, base, data, address, offset):
    """Verify both additions and both multiplications of the retained cubic_out specialization."""
    body = code[offset:offset+28]
    if arch == 'arm64':
        # FMOV -1, FADD, FMUL, FMUL, FMOV +1, FADD, RET.
        require(body == bytes.fromhex('01103e1e 0028211e 0108201e 0008211e 01102e1e 0028211e c0035fd6'),
                'Different ARM64 cubic')
    else:
        require(arch == 'x64' and len(body) == 28 and body[-1] == 0xc3
                and body[8:19] == bytes.fromhex('0f28c8 f30f59c8 f30f59c1'), 'Different x64 cubic')
        for site, value in ((0, -1.0), (19, 1.0)):
            delta, = struct.unpack_from('<i', body, site+4)
            pos = base + offset + site + 8 + delta - address
            require(body[site:site+4] == bytes.fromhex('f30f5805') and pos >= 0
                    and data[pos:pos+4] == struct.pack('<f', value), 'Different cubic addend')
    return digest(body)


def routines(image, arch, machine):
    base, _, code = section(image, machine, b'.text')
    address, _, data = section(image, machine)
    pe, = struct.unpack_from('<I', image, 60)
    pos, count, size = struct.unpack_from('<IIH', image, pe+12)
    require(image[pe+24+size:pe+32+size] == b'.text\0\0\0', 'Unexpected code section order')
    entries = dict(code_symbols(image, pos, count, 1, len(code)))
    result = {}
    for key in ('_13clipboard_win3raw10get_string', '_8foldhash15hash_bytes_long', '_5emath6easing9cubic_out'):
        sites = {}
        for name, off in entries.items():
            if name.split('.llvm.')[0].endswith(key):
                sites[name] = dict(textOffset=off)
                if key.endswith('cubic_out'):
                    sites[name]['bodySha256'] = cubic(arch, code, base, data, address, off)
        expected = 2 if key.endswith('cubic_out') else 1
        require(len(sites) == len({s['textOffset'] for s in sites.values()}) == expected, 'Changed sites ' + key)
        result[key] = sites
    return result


def sources(credits, manifest, decisions, inputs):
    """Revalidate all project, original and reduced source choices and their installed credit paths."""
    members = {}
    for key, row in inputs.items():
        source = manifest['packages'][key]
        decision = decisions[key]
        if decision['basis'] == 'project':
            require(source['licenseConcluded'] == PROJECT == row['sourceChoice'], 'Changed project terms')
        else:
            require(source['archiveSha256'] == decision.get('upstreamSha256', decision.get('archiveSha256'))
                    and source['reviewedTopLevelLicense'] == row['sourceChoice'], 'Changed source ' + key)
            if decision['basis'] == 'reduced':
                require(json.loads(source['sourceInfo'].split('; ')[1])['archiveSha256'] == decision['kitSha256'],
                        'Changed projection ' + key)
        require(source['notices'] and grants(row['sourceChoice']) <= grants(decision['terms']),
                'Different license selection ' + key)
        for path in source['notices']:
            if path not in members:
                members[path] = digest(credits.read(path))
                require(members[path] == manifest['notices'][path], 'Changed credit ' + path)
    src = manifest['packages']['emath v0.37.0']['sourceAttributions']['src/easing.rs']
    text = checked(ROOT / GUI / 'emath-0.37.0/src/easing.rs', src['sha256'])
    item, = src['ranges']
    require(item['start'] == 0 and digest(text[:item['bytes']]) == item['sha256']
            and members['source-notices/' + item['sha256'] + '.txt'] == item['sha256']
            and b'AHEasing/easing.c' in text[:item['bytes']]
            and b'pub fn cubic_out(t: f32) -> f32 {\n    let f = t - 1.;\n    f * f * f + 1.' in text,
            'Different easing derivation')
    return dict(count=len(members), sha256=digest(encode(members)), easingSha256=src['sha256'])


def separate_sources(image, manifest):
    """Check that the ShareAlike material belongs to two other platforms and winit documentation."""
    def source(key, name):
        sha = manifest['packages'][key]['sourceAttributions'][name]['sha256']
        return checked(ROOT / GUI / key.replace(' v', '-') / name, sha)

    cfg = checked(ROOT / GUI / 'arboard-3.7.0/src/platform/mod.rs',
                  'cbc77d20c42d56d4468288b0720b118571eef8952a94848e5a87cfc47c37c4c4')
    require(cfg.startswith(b'#[cfg(all(unix,') and cfg.splitlines()[1] == b'mod linux;'
            and b'28169745' in source('arboard v3.7.0', 'src/platform/linux/x11.rs'), 'Changed X11 guard')
    icon = source('eframe v0.37.0', 'src/native/app_icon.rs')
    require(icon.splitlines()[200] == b'#[cfg(target_os = "macos")]'
            and b'app_menu.setTitle' in icon, 'Changed menu helper')
    keyboard = source('winit v0.30.13', 'src/keyboard.rs')
    drawings = re.findall(rb'^\s*/// .*?/docs/res/(keyboard_\w+\.svg)\)', keyboard, re.M)
    require(len(set(drawings)) == 4 and all(name not in image for name in drawings), 'Changed winit drawings')


def link_inputs(arch, link, contributors, program):
    files = link['inputs']
    cpu = {'x64': 'x86_64', 'arm64': 'aarch64'}[arch]
    rt = program['rustRuntime']['libraries']
    require(all(files[r['archive']] == r['sha256'] for r in rt.values()), 'Changed Rust component')
    imports = 'advapi32 bcrypt dbghelp gdi32 kernel32 ntdll ole32 shell32 synchronization user32 userenv windows.0.52.0 ws2_32'
    groups = dict(
        cargo=sorted(r['library'] for r in contributors['cargo'].values() if r['library'] in files),
        application=sorted(k for k in contributors['otherInputs'] if k.startswith('immich_folder_watch.')),
        runtime=sorted(r['archive'] for r in rt.values()),
        startup=['crt2.o', 'crtbegin.o', 'crtend.o', 'symbols.o'],
        mingw=['libmingw32.a', 'libmingwex.a', 'libmsvcrt.a'],
        llvm=['libunwind.a', f'libclang_rt.builtins-{cpu}.a'],
        imports=['lib' + k + '.a' for k in imports.split()],
    )
    require(Counter(k for names in groups.values() for k in names) == Counter(files.keys())
            and len(groups['cargo']) == 119 and len(groups['application']) == 17
            and contributors['otherInputs'].keys() <= set(groups['application'] + groups['runtime']),
            'Unassigned editor link input')
    counts = Counter(o['library'] or o['object'] for o in link['objects'])
    require(counts.keys() == set(groups['mingw']) | {'libunwind.a', 'crt2.o'} and counts['libunwind.a'] == 5
            and sum(counts.values()) == (39 if arch == 'x64' else 31), 'Different native editor members')
    return dict(groups=groups, members=counts, inputsSha256=digest(encode(files)))


def runtime(program, native, image):
    rust = program['rustRuntime']
    require(not rust['openSourceComparisons'] and len(rust['libraries']) == 20
            and rust['imageSha256'] == digest(image), 'Different runtime')
    choices = {k: [r['selected'], *r.get('additions', {}).values()] for k, r in rust['libraries'].items()}
    require('MIT AND BSD-2-Clause AND SunPro AND LicenseRef-Sun-2004' in choices['compiler_builtins']
            and native['libunwind'] == LLVM, 'Changed runtime grants')
    choices.update({k: [native[k]] for k in ('windowsRs', 'mingw', 'libunwind')})
    return choices


def referenced(terms, doc, program, native, links, portions):
    old = {r['licenseId']: r for r in doc['hasExtractedLicensingInfos']}
    runtime_sun, = program['rustRuntime']['extractedLicenses']
    # Preserve the same SPDX identifier and original excerpt as the notice snippets.
    permission = 'Permission to use, copy, modify, and distribute this software is freely granted, ' \
                 'provided that this notice is preserved.'
    require(runtime_sun['licenseId'] == SUN and ' '.join(runtime_sun['extractedText'].split()).count(permission) == 2
            and permission in ' '.join(old[SUN]['extractedText'].replace('*', '').split()), 'Different Sun grant')
    for origin in (native, links, portions):
        for row in origin['hasExtractedLicensingInfos']:
            key = row['licenseId']
            require(old.setdefault(key, row) == row, 'Conflicting reference ' + key)
    return [old[t] for t in sorted(terms) if t.startswith('LicenseRef-')]


def conclude(anchors_by_origin, direct, decisions, conditional, host):
    """No new identifier may be inferred solely from uncertain code or from a source grant."""
    confirmed = {t for exprs in anchors_by_origin.values() for expr in exprs for t in grants(expr)}
    omitted = {}
    for key in direct:
        require(decisions[key].get('projectAdditions', PROJECT) in confirmed, 'Unreviewed project additions')
        candidates = grants(decisions[key]['terms'])
        if key in SEPARATE:
            require(SEPARATE[key] in candidates, 'Changed platform terms')
            candidates.remove(SEPARATE[key])
            omitted[key] = SEPARATE[key]
        require(candidates <= confirmed, 'Unsupported direct grant ' + key)
    for key in host:
        require(decisions[key]['terms'] == 'MIT', 'Changed host-only terms ' + key)
    bound(conditional, confirmed)
    terms = grants(conditional[PXFM]['source']['terms'])
    require(terms <= confirmed, 'Uncovered pxfm selection')
    return confirmed, omitted, {t: sorted(k for k, exprs in anchors_by_origin.items()
                                        if any(t in grants(expr) for expr in exprs)) for t in sorted(terms)}


def target(arch, portable, inventory, evidence, obligations):
    def previous(name):
        return json.loads(evidence.read('reports/' + name + '.json'))['targets'][arch]

    scope = json.loads(obligations.read('reports/editor.json'))['targets'][arch]
    doc = json.loads(obligations.read('spdx/' + arch + '.spdx.json'))
    review, links, portions, lut = map(previous, ('review', 'editor-links', 'editor-portions', 'editor-lut'))
    program, native = review['programs'][EDITOR], review['nativeRuntime']
    with archive(portable) as package:
        prefix = 'immich-folder-watch-windows-' + arch + '/'
        image, raw, receipt_bytes = (package.read(prefix + n) for n in (EDITOR, NOTICES, receipt(EDITOR)))
    facts = compiler_receipt(receipt_bytes, REVISION, arch)
    combined = program['combinedWork']
    require(inventory['msiSha256'] == review['msiSha256'] == scope['msiSha256']
            and digest(raw) == scope['noticesSha256'] == review['openFiles'][NOTICES]
            and digest(image) == scope['imageSha256'] == combined['imageSha256'] == links['imageSha256']
            == portions['imageSha256'] == facts['gnullvm']['replaySha256'] == lut['links']['original']['imageSha256']
            and combined['license'] == PROJECT and combined['componentConditionsRetained'], 'Changed product')
    inputs, decisions = program['inputs'], review['sourceDecisions']
    cargo = links['codeEvidence']['directContributors']['cargo']
    host = {k for k, row in inputs.items() if row['scope'] == 'host'}
    require(inputs.keys() - host == cargo.keys() | {combined['rootPackage']} and len(host) == 14,
            'Unaccounted Cargo inputs')
    with archive(raw) as z:
        metadata = json.loads(z.read('manifest.json'))
        separate_sources(image, metadata)
        credits = sources(z, metadata, decisions, inputs)
        require(digest(z.read('repository/rust/audit/notices/rust-runtime-credits.txt'))
                == program['rustRuntime']['runtimeCreditsSha256'], 'Different Rust credits')
        conditional = indirect(facts, cargo, decisions, metadata, z)
    active = {k: inputs[k]['sourceChoice'] for k, row in cargo.items() if row['mappedRustCodeBytes']}
    require(conditional.keys() == cargo.keys() - active.keys() and digest(encode(conditional)) == scope['indirectSha256']
            and conditional[PXFM]['linkSha256'] == lut['pxfmSha256'], 'Different indirect sources')
    ranges = [(p['fileOffset'], p['bytes'], p['sha256']) for p in lut['pxfmData'].values()]
    readback(image, ranges)
    require(len(ranges) == scope['mappedPxfm']['objects']
            and sum(p[1] for p in ranges) == scope['mappedPxfm']['bytes'], 'Incomplete pxfm readback')
    anchors(image, doc)
    editor, = [f for f in doc['files'] if f['fileName'].endswith('/' + EDITOR)]
    copies = [r['relatedSpdxElement'] for r in doc['relationships'] if r['relationshipType'] == 'COPY_OF'
              and r['spdxElementId'] == editor['SPDXID']]
    require(copies == ['DocumentRef-Portable:' + combined['declaration']]
            and dict(algorithm='SHA256', checksumValue=digest(image)) in editor['checksums'],
            'Changed portable editor link')
    icon = program['tray']
    tray = checked(ROOT / icon['source'], icon['sha256'])
    shaders = program['shaders']
    require(set(shaders) == {'src/egui.wgsl', 'src/texture_copy.wgsl'}
            and all(s['selected'] == 'MIT' for s in shaders.values()), 'Changed shader grants')
    readback(image, [(icon['offset'], len(tray), icon['sha256'])]
             + [(s['offset'], s['size'], s['sha256']) for s in shaders.values()])
    snippets = [s['licenseConcluded'] for s in doc['snippets'] if s['snippetFromFile'] == editor['SPDXID']]
    require(snippets.count('OFL-1.1') == 5 and portions['libraryFeatures']['image'] == ['bmp', 'png']
            and 'png unstable SIMD (libpng-2.0)' in portions['portions']['sourceOnly'], 'Different target selection')
    ledger = link_inputs(arch, facts['gnullvm'], links['codeEvidence']['directContributors'], program)
    choices = runtime(program, native, image)
    choices.update({k: [term] for k, term in active.items()})
    choices.update({k: [term] for k, term in links['componentSelections'].items()})
    choices.update({k: [term] for k, term in portions['portions'].items() if k != 'sourceOnly'})
    choices.update(project=[PROJECT], easing=['MIT AND Unlicense'], snippets=sorted(set(snippets)),
                   verifiedData=scope['confirmedForComparison'])
    sites = routines(image, arch, facts['target'])
    terms, omitted, pxfm = conclude(choices, active, decisions, conditional, host)
    require(omitted == SEPARATE and 'clipboard-win v5.4.3' in pxfm['BSL-1.0']
            and 'foldhash v0.2.0' in pxfm['Zlib'], 'Different editor inputs')
    require(terms == set(pxfm) | {'0BSD', PROJECT, 'Apache-2.0', 'CC-BY-4.0', 'CC0-1.0', 'FTL', 'ISC',
                                   'LicenseRef-HarfBuzz-Old-MIT', 'LicenseRef-Pomax', SUN, 'LicenseRef-W3C-2023',
                                   'NCSA', 'OFL-1.1', 'Unicode-3.0', 'Unlicense', 'W3C-20150513'}
            | grants(native['mingw']), 'Changed editor license set')
    expression = ' AND '.join('(' + t + ')' if t == LLVM else t for t in [PROJECT, *sorted(terms - {PROJECT})])
    return dict(msiSha256=inventory['msiSha256'], imageSha256=digest(image), noticesSha256=digest(raw),
                licenseConcluded=expression, licenseComments=COMMENTS, combinedWork=combined,
                hasExtractedLicensingInfos=referenced(terms, doc, program, native, links, portions),
                link=ledger, confirmed=choices, sourceOnlyDifferences=omitted, pxfmIndependentEvidence=pxfm,
                pxfmRanges=len(ranges), pxfmBytes=sum(p[1] for p in ranges), sites=sites,
                direct=len(active), indirect=len(conditional), hostOnly=len(host), installedCredits=credits)


def review(directory):
    base = directory / 'IFW-6860e960-private-qa.zip'
    with (archive(checked(directory / 'IFW-6860e960-msi-review.zip', EVIDENCE)) as evidence,
          archive(checked(directory / 'IFW-6860e960-msi-obligations.zip', OBLIGATIONS)) as obligations):
        targets = {a: target(a, *payload(base, REVISION, pins(), a), evidence, obligations) for a in ('x64', 'arm64')}
    return dict(revision=REVISION, targets=targets, distributionApproved=False,
                evidenceSha256=EVIDENCE, obligationsSha256=OBLIGATIONS)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    sys.stdout.buffer.write(encode(review(**vars(parser.parse_args()))))
