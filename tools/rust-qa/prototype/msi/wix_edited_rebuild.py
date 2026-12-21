"""Private editable .NET 10 WiX trial from the authenticated 857-text route. No toolchain required to stage."""
import argparse
import json
from pathlib import Path
import sys
import tempfile
from zipfile import ZipFile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import wix_edit_sources as stage
import wix_edited_cli as edited
from inventory import require, sha
from license_review import encode

net = stage.net
bindings = edited.bindings
MANAGED = '971b1c50f5b99e742cc75898aac94e521b0307eaba651cf22f2778f688a234e9'
NATIVE = 'a15aa510a8298f102d7156094bf77ff40c22c76a740b17ed46a8ba4efb6906ba'
MANIFEST = 'a21d96b8cdddd2e84b00139780fb707fffd192f729e0284e04b7ef7b11665d03'


def inputs(archive):
    with ZipFile(net.sdk.original(archive, edited.EDITED)) as z:
        files = {k: z.read(k) for k in z.namelist() if k not in ('direct.json', 'SHA256SUMS')}
        edited.check_scope(files)
        record = json.loads(z.read('direct.json'))
    with tempfile.TemporaryDirectory() as tmp, edited.identities():
        root = Path(tmp)
        net.prepare(archive, root)
        texts = net.sources(root, archive)
        native = root / 'native'
        _, changes = stage.native.prepare(archive, native)
        cpp = {p.relative_to(native).as_posix(): p.read_bytes() for p in native.rglob('*') if p.is_file()}
    return texts, cpp, files[bindings.NOTICE], record, changes


def combine(texts, cpp, notice, record, changes):
    require(len(texts) == 708 and sha(stage.manifest(texts)) == MANAGED, 'Unexpected managed sources')
    require(len(cpp) == 143 and sha(stage.manifest(cpp)) == NATIVE, 'Unexpected native sources')
    require(sha(notice) == bindings.MIT, 'Different Microsoft notice')
    files = stage.bundle(texts, cpp)
    files[bindings.NOTICE] = notice
    files['changes.json'] = encode(dict(
        selectionSha256=edited.EDITED, changes=record['changes'], bindingsSource=record['bindingsSource'],
        changeDate=record['changeDate'], change=record['change'], nativeChanges=changes,
        managedChanges=['Program.cs without extension cache', 'Adapted database generator',
                        'Attributes.cs', 'SomeVerInfo.cs'], distributionApproved=False, independentRecipient=False))
    require(len(files) == 856 and sha(stage.manifest(files)) == MANIFEST, 'Unexpected edited source manifest')
    return files


def prepare(archive, destination):
    return stage.save(combine(*inputs(archive)), destination)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('destination', type=Path)
    print(prepare(**vars(parser.parse_args())))
