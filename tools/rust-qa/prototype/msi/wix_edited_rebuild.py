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
MANAGED = '7d70b5cd09e72f4469f26ba0f65fd5c66649f24b5e111b40d8bee7994e89dab9'
NATIVE = '8f2b28460ab5e9d1faf86546831f162f0022b50450a647f3d31d8bc1f97198fa'
MANIFEST = 'df97df5ad6a0990445af79ca26ca8ef07d0f9514aa4e82bef832484f6eaafbff'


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
    record['managedChanges'] = {
        'managed/' + name: dict(source='src/' + name, originalSha256=sha(files['src/' + name]),
                                editedSha256=sha(texts[name]))
        for name in (net.PROGRAM, net.sdk.text.GENERATOR)
    }
    return texts, cpp, files[bindings.NOTICE], record, changes


def combine(texts, cpp, notice, record, changes):
    require(len(texts) == 708 and sha(stage.manifest(texts)) == MANAGED, 'Unexpected managed sources')
    require(len(cpp) == 143 and sha(stage.manifest(cpp)) == NATIVE, 'Unexpected native sources')
    require(sha(notice) == bindings.MIT, 'Different Microsoft notice')
    files = stage.bundle(texts, cpp)
    files[bindings.NOTICE] = notice
    files['changes.json'] = encode(dict(
        selectionSha256=edited.EDITED, sourceRevision=record['sourceRevision'],
        changes=record['changes'], bindingsSource=record['bindingsSource'],
        changeDate=record['changeDate'], change=record['change'], nativeChanges=changes,
        managedChanges=record['managedChanges'], generated=['managed/Attributes.cs', 'managed/SomeVerInfo.cs',
                                                          'native/dutil/inc/compat.h'],
        distributionApproved=False, independentRecipient=False))
    require(len(files) == 856 and sha(stage.manifest(files)) == MANIFEST, 'Unexpected edited source manifest')
    return files


def prepare(archive, destination):
    return stage.save(combine(*inputs(archive)), destination)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('destination', type=Path)
    print(prepare(**vars(parser.parse_args())))
