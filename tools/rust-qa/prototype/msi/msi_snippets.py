"""Conclude individual byte ranges in both 6860e960 MSIs without modifying the original companions."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import struct
import sys
from zipfile import ZIP_STORED

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import brotli_inputs
from application_licenses import DICTIONARY, HEADERS
from archive_rights import payload
from embedded_terms import dictionary, fonts
from installer_terms import checksum, partition
from license_review import EDITOR, NOTICES, UNKNOWN, WORKER, archive, checked, digest, encode, require
from notice_arrangement import rebuild
from notice_documents import AUDIT, RING, legal_codes
from paired_rights import CURRENT
from rebuild_imports import ROOT
from worker_literals import BROTLI, EVIDENCE

BUNDLES = {'review': EVIDENCE,
           'rights': '9af55667e0f1b88291da307ea02f42ea4f73a85109a032c29591d8acee03ab02',
           'spdx': '18de8ebb23a9e6b9eb107bd69d1f5333e0b47be88a9411544031d709d7dc8ea0'}
REPORTS = {
    'editor': 'bd7cf6412b4062563a424b9024c3b451f04ef80f74dc42785fdd84e31c81ac05',
    'notice': 'fc9ac51a1894c69ad3256a96a6105399618f65195d0e0d42e51991a34825218a',
    'schema': '0aafd3305e2b7d6cec6a9978ca4f60012ddea96c3ee92435bb1ee70b71619ae0',
    'worker': '65259ef39e530b034ff276fff0dbff3b78d76bd2b34f90acbe37cd28c02da11a',
}
PD = 'LicenseRef-MinGW-Disclaimer-PD'
HB = 'LicenseRef-HarfBuzz-Old-MIT'


def snippet(host, data, name, offset, length, sha, decision, basis, detected=None, copyright_text=UNKNOWN):
    end = offset + length
    require(length > 0 and 0 <= offset < end <= len(data) and digest(data[offset:end]) == sha,
            'Invalid snippet bounds or digest for ' + name)
    # SPDX 2.3 clause 9.3 counts from 1, with both endpoints inclusive.
    pointers = dict(startPointer=dict(reference=host, offset=offset+1), endPointer=dict(reference=host, offset=end))
    row = dict(SPDXID=f'SPDXRef-Snippet-{host.removeprefix("SPDXRef-")}-{offset+1}-{end}',
               name=name, ranges=[pointers], snippetFromFile=host, copyrightText=copyright_text,
               licenseConcluded=decision, licenseComments=basis, comment='SHA-256 ' + sha)
    if detected:
        row['licenseInfoInSnippets'] = [detected]
    return row


def verify_ranges(rows):
    by_file = {}
    for row in rows:
        host = row['snippetFromFile']
        pair, = row['ranges']
        start, end = pair['startPointer'], pair['endPointer']
        require(start['reference'] == end['reference'] == host and 1 <= start['offset'] <= end['offset'],
                'Invalid SPDX pointers')
        by_file.setdefault(host, []).append((start['offset'], end['offset']))
    for spans in by_file.values():
        spans.sort()
        require(all(a[1] < b[0] for a, b in zip(spans, spans[1:])), 'Overlapping SPDX ranges')
    require(len({row['SPDXID'] for row in rows}) == len(rows), 'Duplicate snippet ID')


def editor_ranges(host, data, arch, packages, links, portions, references):
    positions = {key: data.find(bytes.fromhex(value)) for key, value in HEADERS.items()}
    for name, font in fonts(data, arch, packages, positions=positions).items():
        yield snippet(host, data, name, font['offset'], font['size'], font['sha256'], 'OFL-1.1',
                      'Original font with OFL name record and credit. Preserve the accompanying full license.',
                      'OFL-1.1', font['copyright'][0])
    for caller, records in references.items():
        for record in records:
            yield snippet(host, data, 'Unicode 16 category data', record['fileOffset'], record['size'],
                          record['sha256'], 'Apache-2.0 AND Unicode-3.0', 'Referenced by ' + caller)
    for key, table in links['retainedTables'].items():
        if key == 'OPEN_TYPE_LANGUAGES':
            group = 'languageTags'
        elif key in ('LEAF', 'TRIE_START', 'TRIE_CONTINUE') or key.startswith('WIDTH_'):
            group = 'unicodeIdentAndWidth'
        else:
            # Shaping has several distinct donors. Do not copy the group expression to every table.
            continue
        yield snippet(host, data, key, table['offset'], table['bytes'], table['sha256'],
                      links['componentSelections'][group], 'See editor-links.json and the associated Unicode and HarfRust notices for ' + group)
    for name in ('CRC32_TABLE', 'FIXED_DIST_TABLE', 'FIXED_LITLEN_TABLE'):
        row = portions['tables'][name]
        yield snippet(host, data, name, row['offset'], row['entries']*4, row['sha256'],
                      portions['portions']['deflateAndCrc'], 'Complete crc32fast or fdeflate array in editor-portions.json.')


def worker_ranges(host, data, arch, packages, decoder, rights, portions, google):
    item = dictionary(data, arch, packages, position=data.find(DICTIONARY))['RFC 7932 dictionary']
    require(data[item['offset']:item['offset']+item['size']] == google['dictionary'], 'Different Google data')
    yield snippet(host, data, 'Brotli dictionary', item['offset'], item['size'], item['sha256'], 'MIT',
                  'Unchanged Google dictionary.c and dictionary.bin. Retain the Dropbox grant for the Rust port.')
    for name, table in decoder['decoder'].items():
        require(len(google[name]) == table['bytes'] and digest(google[name]) == table['sha256'],
                'Changed C and Rust comparison')
        for at in table['fileOffsets']:
            yield snippet(host, data, 'Brotli ' + name, at, table['bytes'], table['sha256'],
                          decoder['selections'][BROTLI]['terms'],
                          'Keep the Google notice for the original data and Dropbox conditions for the Rust port.')
    for name, row in rights['widths'].items():
        yield snippet(host, data, name, row['offset'], row['bytes'], row['sha256'],
                      rights['portions']['unicode-width v0.2.3'], 'Main or shared unicode-width data in worker-rights.json.')
    for package, record in portions['generatedData'].items():
        if package.startswith('icu_'):
            for row in record['matches']:
                yield snippet(host, data, f"{package} {row['file']} #{row['index']}", row['offset'],
                              row['bytes'], row['sha256'], record['dataLicense'],
                              'One complete baked ICU byte literal from worker-portions.json. Keep the associated Unicode notice.')


def stored_offset(raw, info, member):
    """The range refers to stored bytes within the ZIP, excluding the local header."""
    pos = info.header_offset
    size, extra = struct.unpack_from('<HH', raw, pos+26)
    start = pos + 30 + size + extra
    require(raw[pos:pos+4] == b'PK\x03\x04' and info.compress_type == ZIP_STORED
            and info.file_size == info.compress_size == len(member) and raw[start:start+len(member)] == member,
            'Unverified stored member')
    return start


def notice_ranges(host, raw, files, offsets, excerpts, standalone, apache, scope):
    for name, decision in excerpts.items():
        require(name == 'source-notices/' + digest(files[name]) + '.txt', 'Wrong source excerpt')
        yield snippet(host, raw, name, offsets[name], len(files[name]), digest(files[name]), decision['selection'],
                      'Selected for the excerpt in donors.json. Retain separate donor credits and conditions '
                      'for described works and quoted material. Basis ' + decision['basis'] + '.')
    for path, code in legal_codes(files).items():
        lines = files[path].splitlines(True)
        start = len(b''.join(lines[:code['first']-1]))
        end = len(b''.join(lines[:code['last']]))
        yield snippet(host, raw, path + ' legal code', offsets[path]+start, end-start, code['sha256'],
                      code['selection'], 'CC0 applies to the legal code itself under Creative Commons policy. '
                      'Preserve trademark restrictions and the separate terms for the described work.',
                      'CC0-1.0' if path.endswith('data-17.md') else 'CC-BY-4.0')
    name = RING
    yield snippet(host, raw, name, offsets[name], len(files[name]), scope['ring']['licenseFiles'][name],
                  scope['ring']['indexWithPackage'], 'Original index with the package and its referenced notices.')
    name = AUDIT + 'data-resolution.md'
    lines = files[name].splitlines(True)
    passage = b''.join(lines[933:1004])
    index = scope['llvm']['inheritedIndex']
    require(len(passage) == index['bytes'] and digest(lines[1003]) == index['additionalRowSha256'],
            'Changed compiler index')
    yield snippet(host, raw, 'DXC inherited LLVM documentation', offsets[name]+len(b''.join(lines[:933])),
                  len(passage), digest(passage), index['license'],
                  'Preserve the complete NCSA text and inherited index, including the additional miniz entry.',
                  'NCSA', lines[939].decode().strip())
    # These are licenses found in intact accompanying documents. Do not
    # infer that the terms on the software also license the template.
    require(standalone['documents'].keys().isdisjoint(apache['documents']), 'Duplicate notice group')
    for name, record in {**standalone['documents'], **apache['documents']}.items():
        if name in apache['documents']:
            license_id = 'Apache-2.0'
        else:
            group = record['group']
            if group == 'MinGW public domain statement':
                yield snippet(host, raw, name, offsets[name], len(files[name]), record['sha256'], PD,
                              'The dedication expressly addresses this file. Retain the disclaimer.', PD)
                continue
            license_id = 'OFL-1.1' if group.startswith('OFL ') else group.split()[0]
        yield snippet(host, raw, name, offsets[name], len(files[name]), record['sha256'], UNKNOWN,
                      'Supply the intact notice with its work. The detected terms describe the work. '
                      'No separate license expression for the wording is asserted.', license_id)


def old_mit(files):
    copies = []
    for path in ('data-17.md', 'data-followup.md'):
        raw = files[AUDIT + path]
        start = raw.index(b'HarfBuzz is licensed under the so-called')
        copies.append(raw[start:raw.index(b'\n```', start)+1])
    require(copies[0] == copies[1] and digest(copies[0]) ==
            'ba8f810f2455c2f08e2d56bb49b72f37fcf68f1f4fade38977cfd7372050ad64', 'Different HarfBuzz grant')
    return dict(licenseId=HB, extractedText=copies[0].decode())


def matching(target, inventory):
    images = inventory['installed']
    for key, expected in [('msiSha256', inventory['msiSha256']), ('workerSha256', images[WORKER]['sha256']),
                          ('imageSha256', images[EDITOR]['sha256']), ('noticesSha256', images[NOTICES]['sha256'])]:
        if key in target:
            require(target[key] == expected, 'Mismatched ' + key)


def review(archives, arch, pins, reports, prior, google, created):
    portable, facts = payload(archives, CURRENT, pins, arch)
    document = json.loads(prior)
    rows, _ = partition(document, facts['installed'], facts['installerAction']['sha256'])
    package, = document['packages']
    require(checksum(package, 'SHA256') == facts['msiSha256'] and package['licenseConcluded'] == UNKNOWN,
            'Different MSI inventory')
    targets = {}
    for key, report in reports.items():
        require(report['revision'] == CURRENT and report.get('distributionApproved', False) is False,
                'Different report scope')
        targets[key] = report['targets'][arch]
        matching(targets[key], facts)
    with archive(portable) as z:
        editor, worker, raw = [z.read(f'immich-folder-watch-windows-{arch}/' + name)
                               for name in (EDITOR, WORKER, NOTICES)]
    with archive(raw) as z:
        files = {name: z.read(name) for name in z.namelist()}
        require(raw == rebuild(files), 'Different archive layout')
        offsets = {name: stored_offset(raw, z.getinfo(name), data) for name, data in files.items()}
    portable_doc = json.loads(files['portable.spdx.json'])
    reference, = document['externalDocumentRefs']
    require(reference['spdxDocument'] == portable_doc['documentNamespace']
            and reference['checksum'] == dict(algorithm='SHA256', checksumValue=digest(files['portable.spdx.json'])),
            'Different portable document')
    for path, sha in targets['decoder']['selections'][BROTLI]['members'].items():
        require(digest(files[path]) == sha, 'Missing decoder credit')
    require(digest(files['repository/tools/rust-qa/workspace-http/notices/google-brotli-LICENSE'])
            == brotli_inputs.INPUTS['LICENSE'], 'Changed Google grant')
    packages = portable_doc['packages']
    items = list(editor_ranges(rows[EDITOR]['SPDXID'], editor, arch, packages, targets['editor-links'],
                               targets['editor-portions'], targets['editor']['unicodeReferences']))
    items.extend(worker_ranges(rows[WORKER]['SPDXID'], worker, arch, packages, targets['decoder'],
                               targets['worker-rights'], targets['worker-portions'], google))
    items.extend(notice_ranges(rows[NOTICES]['SPDXID'], raw, files, offsets, reports['donors']['primaryExcerpts'],
                               targets['standalone'], targets['apache-rights'], targets['notice']))
    verify_ranges(items)
    document['snippets'] = items
    document['hasExtractedLicensingInfos'].append(old_mit(files))
    for name, row in targets['standalone']['documents'].items():
        key = row['group']
        if key == 'MinGW public domain statement':
            key = PD
        if key.startswith('LicenseRef-'):
            document['hasExtractedLicensingInfos'].append(dict(licenseId=key, extractedText=files[name].decode()))
    document['name'] += '-snippets'
    document['creationInfo'] = dict(created=created, creators=['Tool: IFW-MSI-snippets-1.0'],
                                    comment=f"Private analysis of {digest(prior)} using reports {digest(encode(REPORTS))}.")
    rows[WORKER]['licenseComments'] = (
        'AGPL-3.0-only for the combined program. Preserve the individual code and data grants. '
        f"{len(targets['worker']['sourceOnly'])} source-only decisions including encoding_rs, simdutf8 and "
        f"sync_wrapper. {len(targets['worker']['conditionalPortions'])} indirect inputs have conditional terms. "
        'Caller analysis does not prove physical absence. No complete binary expression.')
    rows[EDITOR]['licenseComments'] += ' Retain Apache-2.0 and Unicode-3.0 for the category data and MIT and W3C-20150513 for cursor names.'
    rows[NOTICES]['licenseComments'] += ' Apply the ring and NCSA index decisions in the context of their accompanying works.'
    package['licenseComments'] += ' The schema review reconciles the 361 records with project choices and binder defaults.'
    document['documentNamespace'] += '-snippets-' + digest(encode(document))
    return encode(document)


def generate(transfer, inputs, reports, created):
    parsed = datetime.strptime(created, '%Y-%m-%dT%H:%M:%SZ')
    require(parsed.isoformat(timespec='seconds') + 'Z' == created, 'Invalid creation time')
    pins = {k: v for v, k in (s.split() for s in (ROOT / 'docs/rust/candidate-6860e960.sha256').read_text().splitlines())}
    records = {k: json.loads(checked(reports / (k+'.json'), sha)) for k, sha in REPORTS.items()}
    prior = {}
    for key, names in [('review', ['worker-portions', 'worker-rights', 'editor-links', 'editor-portions', 'apache-rights']),
                       ('rights', ['worker', 'standalone']), ('spdx', ['donors'])]:
        with archive(checked(transfer / f'IFW-6860e960-msi-{key}.zip', BUNDLES[key])) as z:
            for name in names:
                records['decoder' if name == 'worker' else name] = json.loads(z.read('reports/' + name + '.json'))
            if key == 'spdx':
                prior = {a: z.read('spdx/' + a + '.spdx.json') for a in ('x64', 'arm64')}
    google = brotli_inputs.reconstruct(inputs)
    return {a: review(transfer/'IFW-6860e960-private-qa.zip', a, pins, records, doc, google, created)
            for a, doc in prior.items()}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('transfer', 'inputs', 'reports', 'destination'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--created', required=True)
    args = parser.parse_args()
    outputs = generate(args.transfer, args.inputs, args.reports, args.created)
    args.destination.mkdir()
    for arch, data in outputs.items():
        (args.destination / (arch + '.spdx.json')).write_bytes(data)
