"""Read five pinned CodePlex records and compare Candle 2 with the historical WiX 6 fixture."""
import argparse
from hashlib import sha1
import io
import json
import os
import struct
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
import zlib
from pathlib import Path

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from inventory import require, sha
from wix_legacy import historical, MICROSOFT

CVS_CANDLE = '9be8095bcf3f06f433efdd108b757c95924f89d2'
RTM = 'cdea4ab0f50f64997f87dc82168ee5ad4fa2de90'
TREE = '00b3e251a57cea2e1fd69fd9f13c7cd12734f2d8'
CPL = '17e786ec099f2b24cd312394ffa5feab15780a88d81686241d6ee2962ab0d528'
SPDX = 'e69850a9db726a625c1afae04aca704fa332ed25ce3ac9f222044d49d72a08a3'
URL = "https://archive.org/download/sylirana_ms_codeplex_zips/large/wix.zip"
SIZE = 1241625352
PACK = "308a989a5f700c0eb8ef0e92a7b74cfb29a8f91c"
PREFIX = "sourceCode\\wix\\.git\\objects\\pack\\pack-" + PACK
PINS = {
    "tail": (65536, "2b95c995e88464b2edadfdb2a199d1b991f8a754fe7c9def42f304eb745984d6"),
    "file3": (58546, "592ed238c47dd274ee3de21497b49a37a1d545ce950736a05099021fb271951d"),
    "file12": (2267403, "5343663d9272726eda79cf0e2549b4c3eba9d76f0047f567290c7dbc5cc0aa45"),
    "file58": (2219, "999dd564f655640d0eb9a7c0c250213fcd8c1d584c0225496f357c713df5d64f"),
    "source.idx": (1600012, "7d12147bc605dcb235b870b41a7585be7673e72836db3b1c63e6385d5496d98c"),
    "source.pack": (141183183, "b2325a25b486085f9081508c7e9b44d62fa050103d6ce0abf010cc4d5cec9ac4"),
}
RECORDS = (
    (3, "file3", r"releases\releaseList.json"),
    (12, "file12", r"releases\10\443590f3-f2b5-4011-9052-1f4c3fe70201"),
    (58, "file58", r"sourceCode\wix\.git\packed-refs"),
    (75, "source.idx", PREFIX + ".idx"),
    (76, "source.pack", PREFIX + ".pack"),
)


def request(offset, count):
    spec = f"bytes={offset}-{offset + count - 1}"
    req = urllib.request.Request(URL, headers={"Range": spec, "Accept-Encoding": "identity"})
    with urllib.request.urlopen(req, timeout=180) as r:
        require(r.status == 206 and r.geturl().startswith("https://"), spec)
        require(r.headers["Content-Range"] == spec.replace("=", " ") + f"/{SIZE}", spec)
        raw = r.read(count + 1)
        require(len(raw) == count, spec)
        return raw


def member(item, offset, count):
    raw = request(offset, count)
    values = struct.unpack_from("<4s5H3I2H", raw)
    name = item.filename.encode("ascii")
    require(values[0] == b"PK\x03\x04" and values[2:4] == (0, 8), name)
    require(values[6:] == (item.CRC, item.compress_size, item.file_size, len(name), 0), name)
    require(raw[30:30 + len(name)] == name, name)
    dec = zlib.decompressobj(-15)
    data = dec.decompress(memoryview(raw)[30 + len(name):], item.file_size + 1)
    require(dec.eof and not dec.unused_data and not dec.unconsumed_tail, name)
    return data


def obtain(path, fetch, get, crc=None):
    size, expected = PINS[path.name]
    if fetch:
        data = get()
    else:
        require(not path.is_symlink() and path.stat().st_size == size, path)
        data = path.read_bytes()
    require(len(data) == size and sha(data) == expected, path)
    require(crc is None or zlib.crc32(data) == crc, path)
    if fetch:
        with path.open("xb") as out:
            out.write(data)
    return data


