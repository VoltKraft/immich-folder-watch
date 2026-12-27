"""Rebind all MIT-primary choices to both 6860e960 installers and check specific donor passages."""
import argparse
import json
import re
from pathlib import Path
import sys
from zipfile import ZipFile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from archive_portions import kit_sources, normalized, owner_grants
from archive_rights import original, payload
from composite_rights import read_crate
from license_review import NOTICES, UNKNOWN, archive, checked, digest, encode, require
from notice_documents import AUDIT
from paired_rights import CURRENT, DECISIONS, REPORTS
from rebuild_imports import ROOT

INPUTS = {
    'PeakEwma.scala': 'a8ff4f617c71a10183c2a6cd439185696c835fe9c2b59abb1dfb51e3f82791cc',
    'LICENSE': 'cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30',
    'NOTICE': '834671219aab8f95be5f5dfd6db3891a6b256c133c68bd065c417e1f358d4086',
    'stb_image.h': '594c2fe35d49488b4382dbfaec8f98366defca819d916ac95becf3e75f4200b3',
    'cbrt.c': '22db8d53cf794d7a9696ae48ad0e50a726d8203b78a2521c9dd7c7e0b62a6f6b',
    'http.crate': '75f43d41e26995c17e71ee126451dd3941010b0514a81a9d11f3b341debc2399',
    'hexf-parse.crate': 'dfa686283ad6dd069f105e5ab091b04c62850d3e4cf5d67debad1933f55023df',
    'hexf.toml': '2e5ba11329105c8d4b2518730fb03d48a41be9cc84dc489cada2412fd9776497',
    'hexf.rs': 'd5e571be666a6ee0b17e31a5897bfb8903ad276ca2fa2a098e75dfc05f7c1662',
    'LICENSE-hexf': '3662a9adfe6feddb077f96dfad3cb30408540a2a3eae5a656b7ff4375e622be0',
    'xoshiro128.c': '02ea46a9b9acb5474946a11dfad2c9ecbec7768f3feb05bfdbdd71af3b019982',
    'xoshiro256.c': 'c60fa97279fea9da87b0ffa047eccb6f85d66102ce559aaed8bb5a7217809919',
}


def lines(raw, first, last):
    rows = raw.splitlines(keepends=True)
    require(1 <= first <= last <= len(rows), 'Invalid source line interval')
    return b''.join(rows[first-1:last])


def locate(raw, passage):
    require(passage and raw.count(passage) == 1, 'Expected one exact passage')
    return dict(byteOffset=raw.index(passage), bytes=len(passage), sha256=digest(passage))


def png(text, stb, credit):
    part = lines(text, 3, 5)
    source = lines(stb, 4659, 4661)
    require(part == b''.join(b' ' + row for row in source.splitlines(keepends=True)), 'Changed PNG quotation')
    grant = lines(credit, 249, 264)
    require(grant == lines(stb, 7953, 7968) and lines(stb, 7952, 7952) == b'ALTERNATIVE A - MIT License\n',
            'Changed Barrett permission')
    return dict(source='stb_image.h', excerpt=locate(text, part), donor=locate(stb, source),
                credit=AUDIT + 'data-supplement.md', grant=locate(credit, grant), donorSelection='MIT')


def hexf(text, inputs, credit):
    original_crate = read_crate(inputs['hexf-parse.crate'], {'hexf-parse-0.2.1/' + k
                                                           for k in ('Cargo.toml', 'src/lib.rs')})
    old = original_crate['hexf-parse-0.2.1/src/lib.rs']
    new = inputs['hexf.rs']
    require(b'license = "CC0-1.0"' in original_crate['hexf-parse-0.2.1/Cargo.toml']
            and b'license = "0BSD"' in inputs['hexf.toml'] and b'(0BSD)' in text
            and lines(old, 67, 68) == lines(new, 67, 68)
            and old != new and old.replace(b'(2.0 as $f).powf(exponent as $f)',
                                           b'libm::exp2(exponent as f64) as $f') == new,
            'Different parser revisions')
    require(lines(credit, 386, 395) == inputs['LICENSE-hexf'], 'Different 0BSD permission')
    return dict(source='hexf.rs', grant=locate(credit, inputs['LICENSE-hexf']), credit=AUDIT + 'data-resolution.md',
                donorSelection='0BSD', commonPrefix=locate(new, lines(old, 1, 342)))


