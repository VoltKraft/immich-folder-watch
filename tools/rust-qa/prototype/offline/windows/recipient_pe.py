"""Read the five x64 PE import tables and check local outputs for complete WiX binary inputs."""
import argparse
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from zipfile import ZipFile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import candidate_terms as terms
from recipient_outputs import checked, unique, require, PORTABLE

START = 'Start-Immich-Folder-Watch'
EDITOR = 'immich-folder-watch'
WORKER = EDITOR + '-worker'
GUARD = 'process-guard/process-guard.dll'
MESSAGE = 'message-resource/ImmichFolderWatchMessages.dll'


def table(output, expected):
    require('file format pei-x86-64' in output and
            re.findall(r'^Entry d (.*) Delay Import Directory$', output, re.M) == ['0000000000000000 00000000'],
            'Review PE type or delay imports')
    names = sorted(dll.lower() for dll in re.findall(r'^\s*DLL Name: (\S+)$', output, re.M))
    require(names == sorted(dll.lower() for dll in expected) and len(names) == len(set(names)),
            'PE imports differ from compiler record')
    runtime = [name for name in names if name.startswith('api-ms-win-crt-')]
    require(not any(name.startswith(('vcruntime', 'msvcp', 'msvcr', 'ucrtbase', 'concrt')) for name in names),
            'Review direct runtime dependency')
    return dict(imports=names, crtContracts=runtime)


def scan(data, originals):
    require(not any(raw in data for raw in originals), 'Review complete WiX binary input')


def unpack(raw, originals):
    scan(raw, originals)
    with ZipFile(io.BytesIO(raw)) as archive:
        rows = archive.infolist()
        require(0 < len(rows) <= 4096 and sum(row.file_size for row in rows) <= 96 << 20,
                'Unexpected ZIP size')
        files = {}
        for row in rows:
            require(row.filename not in files and not row.is_dir(), 'Invalid archive entry')
            files[row.filename] = archive.read(row)
            scan(files[row.filename], originals)
        return files


def inspect(revision, local, portable, support, wix):
    require(re.fullmatch('[a-f0-9]{40}', revision) and revision == portable['revision'] == support['revision'],
            'Different control revision')
    originals = {v for k, v in terms.wix_inputs(wix).items() if k.endswith(('.dll', '.cub'))}
    require(len(originals) == 6 and all(originals), 'Incomplete WiX reference')
    prefix = PORTABLE[:-4] + '/'
    packed = unpack(checked(local / PORTABLE, portable['portableSha256']), originals)
    files = {k.removeprefix(prefix): v for k, v in packed.items()}
    require(all(k.startswith(prefix) for k in packed) and
            {k for k in files if k.lower().endswith(('.exe', '.dll'))} ==
            {stem + '.exe' for stem in (START, EDITOR, WORKER)}, 'Unexpected portable programs')
    notices = unpack(files['third-party-notices.zip'], originals)
    expected = {}
    for stem in (START, EDITOR, WORKER):
        record = json.loads(files[stem + '-compiler.json'], object_pairs_hook=unique)
        image = stem + '.exe'
        require(record['revision'] == revision and sha256(files[image]).hexdigest()
                == record['executableSha256' if stem == EDITOR else 'sha256'], 'Different compiler input')
        expected[image] = (record if stem == START else record['gnullvm'])['imports']
    for name in (MESSAGE, GUARD, 'message-resource/compiler.json', 'process-guard/compiler.json'):
        files[name] = checked(local / name, support['compilerFiles'][name])
        scan(files[name], originals)
    guard = json.loads(files['process-guard/compiler.json'], object_pairs_hook=unique)
    require(guard['revision'] == revision and guard['sha256'] == guard['repeatedSha256']
            == sha256(files[GUARD]).hexdigest(), 'Different process guard')
    expected.update({GUARD: guard['imports'], MESSAGE: {}})
    result = {}
    with tempfile.TemporaryDirectory() as work:
        path = Path(work) / 'image'
        for name, imports in expected.items():
            path.write_bytes(files[name])
            output = subprocess.check_output(['/usr/bin/objdump', '-p', path], env={'LC_ALL': 'C'},
                                             text=True, errors='replace', timeout=60)
            result[name] = dict(table(output, imports), sha256=sha256(files[name]).hexdigest())
    return dict(revision=revision, images=result, noticeEntries=len(notices), wixSource=terms.wix.WIX_SOURCE,
                comparedFiles=sorted(sha256(raw).hexdigest() for raw in originals),
                portableSha256=portable['portableSha256'], independentRecipient=False, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('local', type=Path)
    parser.add_argument('wix', type=Path)
    for name in ('portable', 'support'):
        parser.add_argument('--' + name, required=True, nargs=2, metavar=('REPORT', 'SHA256'))
    args = parser.parse_args()

    def report(pair):
        return json.loads(checked(Path(pair[0]), pair[1]), object_pairs_hook=unique)

    print(json.dumps(inspect(args.revision, args.local, report(args.portable), report(args.support), args.wix),
                     indent=2, sort_keys=True))
