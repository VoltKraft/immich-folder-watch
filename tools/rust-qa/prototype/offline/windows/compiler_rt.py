"""Reconcile earlier compiler-rt terms with the Rust 1.100.0 compiler_builtins evidence."""
import argparse
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile, ZipInfo

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from rust_std import ROOT, RUST, SOURCE, read_member, require, sha


CREDITS = 'a9901f47a089da41e4690682d00ce4cedaa2baf41fedbe79beee366d43ac2461'
MIT = 'af21cdc09093a4402da6e76f3ad2c504e17eca0dc73f6ca0066c99b0ed310634'
ORIGINAL = '0e13fed90654e0bc677d624a2d770833a09541fe0c0bdb3d051b3d081207393a'
CURRENT = 'ab6eec6caf0fa5775e411c7a8bc6a45c4ef2956b0980b157ab74fc5cd62a928b'
LLVM = {
    '3.9.0': ('ce25e1a77e895c7ef32c156f6cff3012f6c5a946',
              '415ec2b15961f8b34859a50af386663f552bb62b9fffd69e8eb676c792ea022e'),
    '2019-before': ('f51a96358b759b6df216b98f8dea25835fe0b775',
                    'dd27f8c290bcdc8368549cd7cd98710a9dbdc34122f2e096a1edb97824ed4148'),
    '2019-after': ('469bdefd448b76c5adcdd67256e9a44fabf7e027',
                   '565c75ca75ce3ea48aea2f0566e06bb025a4a04aa36e3ea93357be277025bb4b'),
    '23.1.8': ('8bd1f7f0e77138b8a5a310dd1d74e74510aa32a3',
               '1a8f1058753f1ba890de984e48f0242a3a5c29a6a8f2ed9fd813f36985387e8d'),
    '2026-12-19': ('8dfdb87f055a9542056f5ec8812a1e9e94ee5de2',
                   '1a8f1058753f1ba890de984e48f0242a3a5c29a6a8f2ed9fd813f36985387e8d'),
}
BUILTINS = {
    '2016': ('c064549c4b09c3d71401f1f31360e27816fd89a7', ORIGINAL),
    '2024-before': ('27d64ee16d103f09cfde9e42052a7a495f7080f3', ORIGINAL),
    '2024-after': ('8646087b4aef1210f0d3dbf816def3a79ac3d8db',
                   '789f172b2ebcfdd6ce9f0ef16763615c07d04fd1e0d352f7ce39c927d308de64'),
    '2025': ('2691b35123b60d259d42d5608ae0fc6919443b3b', CURRENT),
}
LIBRARIES = {
    'x64': ('libcompiler_builtins-0d54f3e628840eb9.rlib',
            'c5686dadc50c12a32af3807d49e8f24c16487bddde5c1349673cd5160915ff2f'),
    'arm64': ('libcompiler_builtins-da38e7e4660182da.rlib',
              '1dbcd9a172419f090e6777fac7f11e55524303e3f8c98e39900e601d6d8d6be0'),
}
NOTES = b"""Private compiler-rt attribution supplement

Keep this evidence with windows-rust-std.json and windows-rust-std-notices.zip.
The latter carries the Rust 1.100.0 compiler-builtins grant, the bundled libm
material and separate source credits. The accompanying compiler-rt.json lists
each upstream revision and SHA-256. The upstream CREDITS.TXT describes itself
as a partial list. The identical list was verified across five LLVM snapshots.

Retain both historical notices. The earlier LLVM MIT permission names
2009-2015. The Rust combined license credits 2009-2016 for the older MIT
portion. Keep the LLVM exception and the later Apache terms with the MIT
permission. These snapshots document the license history and do not establish
the origin of each compiled instruction or authorize distribution.
"""


def inputs():
    for label, (commit, pin) in LLVM.items():
        path = f'llvm/llvm-project/{commit}/compiler-rt/'
        yield f'llvm-{label}/CREDITS.TXT', path + 'CREDITS.TXT', CREDITS
        yield f'llvm-{label}/LICENSE.TXT', path + 'LICENSE.TXT', pin
    for label, (commit, pin) in BUILTINS.items():
        name = 'LICENSE.TXT' if label == '2016' else 'LICENSE.txt'
        yield f'builtins-{label}/{name}', f'rust-lang/compiler-builtins/{commit}/{name}', pin


def sources(directory, fetch):
    data, records = {}, {}
    for key, path, pin in inputs():
        url = 'https://raw.githubusercontent.com/' + path
        parts = path.split('/')
        dest = directory / parts[2] / parts[-1]
        if fetch and not dest.exists():
            dest.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
                fresh = Path(temp) / dest.name
                subprocess.run(['curl', '--fail', '--location', '--retry', '2', '--proto', '=https',
                                '--proto-redir', '=https', '--max-filesize', '20000', '--output', fresh, url],
                               check=True)
                require(sha(fresh.read_bytes()) == pin, 'Wrong upstream snapshot ' + key)
                fresh.rename(dest)
        data[key] = dest.read_bytes()
        require(sha(data[key]) == pin, 'Wrong upstream snapshot ' + key)
        records[key] = dict(url=url, sha256=pin)
    return data, records