def references(text):
    """Distinguish a citation from an included answer, even when it names the answer."""
    found = []
    for line in text.splitlines(keepends=True):
        match = re.fullmatch(rb'[ \t]*// (?:See: )?(https?://stackoverflow\.com/questions/'
                             rb'[0-9]+/[a-z0-9-]+(?:#answer-[0-9]+)?)\n', line)
        require(match, 'Additional material next to question link')
        found.append(dict(url=match[1].decode(), **locate(text, match[1])))
    require(found, 'Missing question link')
    return found


def links(files, records, inputs):
    def key(prefix):
        path, = [k for k in records if k.startswith('source-notices/' + prefix)]
        return path

    def text(prefix):
        return files[key(prefix)]

    http = read_crate(inputs['http.crate'], {'http-0.2.8/src/extensions.rs', 'http-0.2.8/LICENSE-MIT'})
    http_path = 'crates/http-1.5.0/LICENSE-MIT'
    require(http['http-0.2.8/LICENSE-MIT'] == files[http_path], 'Changed http credit')
    cbrt = inputs['cbrt.c']
    libm = 'crates/libm-0.2.16/LICENSE.txt'
    permission = lines(cbrt, 8, 24)
    require(lines(files[libm], 4, 20) == permission, 'Changed CORE-MATH grant')
    tower = AUDIT + 'tower-0.5.3-finagle-'
    require(all(files[tower + k] == inputs[k] for k in ('NOTICE', 'LICENSE')), 'Different Finagle terms')
    namespace = lines(inputs['PeakEwma.scala'], 1, 1).removeprefix(b'package ').strip()
    require(namespace == b'com.twitter.finagle.loadbalancer', 'Different Scala package')
    results = {
        key('df5c13df'): png(text('df5c13df'), inputs['stb_image.h'], files[AUDIT + 'data-supplement.md']),
        key('789daf1d'): hexf(text('789daf1d'), inputs, files[AUDIT + 'data-resolution.md']),
        key('730330ca'): dict(source='http-0.2.8/src/extensions.rs', credit=http_path, donorSelection='MIT',
                              donor=locate(http['http-0.2.8/src/extensions.rs'], text('730330ca'))),
        key('f19171d4'): dict(source='cbrt.c', credit=libm, donorSelection='MIT',
                              excerpt=locate(text('f19171d4'), lines(cbrt, 3, 3)),
                              grant=locate(files[libm], permission)),
        key('757afe4e'): dict(source='NOTICE', credit=tower + 'NOTICE', grantPath=tower + 'LICENSE',
                              sourcePath=locate(text('757afe4e'), namespace.replace(b'.', b'/') + b'/PeakEwma.scala'),
                              excerpt=locate(text('757afe4e'), lines(inputs['NOTICE'], 1, 1)),
                              donorSelection='Apache-2.0'),
    }
    ports = AUDIT + 'ports-supplement.md'
    for prefix, bits in [('bcc30bb6', '128'), ('eabf499d', '256')]:
        name = 'xoshiro' + bits + '.c'
        header = lines(inputs[name], 1, 16)
        authors = b'David Blackman and Sebastiano Vigna'
        require(lines(files[ports], 293, 308) == header and ('xoshiro' + bits + 'plusplus.c').encode()
                in text(prefix), 'Different Rand attribution')
        results[key(prefix)] = dict(source=name, credit=ports, donorSelection='LicenseRef-xoshiro-permission',
                                    excerpt=locate(text(prefix), authors), donor=locate(header, authors),
                                    grant=locate(files[ports], header))
    for k, item in results.items():
        for field in ('credit', 'grantPath'):
            if field in item:
                require(item[field] in records[k]['credits'], 'Unassigned donor credit')
    return results


