"""Review the MinGW component in the four af03720d application files. No publication decision."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
REVISION = 'af03720db80a6bea63d3183c8def3a8851b4f468'
# These reports bind the replayed objects, original MSI companions and installed notice hashes.
REPORTS = {
    'crt': '843ef72f3337e3580b9b833106646231b590dbee89353dda0ed422af2449fad3',
    'unwind': '4ed5d49c45ee97f475b6fe81c80acf09838b5bdfd650170885755863daeaf4f5',
    'delta': 'ee7cb9d2983cdac410f26c5a876b6f0bd84e1961a90498ce0b44300a47764adb',
}
BASE = 'repository/rust/audit/notices/mingw-w64-'
PD = 'LicenseRef-MinGW-w64-PD'
PSEUDO = 'LicenseRef-MinGW-w64-pseudo-reloc'
MARSHALL = 'LicenseRef-MinGW-w64-Marshall'
RUNTIME = 'COPYING.MinGW-w64-runtime.txt'
DATES = ['1997, 1999, 2001 Lucent', '1998 by Lucent', '1998, 1999 by Lucent', '1998-2000 by Lucent']
# Normalized terms from SPDX License List v3.27.0, with the Lucent template fields filled.
SMLNJ = '8d0bd860f1ebd6e197410f575f5f087a35533127e6aab34986b649576b3c3f88'
ZPL = '1cb0dff266309729b8cb773d807d8df920922d41897035f32b8fde2707509b03'
EMPTY = {'generic-w64-mingw32/include/' + name for name in ('pthread_signal.h', 'msxml.h')}
EMPTY.update('lib/clang/23/include/' + name + 'intrin.h' for name in
             ('avx512vlvp2intersect', 'avx512vp2intersect', 'avxvnni', 'keylocker'))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def terms(text, first, last, expected):
    start = text.index(first)
    end = text.index(last, start) + len(last)
    # Strip C comment prefixes, case and whitespace. Keep the actual names and wording.
    body = ' '.join(line.lstrip(' *') for line in text[start:end].splitlines())
    require(sha(' '.join(body.lower().split()).encode()) == expected, 'Different terms after ' + first)


def selection(arch, members):
    """Use after gnullvm_notices.add has checked the original bytes of the ZIP members."""
    require(arch in ('x86_64', 'aarch64'), 'Unexpected MinGW target')
    credits = members[BASE + 'credits.txt'].decode()
    runtime = members[BASE + RUNTIME].decode()
    for doc in (runtime, members[BASE + 'COPYING'].decode(), members[BASE + 'DISCLAIMER'].decode()):
        terms(doc, 'Redistribution and use', 'POSSIBILITY OF SUCH DAMAGE.', ZPL)
    combined = '1997, 1998, 1999, 2000, 2001 by Lucent'
    for text, date in [(runtime, combined), *((credits, year) for year in DATES)]:
        start = text.index('Copyright (C) ' + date + ' Technologies')
        terms(text[start:], 'Permission to use, copy', 'THIS SOFTWARE.', SMLNJ)
    refs = [
        dict(licenseId=PD, name='MinGW-w64 public domain dedication',
             extractedText=members[BASE + 'DISCLAIMER.PD'].decode()),
        dict(licenseId=PSEUDO, name='MinGW-w64 pseudo-relocation public domain permission',
             extractedText=credits[credits.index('/* pseudo-reloc.c'):credits.index('\n\nstdio/mingw_fprintf.c')]),
    ]
    grants = ['ZPL-2.1']
    if arch == 'x86_64':
        grants.append('SMLNJ')
        start = credits.index('Written by Keith Marshall', credits.index('stdio/mingw_pformat.c'))
        end = credits.index('resulting from the use of this software.', start)
        refs.append(dict(licenseId=MARSHALL, name='Keith Marshall formatting routines',
                         extractedText=credits[start:end + len('resulting from the use of this software.')]))
    return ' AND '.join(grants + [row['licenseId'] for row in refs]), refs


def reports(directory):
    result = {}
    for key, pin in REPORTS.items():
        data = (directory / (key + '.json')).read_bytes()
        require(sha(data) == pin, 'Different original evidence for ' + key)
        result[key] = json.loads(data)
        require(result[key]['revision'] == REVISION, 'Mixed source revisions')
    return result


def control(root, arch, original, unwind, crt):
    rows = {}
    for name, group in crt.sources(arch).items():
        baseline = original['crt']['objects'][arch][name]
        actual = crt.rebuild(root, arch, name, group)
        expected = dict(baseline)
        expected['inputs'] = expected.pop('withoutGccHeader', expected['inputs'])
        require(actual == expected, 'Different CRT control for ' + name)
        rows[name] = actual['objectSha256']
    objects, headers = unwind.audit(root, arch)
    before = original['unwind']
    require(objects == before['objects'][arch] and headers == set(before['headers'][arch]),
            'Different libunwind control')
    return rows, objects


def audit(directory, llvm, crt_dir):
    sys.path[:0] = [str(HERE), str(HERE.parents[1])]
    try:
        import gnullvm_notices
        import mingw_crt_headers as crt
        import unwind_sources as unwind
    finally:
        del sys.path[:2]
    original = reports(directory)
    require(unwind.sources(unwind.ORIGIN) == original['unwind']['sources'], 'Different unwind sources')
    members = {}
    for path, digest in gnullvm_notices.HASHES.items():
        data = (HERE.parents[4] / path).read_bytes()
        require(sha(data) == digest, 'Different notice ' + path)
        members['repository/' + path] = data
    result = dict(revision=REVISION, reports=REPORTS, distributionApproved=False, targets={})
    with tempfile.TemporaryDirectory() as work:
        root = Path(work).resolve()
        crt.prepare(root, llvm, crt_dir)
        subprocess.run(['tar', '-xJf', llvm.resolve(), '--strip-components=1', '-C', root,
                        *(crt.RELEASE + '/' + arch + '-w64-mingw32/lib/libunwind.a' for arch in crt.ARCHES)],
                       env={'PATH': '/usr/bin:/bin'}, check=True)
        for src in ('crt/pseudo-reloc.c', 'stdio/mingw_fprintf.c', 'stdio/mingw_pformat.c',
                    'stdio/mingw_pformat.h', 'gdtoa/dmisc.c', 'gdtoa/gmisc.c', 'gdtoa/gdtoa.h',
                    'gdtoa/gdtoa.c', 'gdtoa/misc.c', 'gdtoa/gdtoaimp.h', 'complex/complex_internal.h'):
            raw = (root / 'crt' / src).read_bytes()
            part = raw[raw.index(b'/*'):raw.index(b'*/') + 2]
            name = 'DISCLAIMER' if src == 'complex/complex_internal.h' else 'credits.txt'
            require(part in members[BASE + name], 'Missing original source grant for ' + src)
        # Fill the required include paths with independent empty files in this private tree only.
        (root / crt.GCC).unlink()
        result['replacedHeaders'] = {}
        for path in sorted(EMPTY):
            item = root / path
            result['replacedHeaders'][path] = sha(item.read_bytes())
            item.unlink()
            item.touch()
        for arch, label in [('x86_64', 'x64'), ('aarch64', 'arm64')]:
            delta = original['delta']['targets'][label]
            require(all(delta['added'][path] == sha(raw) for path, raw in members.items()),
                    'Different installed MinGW or LLVM texts')
            expression, refs = selection(arch, members)
            rows, objects = control(root, arch, original, unwind, crt)
            images = original['crt']['images'][arch]
            require(images == original['unwind']['images'][arch], 'Different application images')
            files = {}
            for role, digest in images.items():
                kept = {src: value for src, value in rows.items() if role == 'desktop' or src not in crt.EDITOR_ONLY}
                files[role] = dict(sha256=digest, mingwTerms=expression, mingwObjects=kept,
                                   libunwindTerms='Apache-2.0 WITH LLVM-exception', libunwindObjects=objects)
            result['targets'][label] = dict(msiSha256=delta['msiSha256'], noticesSha256=delta['noticesSha256'],
                                            files=files, hasExtractedLicensingInfos=refs)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reports', type=Path, required=True)
    parser.add_argument('--llvm', type=Path, required=True)
    parser.add_argument('--crt', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(audit(args.reports, args.llvm, args.crt), indent=2, sort_keys=True))
