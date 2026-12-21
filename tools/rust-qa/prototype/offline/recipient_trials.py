"""Split the filtered e2845a6c inputs into private Linux, Windows and WiX rehearsals."""
import argparse
import hashlib
from pathlib import Path
import runpy
import shutil
import tempfile

HERE = Path(__file__).resolve().parent
STAGE = runpy.run_path(str(HERE / 'recipient_sources.py'))
TRIALS = {
    'linux-x64': ('LICENSE', 'project.pack', 'projected.tar', 'base64-recipient.patch',
                  'native-x86_64.txt', 'rebuild_filtered.sh'),
    'windows-x64': ('LICENSE', 'filtered.tar'),
    'wix-x64': ('LICENSE', 'project.pack', 'cli.zip', 'recipient_msi.py', 'wix_recipient.py', 'wix_sources.py'),
}
OBSERVERS = {
    'rebuild_filtered.sh': (HERE, 'ebd1f58e9620c9c77d0594bce66cb7ad20a0cbd42a88a4026f4fd87be80be92f'),
    'wix_recipient.py': (HERE.parent / 'msi', 'ba3531aa2667283e1ab923db2fb95969f75455af4f710d77cf839d0575589608'),
    'wix_sources.py': (HERE.parent / 'msi', 'c1982874f0ee19fdb19ccf48cd3d4228c163b4dade81c75642ebcf1d04862d1e'),
}


def split(sources, destination):
    """Make independent copies. Keep the completion record outside the three trial directories."""
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    if destination.resolve().is_relative_to(sources.resolve()):
        raise ValueError('Keep trial copies separate from the source record')
    check = STAGE['check']
    check(sources / 'SHA256SUMS', STAGE['MANIFEST'])
    with tempfile.TemporaryDirectory(dir=destination.parent) as work:
        root = Path(work) / 'trials'
        root.mkdir(mode=0o700)
        entries = []
        for trial, names in TRIALS.items():
            (root / trial).mkdir(mode=0o700)
            for name in names:
                if name in OBSERVERS:
                    parent, expected = OBSERVERS[name]
                else:
                    parent, expected = sources, STAGE['EXPECTED'][name]
                target = root / trial / name
                check(parent / name, expected)
                shutil.copyfile(parent / name, target)
                check(target, expected)
                entries.append(f'{expected}  {trial}/{name}\n')
        manifest = ''.join(sorted(entries)).encode('ascii')
        (root / 'SHA256SUMS').write_bytes(manifest)
        root.rename(destination)
    return hashlib.sha256(manifest).hexdigest()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sources', type=Path, help='verified recipient_sources.py directory')
    parser.add_argument('destination', type=Path, help='new private directory with 1 GiB free')
    args = parser.parse_args()
    print(split(**vars(args)), ' SHA256SUMS')
