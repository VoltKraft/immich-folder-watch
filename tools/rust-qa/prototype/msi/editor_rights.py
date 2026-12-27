"""Follow FreeType inputs through Fontations to the editors and their installed grants."""
import argparse
import ast
import io
import json
from pathlib import Path
import re
import struct
import sys
import tarfile
import tomllib

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from archive_rights import payload
from editor_terms import NOTICES_DIR, ROOT, section
from license_review import EDITOR, NOTICES, UNKNOWN, archive, checked, digest, encode, receipt, require

INPUTS = {
    'read-fonts.crate': '046a7d674daf459825b32f5062056d6882db0d2f5a479fbd76ccfc870ac18709',
    'ttinterp.c': '8ac535b3945a8c3c8e100608b1014d6bdccb9c57e0183dcab0dafbe2fd3b7188',
    'skrifa.crate': '819ab7d62b1d3e72d9d9dea5650bac30424f9111364bb94928dbf5ecad1baa68',
    'old-gen_autohint_styles.py': '6d54e9e0530300cdc7d37eac0b5c8df2d45108ad56544683b57f9e2bc7d68784',
    'old-workspace.toml': '1c78670ef3c03de6520cae9dd909bc486fd3cb53c762d7c5380b782d0a256414',
    'old-Cargo.toml': '6af79356ce466106c4ab56122b27bd230861177ea7b75d557b1ba5b0baaa5f03',
    'old-LICENSE-MIT': '8a62fa27ffdccc3df19dce90f8bb3d572e27aecffc1a383d0c2601834dcec434',
    'updated-LICENSE-MIT': '7b4c9a3946dfcea7967582760e963e27799e225dcf20565c8ef55324bb017427',
    'afcover.h': 'e5ea42fedd23d31e1e669a425e3c62e4195eece80ec029bb69b8b7e1a98ccde1',
    'afscript.h': 'd91ff95944c45ba3d65ea6b4c7d6d81086278572011cd4404c6ee8ed81a3abb5',
    'afranges.c': '8b69b3edfeeb482a8eb421087440c26fbb13321adcafff0ee61fd82f224ada1b',
    'afblue.h': 'f61a44ae5ea1403ee6245831e08ece57559e8dbac56d2a187d9b50dfebbf7405',
    'afblue.dat': 'de7e14d560c92692eebf4f8afe90e77612ca17a57d4fc465adc484500475bc10',
}
READ_FONTS_KIT = 'a594ff67c788bb8a16844f5de166a15f48f958e41a94d0599e318ccb87395525'
FTL = '08c135755dd589039470f1fdbb400daaabaaa50d0b366d19cebff4d22986baa1'
FLAGS = {'0': 0, 'TOP': 2, 'SUB_TOP': 4, 'NEUTRAL': 8, 'X_HEIGHT': 32, 'LONG': 64, 'HORIZONTAL': 4, 'RIGHT': 2}


