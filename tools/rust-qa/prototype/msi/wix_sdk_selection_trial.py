"""Reconstruct the edited ZIP on the diagnostic host. No external QA files or product inputs."""
from pathlib import Path
import tarfile
from unittest.mock import patch
from zipfile import ZipFile

import wix_edited_texts as producer
import wix_reference_terms as terms
import wix_sdk_notices as notices
from inventory import require, sha

sdk = notices.sdk
upstream = producer.upstream
selected = producer.selected
FULL = '5f05f9116c18e4f100ac85382ee45b44420dc92cdbdf5ab0cdee10f425b1ea39'


def contents(reduced):
    return selected.EDITED_CONTENTS if reduced else FULL


def prepare(source, standard, root, reduced):
    """Recreate upstream selections, retain terms and stage only authenticated compiler inputs."""
    package = root / terms.STANDARD
    sdk.put(package, standard)
    with ZipFile(sdk.original(package, terms.SUPPORT[terms.STANDARD])) as archive:
        sdk.put(root / 'MIT.txt', archive.read('LICENSE.TXT').replace(b'\r\n', b'\n'))
    # A Windows checkout may convert the checked-in JSON to CRLF. recover still checks its LF pin.
    reference = root / 'reference.json'
    sdk.put(reference, upstream.REFERENCE.read_bytes().replace(b'\r\n', b'\n'))
    with patch.object(upstream, 'REFERENCE', reference):
        upstream.recover(source, root / 'MIT.txt', root / 'originals')
    folder = root / 'inputs'
    edited = folder / 'texts-edited.zip'
    with sdk.urlopen(producer.bindings.URL, timeout=90) as response:
        producer.prepare(root / 'originals/texts.zip', edited, response.read())
    with ZipFile(edited) as archive:
        sdk.put(folder / 'SimpleJson.txt', archive.read('notices/SimpleJson.txt'))
    terms.source_terms('edited', root)

    originals = {producer.headers.LOCALE, producer.bindings.DPI, producer.bindings.PATH, producer.bindings.THEME}
    paths = originals | {upstream.source.ICON}
    if not reduced:
        paths.add('src/wix/wixnative/Win32/mergemod.dll')
        for arch in sdk.ARCHES:
            paths.update(sdk.copied_inputs(arch).values())
    with tarfile.open(fileobj=sdk.original(source, selected.UPSTREAM), mode='r:gz') as tree:
        extra = upstream.originals(tree, paths)
    baseline = {name: extra.pop(name) for name in originals}
    sdk.put(folder / 'stub.ico', extra.pop(upstream.source.ICON))
    files = selected.selection(upstream.source, folder, True)
    require(len(extra) == (0 if reduced else 5) and not extra.keys() & files.keys(), 'Unexpected SDK extras')
    files.update(extra)
    require(notices.canonical({k: sha(v) for k, v in files.items()}) == contents(reduced),
            'Different diagnostic inputs')
    path = root / 'inputs.tar.gz'
    digest = selected.write_subset(path, 'wix-' + sdk.WIX_REVISION + '/', files)
    return path, digest, baseline
