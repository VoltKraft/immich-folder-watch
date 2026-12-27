"""Compare the recipient's editable WiX texts to the private installer recipe offline."""
from pathlib import Path
from tempfile import TemporaryDirectory

import wix_candidate_sources as editable
from wix_candidate_sources import paths, pins, require, sdk, sha


def verify_wix(root: Path, binder: dict) -> dict:
    """Use the two license files separately. No SDK, icon, upstream TAR or package is read."""
    require(root.is_dir() and not root.is_symlink() and not root.is_junction(), 'Expected a private WiX source area')
    standard = root / 'LICENSE.TXT'
    require(standard.is_file() and not standard.is_symlink() and standard.stat().st_nlink == 1,
            'Expected a single regular MIT file')
    mit = pins.checked(standard, editable.upstream.MIT)
    texts = editable.verify(root / 'texts')
    originals = {k: v for k, v in texts.items() if k.startswith('src/') or k in ('LICENSE.TXT', 'OSMFEULA.txt')}
    editable.selected.validate(originals, 'texts')
    require(originals['LICENSE.TXT'] == pins.checked(editable.LICENSE, paths.MS_RL), 'Different WiX terms')
    generator = sha(texts['adapted/' + paths.GENERATOR])
    require(binder.get('sourceSha256') == sdk.WIX_SOURCE and binder.get('generatorSha256') == generator == sdk.text.MODIFIED,
            'Different WiX source or installer generator')
    messages, resource = paths.error_table(originals[paths.ERRORS + '.txt'])
    require(messages == 396 and sha(resource.replace(b'\n', b'\r\n')) == pins.RESOURCE, 'Different DTF messages')

    # Replay all three edits and the SimpleJson attribution. The SDK serializer omits the XML credit.
    with TemporaryDirectory() as work:
        changes = editable.supplements(originals, mit, Path(work))
        config = (Path(work) / 'wix.exe.config').read_bytes().replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
    require(originals | changes | {'README.md': editable.README} == texts, 'Different WiX adaptations or notices')
    credited = texts['adapted/' + paths.CONFIG]
    require(paths.with_notice(originals[paths.CONFIG], config) == credited, 'Different WiX configuration credit')
    return dict(originalTexts=len(originals), textFiles=len(texts), dtfMessages=messages,
                manifestSha256=sha(editable.manifest(texts)), generatorSha256=generator,
                propsSha256=sha(texts['adapted/' + paths.PROPS]), originalConfigSha256=sha(originals[paths.CONFIG]),
                serializedConfigSha256=sha(config), creditedConfigSha256=sha(credited),
                msRlSha256=sha(originals['LICENSE.TXT']), osmfEulaSha256=sha(originals['OSMFEULA.txt']),
                dotnetMitSha256=sha(mit), simpleJsonSha256=sha(texts['notices/SimpleJson.txt']))
