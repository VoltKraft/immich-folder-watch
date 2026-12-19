"""Reconcile Windows Cargo units with reviewed originals and modified source trees."""
import json

from license_review import PROJECT, UNKNOWN, digest, require

HISTORY = '63888df8d5eff284b487ba89d4f5d1960a79a2cea6afcef76fa324e1d2b3d56d'
DECISIONS = 'd7981c220285f3570c3511cb63f3b03fb1c037b8cb7ea2aa61a710b8f71b7625'
# See cargo-math-resolution.md and cargo-notice-review-07e3a7ef.md.
# The historical decision for libc applies to its reduced kit only.
REPLACEMENTS = {
    'libc v0.2.191': (
        'MIT',
        '65cd87c9a6d60536580b316ad985726104730a5151c99845f2490428ef91240a',
        '539367c15ccb891b8bf2303cae2c8c2fe6407989721a8c8dfeecb1c72e003e92',
        'cc53911861fafc3c64dc68a9b28748c9ede0d165d2a17459616bee688b9195d7'),
    'libm v0.2.16': (
        'MIT AND BSD-2-Clause AND SunPro AND LicenseRef-Sun-2004',
        'b6d2cec3eae94f9f509c767b45932f1ada8350c4bdb85af2fcab4a3c14807981',
        'b474e03b0d92681de49e6e8432a8b2ec4b316eef21f22744059b7a60090f94a8',
        '8a8a404c7defe19d03a5e3457912953c7e96800b94950c7d87bd6fb2a99c25d6'),
}


def evidence(history, decisions):
    require(digest(history) == HISTORY and digest(decisions) == DECISIONS,
            'Different source decisions')
    current = json.loads(decisions)
    require(current['historicalWorksheet'] == HISTORY and not current['remainingSources']
            and not current['distributionApproved'], 'Incomplete source worksheet')
    return json.loads(history)['records'], current['records']


def source(name, row, historical, current):
    """Source obligations can include examples, comments and tests absent from the PE."""
    if 'sourceProjection' in row:
        if name in REPLACEMENTS:
            terms, upstream, kit, tree = REPLACEMENTS[name]
        else:
            require(name in current, 'Unexpected reduced source ' + name)
            choice = current[name]
            terms, upstream = choice['retainedTerms'], choice['upstreamSha256']
            kit, tree = choice['kitSha256'], choice['compilerTree']
        require(row['archiveSha256'] == upstream and row['sourceProjection']['archiveSha256'] == kit
                and row['verifiedReconstruction'] == row['sourceProjection']
                and row['compilerTree']['compilerTreeSha256'] == tree, 'Different reduced source ' + name)
        return dict(basis='reduced', terms=terms, kitSha256=kit, upstreamSha256=upstream,
                    compilerTreeSha256=tree, projectAdditions=PROJECT)
    require(name not in REPLACEMENTS and name not in current, 'Missing reduced source ' + name)
    if name in historical:
        prior = historical[name]
        require(prior['archiveSha256'] == row['archiveSha256'], 'Different original ' + name)
        return dict(basis='worksheet', terms=prior['sourceLicense'], archiveSha256=row['archiveSha256'])
    choice = row['licenseConcluded']
    require(choice not in (UNKNOWN, 'NONE', '') and isinstance(choice, str), 'Undecided source ' + name)
    if name.endswith(' v0.0.0'):
        require(choice == PROJECT, 'Different project license')
        return dict(basis='project', terms=choice)
    return dict(basis='inventory', terms=choice, archiveSha256=row['archiveSha256'])


def reconcile(packages, worksheets):
    rows = {name: source(name, row, *worksheets) for name, row in packages.items()}
    require(sum(row['basis'] == 'reduced' for row in rows.values()) == 8,
            'Review changed Windows source projections')
    return rows


def variants(texts, sources):
    """Retain the actual grant variants under the worksheet identifiers."""
    entries = {}
    for crate, filename, reference, sha in (
        ('rustls-webpki v0.103.17', 'LICENSE', 'LicenseRef-webpki-plural',
         '5b698ca13897be3afdb7174256fa1574f8c6892b8bea1a66dd6469d3fe27885a'),
        ('untrusted v0.9.0', 'LICENSE.txt', 'LicenseRef-untrusted-0.9.0',
         '7abd9b6960dcf7d4d0a48606a5b71bfe37d472db68d70637f3a58a56785f1621')):
        path = 'crates/' + crate.replace(' v', '-') + '/' + filename
        raw = texts.read(path)
        require(digest(raw) == sha and reference in sources[crate]['terms'].split(' AND '),
                'Different permission for ' + crate)
        entries[reference] = dict(licenseId=reference, extractedText=raw.decode(), paths=[path])
    prefix = 'repository/rust/audit/notices/'
    ref = 'LicenseRef-HarfBuzz-Old-MIT'
    paths = []
    for name, crate in [('data-17.md', 'harfrust v0.12.0'), ('data-followup.md', 'skrifa v0.44.0')]:
        path = prefix + name
        raw = texts.read(path)
        start = raw.index(b'HarfBuzz is licensed under the so-called')
        fragment = raw[start:raw.index(b'\n```', start) + 1]
        require(digest(fragment) == 'ba8f810f2455c2f08e2d56bb49b72f37fcf68f1f4fade38977cfd7372050ad64'
                and ref in sources[crate]['terms'].split(' AND '), 'Different HarfBuzz permission')
        paths.append(path)
    entries[ref] = dict(licenseId=ref, extractedText=fragment.decode(), paths=paths)
    ftl = prefix + 'skrifa-0.44.0-FreeType-FTL.TXT'
    require(digest(texts.read(ftl)) == '08c135755dd589039470f1fdbb400daaabaaa50d0b366d19cebff4d22986baa1'
            and b'based in part on the work of the\nFreeType Team' in texts.read(prefix + 'data-followup.md')
            and 'copyright © 2023, 2024, 2026 The\nFreeType Project'.encode() in texts.read(prefix + 'samples-8.md')
            and all('FTL' in sources[k]['terms'].split(' AND ') for k in ('read-fonts v0.41.0', 'skrifa v0.44.0')),
            'Different FreeType credit or selection')
    return dict(references=entries, freeTypeGrant=ftl, freeTypeCredits=[prefix + f for f in
                ('data-followup.md', 'samples-8.md')])
