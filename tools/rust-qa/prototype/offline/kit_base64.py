"""Supply the already reviewed base64 compiler tree in the regular dependency TARs."""
from pathlib import Path
import runpy

QA = Path(__file__).resolve().parents[2]
YAML = runpy.run_path(str(QA / 'yaml/prepare.py'))
MARKER = 'tools/rust-qa/prototype/offline/kit_base64.py'
NAME = YAML['BASE64_NAME']
FILE = NAME + '.crate'
ORIGINAL = YAML['BASE64_ORIGINAL']
FILTERED = YAML['BASE64_FILTERED']


def archive(path, checksum):
    """The upstream license review and lock identity remain unchanged."""
    if checksum != ORIGINAL or path.is_symlink() or not path.is_file():
        raise ValueError('Different base64 kit input')
    files, _ = YAML['source_files'](path, NAME, checksum)
    pack = runpy.run_path(str(QA / 'kit_sources.py'))['_pack']
    result = pack(NAME, files)
    if YAML['digest'](result) != FILTERED:
        raise ValueError('Different base64 kit archive')
    return result