def compare_donors(inputs, scripts, features):
    """Include the optional Indic, CJK and vertical CJK definitions. Omit disabled entries."""
    def source(name):
        return re.sub(r'/\*.*?\*/|#if 0.*?#endif|//[^\n]*', '', inputs[name].decode(), flags=re.S)

    codes = re.findall(r'COVERAGE\(\s*\w+,\s*\w+,\s*"([^"]+)",([^)]*)\)', source('afcover.h'))
    require(len(features) == 10 and features == [
        dict(name=name, tag=''.join(re.findall(r"'(.)'", chars))) for name, chars in codes], 'Different features')
    rows = re.findall(r'SCRIPT\(\s*\w+,\s*(\w+),\s*"([^"]+)",\s*\w+,\s*HINTING_(\w+),\s*("[^)]*")\s*\)',
                      source('afscript.h'))
    properties = {tag: (name, direction == 'TOP_TO_BOTTOM', ast.literal_eval('b' + text.replace('" "', '"')).decode())
                  for tag, name, direction, text in rows}
    ranges = {}
    for tag, mark, body in re.findall(r'af_(\w+?)_(nonbase_)?uniranges\[\]\s*=\s*\{([^}]*)\}', source('afranges.c')):
        pairs = re.findall(r'AF_UNIRANGE_REC\(\s*(0x\w+),\s*(0x\w+)\s*\)', body)
        ranges[tag.upper(), 'non_base_ranges' if mark else 'base_ranges'] = [(int(x, 16), int(y, 16)) for x, y in pairs]
    data = source('afblue.dat').replace('#ifdef AF_CONFIG_OPTION_CJK_BLUE_HANI_VERT', '')
    data = data.replace('PROPERTY_CJK_HORIZ', 'PROPERTY_CJK_HORIZONTAL')
    strings = {key: ''.join(re.findall(r'"([^"]+)"', text))
               for key, text in re.findall(r'AF_BLUE_STRING_(\w+)\s*((?:"[^"]+"\s*)+)', data)}
    zones = {}
    for tag, body in re.findall(r'AF_BLUE_STRINGSET_(\w+)\s*((?:\{[^}]+\}\s*)+)', data):
        values = re.findall(r'\{\s*AF_BLUE_STRING_(\w+),([^}]+)\}', body)
        zones[tag] = [(strings[k], ' '.join(re.sub('AF_BLUE_PROPERTY_(?:LATIN|CJK)_', '', v).split()))
                      for k, v in values if k != 'MAX']
    expected = {s['tag'].replace('LAOO', 'LAO') for s in scripts} - {'HMNP'}
    require(properties.keys() == expected and len(expected) == 60 and len(ranges) == 120
            and zones.keys() <= expected, 'Different autofit scripts')
    for s in scripts:
        tag = s['tag'].replace('LAOO', 'LAO')
        if tag == 'HMNP':
            continue  # Fontations added this script separately.
        require(properties[tag] == (s['name'], s['hint_top_to_bottom'], s['std_chars'])
                and all(ranges[tag, key] == s[key] for key in ('base_ranges', 'non_base_ranges'))
                and zones.get(tag, []) == s['blues'], 'Different autofit data for ' + tag)
    return dict(scripts=len(properties), features=len(features), ranges=sum(map(len, ranges.values())),
                zoneEntries=sum(map(len, zones.values())), additionalScript='HMNP')


def character_ranges(scripts, styles):
    """The first covering script wins. Mark non-base characters only inside that script."""
    assignments = {}
    for script, row in enumerate(scripts):
        index = styles.index((row['name'], script, ''))
        marks = {code for lo, hi in row['non_base_ranges'] for code in range(lo, hi + 1)}
        for lo, hi in row['base_ranges']:
            for code in range(lo, hi + 1):
                assignments.setdefault(code, index | (256 if code in marks else 0))
    merged = []
    for code, style in sorted(assignments.items()):
        if merged and merged[-1][1:] == (code-1, style):
            merged[-1] = merged[-1][0], code, style
        else:
            merged.append((code, code, style))
    return merged


def instruction_lengths(inputs):
    """Match the 256 signed TrueType opcode lengths, including the two variable sizes."""
    with tarfile.open(fileobj=io.BytesIO(inputs['read-fonts.crate'])) as crate:
        source = crate.extractfile('read-fonts-0.41.0/src/tables/glyf/bytecode/opcode.rs').read()
        require(crate.extractfile('read-fonts-0.41.0/LICENSE-MIT').read() == inputs['updated-LICENSE-MIT'],
                'Different read-fonts grant')
    table = source.split(b'const OPCODE_LENGTHS: [i8; 256] = [')[1].split(b']')[0]
    upstream = inputs['ttinterp.c'].split(b'opcode_length[256] =')[1].split(b'}')[0]
    lengths = re.findall(rb'-?\d+', table)
    require(len(lengths) == 256 and lengths == re.findall(rb'-?\d+', upstream), 'Different opcode lengths')
    return struct.pack('<256b', *map(int, lengths))


