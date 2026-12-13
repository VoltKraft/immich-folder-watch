"""Fingerprint LLD's COFF input archive after replaying it against the actual PE."""
import argparse
from collections import Counter
import hashlib
import json
import ntpath
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import tarfile
import tempfile


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def safe_path(name):
    parts = name.split('/')
    if ('\\' in name or ':' in name
            or any(part in ('', '.', '..') or ntpath.isreserved(part) for part in parts)):
        raise ValueError(f'Unexpected path in COFF capture: {name}')
    return name


def archive_members(path):
    """Preserve ordinal, actual member name and body hash, including duplicate import names."""
    result = []
    long_names = b''
    with path.open('rb') as stream:
        if stream.read(8) != b'!<arch>\n':
            raise ValueError('Expected a regular COFF archive: '+path.name)
        while header := stream.read(60):
            if len(header) != 60 or header[58:] != b'`\n':
                raise ValueError('Invalid member header: '+path.name)
            size = int(header[48:58].strip())
            body = stream.read(size)
            if len(body) != size or (size % 2 and stream.read(1) not in (b'\n', b'\0')):
                raise ValueError('Truncated archive member: '+path.name)
            name = header[:16].decode('ascii').rstrip()
            if name == '//':
                long_names = body
            elif name.startswith('/') and name[1:].isdecimal():
                off = int(name[1:])
                ends = [i for i in (long_names.find(b'\0', off), long_names.find(b'/\n', off)) if i >= off]
                if not ends:
                    raise ValueError('Invalid COFF long name: '+path.name)
                name = long_names[off:min(ends)].decode('utf-8')
            elif name.startswith('#1/'):
                n = int(name[3:])
                if not 0 < n <= size:
                    raise ValueError('Invalid extended archive name')
                name, body = body[:n].rstrip(b'\0').decode('utf-8'), body[n:]
            elif name.endswith('/') and name != '/':
                name = name[:-1]
            row = dict(name=name, bytes=len(body), sha256=hashlib.sha256(body).hexdigest())
            if body[:8] == b'\0\0\xff\xff\0\0\x64\x86' and len(body) >= 20:
                row['importSymbol'] = body[20:].split(b'\0', 1)[0].decode('ascii')
            result.append(row)
    return result


def unpack(capture, root):
    order = []
    seen = set()
    prefix = None
    with tarfile.open(capture, 'r:') as archive:
        for member in archive:
            parts = safe_path(member.name).split('/', 1)
            if len(parts) != 2 or not member.isfile() or member.size > 2**31:
                raise ValueError('Expected regular LLD reproducer members')
            if prefix is None:
                prefix = parts[0]
            if parts[0] != prefix:
                raise ValueError('Multiple COFF reproducer roots')
            name = parts[1]
            if name.casefold() in seen:
                raise ValueError('Duplicate Windows path in the COFF reproducer: ' + name)
            seen.add(name.casefold())
            dst = root/name
            dst.parent.mkdir(parents=True, exist_ok=True)
            with archive.extractfile(member) as source, dst.open('xb') as output:
                shutil.copyfileobj(source, output)
            if name != 'response.txt':
                order.append(name)
    return order


