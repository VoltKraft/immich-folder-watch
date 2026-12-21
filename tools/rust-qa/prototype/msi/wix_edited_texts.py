"""Operator only. Stage an edited private WiX selection before a disconnected build."""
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


def prepare(archive, output):
    with ZipFile(upstream.sdk.original(archive, upstream.cli.TEXTS)) as source:
        files = {name: source.read(name) for name in source.namelist()}
    del files['SHA256SUMS']
    record = json.loads(files.pop('selection.json'))
    require(len(files) == record['textFiles'] == 1032 and
            sha(files['notices/SimpleJson.txt']) == selected.NOTICE, 'Different WiX selection')
    edited, changes = edit(files, headers.RANGES)
    upstream.source.check_texts(edited)
    record.update(originalSelectionSha256=upstream.cli.TEXTS, changes=changes, editedBeforeBuild=True,
                  changeDate='2026-12-21', change='Remove ordinary comments from two WiX source files. '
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
    args = parser.parse_args()
    print(json.dumps(prepare(args.archive, args.output), sort_keys=True, indent=2))