def inputs(root, fetch=False):
    if fetch:
        root.mkdir(mode=0o700)
    tail = obtain(root / "tail", fetch, lambda: request(SIZE - 65536, 65536))
    data = {}
    with zipfile.ZipFile(io.BytesIO(tail)) as z:
        rows = z.infolist()
        require(len(rows) == 84, "central directory")
        for i, filename, name in RECORDS:
            item = rows[i]
            offset = SIZE - len(tail) + item.header_offset
            count = rows[i + 1].header_offset - item.header_offset
            require(item.filename == name and item.file_size == PINS[filename][0], name)
            require(count == item.compress_size + 30 + len(name), name)
            require(item.flag_bits == 0 and item.compress_type == 8, name)
            data[filename] = obtain(root / filename, fetch, lambda: member(item, offset, count), item.CRC)
    return data


def version_headers(git, refs):
    """Check only the recorded version paths reachable from the archived refs."""
    heads = [line.split()[0] for line in refs.splitlines() if not line.startswith(('#', '^'))]
    require(len(heads) == 34, 'Unexpected packed references')
    rows = git('rev-list', '--objects', *heads).splitlines()
    result = {}
    for line in rows:
        oid, _, path = line.partition(b' ')
        if path.lower() in (b'inc/wixver.cs', b'inc/wixver.h', b'inc/wixver.wxi'):
            result[oid.decode()] = path.decode()
    require(len(result) == 253, 'Different version header coverage')
    headers = git('cat-file', '--batch', stdin=''.join(k + '\n' for k in result).encode())
    headers = io.BytesIO(headers)
    for key in result:
        oid, kind, size = headers.readline().split()
        require(oid.decode() == key and kind == b'blob', 'Different version blob')
        raw = headers.read(int(size))
        require(headers.read(1) == b'\n' and b'5805' not in raw.replace(b'\0', b''), 'Review possible 5805 input')
    return len(result)


