"""Reconcile the installed notice ZIP with the earlier private review. Emit evidence, never rewrite the SPDX."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import notice_delta as delta
import notice_documents as documents
from inventory import spdx_sha1
from license_review import NOTICES, PROJECT, UNKNOWN, archive, digest, encode, require
from rebuild_imports import ROOT, checked

PREVIOUS = 'ee7cb9d2983cdac410f26c5a876b6f0bd84e1961a90498ce0b44300a47764adb'
APACHE = 'crates/encoding_rs-0.8.44/LICENSE-APACHE'
APACHE_SHA = 'cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30'
CORE = re.compile(r'Apache License Version 2\.0, January 2004 .*?END OF TERMS AND CONDITIONS')
TRUST = 'https://trustee.ietf.org/wp-content/uploads/IETF-TLP-4.pdf'
RING = documents.RING
COMMENT = (
    'Reviewed the archive as a collection. The project grant covers its own writing. The SPDX data '
    'license covers metadata. The archive also contains software, required license copies, limited RFC '
    'quotations and explanatory texts. Preserve the ring index with the package under both '
    'declared conditions. Permissions to reproduce templates with their packages do not establish '
    'a single grant on all wording in the combined credit documents.')
# Each prefix addresses a complete SHA-256 in the authenticated original worksheet.
# These subjects describe the enclosed texts. They do not license the ZIP.
SUBJECTS = {
    'MIT choice': ('11789f45bb1 13361f93b3d ec82b96487e d3824f88d34 01c266bced4 d2a809eafab '
                   '90eb64f0279 92b81db30f7 db11fec9946 23860c2a7b5 c30152c94a6 3210be7332b'),
    'Apache conditions': '8ada45cd9f8 eba68420407 aaff376532e 35242e7a83f 6df43f6f4b5',
    'Apache reference': '644d05561bc 9eacbcb81be 553fffcd9b1',
    'Zlib': '84b34dd7608 01e533bd94e 0a54e647fe5 ae895c8576e',
    '0BSD': '861399f8c21', 'Unlicense': '7e12e5df4ba', 'BSD-2-Clause': '83c1763356e',
    'Tectonic MIT': '1e2b7ade3fb', 'MIT permission': '6ee2ed6c777',
    'authors': '91029dd59a5', 'license index': 'b3d734001a9', 'image attribution': 'cce791f4d42',
}


def unmatched(files, old, packages):
    """Classify every complete Cargo document without a selected text match in the old scanner."""
    lookup = {key: title for title, keys in SUBJECTS.items() for key in keys.split()}
    result = {}
    seen = set()
    for path, row in old.items():
        if not path.startswith('crates/') or row['observed']:
            continue
        key = row['sha256'][:11]
        require(key in lookup and digest(files[path]) == row['sha256'], 'Unexpected whole Cargo text')
        subject = lookup[key]
        seen.add(key)
        package, = row['packages']
        record = result[path] = dict(sha256=row['sha256'], package=package, subject=subject)
        if subject == 'MIT choice':
            grants = [p for p in packages[package]['notices'] if 'MIT' in old[p]['observed']]
            require(b'MIT' in files[path] and grants and all(g in files for g in grants),
                    'Missing accompanying MIT terms')
            record.update(selection='MIT', retain=sorted(grants))
    require(seen == lookup.keys() and len(result) == 41, 'Different unmatched Cargo documents')
    return result


def normalized(data):
    return ' '.join(data.decode().split()).replace('https://', 'http://')


def apache(files):
    """Compare every complete occurrence of sections 1–9, leaving all surrounding material intact."""
    require(digest(files[APACHE]) == APACHE_SHA, 'Different Apache reference')
    original, = CORE.findall(normalized(files[APACHE]))
    forms = {original: 'matching terms',
             original.replace('http://www.apache.org/licenses/', 'http://www.apache.org/licenses/LICENSE-2.0', 1):
                 'explicit license URL',
             re.sub(r'[(][abcd][)] ', '', original): 'unlabelled clauses'}
    matches = {}
    for path, raw in files.items():
        for core in CORE.findall(normalized(raw)):
            require(core in forms, 'Unreviewed Apache wording in ' + path)
            matches.setdefault(path, []).append(forms[core])
    return matches


def equivalence(files, old, current, previous):
    """Reconstruct the earlier path-to-digest map from authenticated 0caf8165 and af03720d records."""
    earlier = {k: row['sha256'] for k, row in old.items() if k not in previous['removed']}
    earlier.update(previous['added'])
    earlier.update(previous['regenerated'])
    hashes = {k: digest(raw) for k, raw in files.items()}
    revised = delta.RUNTIME in hashes
    additions = {delta.RUNTIME} if revised else set()
    division = current.get('documents', {}).get('divisionCredits')
    if division is not None:
        require(revised and division == dict(path=delta.DIVISION, sha256=delta.DIVISION_SHA)
                and hashes.get(delta.DIVISION) == delta.DIVISION_SHA, 'Unreviewed division notice')
        additions.add(delta.DIVISION)
    require(len(earlier) == previous['members'] and set(hashes) == earlier.keys() | additions,
            'Unexpected archive path changes')
    changed = {k: dict(before=v, after=hashes[k]) for k, v in earlier.items() if hashes[k] != v}
    expected = delta.GENERATED | {delta.NATIVE} if revised else set()
    require(changed.keys() == expected and current['excerpts'] == previous['excerpts'],
            'Changed notices or excerpt decisions')
    if revised:
        require(hashes[delta.RUNTIME] == delta.notice_collections.RUNTIME
                and hashes[delta.NATIVE] == delta.notice_collections.NATIVE, 'Unreviewed new texts')
    return dict(previousNoticesSha256=previous['noticesSha256'], unchanged=len(earlier)-len(changed),
                changed=changed, added={k: hashes[k] for k in hashes.keys() - earlier.keys()})


def passages(files):
    """Only the quoted RFC prose uses the restricted excerpt permission. Keep the ABNF separate."""
    prose = 'source-notices/2e07242141d5522ef6cba44b76877cdbd10725844e1c33e81f4f6497f84cd647.txt'
    dns = 'source-notices/32f149eec6458a195e90031b6c54af2300ce1b15e31834ea404374e71b23b3e1.txt'
    rows = []
    for path, first, last, license_id, expected in (
            (dns, 3, 4, 'LicenseRef-RFC6125-Excerpt', '57c665d8162e2e025ab8fa0586fe9f76afc2bac4ecdac0fcd1a3437e35ed1c1f'),
            (prose, 13, 16, 'BSD-3-Clause', '595bd242cd258d4f7e7a77b0d733af0df4fd4a406e4782eb98b14574e832005c'),
            (prose, 6, 10, 'LicenseRef-RFC7230-Excerpt', '14154650afde8504bddb08a65635f3f8c065262ef5a64138ddf9ab8990df0886')):
        if license_id == 'LicenseRef-RFC7230-Excerpt' and delta.RUNTIME not in files:
            continue
        data = b''.join(files[path].splitlines(keepends=True)[first-1:last])
        require(digest(data) == expected, 'Changed RFC passage')
        rows.append(dict(path=path, first=first, last=last, sha256=expected, selection=license_id))
    return rows


def references(files, documents):
    """Return exact short references for the quoted segments, not the terms of their source crates."""
    rows = []
    for path, first, last, name in [(delta.PORTS, 305, 310, 'RFC6125'), (delta.NATIVE, 281, 292, 'RFC7230')]:
        if path == delta.NATIVE and delta.RUNTIME not in files:
            continue  # Keep the optional historical TLP quotation outside this report.
        text = b''.join(files[path].splitlines(keepends=True)[first-1:last]).decode()
        require(TRUST in text and '3.c.iii' in text and name.replace('RFC', 'RFC ') in text,
                'Changed RFC licensing reference')
        rows.append(dict(licenseId='LicenseRef-' + name + '-Excerpt', extractedText=text, seeAlsos=[TRUST],
                         comment=f'{path} lines {first}–{last}. Applies to the unmodified prose only.'))
    wording = re.search(rb'Everyone is permitted to copy and distribute verbatim copies\s+'
                        rb'of this license document, but changing it is not allowed\.', files['repository/LICENSE'])
    require(wording is not None and len(documents['verbatimFSF']) == 5
            and all(b' '.join(wording[0].split()) in b' '.join(files[p].split()) for p in documents['verbatimFSF']),
            'Different verbatim copying permissions')
    rows.append(dict(licenseId='LicenseRef-FSF-Verbatim', extractedText=wording[0].decode()))
    return rows


def composition(raw, old, record, previous):
    """Record narrow decisions for members and distinguish candidate text matches from file conclusions."""
    with archive(raw) as notices:
        files = {path: notices.read(path) for path in notices.namelist()}
    manifest = json.loads(files['manifest.json'])
    packages = manifest['packages']
    docs = record['documents']
    comparison = equivalence(files, old, record, previous)
    additional = unmatched(files, old, packages)
    sections = apache(files)
    require(all((k in sections) == (row['subject'] == 'Apache conditions') for k, row in additional.items()),
            'Different Apache text coverage')
    decisions = {'NOTICE.txt': PROJECT, **{k: 'LicenseRef-FSF-Verbatim' for k in docs['verbatimFSF']}}
    decisions.update({k: ' AND '.join(grants) for k, grants in docs['sources'].items()})
    for path, row in additional.items():
        if row.get('selection') == 'MIT':
            decisions[path] = 'MIT'
    authored = documents.authored(files, packages)
    decisions.update({row['path']: row['selection'] for row in authored})
    decisions.update(documents.repository_selections(files, packages))
    require(len(decisions) == 40 and RING not in decisions, 'Different scoped conclusions')
    splits = documents.partitions(files, docs.get('divisionCredits', {}).get('path'))
    cargo = documents.cargo(files, old, decisions, additional, sections, splits)
    fonts = documents.font_notices(files, manifest['fonts'])
    repository = documents.repository(files, decisions, docs, fonts, splits, sections)
    paths = [path for entries in [*cargo.values(), *repository.values()] for path in entries]
    require(len(paths) == len(set(paths))
            and set(paths).isdisjoint(record['excerpts'])
            and set(paths) | record['excerpts'].keys() | delta.GENERATED == files.keys(), 'Unaccounted member')
    isc = dict(permission=documents.ISC_PERMISSION, url='https://www.isc.org/licenses/',
               comment='Applies to the ISC template only. Retain the software notices.')
    return dict(comparison=comparison, selectedMembers=decisions, rfcPassages=passages(files),
                extractedReferences=references(files, docs), externalTemplatePermission=isc,
                furtherCargoTexts=additional, subjects=Counter(v['subject'] for v in additional.values()),
                apacheSections=sections, apacheOccurrences=Counter(v for rows in sections.values() for v in rows),
                apacheIdenticalFiles=sorted(k for k, raw in files.items() if digest(raw) == APACHE_SHA),
                accompanyingIndexes=documents.indexes(files, packages), authoredCredits=authored,
                cargoDocuments=cargo, compositeParts=splits, legalCodes=documents.legal_codes(files),
                donorExcerpts=documents.donor_excerpts(files, record['excerpts']),
                fontCredits=fonts, repositoryDocuments=repository)


def file_decision(document, raw):
    """Copy the matching SPDX File fields for review without changing the shipped companion."""
    row, = [f for f in document['files'] if f['fileName'].endswith('/' + NOTICES)]
    require(row['licenseConcluded'] == UNKNOWN and 'ARCHIVE' in row['fileTypes']
            and [c['checksumValue'] for c in row['checksums'] if c['algorithm'] == 'SHA256'] == [digest(raw)]
            and [c['checksumValue'] for c in row['checksums'] if c['algorithm'] == 'SHA1'] == [spdx_sha1(raw)],
            'Different installed archive')
    return dict(row, licenseComments=COMMENT)


def review(terms, artifacts, tlp, report, previous):
    history = json.loads(checked(previous, PREVIOUS))['targets']
    old = json.loads(checked(terms, delta.EVIDENCE['terms.json']))['targets']
    text = checked(tlp, delta.notice_collections.TLP)
    data = report.read_bytes()
    current = json.loads(data)
    revision = current['revision']
    require(re.fullmatch('[a-f0-9]{40}', revision) and current['synthetic'] is False
            and current['distributionApproved'] is False, 'Expected a private product comparison')
    pins = (ROOT / 'docs/rust' / ('candidate-' + revision[:8] + '.sha256')).read_text().splitlines()

    def original(stem):
        path = artifacts / (stem + '-' + revision + '.zip')
        blob = path.read_bytes()
        require(digest(blob) + '  ' + path.name in pins, 'Different artifact ' + path.name)
        return archive(blob)

    results = {}
    for arch in delta.PROFILES:
        prefix = 'immich-folder-watch-windows-' + arch
        with original('windows-payload-' + arch) as payload:
            portable = payload.read(prefix + '.zip')
        with archive(portable) as package:
            raw = package.read(prefix + '/' + NOTICES)
        suffix = 'arm64-experimental' if arch == 'arm64' else arch
        with original('private-rust-msi-' + suffix) as installer:
            msi = digest(installer.read('prototype.msi'))
            with archive(installer.read('companion.zip')) as companion:
                document = json.loads(companion.read('installer.spdx.json'))
                inventory = json.loads(companion.read('inventory.json'))
                with archive(raw) as notices:
                    require(companion.read('portable.spdx.json') == notices.read('portable.spdx.json'),
                            'Different companion SPDX')
        record = delta.compare(raw, old[arch], arch, revision, tlp=text)
        require(current['targets'][arch] == dict(record, msiSha256=msi)
                and msi == inventory['msiSha256'] and revision == inventory['revision']
                and digest(portable) == inventory['portableSha256']
                and digest(raw) == inventory['installed'][NOTICES]['sha256'], 'Different installed notice evidence')
        results[arch] = dict(msiSha256=msi, proposedFile=file_decision(document, raw),
                             **composition(raw, old[arch]['members'], record, history[arch]))
    return dict(revision=revision, targets=results, distributionApproved=False,
                previousReportSha256=PREVIOUS, reportSha256=digest(data))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('terms', 'artifacts', 'tlp', 'report', 'previous'):
        parser.add_argument(name, type=Path)
    sys.stdout.buffer.write(encode(review(**vars(parser.parse_args()))))