def verify_choices(files, records, choices, packages):
    reference = normalized(files['crates/adler2-2.0.1/LICENSE-MIT']).removesuffix(b'.')
    require(records.keys() == choices.keys() and len(records) == 186, 'Changed excerpt population')
    for path, row in records.items():
        require(path == 'source-notices/' + digest(files[path]) + '.txt', 'Wrong excerpt bytes')
        choice = choices[path]
        if choice['basis'] != 'donorExcerpts':
            require(choice['selection'] == 'MIT'
                    and owner_grants(files, packages, row, reference) == choice['ownerGrants'],
                    'Different owner grant')


def review(archives, evidence, inputs):
    donors = {name: checked(inputs / name, sha) for name, sha in INPUTS.items()}
    with ZipFile(evidence) as reports:
        raw = reports.read('reports/delta.json')
        prior = reports.read('baseline-35097ab0/disposition.json')
    require(digest(raw) == REPORTS['delta'] and digest(prior) == DECISIONS, 'Changed baseline')
    delta = json.loads(raw)['targets']
    baseline = json.loads(prior)['targets']
    pins = {k: v for v, k in (s.split() for s in (ROOT / 'docs/rust/candidate-6860e960.sha256').read_text().splitlines())}

    def kit(name):
        return archive(original(archives, name + '-' + CURRENT + '.zip', pins))

    targets = {}
    common = None
    for arch in ('x64', 'arm64'):
        profile = delta[arch]
        portable, facts = payload(archives, CURRENT, pins, arch)
        with archive(portable) as package:
            contents = package.read('immich-folder-watch-windows-' + arch + '/' + NOTICES)
        require(facts['msiSha256'] == profile['msiSha256'] and
                digest(contents) == facts['installed'][NOTICES]['sha256'] == profile['noticesSha256'],
                'Different installer or notices')
        with archive(contents) as z:
            files = {path: z.read(path) for path in z.namelist()}
            require(len(z.namelist()) == len(files), 'Duplicate member')
        manifest = json.loads(files['manifest.json'])
        require(manifest['revision'] == CURRENT and manifest['platform'] == 'windows-' + arch,
                'Wrong notice manifest')
        records = {k: v for k, v in profile['excerpts'].items() if v['treatment'] == 'MIT-primary'}
        choices = baseline[arch]['primaryExcerpts']
        packages = {p: manifest['packages'][p] for row in records.values() for p in row['packages']}
        verify_choices(files, records, choices, packages)
        matches = links(files, records, donors)
        citations = {k: references(files[k]) for k in records if b'stackoverflow.com/' in files[k]}
        require(sum(map(len, citations.values())) == 4, 'Different question citations')
        check = (records, choices, packages, matches, citations)
        if common is None:
            common = check
            sources = kit_sources(kit, packages, files, records)
            associations = [hits for item in sources.values() for hits in item['excerpts'].values()]
            require(len(sources) == 44 and len(associations) == 193 and sum(map(len, associations)) == 324,
                    'Different source coverage')
        else:
            require(common == check, 'Different ARM64 excerpt origins')
        targets[arch] = dict(msiSha256=facts['msiSha256'], noticesSha256=digest(contents), licenseConcluded=UNKNOWN,
                             donorComparisons=matches, linkOnlyExcerpts=citations)
    return dict(revision=CURRENT, targets=targets, inputs=INPUTS, sources=sources,
                primaryExcerpts=choices, deltaSha256=REPORTS['delta'], decisionsSha256=DECISIONS,
                distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ('archives', 'evidence', 'inputs'):
        parser.add_argument(argument, type=Path)
    sys.stdout.buffer.write(encode(review(**vars(parser.parse_args()))))
