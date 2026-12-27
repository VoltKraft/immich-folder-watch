"""Compare two attributed WiX comment ranges and rebuild the managed variant privately."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch
from zipfile import ZipFile

PATCH = 'src/wix/WixToolset.Core.Native/PatchAPI/PatchInterop.cs'
LOCALE = 'src/libs/dutil/WixToolset.DUtil/locutil.cpp'
# Preserve both "from" lines, license notices, XML documentation, blank lines and line endings.
RANGES = {
    PATCH: ('PatchApi.h', 302, 512, 51,
            '111a34a8340fe5fb1e2bf16109f25c6aadb14a5e895839882c71d2312f2cfa63',
            '22472bd39b7537496905f729f850e81582766cb0777531905eef74ce77e3374d'),
    LOCALE: ('WinNls.h', 46, 52, 3,
             'da594e64c26021d1959e00ce6534e597da7b3a2b6264759d8e8c71f7294224ec',
             '50d743152f1cb0c116a633ac964956736965387fe63ffe60580da6c801e16e87'),
}
HEADERS = {
    'PatchApi.h': '276f3694c3ea950d5604496ff9208ddf22f8e85f371308b584be9b8a6867155c',
    'WinNls.h': '49155d6b07837061155d477e78e44be1dae5456eb94eb5c9ac21e46bd1bf0c05',
    'LICENSE': 'f77e90e19aa86612b0d6f3c8b25e0289590e73c841e2e6c80dad0072d3b2a69b',
}
ZIP_PINS = {
    'texts-originals.zip': '4177110fafde8b6c805b6243bb638d585350322a43b0a62e25642768fedaa162',
    'cli-originals.zip': '0c4e37054eccc5e752fe4e984018d60950c9ad0dff1ff8c0e4c3d3a90321af30',
}


def digest(raw):
    return sha256(raw).hexdigest()


def checked(path, pin):
    raw = path.read_bytes()
    if digest(raw) != pin:
        raise ValueError('Unexpected ' + path.name)
    return raw


def edit(raw, spec):
    _, start, end, count, original, result = spec
    if digest(raw) != original:
        raise ValueError('Different WiX source')
    lines = raw.splitlines(keepends=True)
    comments = {}
    for i in range(start, end + 1):
        line = lines[i - 1]
        code, _, text = line.partition(b'//')
        if not text.strip() or text.startswith(b'/'):
            continue
        comments[i] = text.strip()
        lines[i - 1] = code.rstrip() + line[len(line.rstrip(b'\r\n')):]
    edited = b''.join(lines)
    if len(comments) != count or digest(edited) != result:
        raise ValueError('Different WiX edit')
    return edited, comments


def locations(comments, header):
    lookup = {}
    for i, line in enumerate(header.splitlines(), 1):
        text = line.partition(b'//')[2].strip()
        if text:
            lookup.setdefault(text, []).append(i)
    return {str(i): lookup.get(text, []) for i, text in comments.items()}


def compare(archives, headers):
    from io import BytesIO
    references = {name: checked(headers / name, pin) for name, pin in HEADERS.items()}
    result = {}
    for name, pin in ZIP_PINS.items():
        with ZipFile(BytesIO(checked(archives / name, pin))) as z:
            for path, spec in RANGES.items():
                edited, comments = edit(z.read(path), spec)
                result[path] = dict(header=spec[0], original=spec[4], edited=digest(edited),
                                    lines=locations(comments, references[spec[0]]))
    return dict(archives=ZIP_PINS, headers=HEADERS, comparisons=result, distributionApproved=False)


def build(originals, inputs, windows, linux, messages):
    if sys.platform != 'linux':
        raise ValueError('Linux managed comparison only')
    import wix_dtf_trial as trial

    stage = trial.stage
    changes = []

    def variant(archive, root, table):
        config = stage(archive, root, table)
        path = root / PATCH.removeprefix('src/')
        edited, _ = edit(path.read_bytes(), RANGES[PATCH])
        path.write_bytes(edited)
        changes.append(digest(path.read_bytes()))
        return config

    with patch.object(trial, 'stage', variant):
        result = trial.restore_sdk(originals, inputs, windows, linux, messages)
    report = digest((json.dumps(result, indent=2, sort_keys=True) + '\n').encode())
    if changes != [RANGES[PATCH][5]] or report != 'edfe714b21637a4a350eb0eab03d88167e5ee5b54459d77656b7b8780136be0d':
        raise ValueError('Different restored DTF comparison')
    return dict(managedSourceSha256=changes[0], restoredReportSha256=report, managedComparison=result,
                nativeBuilt=False, distributionApproved=False)


if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(required=True)
    for function, names in [(compare, 'archives headers'), (build, 'originals inputs windows linux messages')]:
        command = modes.add_parser(function.__name__)
        command.set_defaults(run=function)
        for key in names.split():
            command.add_argument(key, type=Path)
    args = vars(parser.parse_args())
    run = args.pop('run')
    print(json.dumps(run(**{key: value.absolute() for key, value in args.items()}), indent=2, sort_keys=True))