def tables(inputs):
    with tarfile.open(fileobj=io.BytesIO(inputs['skrifa.crate'])) as crate:
        def read(name):
            return crate.extractfile('skrifa-0.44.0/' + name).read()
        source = read('scripts/gen_autohint_styles.py')
        generated = read('generated/generated_autohint_styles.rs').decode()
        require(read('LICENSE-MIT') == inputs['updated-LICENSE-MIT'] and
                tomllib.loads(read('Cargo.toml').decode())['package']['license'] == 'MIT OR Apache-2.0',
                'Different Skrifa terms')
    workspace = tomllib.loads(inputs['old-workspace.toml'].decode())['workspace']
    require(inputs['old-gen_autohint_styles.py'].replace(b'pub(super) const', b'pub const') == source
            and tomllib.loads(inputs['old-Cargo.toml'].decode())['package']['license'] == {'workspace': True}
            and workspace['package']['license'] == 'MIT OR Apache-2.0'
            and inputs['old-LICENSE-MIT'].replace(b'Colin Rothfels', b'Fontations Developers')
            == inputs['updated-LICENSE-MIT'], 'Different historical Fontations terms or data')
    # Parse only literal assignments without executing code from the archive.
    values = {n.targets[0].id: ast.literal_eval(n.value) for n in ast.parse(source).body if isinstance(n, ast.Assign)}
    scripts, features = values['SCRIPT_CLASSES'], values['STYLE_FEATURES']
    styles = []
    for i, script in enumerate(scripts):
        script['blues'] = [(v.replace(r'\u{200d}', '\u200d'), f) for v, f in script['blues']]
        tag = script['tag']
        script['group'] = 1 if tag in values['CJK_GROUP'] else 2 if tag in values['INDIC_GROUP'] else 0
        if tag in values['SCRIPTS_WITH_FEATURES']:
            styles.extend((script['name'] + ' ' + f['name'], i, f['tag']) for f in features)
        styles.append((script['name'], i, ''))
    ranges = re.findall(r'(non_)?base_range\((\d+), (\d+), (\d+)\)', generated)
    require((len(scripts), len(styles), len(ranges)) == (61, 91, 433), 'Unexpected table sizes')
    entries = [(int(lo), int(hi), int(index) | (256 if mark else 0)) for mark, lo, hi, index in ranges]
    require(entries == character_ranges(scripts, styles), 'Different generated style ranges')
    packed = b''.join(struct.pack('<IIHxx', *entry) for entry in entries)
    return scripts, styles, packed, compare_donors(inputs, scripts, features)


def verify_copy(data, address, start, scripts, styles):
    """Follow all relocated names, alignment strings, flags, and links between the two arrays."""
    def string(pos, value):
        ptr, size = struct.unpack_from('<QQ', data, pos)
        offset = ptr - address
        require(size == len(value.encode()) and (not size or
                (0 <= offset <= len(data) - size and data[offset:offset+size] == value.encode())),
                'Different UTF-8 data pointer or length')

    require(0 <= start <= len(data) - 56*len(scripts), 'Truncated script array')
    for i, row in enumerate(scripts):
        pos = start + 56*i
        string(pos, row['name'])
        string(pos + 16, row['std_chars'])
        ptr, count, tag, group, direction = struct.unpack_from('<QQ4sBB', data, pos + 32)
        require((count, tag, group, direction) == (len(row['blues']), row['tag'].capitalize().encode(),
                                                   row['group'], row['hint_top_to_bottom']), 'Different script class')
        zone = ptr - address
        require(not count or 0 <= zone <= len(data) - 24*count, 'Invalid zone pointer')
        for text, flags in row['blues']:
            string(zone, text)
            bits, = struct.unpack_from('<H', data, zone + 16)
            require(bits == sum(FLAGS[f] for f in flags.split(' | ')), 'Different zone flags')
            zone += 24
    reference = data[start:start+16] + struct.pack('<Q', address + start)
    require(data.count(reference) == 1, 'Expected one linked style array')
    first = data.index(reference)
    require(first + 40*len(styles) <= len(data), 'Truncated style array')
    for i, (name, script, feature) in enumerate(styles):
        pos = first + 40*i
        string(pos, name)
        ptr, index, enabled, tag = struct.unpack_from('<QQB4s', data, pos + 16)
        require(ptr == address + start + script*56 and i == index and enabled == bool(feature)
                and (not enabled or tag == feature.encode()), 'Different style class')
    return first


def match(image, target, scripts, styles, ranges, lengths):
    address, offset, data = section(image, target)
    require(data.count(lengths) == 1, 'Expected one TrueType instruction table')
    # Search for the first script pointer followed by the Adlm tag in the same record.
    copies = []
    for name in re.finditer(b'Adlam', data):
        ref = struct.pack('<QQ', address + name.start(), 5)
        for hit in re.finditer(re.escape(ref), data):
            pos = hit.start()
            if data[pos+48:pos+52] == b'Adlm':
                first = verify_copy(data, address, pos, scripts, styles)
                copies.append(dict(scripts=offset + pos, styles=offset + first))
    require(len(copies) == 3 and data.count(ranges) == 1, 'Unexpected autohint table coverage')
    return dict(autohintCopies=copies, rangesOffset=offset + data.index(ranges), rangesSha256=digest(ranges),
                opcodeOffset=offset + data.index(lengths), opcodeSha256=digest(lengths))