def arguments(response, files):
    """Validate path-bearing options before running the build's own trusted response."""
    rows = []
    library_names = {}
    for path in files:
        library_names.setdefault(PurePosixPath(path).name.casefold(), []).append(path)
    outputs = []
    for line in response.read_text(encoding='utf-8-sig').splitlines():
        if not line:
            continue
        # LLD quotes a complete filename, but only the value of /libpath:.
        arg = line
        if line.startswith('"') and line.endswith('"'):
            arg = line[1:-1]
        elif line.startswith(('/', '-')) and ':"' in line and line.endswith('"'):
            option, value = line.split(':"', 1)
            arg = option + ':' + value[:-1]
        elif any(char.isspace() for char in line):
            raise ValueError('Expected one quoted COFF response argument per line')
        if '"' in arg or '\0' in arg or '\n' in arg:
            raise ValueError('Unexpected quoting in the captured COFF response')
        if arg in files:
            rows.append({'file':arg})
            continue
        if arg.startswith(('/', '-')):
            flag, _, value = arg[1:].partition(':')
            key = flag.lower()
            if key in {'out','implib'}:
                safe_path(value)
                if '/' in value or any(char.isspace() for char in value):
                    raise ValueError('Expected a basename for the COFF output')
                if key == 'out':
                    outputs.append(value)
            elif key in {'libpath','natvis'}:
                safe_path(value)
            elif key == 'pdbaltpath':
                if value != '%_PDB%':
                    raise ValueError('Expected the basename placeholder from the native Rust compiler')
            elif key in {'defaultlib','nodefaultlib','disallowlib'} and value:
                safe_path(value)
                if '/' in value:
                    raise ValueError('Expected a library basename')
            elif key not in {'nologo','nodefaultlib','entry','subsystem','machine','dynamicbase','highentropyva',
                             'nxcompat','opt','incremental','timestamp','debug','stack','norepro',
                             'largeaddressaware','guard','ignore','include','alternatename','merge','release',
                             'manifest','manifestuac','brepro','export','wholearchive','dll'} or (
                    key == 'wholearchive' and value and value not in files):
                raise ValueError('Unreviewed COFF link option: '+arg)
        else:
            matches = library_names.get(arg.casefold(), [])
            if '/' in arg or '\\' in arg or len(matches) != 1:
                raise ValueError('Unresolved or ambiguous COFF response input: ' + arg)
            rows.append({'file':matches[0]})
            continue
        rows.append({'argument':arg})
    if len(outputs) != 1:
        raise ValueError('Expected one named PE output in the response')
    return rows, outputs[0]


def check_reads(log, root, inputs):
    """Keep the replay bound to captured files, including implicit CRT and SDK libraries."""
    relative = {name.casefold(): name for name in inputs}
    basenames = {}
    for name in inputs:
        basenames.setdefault(PurePosixPath(name).name.casefold(), []).append(name)
    opened = set()
    members = Counter()
    for line in log.read_text(encoding='utf-8', errors='strict').splitlines():
        if ': Reading ' not in line:
            continue
        path = line.split(': Reading ', 1)[1].replace('\\', '/')
        # LLD names an extracted archive member as archive.lib(member.obj).
        if path.endswith(')') and '(' in path:
            archive, name = path[:-1].rsplit('(', 1)
            candidates = basenames.get(archive.casefold(), [])
            parent = relative.get(archive.casefold())
            if parent:
                members[parent, name] += 1
            elif len(candidates) == 1:
                members[candidates[0], name] += 1
            continue
        actual = (root / path).resolve().relative_to(root).as_posix()
        if actual.casefold() not in relative:
            raise ValueError('The replay linker opened an unrecorded input: ' + path)
        opened.add(relative[actual.casefold()])
    if not opened:
        raise ValueError('The replay linker did not report reading any recorded inputs')
    return members


def data_contributions(link_map, rows, inputs):
    """Locate nonempty .data contributions from explicit Rust objects, in output order."""
    objects = {}
    for ordinal, row in enumerate(rows):
        name = row.get('file', '')
        if name.endswith('.rcgu.o'):
            objects.setdefault(ntpath.normcase(name), []).append((ordinal, name))
    result = []
    base = None
    with link_map.open(encoding='utf-8', errors='replace') as stream:
        for line in stream:
            fields = line.split(None, 3)
            if len(fields) != 4:
                continue
            address, size, alignment, label = fields
            label = label.rstrip()
            if label == '.data':
                base = int(address, 16)
                continue
            if base is None or not label.endswith('.rcgu.o:(.data)'):
                continue
            length = int(size, 16)
            if not length:
                continue
            key = ntpath.normcase(label.removesuffix(':(.data)'))
            matches = objects.get(key, [])
            # Never attribute an archive member or a colliding name to an input.
            if len(matches) != 1:
                continue
            ordinal, name = matches[0]
            result.append(dict(offset=int(address, 16)-base, bytes=length, alignment=int(alignment),
                               responseIndex=ordinal, objectSha256=inputs[name]['sha256']))
    return result