def grants(data):
    first = data['llvm-3.9.0/LICENSE.TXT']
    legacy = data['builtins-2016/LICENSE.TXT']
    marker = b'University of Illinois/NCSA'
    require(first[first.index(marker):] == legacy[legacy.index(marker):], 'Different original grants')
    start = first.index(b'Copyright (c) 2009-2015')
    grant = first[start:first.index(b'\n\n===', start)] + b'\n'
    require(sha(grant) == MIT, 'Different historical MIT grant')
    credits = data['llvm-3.9.0/CREDITS.TXT']
    names = [line[3:] for line in credits.decode().splitlines() if line.startswith('N: ')]
    require(len(names) == len(set(names)) == 6 and b'partial list' in credits, 'Review contributor list')
    for key, text in data.items():
        if key.endswith('CREDITS.TXT'):
            require(text == credits, 'Changed contributor list')
        elif key in ('builtins-2024-after/LICENSE.txt', 'builtins-2025/LICENSE.txt'):
            permission = text.split(b'MIT License\n\n', 1)[1].split(b'\n---', 1)[0]
            require(b'Copyright (c) 2009-2016 by the contributors listed in CREDITS.TXT' in text and
                    permission.split() == grant.split(b'\n\n', 1)[1].split(), 'Different builtins credit or permission')
        else:
            require(grant in text, 'Missing earlier MIT notice in ' + key)
    return names, grant


def bind(directory):
    raw = (directory / 'windows-rust-std.json').read_bytes()
    record = json.loads(raw)
    notices = (directory / 'windows-rust-std-notices.zip').read_bytes()
    require(record['rustCommit'] == RUST['commit'] and record['rustSrcSha256'] == SOURCE and
            record['packages']['compiler_builtins']['version'] == '0.1.160' and
            record['supplementSha256'] == sha(notices), 'Different Rust evidence or supplement')
    with ZipFile(BytesIO(notices)) as archive:
        require(sha(read_member(archive, 'library/compiler-builtins/LICENSE.txt')) == CURRENT,
                'Different Rust compiler-builtins license')
    for label, (name, pin) in LIBRARIES.items():
        target = record['targets'][label]
        require(target['librarySha256'][name] == pin and all(
            target['programs'][role]['libraries']['compiler_builtins'] == name for role in ('desktop', 'worker')),
            'Different compiler_builtins inputs for ' + label)
    return dict(revision=record['revision'], pairedCompilerArtifacts=record['pairedCompilerArtifacts'],
                rustReportSha256=sha(raw), rustSupplementSha256=sha(notices))


def supplement(data, grant):
    # Store identical credits once. Keep the full combined Rust text and legacy options.
    entries = {'README.txt': NOTES, 'CREDITS.TXT': data['llvm-3.9.0/CREDITS.TXT'], 'MIT-legacy.txt': grant}
    for key in ('llvm-3.9.0/LICENSE.TXT', 'llvm-2019-before/LICENSE.TXT', 'llvm-2019-after/LICENSE.TXT',
                'llvm-23.1.8/LICENSE.TXT', 'builtins-2016/LICENSE.TXT', 'builtins-2024-after/LICENSE.txt',
                'builtins-2025/LICENSE.txt'):
        entries[key] = data[key]
    output = BytesIO()
    with ZipFile(output, 'w') as archive:
        for name, text in sorted(entries.items()):
            info = ZipInfo(name)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, text)
    return output.getvalue()


def review(directory, rust, output):
    record = bind(rust)
    data, provenance = sources(directory, False)
    names, grant = grants(data)
    note = (ROOT / 'rust/audit/notices/ports-supplement.md').read_bytes()
    require(grant in note, 'Review the existing historical grant')
    content = supplement(data, grant)
    record.update(sources=provenance, partialList=names, legacyMitSha256=sha(grant),
                  repositoryPortsSupplementSha256=sha(note), distributionApproved=False, supplementSha256=sha(content))
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    (output / 'compiler-rt-notices.zip').write_bytes(content)
    (output / 'compiler-rt.json').write_bytes((json.dumps(record, sort_keys=True, indent=2) + '\n').encode())
    print('Private compiler-rt supplement SHA-256', sha(content))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest='mode', required=True)
    for mode in ('fetch', 'review'):
        command = modes.add_parser(mode)
        command.add_argument('directory', type=Path)
        if mode == 'review':
            command.add_argument('rust', type=Path, help='paired Rust observer ZIP and JSON directory')
            command.add_argument('output', type=Path)
    args = parser.parse_args()
    if args.mode == 'fetch':
        sources(args.directory, True)
    else:
        review(args.directory, args.rust, args.output)
