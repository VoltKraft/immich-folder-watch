"""Use the two reviewed fixture-free crates in regular source kits."""
from pathlib import Path
import runpy

MARKER = 'tools/rust-qa/prototype/offline/kit_fixtures.py'
RECEIPT = 'adbbb53211d380ec9862c22434c06ee02b643b6d570b44ae47f0f453bdd9c1f7'
STAGED = 'bd05c9b9f8aaf95576fc3deca72cd9af89f0216c3c742c225a97bfa39d92de4a'
_review = runpy.run_path(str(Path(__file__).parent / 'windows/fixture_archives.py'))
REMOVALS = _review['REMOVALS']
VENDOR = _review['REDUCED'][_review['VENDOR']]
_names = (_review['LIB'] + '.crate', _review['WIT'] + '.crate')
ORIGINALS = {name: _review['ORIGINALS'][name] for name in _names}
REDUCED = {name: _review['REDUCED'][name] for name in _names}


def archive(name, raw):
    """Support upstream and staged caches. Never transform a vendor TAR here."""
    if name not in ORIGINALS:
        raise ValueError('Unexpected fixture crate ' + name)
    if _review['sha'](raw) == REDUCED[name]:
        return raw
    return _review['reduce_archive'](name, raw)
