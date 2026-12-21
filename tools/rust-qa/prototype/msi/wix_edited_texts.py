"""Stage an edited private WiX selection before a disconnected build."""
import argparse
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import wix_header_trial as headers
import wix_mask_review as mask
import wix_sdk_bindings as bindings
import wix_sdk_selected as selected
import wix_upstream as upstream
from inventory import require, sha


def edit(files, specs):
    result = files.copy()
    changes = {}
    omitted = set()
    for name, spec in specs.items():
        result[name], comments = headers.edit(files[name], spec)
        omitted.update(comments.values())
        changes[name] = dict(originalSha256=spec[4], editedSha256=spec[5], header=spec[0],
                             removedCommentLines=sorted(comments))
    for name, raw in result.items():
        for line in raw.splitlines():
            if line.partition(b'//')[2].strip() in omitted:
                raise ValueError('Repeated omitted comment in ' + name)
    return result, changes


def revised(files):
    edited, changes = edit(files, headers.RANGES)
    edited[mask.MASK] = mask.omit(files[mask.MASK])
    changes[mask.MASK] = dict(originalSha256=mask.ORIGINAL, editedSha256=mask.EDITED,
                              removedDiagramLines=list(range(38, 49)), removedTableLines=list(mask.ROWS),
                              attributionLine=36)
    return edited, changes


def prepare(archive, output, crate):
    with ZipFile(upstream.sdk.original(archive, upstream.cli.TEXTS)) as source:
        files = {name: source.read(name) for name in source.namelist()}
    del files['SHA256SUMS']
    record = json.loads(files.pop('selection.json'))
    require(len(files) == record['textFiles'] == 1032 and
            sha(files['notices/SimpleJson.txt']) == selected.NOTICE, 'Different WiX selection')
    edited, changes = revised(files)
    bindings.regenerate(edited, changes, crate)
    upstream.source.check_texts(edited)
    record.update(textFiles=len(edited), bindings=dict(source=bindings.URL, sha256=bindings.CRATE,
                  license='MIT', notice=bindings.NOTICE, noticeSha256=bindings.MIT),
                  originalSelectionSha256=upstream.cli.TEXTS, changes=changes, editedBeforeBuild=True,
                  changeDate='2026-12-21', change='Remove ordinary comments from two WiX source files. '
                  'Remove an access mask diagram, key and table rows in a third file. '
                  'Omit five XML summary lines. Regenerate 40 API values from windows-sys 0.61.2. '
                  'Preserve header references and license notices. Retain MS-RL for WiX code.',
                  independentRecipient=False)
    with TemporaryDirectory(dir=output.parent) as work:
        stage = Path(work) / 'edited.zip'
        result = upstream.stage(edited, 'selection.json', record, stage, selected.EDITED)
        os.link(stage, output)
    return dict(result, changes=changes, distributionApproved=False, independentRecipient=False, sdkBuilt=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path, help='Authenticated texts.zip from the original selection')
    parser.add_argument('output', type=Path, help='New private texts-edited.zip')
    parser.add_argument('--windows-sys', type=Path, required=True, help='Pinned windows-sys 0.61.2 crate')
    args = parser.parse_args()
    print(json.dumps(prepare(args.archive, args.output, args.windows_sys.read_bytes()), sort_keys=True, indent=2))
