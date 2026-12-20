"""Check the product MSIs against the pre-bind control and search for residual WiX text."""
import argparse
from pathlib import Path
import re
import subprocess
import sys
import tempfile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from inventory import GUARD_STREAM, require, sha, stream, table
from license_review import archive, encode
from wix_sdk_text import NOTICE

# See docs/rust/msi-rights-35097ab0.md and the authenticated wix-output.json.
REFERENCE = '9c96c963b8ea9fcaf31354d848e9b2277a0715c5bfce44eb13d6c298bf739c0f'
ORIGINAL = '05fd7ab54f080cdc4fef738149b9a7e8d5459791dd986d710b9e9df1ce72b5d8'
CONTROL = '1ce5480e18be00bf9e8965eb72a7ec417ee1a4ca902b923152a5812fa3ac6a09'
COLUMNS = 'Table Column Nullable MinValue MaxValue KeyTable KeyColumn Category Set Description'.split()
PLATFORMS = {'x64': 'x64;1033', 'arm64': 'Arm64;1033'}


def validation(rows, *, original=False):
    """Match the exact ten-column export, independent of physical row order."""
    require(len(rows) == 106 and all(list(row) == COLUMNS for row in rows), 'Different validation schema')
    keys = {(r['Table'], r['Column']) for r in rows}
    require(len(rows) == len(keys), 'Duplicate validation key')
    if not original:
        require(not any(r['Description'] for r in rows), 'Unexpected validation description')
    digest = sha(encode(sorted(list(r.values()) for r in rows)))
    require(digest == (ORIGINAL if original else CONTROL), 'Different validation constraints')
    return digest


def summary(msi):
    rows = table(msi, '_SummaryInformation')
    fields = {r['PropertyId']: r['Value'] for r in rows}
    require(len(fields) == len(rows), 'Duplicate summary property')
    return fields


def check_database(msi, arch):
    """Check both the test-derived validation digest and the project comment on the regular package."""
    digest = validation(table(msi, '_Validation'))
    fields = summary(msi)
    require(fields.get('7') == PLATFORMS[arch], 'Unexpected summary platform')
    require(fields.get('6') == NOTICE, 'Unexpected summary comment')
    return dict(rowsSha256=digest, rowCount=106, descriptions=0, comment=NOTICE, platform=fields['7'])


def reference_texts(reference):
    """Use one pinned donor. Both prior architectures had exactly the same validation rows."""
    require(sha(reference.read_bytes()) == REFERENCE, 'Expected original 35097ab0 x64 MSI')
    rows = table(reference, '_Validation')
    validation(rows, original=True)
    descriptions = {r['Description'] for r in rows if r['Description']}
    fields = summary(reference)
    prefix, product, _ = fields['6'].partition(fields['3'])
    require(len(descriptions) == 88 and len(prefix) > 40 and product, 'Unexpected original descriptions or comment')
    # Match the constant part of the default comment, even if a product name changed.
    return sorted(descriptions | {prefix})


def check_bytes(label, data, texts):
    for text in texts:
        for codec in ('cp1252', 'utf-16le'):
            if text.encode(codec) in data:
                raise ValueError(f'Residual WiX text in {label} ({codec}, {sha(text.encode())})')


def members(path, kind):
    """Read the reassembled streams, including values split between nonadjacent storage sectors."""
    listing = subprocess.check_output(['7z', 'l', '-t' + kind, '-slt', '-ba', '--', path], text=True)
    records = re.findall(r'^Path = (.+)\nSize = (\d+)$', listing, re.MULTILINE)
    require(records and len(records) == listing.count('Path = ') == len(dict(records)),
            'Incomplete or duplicate ' + kind + ' entries')
    data = subprocess.check_output(['7z', 'x', '-t' + kind, '-so', '--', path])
    start = 0
    for name, size in records:
        end = start + int(size)
        require(end <= len(data), 'Truncated ' + kind + ' stream')
        yield name, data[start:end]
        start = end
    require(start == len(data), 'Unaccounted ' + kind + ' bytes')


def sweep(msi, texts):
    raw = msi.read_bytes()
    check_bytes('raw MSI', raw, texts)
    streams = dict(members(msi, 'Compound'))
    require(len(streams) == 27 and streams.get('!_StringData') and streams.get('!_Validation'),
            'Missing compound directory entries')
    for name, body in streams.items():
        check_bytes(name, body, texts)
    for name, alias in [('prototype.cab', 'prototype.cab'), (GUARD_STREAM, GUARD_STREAM),
                        ('[5]SummaryInformation', '\x05SummaryInformation')]:
        require(streams.get(name) == stream(msi, alias), 'Inconsistent compound stream ' + name)
    files = table(msi, 'File')
    sizes = {r['File']: int(r['FileSize']) for r in files}
    names = {r['File']: r['FileName'].split('|')[-1] for r in files}
    require(len(files) == len(sizes) == 12, 'Different cabinet inventory')
    with tempfile.TemporaryDirectory() as work:
        path = Path(work) / 'prototype.cab'
        path.write_bytes(streams['prototype.cab'])
        revision = notice_count = None
        for name, body in members(path, 'Cab'):
            require(sizes.pop(name, None) == len(body), 'Different cabinet member ' + name)
            check_bytes(name, body, texts)
            if names[name] == 'REVISION.txt':
                revision = body.decode('ascii').strip()
            if names[name] == 'third-party-notices.zip':
                with archive(body) as notices:
                    notice_count = len(notices.infolist())
                    for info in notices.infolist():
                        check_bytes(info.filename, notices.read(info), texts)
    require(not sizes and notice_count and revision and re.fullmatch('[a-f0-9]{40}', revision),
            'Missing cabinet or notice evidence')
    require(sha(msi.read_bytes()) == sha(raw), 'MSI changed during readback')
    return dict(msiSha256=sha(raw), revision=revision, compoundStreams=len(streams), cabinetFiles=len(files),
                noticeMembers=notice_count, residualMatches=0)


def review(x64, arm64, reference):
    texts = reference_texts(reference)
    targets = {}
    for arch, msi in [('x64', x64), ('arm64', arm64)]:
        targets[arch] = dict(check_database(msi, arch), **sweep(msi, texts))
    require(targets['x64']['revision'] == targets['arm64']['revision'], 'Different product revisions')
    return dict(referenceSha256=REFERENCE, descriptionsChecked=len(texts) - 1, defaultCommentPrefixChecked=True,
                targets=targets, distributionApproved=False, nativeInstallation=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('x64', type=Path)
    parser.add_argument('arm64', type=Path)
    parser.add_argument('--reference', type=Path, required=True, help='Original 35097ab0 x64 MSI')
    sys.stdout.buffer.write(encode(review(**vars(parser.parse_args()))))