def source_files(data):
    """Use an isolated Git object database. Do not check out or run any archived project."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        env = dict(PATH=os.environ['PATH'], HOME=tmp, GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull)

        def git(*args, stdin=None):
            return subprocess.check_output(['git', '--no-lazy-fetch', '--no-replace-objects', *args],
                                           cwd=root, env=env, input=stdin)

        git('init', '--quiet', '--bare', '--template=', '--object-format=sha1')
        for suffix in ('.pack', '.idx'):
            (root / 'objects/pack' / ('pack-' + PACK + suffix)).write_bytes(data.pop('source' + suffix))
        git('verify-pack', 'objects/pack/pack-' + PACK + '.idx')
        head, = [line.split()[0] for line in data['file58'].decode().splitlines()
                 if line.endswith(' refs/remotes/origin/wix20')]
        require(git('rev-parse', head + '~~').decode().strip() == RTM
                and git('rev-parse', RTM + '^{tree}').decode().strip() == TREE, 'Unexpected WiX 2 RTM tree')
        paths = git('ls-tree', '-r', '--name-only', RTM).decode().splitlines()
        require(len(paths) == 775, 'Unexpected WiX 2 path count')
        names = ('CPL.TXT', 'src/ui/wixui/License.rtf', 'inc/wixver.cs', 'src/votive/Setup/License.rtf',
                 'wix.include', 'inc/wixver.h', 'history.txt')
        files = {p: git('cat-file', 'blob', RTM + ':' + p) for p in paths if p.startswith('src/candle/') or p in names}
        return files, version_headers(git, data['file58'].decode())


def candle_tree(files):
    """Reconstruct the eight-entry Git directory recorded for both Software Heritage CVS revisions."""
    def oid(kind, data):
        raw = kind + b' %d\0' % len(data) + data
        return sha1(raw, usedforsecurity=False).digest()

    rows = []
    for key, content in sorted(files.items()):
        if key.startswith('src/candle/'):
            name = key.removeprefix('src/candle/').encode('ascii')
            if name != b'App.ico':
                content = content.replace(b'\r\n', b'\n')
            rows.append(b'100644 ' + name + b'\0' + oid(b'blob', content))
    require(len(rows) == 8, 'Unexpected Candle directory size')
    tree = oid(b'tree', b''.join(rows)).hex()
    require(tree == CVS_CANDLE, 'Different CVS Candle tree')
    return tree


def check_source(files, binary, manifest):
    require(files['CPL.TXT'] == binary['CPL.TXT'] and files['src/ui/wixui/License.rtf']
            == files['src/votive/Setup/License.rtf'] == binary['License.rtf'], 'Different license copies')
    require(files['src/candle/candle.exe.config'] == binary['candle.exe.config']
            and files['src/candle/candle.exe.manifest'] == manifest, 'Different configuration or manifest')
    require(b'AssemblyVersion("2.0.0.0")' in files['inc/wixver.cs']
            and b'AssemblyFileVersion("2.0.7518.0")' in files['inc/wixver.cs']
            and b'"2.0.7518.0"' in files['inc/wixver.h']
            and b'file.wixver' in files['wix.include'] and b'wixver.cs' in files['wix.include']
            and b'${file.wixver}' in files['src/candle/candle.build'], 'Reassess version difference')
    require(all(b'Common Public License 1.0' in files['src/candle/' + name]
                for name in ('candle.cs', 'AssemblyInfo.cs', 'candle.rc')), 'Missing source notice')
    return {path: sha(content) for path, content in files.items()}


def review(data, wix, spdx):
    release, = [row for row in json.loads(data['file3']) if row['Id'] == '10']
    item, = [f for f in release['Files'] if f['FileName'] == 'wix2-binaries.zip']
    require(release['Name'] == 'WiX Toolset v2.0' and release['DevelopmentStatus'] == 'Stable'
            and item['Id'] == RECORDS[1][2].split('\\')[-1], 'Different release record')
    images, metadata = historical(wix)
    info = metadata[MICROSOFT]
    with zipfile.ZipFile(io.BytesIO(data['file12'])) as archive:
        names = ('candle.exe', 'candle.exe.config', 'CPL.TXT', 'License.rtf')
        require(all(archive.namelist().count(k) == 1 for k in names), 'Missing or duplicate WiX 2 input')
        binary = {name: archive.read(name) for name in names}
    require(binary['candle.exe'] == images[MICROSOFT] and info['fixedVersion'] == '2.0.5805.0',
            'Different Candle 2 image')
    require(sha(binary['CPL.TXT']) == CPL and sha(spdx) == SPDX
            and binary['CPL.TXT'].split() == spdx.split(), 'Different CPL text')
    start = info['offset']
    manifest = images[MICROSOFT][start:start + info['bytes']]
    files, count = source_files(data)
    history = files['history.txt'].replace(b'\r', b'')
    require(history.startswith(release['Description'].encode()) and b'WiX v2 Production/Stable release' in history
            and b'SFBUG:2417137' in history.split(b'WiX v2 Production/Stable release')[-1]
            and b'SFBUG:2839648' in history.split(b'WiX v2 Production/Stable release')[-1],
            'Different CodePlex change history')
    evidence = check_source(files, binary, manifest)
    return dict(binary={k: sha(v) for k, v in binary.items()}, source=evidence, spdxReferenceSha256=SPDX,
                sourceCommit=RTM, tree=TREE, cvsCandleTree=candle_tree(files), versionHeaderCount=count,
                binaryVersion=info['fixedVersion'], sourceFileVersion='2.0.7518.0',
                exactSourceVerified=False, deliveryVerified=False, distributionApproved=False), binary['CPL.TXT']


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest='mode', required=True)
    fetch = modes.add_parser('fetch', help='obtain the five records in a new private directory')
    fetch.add_argument('directory', type=Path)
    verify = modes.add_parser('check', help='offline comparison and original CPL text recovery')
    for arg in ('directory', 'wix6', 'spdx', 'output'):
        verify.add_argument(arg, type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    if args.mode == 'fetch':
        inputs(args.directory, True)
    else:
        report, license_text = review(inputs(args.directory), args.wix6, args.spdx.read_bytes())
        with args.output.open('xb') as out:
            out.write(license_text)
        print(json.dumps(report, indent=2, sort_keys=True))
