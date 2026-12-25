"""Audit explicit SDK constant references and compare a smaller documentation edit privately."""
import argparse
from io import BytesIO
import json
from pathlib import Path
import re
import sys
from unittest.mock import patch
from zipfile import ZipFile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import wix_header_trial as trial

MASK = 'src/api/wix/WixToolset.Data/Symbols/LockPermissionsSymbol.cs'
ORIGINAL = '145819cc0e9c0013153221d0fa56f81f09eab5626d9fc490acd4117accd0eb1d'
EDITED = 'db478b76aa0073b77a19b435f64ac53924599b022aaa7480ab42eb602099cc90'
ROWS = (*range(55, 59), *range(65, 70), *range(78, 87), *range(99, 108), 109, 110)
DUTIL = 'src/libs/dutil/WixToolset.DUtil/'
SITES = {
    'winnt.h': (MASK, ROWS),
    'winerror.h': (trial.PATCH, (18,)),
    'WinUser.h': (DUTIL + 'inc/dpiutil.h', (11, 14)),
    'PathCch.h': (DUTIL + 'path2utl.cpp', (35,)),
    'CommCtrl.h': (DUTIL + 'thmutil.cpp', (27, 31, 35, 39)),
}
PINS = {
    'winnt.h': 'd66df443218279ed2ffe7718b5347e64bf712dbfa5d25a3b0692787169405c69',
    'winerror.h': '0423ebea8bca5bd635681f274e762a8aefdd7b723c9da1e14cd4e3dcf71ff8e1',
    'WinUser.h': 'c2dfb3294058ed4c1e8040784ffa274bb9c3aa9bbb4229c87dc7d740069dcd20',
    'PathCch.h': 'fa80ef12366251d02a1e6cd023e19bf077e93cc02e0853a4ff905cb5dcbe6ab7',
    'CommCtrl.h': '64aeed65c893c3c853995ad144699ccc59ddc6af696b623669d623db1e955820',
}


def omit(raw):
    if trial.digest(raw) != ORIGINAL:
        raise ValueError('Different mask source')
    lines = raw.splitlines(keepends=True)
    for n in (*range(38, 49), *ROWS):
        line = lines[n-1]
        prefix, sep, _ = line.partition(b'///')
        if not sep or prefix.strip():
            raise ValueError('Expected XML comments only')
        lines[n-1] = prefix + sep + line[len(line.rstrip(b'\r\n')):]
    result = b''.join(lines)
    if trial.digest(result) != EDITED:
        raise ValueError('Different mask edit')
    return result


def definition(line):
    code = line.partition(b'//')[0].strip()
    match = re.fullmatch(rb'#define\s+(\w+)\s+(.+)', code) or re.fullmatch(rb'(\w+)\s*=\s*(.+),', code)
    if match:
        return match[1], match[2].split()
    return None


def classify(row, header):
    # Keep the one explanation of a bit in a combined mask separate from a definition.
    if row.strip().startswith(b'/// via mask '):
        return dict(comparison='mask explanation')
    text = row.strip().removeprefix(b'/// ').removeprefix(b'#define ').removeprefix(b'internal const ushort ')
    name, value = text.split(None, 1)
    tokens = value.removeprefix(b'= ').removesuffix(b';').split()
    hits = [(n, line) for n, line in enumerate(header, 1) if definition(line) == (name, tokens)]
    if len(hits) != 1:
        raise ValueError('Expected one matching constant')
    n, line = hits[0]
    return dict(name=name.decode('ascii'), headerLine=n,
                comparison='identical line' if line == row else 'name and value tokens')


def compare(archives, headers):
    trial.checked(headers / 'LICENSE', trial.HEADERS['LICENSE'])
    originals = {}
    for name, pin in trial.ZIP_PINS.items():
        with ZipFile(BytesIO(trial.checked(archives / name, pin))) as z:
            for path, _ in SITES.values():
                raw = z.read(path)
                if originals.setdefault(path, raw) != raw:
                    raise ValueError('Different WiX inputs')
    omit(originals[MASK])
    result = {}
    for name, (path, positions) in SITES.items():
        reference = trial.checked(headers / name, PINS[name]).splitlines()
        lines = originals[path].splitlines()
        result[name] = dict(source=path, rows={n: classify(lines[n-1], reference) for n in positions})
    return dict(headers=PINS, archives=trial.ZIP_PINS, comparisons=result, distributionApproved=False)


def build(originals, inputs, windows, linux, messages):
    import wix_dtf_trial as dtf
    stage = dtf.stage
    observed = []

    def variant(archive, root, table):
        config = stage(archive, root, table)
        path = root / MASK.removeprefix('src/')
        path.write_bytes(omit(path.read_bytes()))
        observed.append(trial.digest(path.read_bytes()))
        return config

    with patch.object(dtf, 'stage', variant):
        result = trial.build(originals, inputs, windows, linux, messages)
    if observed != [EDITED]:
        raise ValueError('Expected one mask edit')
    return dict(maskOriginalSha256=ORIGINAL, maskEditedSha256=EDITED, patchComparison=result,
                nativeBuilt=False, productMsiBuilt=False, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True)
    for function, keys in [(compare, 'archives headers'), (build, 'originals inputs windows linux messages')]:
        command = commands.add_parser(function.__name__)
        command.set_defaults(run=function)
        for key in keys.split():
            command.add_argument(key, type=Path)
    args = vars(parser.parse_args())
    run = args.pop('run')
    print(json.dumps(run(**{k: v.resolve(strict=True) for k, v in args.items()}), sort_keys=True, indent=2))