def index(capture, image, linker, linker_sha, directory):
    if sha(linker) != linker_sha:
        raise ValueError('Selected COFF linker differs from its supplied SHA-256')
    directory.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(dir=directory) as work:
        root = Path(work).resolve()
        order = unpack(capture, root)
        response = root/'response.txt'
        rows, binary = arguments(response, set(order))
        if (root/binary).exists():
            raise ValueError('PE output aliases a captured input')
        env = {k:v for k,v in os.environ.items() if k.upper() not in {'LIB','LINK','_LINK_','LLD_REPRODUCE'}}
        env.update(TEMP=str(root), TMP=str(root))
        with (directory/'verbose.log').open('xb') as log:
            subprocess.run([linker.resolve(), '-flavor','link','@response.txt','/verbose','/lldmap:replayed.map'],
                           env=env, cwd=root, stdout=log, stderr=subprocess.STDOUT, check=True)
        rebuilt = sha(root/binary)
        if rebuilt != sha(image):
            raise ValueError('Link capture does not reproduce the supplied executable')
        shutil.copyfile(root/'replayed.map', directory/'replayed.map')
        inputs = {}
        for name in order:
            path = root/name
            record = {'sha256':sha(path),'bytes':path.stat().st_size}
            with path.open('rb') as stream:
                is_archive = stream.read(8) == b'!<arch>\n'
            if is_archive:
                record['members'] = archive_members(path)
            inputs[name] = record
        selected = check_reads(directory/'verbose.log', root, inputs)
        for (archive, name), count in selected.items():
            inputs[archive].setdefault('observedMemberNames',{})[name] = count
        record = dict(captureSha256=sha(capture), linkerSha256=linker_sha, responseSha256=sha(response),
                      imageSha256=rebuilt, verboseSha256=sha(directory/'verbose.log'), mapSha256=sha(directory/'replayed.map'),
                      rawResponseLines=response.read_text(encoding='utf-8-sig').splitlines(),
                      dataContributions=data_contributions(directory/'replayed.map', rows, inputs),
                      orderedResponse=rows, capturedFileOrder=order, files=inputs)
    (directory/'index.json').write_text(json.dumps(record,indent=2)+'\n',encoding='utf-8',newline='\n')
    return record


def first(left, right, key):
    for i in range(max(len(left),len(right))):
        a = left[i] if i < len(left) else None
        b = right[i] if i < len(right) else None
        if a is None or b is None or key(a) != key(b):
            return {'index':i, 'left':a, 'right':b}
    return None


def compare(left, right):
    def records(index, names):
        return [{'path':name, 'name':PurePosixPath(name).name, 'sha256':index['files'][name]['sha256']} for name in names]
    def inputs(a, b):
        diff = first(records(left,a),records(right,b),lambda r:(r['name'],r['sha256']))
        if diff and diff['left'] and diff['right']:
            members = [idx['files'][diff[k]['path']].get('members') for k,idx in [('left',left),('right',right)]]
            if all(x is not None for x in members):
                diff['firstArchiveMemberDifference'] = first(*members,key=lambda r:(r['name'],r['sha256']))
        return diff
    explicit = [[r['file'] for r in i['orderedResponse'] if 'file' in r] for i in (left,right)]
    return dict(leftPE=left['imageSha256'],rightPE=right['imageSha256'],
                firstRawResponseDifference=first(left['rawResponseLines'],right['rawResponseLines'],lambda x:x),
                firstExplicitInputDifference=inputs(*explicit),
                firstCaptureOrderDifference=inputs(left['capturedFileOrder'],right['capturedFileOrder']))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command',required=True)
    arg = commands.add_parser('index',help='check an LLD reproduction against the exact Windows binary')
    for name in ('capture','image','linker','directory'):
        arg.add_argument(name,type=Path)
    arg.add_argument('--linker-sha256',required=True)
    arg = commands.add_parser('compare',help='find first observed differences between two verified local indexes')
    arg.add_argument('left',type=Path)
    arg.add_argument('right',type=Path)
    args = parser.parse_args()
    if args.command=='index':
        record = index(args.capture,args.image,args.linker,args.linker_sha256,args.directory)
        print(record['imageSha256'],sha(args.directory/'index.json'))
    else:
        print(json.dumps(compare(json.loads(args.left.read_bytes()),json.loads(args.right.read_bytes())),indent=2))


if __name__=='__main__':
    main()
