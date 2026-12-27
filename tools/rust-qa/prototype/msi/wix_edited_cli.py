"""Private Linux comparison of the edited direct WiX CLI. No SDK, Windows execution or product binding."""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import wix_edited_texts as producer
import wix_mingw_cli as direct
from inventory import require, sha
from license_review import encode

bindings = producer.bindings
cli = direct.cli
native = direct.native
BASE = 'e52099d7133a925ddc0265bb5a6331b2c5f8a57d08f1f7ae63d5373fb36fa4da'
EDITED = 'cd8f863825623cec9741dd72d05e551f9c4077e1467f100d0c7be30a4299fd5a'
# Predicted by changing only the authenticated selection and path2utl.cpp adaptation hashes.
ORIGINAL_REPORT = '5a52a91d3d7d5a189d281f24e474729f9cf4c285dc1512b38d9cce5999c18d62'
REPORT = 'fc5b7a5faffea9c87a636173ad42274ffe3370aa818b47ce17721d69419d0f34'


def check_scope(files):
    require(len(files) == 861 and {bindings.NOTICE, 'notices/SimpleJson.txt'} <= files.keys()
            and all(cli.include(k) or k == bindings.NOTICE for k in files)
            and sha(files[bindings.NOTICE]) == bindings.MIT
            and sha(files['notices/SimpleJson.txt']) == producer.selected.NOTICE,
            'Unexpected direct texts or notices')
    cli.source.check_texts(files)
    require(len(cli.native_files(files)) == 142, 'Different native source selection')


def prepare(archive, crate, output):
    with ZipFile(cli.sdk.original(archive, BASE)) as z:
        record = json.loads(z.read('direct.json'))
        files = {k: z.read(k) for k in z.namelist() if cli.include(k)}
    edited, changes = producer.revised(files)
    bindings.regenerate(edited, changes, crate.read_bytes())
    check_scope(edited)
    record.update(textFiles=len(edited), baseCliSha256=BASE, changes=changes, changeDate='2026-12-21',
                  bindingsSource=dict(source=bindings.URL, sha256=bindings.CRATE, license='MIT',
                                      notice=bindings.NOTICE, noticeSha256=bindings.MIT),
                  independentRecipient=False, change='Omit comments, diagram and table rows. Omit five XML summary lines. Regenerate 40 '
                  'constants from windows-sys 0.61.2. Preserve notices and MS-RL for WiX code.')
    with TemporaryDirectory(dir=output.parent) as temp:
        path = Path(temp) / 'selection.zip'
        result = producer.upstream.stage(edited, 'direct.json', record, path, EDITED)
        os.link(path, output)
    return result


@contextmanager
def identities():
    """Limit the two alternative input identities to this single-process comparison."""
    require(cli.SELECTION == BASE and native.REPORT == ORIGINAL_REPORT, 'Different original CLI recipe')
    with patch.object(cli, 'SELECTION', EDITED), patch.object(native, 'REPORT', REPORT):
        yield


def compare(archive, llvm, downloads, dotnet, support):
    require(sys.platform == 'linux', 'Use an isolated Linux x64 build host')
    with ZipFile(cli.sdk.original(archive, EDITED)) as z:
        check_scope({k: z.read(k) for k in z.namelist() if k not in ('direct.json', 'SHA256SUMS')})
    with TemporaryDirectory() as temp, identities():
        work = Path(temp)
        receipt = native.build(archive, llvm.resolve(strict=True), work)
        require(sha(receipt) == REPORT, 'Different native report')
        result = direct.trial(archive, work / 'wixnative.exe', downloads, dotnet, support)
    require(sha(encode(result)) == '092be6f7ed767cc1edb7e604df085ea894f7a693be39dfbdebce9e9f7fdb3b53',
            'Unexpected direct compiler comparison')
    return dict(result, selectionSha256=EDITED, nativeReportSha256=REPORT, windowsSysMitSha256=bindings.MIT,
                productMsiBuilt=False, independentRecipient=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest='mode', required=True)
    for mode, keys in [('prepare', ('archive', 'crate', 'output')),
                       ('compare', ('archive', 'llvm', 'downloads', 'dotnet', 'support'))]:
        command = modes.add_parser(mode)
        for key in keys:
            command.add_argument(key, type=Path)
    args = vars(parser.parse_args())
    result = (prepare if args.pop('mode') == 'prepare' else compare)(**args)
    sys.stdout.buffer.write(encode(result))
