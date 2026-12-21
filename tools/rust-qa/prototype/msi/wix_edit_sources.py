"""Stage reviewed WiX texts and a standalone rebuild recipe for a private offline trial."""
import argparse
from pathlib import Path
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
if __name__ == '__main__':
    sys.path.insert(0, str(HERE))
import wix_net10 as net
from inventory import require, sha
from license_review import encode

native = net.combined.native
MANAGED = '2676e68db707a6f58f5aed69ffcf0bf1d6633ce3a6a75725c78d5d969b555dcc'
NATIVE = '1126bacca2bd42524715b7e1b188b83b0b3018f69088cc55fb42db57a244f485'


def manifest(files):
    return ''.join(f'{sha(raw)}  {name}\n' for name, raw in sorted(files.items())).encode()


def native_sources(folder):
    files = {}
    for path in folder.rglob('*'):
        require(not path.is_symlink(), 'Unexpected native link')
        name = path.relative_to(folder).as_posix()
        if path.is_dir() or name in ('wixnative.exe', 'receipt.json', 'LICENSE.TXT', 'OSMFEULA.txt'):
            continue
        require(path.is_file() and path.suffix in ('.cpp', '.h', '.vcxproj'), 'Unexpected native file')
        files[name] = path.read_bytes()
    require(len(files) == 143 and sha(manifest(files)) == NATIVE, 'Different native source manifest')
    return files


def prepare(managed, folder, destination):
    with ZipFile(net.sdk.original(managed, MANAGED)) as z:
        texts = {k: z.read(k) for k in z.namelist() if k != 'SHA256SUMS'}
        require(len(texts) == 710 and manifest(texts) == z.read('SHA256SUMS'), 'Different managed sources')
    cpp = native_sources(folder)
    for name in ('LICENSE.TXT', 'OSMFEULA.txt'):
        require((folder / name).read_bytes() == texts[name], 'Inconsistent WiX license')
    return save(bundle(texts, cpp), destination)


def bundle(texts, cpp):
    texts = dict(texts)
    units = sorted(k for k in cpp if k.startswith('wixnative/') and k.endswith('.cpp'))
    units.extend('dutil/' + k + '.cpp' for k in native.DUTIL)
    require(len(units) == 23 and set(units) <= cpp.keys(), 'Wrong native units')
    files = {k: texts.pop(k) for k in ('LICENSE.TXT', 'OSMFEULA.txt')}
    files.update({'managed/' + k: v for k, v in texts.items()})
    files.update({'native/' + k: v for k, v in cpp.items()})
    files['recipe.json'] = encode(dict(
        units=units, flags=native.FLAGS, guard=native.GUARD, libraries=['shlwapi', *net.sdk.native.LIBRARIES],
        projects=[k for k in net.front.PROJECTS if k != net.OMIT], references=net.REFS,
        compiler=net.front.CSC_SHA, original=net.CLI))
    files['build.py'] = (HERE / 'wix_edit_build.py').read_bytes()
    files['build.LICENSE'] = (HERE.parents[3] / 'LICENSE').read_bytes()
    return files


def save(files, destination):
    files['SHA256SUMS'] = manifest(files)
    destination.mkdir(mode=0o700)
    for name, data in files.items():
        net.sdk.put(destination / name, data)
    return sha(files['SHA256SUMS'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('managed', 'folder', 'destination'):
        parser.add_argument(key, type=Path)
    print(prepare(**vars(parser.parse_args())))
