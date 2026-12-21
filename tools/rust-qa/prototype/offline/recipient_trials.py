"""Split the filtered e2845a6c inputs into private Linux, Windows and WiX rehearsals."""
import argparse
import hashlib
from pathlib import Path
import runpy
import shutil
import tempfile
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
STAGE = runpy.run_path(str(HERE / 'recipient_sources.py'))
TRIALS = {
    'linux-x64': ('LICENSE', 'project.pack', 'projected.tar', 'base64-recipient.patch',
                  'native-x86_64.txt', 'rebuild_filtered.sh'),
    'windows-x64': ('LICENSE', 'filtered.tar'),
    'wix-x64': ('LICENSE', 'project.pack', 'cli.zip', 'recipient_msi.py', 'wix_recipient.py', 'wix_sources.py'),
}
OBSERVERS = {
    'rebuild_filtered.sh': (HERE, '68efa7796ee9fc54bc8448587a1dd99af9cda5d0fc33de1842c185ffd15c4f63'),
    'wix_recipient.py': (HERE.parent / 'msi', 'dfdfa673953cd2cf33655c0e8ae85ab73af9521a7c943483274d6b125c0030dd'),
    'wix_sources.py': (HERE.parent / 'msi', 'c1982874f0ee19fdb19ccf48cd3d4228c163b4dade81c75642ebcf1d04862d1e'),
}


PROFILE = runpy.run_path(str(HERE / 'recipient_record.py'))
WINDOWS = HERE / 'windows'
EXTRA = {
    'linux-x64': ('fixture-recipient.patch', 'recipient_inventory.patch', 'linux-fixtures.patch'),
    'windows-x64': ('recipient_build.sh', 'recipient_trial.sh', 'recipient_package.py',
                    'recipient_inventory.patch', 'recipient_msi.py'),
}
OBSERVERS.update({
    'recipient_trial.sh': (WINDOWS, '8f677b68c4b62cf6f12c63c3176eb6bca99df301792a81ac2e55ea0856bccbaf'),
    'recipient_build.sh': (WINDOWS, '1cfe5a48cb95854785291595fbe9d5b92dc7f3bad12da2e7a61421cd8c4bed56'),
    'recipient_package.py': (WINDOWS, 'f57b1213ba1e8027428eccfc8af49acdbeb32f6913552ddcbbce7eb708965c0e'),
})
for patch in EXTRA['linux-x64']:
    OBSERVERS[patch] = (HERE if patch == 'linux-fixtures.patch' else WINDOWS, PROFILE['LINUX'][1][patch])


def copy_facts(transfer, destination):
    """Select only the seven pinned JSON members. Never copy a producer ZIP or executable."""
    revision = STAGE['REVISION']
    STAGE['check'](transfer, STAGE['TRANSFER'])
    with ZipFile(transfer) as qa:
        for arch in ('x64', 'arm64'):
            compiler = f'windows-compiler-{arch}'
            msi = 'private-rust-msi-' + ('arm64-experimental' if arch == 'arm64' else arch)
            members = {'message.json': 'message-resource/compiler.json'}
            if arch == 'arm64':
                members.update({'desktop.json': 'prototype-desktop/compiler.json',
                                'worker.json': 'prototype-worker/build.json',
                                'starter.json': 'prototype-worker/launcher-compiler.json'})
            for package, selection in [(compiler, members), (msi, {'msi.json': 'build.json'})]:
                path = f'archives/{package}-{revision}.zip'
                with qa.open(path) as stream, ZipFile(stream) as archive:
                    for filename, member in selection.items():
                        relative = f'facts/{arch}/{filename}'
                        target = destination / relative
                        target.parent.mkdir(parents=True, exist_ok=True)
                        STAGE['copy_member'](archive, member, target)
                        STAGE['check'](target, PROFILE['FACTS'][relative])
    return PROFILE['FACTS']


def reduce_input(source, target):
    if target.name == 'filtered.tar':
        runpy.run_path(str(WINDOWS / 'fixture_sources.py'))['stage'](source, target)
        return PROFILE['WINDOWS'][1][target.name]
    runpy.run_path(str(HERE / 'fixture_projection.py'))['stage'](source, target)
    return PROFILE['LINUX'][1][target.name]


def split(sources, destination, reduced_from=None):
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
            if reduced_from is not None:
                names += EXTRA.get(trial, ())
                if trial == 'windows-x64':
                    facts = copy_facts(reduced_from, root / trial)
                    entries.extend(f'{value}  {trial}/{path}\n' for path, value in facts.items())
            for name in names:
                if name in OBSERVERS:
                    parent, expected = OBSERVERS[name]
                else:
                    parent, expected = sources, STAGE['EXPECTED'][name]
                target = root / trial / name
                check(parent / name, expected)
                if reduced_from is not None and name in ('filtered.tar', 'projected.tar'):
                    expected = reduce_input(parent / name, target)
                else:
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
    parser.add_argument('--reduced-from', type=Path, metavar='QA_ZIP',
                        help='omit DLL and Wasm fixtures and select the seven Windows records from the original QA ZIP')
    args = parser.parse_args()
    print(split(**vars(args)), ' SHA256SUMS')
