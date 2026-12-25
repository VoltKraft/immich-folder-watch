"""Recheck the source chain for the separate Windows division notice. Never execute upstream files."""
import argparse
import html
from io import BytesIO
import json
from pathlib import Path
import re
import runpy
import subprocess
import tarfile
from zipfile import ZipFile

G = runpy.run_path(str(Path(__file__).with_name('rust_grants.py')))
STD, sha, require = G['STD'], G['sha'], G['require']
ARCHIVE = 'https://web.archive.org/web/'
ARTICLE = 'www.codeproject.com/Tips/785014/UInt-Division-Modulus'
SNAPSHOTS = {
    'special.crate': ('https://static.crates.io/crates/specialized-div-rem/specialized-div-rem-1.0.0.crate',
                      G['SPECIAL']),
    'cp2014.html': (ARCHIVE + '20140612184125id_/http://' + ARTICLE,
                    '1fc037dc2d5d8c4b880daede0866e733de4dfbf873b03da9861ab8a068ccaff0'),
    'cp.html': (ARCHIVE + '20230703121507id_/https://' + ARTICLE,
                '50e5c3f9185a57a5ce80f56165bbfcde84826f2bb8c4337186513036de3c8b7d'),
    'cp.zip': (ARCHIVE + '20241116203501id_/https://www.codeproject.com/KB/recipes/785014/UInt128.zip',
               'c1869ed4cf5278725ccfca5bfcab6dae52ac8bc5a845be3bb27f5c1fa9c9f08d'),
    'osi.html': (ARCHIVE + '20140620230500id_/http://opensource.org:80/licenses/bsd-license.php',
                 '41533bad1552a131dcdc77c06cdf5fd3fabd5eec31edee582e4f4b2e79b6d5ab'),
    'hw.html': (ARCHIVE + '20140313003119id_/http://www.hackersdelight.org:80/permissions.htm',
                '8104c8d6123735b33663df91dcb6a6eab5630b5ebf7ea874be342b11c3d07d8f'),
}


def inputs(directory, fetch):
    data = {}
    for key, (url, pin) in SNAPSHOTS.items():
        path = directory / key
        if fetch and not path.exists():
            raw = subprocess.check_output(['curl', '--fail', '--location', '--retry', '2', '--proto', '=https',
                                           '--proto-redir', '=https', '--max-filesize', '500000', url])
            require(sha(raw) == pin, 'Wrong download ' + key)
            with path.open('xb') as stream:
                stream.write(raw)
        data[key] = path.read_bytes()
        require(sha(data[key]) == pin, 'Different snapshot ' + key)
    return data


def normalized(text):
    return ' '.join(text.split())


def original_grants(data, notice, adaptation):
    with ZipFile(BytesIO(data['cp.zip'])) as archive:
        raw = STD['read_member'](archive, adaptation['member'])
    require(sha(raw) == adaptation['memberSha256'], 'Different UInt128 source member')
    source = raw.decode('ascii')
    header = source.split('/*', 1)[1].split('*/', 1)[0]
    require(normalized(header) in normalized(notice), 'Missing original license and disclaimer')
    signature = 'static void divmod128by128'
    body = normalized(signature + source.rsplit(signature, 1)[1].split('\r\n}')[0] + ' }')
    for key in ('cp2014.html', 'cp.html'):
        page = data[key].decode('utf-8-sig')
        credit = 'Article Copyright 2014 by Jacob F. W.'
        require(credit in page and credit in notice and '/KB/recipes/785014/UInt128.zip' in page
                and 'This article, along with any associated source code and files, is licensed under '
                    '<a href="http://www.opensource.org/licenses/bsd-license.php" rel="license">' in page,
                'Different article rights or download')
        block = re.search(r'divDouble\.c\.txt.*?<pre[^>]*>(.*?)</pre>', page, flags=re.S)
        require(block and normalized(html.unescape(re.sub('<[^>]+>', '', block[1]))) == body,
                'Different published function ' + key)
    template = data['osi.html'].decode().split('Here is the license template:</p>')[1].split('</div>')[0]
    grant = html.unescape(re.sub('<[^>]+>', ' ', template)).replace('<YEAR>, <OWNER>', '2014, Jacob F. W.')
    require(normalized(grant) in normalized(notice), 'Missing dated BSD article terms')
    require('You need not give attribution.' in data['hw.html'].decode(), 'Check referenced site permission')
    return sha(body.encode())


def provenance(src, data, notice):
    base = 'compiler-builtins/compiler-builtins/src/int/specialized_div_rem/'
    prefix = 'rust-src-1.100.0/rust-src/lib/rustlib/src/rust/library/' + base
    files = {path: archive.extractfile(entry).read()
             for path, archive, entry in STD['authenticated'](src, STD['SOURCE'], prefix)
             if path in ('mod.rs', 'asymmetric.rs')}
    builtins = {'additions': {}}
    companion = G['accompanying']('x64', notice, builtins)
    adaptation = builtins['adaptation']
    with tarfile.open(fileobj=BytesIO(data['special.crate']), mode='r:gz') as archive:
        root = 'specialized-div-rem-1.0.0/'
        original = archive.extractfile(root + 'src/asymmetric.rs').read()
        license_text = archive.extractfile(root + 'LICENSE-APACHE').read()
    citation = b'https://www.codeproject.com/tips/785014/uint-division-modulus'
    require(sha(files['mod.rs']) == 'd9565b6f8b30b683a65f437c7d5da460707c02e156b3b91840176a04f1c41b6a'
            and b'version 1.0.0' in files['mod.rs'] and sha(files['asymmetric.rs']) == adaptation['sourceSha256']
            and citation in files['asymmetric.rs'].splitlines()[45] and citation in original.splitlines()[116]
            and license_text.replace(b'\r\n', b'\n').strip() in notice, 'Different Rust adaptation or credit')
    return dict(sources={k: dict(url=url, sha256=pin) for k, (url, pin) in SNAPSHOTS.items()},
                rustSrcSha256=STD['SOURCE'], rustAdaptation=adaptation, originalRustSha256=sha(original),
                publishedFunctionNormalizedSha256=original_grants(data, notice.decode('ascii'), adaptation),
                accompanyingNotice=companion, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('src', type=Path, help='reviewed Rust 1.100.0 rust-src archive')
    parser.add_argument('directory', type=Path, help='existing private directory for the original snapshots')
    parser.add_argument('--fetch', action='store_true', help='download missing snapshots with curl')
    args = parser.parse_args()
    result = provenance(args.src, inputs(args.directory, args.fetch), (STD['ROOT'] / G['DIVISION_NOTICE']).read_bytes())
    print(json.dumps(result, indent=2, sort_keys=True))