def grants(notices, revision, inputs):
    manifest = json.loads(notices.read('manifest.json'))
    entry = manifest['packages']['skrifa v0.44.0']
    require(manifest['revision'] == revision and entry['archiveSha256'] == INPUTS['skrifa.crate']
            and not entry['compilerTree']['transformations'], 'Different Skrifa archive')
    mit = 'crates/skrifa-0.44.0/LICENSE-MIT'
    fonts = manifest['packages']['read-fonts v0.41.0']
    font_mit = 'crates/read-fonts-0.41.0/LICENSE-MIT'
    require(fonts['archiveSha256'] == INPUTS['read-fonts.crate'] and font_mit in fonts['notices']
            and fonts['reviewedTopLevelLicense'] == entry['reviewedTopLevelLicense'] == 'MIT'
            and fonts['sourceProjection']['archiveSha256'] == READ_FONTS_KIT
            and not any(t['path'] == 'src/tables/glyf/bytecode/opcode.rs'
                        for t in fonts['compilerTree']['transformations']), 'Different read-fonts source')
    samples = NOTICES_DIR + 'samples-8.md'
    ftl = NOTICES_DIR + 'skrifa-0.44.0-FreeType-FTL.TXT'
    change = NOTICES_DIR + 'data-followup.md'
    observed = {k: digest(notices.read(k)) for k in (mit, font_mit, ftl, change, samples)}
    require({mit, ftl} <= set(entry['notices']) and observed[mit] == INPUTS['updated-LICENSE-MIT']
            and observed[mit] == observed[font_mit] and observed[ftl] == FTL
            and all(manifest['notices'][k] == v for k, v in observed.items()), 'Missing or changed Fontations grants')
    text = notices.read(change)
    require(b'Portions of this software are based in part on the work of the\nFreeType Team' in text
            and b'CFF hinting and automatic hinting in Rust' in text, 'Missing FreeType credit or change record')
    require(b'FreeType Project (https://freetype.org). All rights reserved.' in notices.read(samples)
            and b'`ttinterp.c`' in notices.read(samples), 'Missing read-fonts FreeType attribution')
    for key in inputs:
        if key.startswith('af') or key == 'ttinterp.c':
            body = re.sub(rb'^ *(\*|//) ?', b'', inputs[key], flags=re.M)
            header = re.search(rb'Copyright \(C\).*?understand and accept it fully\.', body, re.S)
            require(header and text.count(header.group()) == 1, 'Missing FreeType header for ' + key)
    return observed


def review(archives, revision, inputs, manifest=None):
    require(re.fullmatch('[a-f0-9]{40}', revision), 'Expected full product revision')
    manifest = manifest or ROOT / f'docs/rust/candidate-{revision[:8]}.sha256'
    pins = {name: value for value, name in (line.split() for line in manifest.read_text().splitlines())}
    sources = {k: checked(inputs / k, v) for k, v in INPUTS.items()}
    scripts, styles, ranges, donors = tables(sources)
    lengths = instruction_lengths(sources)
    targets = {}
    for arch, machine in [('x64', 'x86_64'), ('arm64', 'aarch64')]:
        portable, inventory = payload(archives, revision, pins, arch)
        root = f'immich-folder-watch-windows-{arch}/'
        with archive(portable) as package:
            image, raw, compiler = (package.read(root + key) for key in (EDITOR, NOTICES, receipt(EDITOR)))
        facts = json.loads(compiler)
        target = machine + '-pc-windows-gnullvm'
        libraries = {u['package'] for u in facts['compilerUnits']['units']
                     if 'lib' in u['kinds'] and target in u['compiledFor']}
        require(facts['revision'] == revision and facts['target'] == target
                and facts['gnullvm']['replaySha256'] == digest(image)
                and {'skrifa v0.44.0', 'read-fonts v0.41.0'} <= libraries, 'Different editor compiler evidence')
        with archive(raw) as notices:
            credits = grants(notices, revision, sources)
        targets[arch] = dict(msiSha256=inventory['msiSha256'], imageSha256=digest(image), noticesSha256=digest(raw),
                             grants=credits, tables=match(image, target, scripts, styles, ranges, lengths),
                             licenseConcluded=UNKNOWN)
    return dict(revision=revision, inputs=INPUTS, freeType=donors, targets=targets,
                projectedReadFontsSha256=READ_FONTS_KIT,
                scriptClasses=len(scripts), styleClasses=len(styles), styleRanges=len(ranges)//12,
                zoneEntries=sum(len(s['blues']) for s in scripts), opcodeLengths=len(lengths), portionTerms='MIT AND FTL',
                distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archives', type=Path)
    parser.add_argument('revision')
    parser.add_argument('inputs', type=Path)
    parser.add_argument('--manifest', type=Path)
    sys.stdout.buffer.write(encode(review(**vars(parser.parse_args()))))
