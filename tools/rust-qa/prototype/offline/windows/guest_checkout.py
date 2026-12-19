"""Measure the Cargo checkout on the isolated Windows guest's real D: volume."""
import ctypes
import hashlib
from ctypes import wintypes
import json
import os
from pathlib import Path, PureWindowsPath
import re
import runpy
import shutil
import stat
import subprocess
import sys
from urllib.parse import unquote, urlsplit

PREVIOUS = '589014bd62d2fed1c67958b826e7429aeced0bf1'
REVISION = '170eb55a178f121aa570d42730b572cfc4bf9093'
CANDIDATES = (
    '07e3a7efc245916cccf2236985b6cb91d56fd93c',
    '6db1b8ece884a478711654c55f791936b1730699',
    '56a250079d0ebbe4f2751c9714648ad801ea706e',
    'bcb582c189ec9a4f81e98ce75241614e716cdd5d',
    'd0e8d92e854256ad7416fcade700aa41049c9293',
    'bc7b7918849bf5d16f182fd3b583315599b774b5',
    '9bd98eb0b94a4d401a4d246d66b240247d0b6395',
    'ebfbe9f5d7c3e378711365d47216f0a448ed8cdc',
    '83b43f00850439d494ff33454609e686cacbaa27',
    'f6ca516cc64acf0c6591f03946548c9c3cc12851',
    '58d546665ad7dd1b74c445563b025ea3dc1974db',
    '2d37d9187c717f32d2100b5fd269165bedfc8515',
    '37a79e7706d19b9ec4c5e167e1f9dca2fa01c917',
    'bb98cf11ca2b64e9f710f77fe8d7f1dbee013170',
    '00ef48f4fca976135323ff8f360a69aab3244cb1',
    '567c847299727fc1e7bd24791f043bf2f77c0102',
    '7fb475ba29d8080d4d36cf66206a2e1b81611cf0',
    '11ed12c49f9b434a25fca8cc064bcd7b6e5c44b5',
    'f20c4f99ec6b2361dfea179085f974b7c0ea2eac',
    'edbe202430b4232cd4c49c5e3728d214f0820b07',
    '01d419856ec34dfb4d6ad291c8882dbc5d7aa67f',
    '0c18cca72fdcdac1ca9908f3b77394f2d7177c62',
    '0b717dbc23217861094403bd0d29c20d08ca4e2e',
    'd1ef8a39f8e51c0bc53666b2eacb09e37447d722',
    '635d0c64ed1022f2ad0df6ce4316b3325ba34e7e',
    '49860d2b5153e6279359a7bc939666a216916aef',
    'a83ecf87cebfabf171644a777eec9df0002b400d',
    '49418a6fdc5cf8088b27f03eabd72e73af66c2fe',
    '9153d990cc4868b043839c9288f9c14f4ef56579',
    'b38fec328663985b84575b55d61cb08c5c904332',
    '1782c07f84f89d880aa7639234373b7d5db6f225',
    '600e58ab6a2d083fbb72faaf840f9a3d32cbd976',
    '78c476695b51adba2a429bcdaad1e8462fb63ecc',
    'e9d077f76a81cac14e33350b6c82d2c8d582cb66',
    'e1b3b728279c123a30ac6ce01f2177bb688e5f4d',
    '982ec3a9725a353a7140da1e1c8948528c978d6e',
    'fea47882d9e42d8743e26b331e1b099eb1ec18bf',
    '6d89e7d45497f7c485250cc57811d31cc8cd56e1',
    '659dcc94dbef2d72ad33e375680aad1db17186ba',
    '473eca1e0359b33561aef7531243c9dc78895991',
    'c4612411aa52b1e4f570326342305e8452f4096e',
    '25221fec504d627563d0a3a29d1b8dc0cbdf080f',
    'db0ade092c6d1b91a3b24a41c5075acbea7eb93c',
    '182d21a443d1ee9abe0ae5043bfc22d1c87e9c1d',
    'a531bdfd6b57fc6ccd0288ec58f2847142db4e78',
    '08551812640401294e09668d7d0e70f6f52bc3ea',
    '0bbaf0d7ec7cb127a6aab2251c7729a70b2f4d4b',
    '77569b9fdd139e4f13fece40d4d0cf8a87a6ce1e',
    'dab7a4d5637924fb013f96e0e300b31bbb11ae06',
)
HOSTED = PureWindowsPath('D:/a/immich-folder-watch/immich-folder-watch')
TARGET = 'x86_64-pc-windows-msvc'
ROOTS = {
    'worker': {'hyper-util': 'artifacts/rust/realtime-sources/hyper-util',
               'immich-folder-watch': 'rust/apps/immich-folder-watch', 'ifw-yaml-assessment': 'tools/rust-qa/yaml',
               **{name:'rust/crates/'+name for name in ('desktop-lifecycle', 'desktop-platform-log',
                   'ifw-http', 'ifw-immich', 'ifw-legacy', 'ifw-persistence', 'safe-fs')}},
    'desktop': {'immich-folder-watch-desktop': 'rust/desktop', 'safe-fs': 'rust/crates/safe-fs',
                'desktop-lifecycle':'rust/crates/desktop-lifecycle', 'desktop-tray':'rust/desktop-tray',
                **{name:'tools/rust-qa/gui/artifacts/text/'+name for name in ('egui', 'epaint', 'unicode-bidi')}},
}


def volume_info():
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    label, fs, device = (ctypes.create_unicode_buffer(260) for _ in range(3))
    serial = wintypes.DWORD()
    if not kernel.GetVolumeInformationW('D:\\', label, len(label), ctypes.byref(serial),
                                        None, None, fs, len(fs)):
        raise ctypes.WinError(ctypes.get_last_error())
    if not kernel.QueryDosDeviceW('D:', device, len(device)):
        raise ctypes.WinError(ctypes.get_last_error())
    if (fs.value != 'NTFS' or label.value != 'IFWCHECKOUT'
            or not re.fullmatch(r'\\Device\\HarddiskVolume[0-9]+', device.value)):
        raise ValueError('The D: checkout requires the dedicated local NTFS partition')
    return dict(label=label.value, filesystem=fs.value, device=device.value, serial=serial.value)


def paths_from_metadata(metadata, role):
    expected = ROOTS[role]
    result = {}
    for package in metadata['packages']:
        if package['source'] is not None:
            continue
        name = package['name']
        manifest = PureWindowsPath(package['manifest_path'])
        ident = package['id']
        url = urlsplit(ident.removeprefix('path+'))
        if (not ident.startswith('path+file:///') or url.netloc or not url.path.startswith('/D:/')
                or PureWindowsPath(unquote(url.path[1:])) != manifest.parent
                or not manifest.is_relative_to(HOSTED) or name in result):
            raise ValueError(f'Cargo resolved an unexpected local package identity: {role}/{name}')
        result[name] = dict(id=ident, manifest=str(manifest))
    if set(expected) != set(result):
        raise ValueError(f'The local Cargo package set differs from the original projection: {role}')
    for name, path in expected.items():
        if name not in result or PureWindowsPath(result[name]['manifest']) != HOSTED / path / 'Cargo.toml':
            raise ValueError(f'Missing original local Cargo dependency: {role}/{name}')
    return result


def observe(project, work, worker, gui, revision):
    if project.resolve(strict=True) != Path(HOSTED):
        raise ValueError('The native checkout path differs from the original hosted jobs')
    for part in (project, *project.parents):
        if part.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError('A reparse point aliases the hosted checkout')
    volume = volume_info()
    top = Path(subprocess.check_output(['git', 'rev-parse', '--show-toplevel'], cwd=project, text=True).strip())
    head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=project, text=True).strip()
    if top != project or head != revision or revision not in CANDIDATES:
        raise ValueError('Unexpected physical Git checkout or revision')
    subprocess.run(['git', 'diff', '--quiet', 'HEAD', '--'], cwd=project, check=True)
    packages = {}
    for role, location, env in [('worker', 'rust', worker), ('desktop', 'rust/desktop', gui)]:
        # Match the working directory of each archived compiler. Starting the GUI
        # under rust/ would import the worker's separate .cargo/config.toml.
        cwd = project/'rust' if role == 'worker' else project
        raw = subprocess.check_output(['cargo', 'metadata', '--format-version', '1', '--frozen',
                                       '--filter-platform', TARGET, '--manifest-path', project/location/'Cargo.toml'],
                                      cwd=cwd, env=env)
        packages[role] = paths_from_metadata(json.loads(raw), role)
    mounted = json.loads(Path('C:/q/checkout-volume.json').read_bytes())
    proof = dict(revision=head, checkout=str(project), volume=volume, mount=mounted, packages=packages)
    verify(proof, revision)
    with (work/'checkout.json').open('x') as out:
        json.dump(proof, out, indent=2)


def stage(kit, work, revision):
    # Keep the kit's verified staging tree on C:. The compiler starts in another
    # process, using only the independently checked physical copy on D:.
    volume_info()
    project = Path(HOSTED)
    if project.exists() or project.parent.resolve(strict=True) != project.parent:
        raise ValueError('Expected an unused checkout on the dedicated data volume')
    replay = runpy.run_path(str(kit/'replay.py'))
    manifest = replay['check_kit'](kit)
    if manifest['revision'] != revision or revision not in CANDIDATES:
        raise ValueError('Incorrect source kit for checkout diagnosis')
    source, worker, gui, sources = replay['prepare'](kit, work, manifest)
    if source != work/'project':
        raise ValueError('Unexpected staging layout in original source kit')
    def copy_checked(origin, destination):
        shutil.copy2(origin, destination)
        with open(origin, 'rb') as before, open(destination, 'rb') as after:
            if hashlib.file_digest(before, 'sha256').digest() != hashlib.file_digest(after, 'sha256').digest():
                raise ValueError(f'The copied checkout file differs: {destination}')
        return destination
    shutil.copytree(source, project, copy_function=copy_checked)
    if project.resolve(strict=True) != project:
        raise ValueError('The checkout was not physically copied to D:')
    # Only the original helper's selected Cargo locations cross this process
    # boundary. Never persist the complete process environment.
    keys = ('CARGO_HOME', 'CARGO_TARGET_DIR', 'CARGO_NET_OFFLINE', 'PYTHONDONTWRITEBYTECODE')
    row = dict(worker={k:worker[k] for k in keys}, desktop={k:gui[k] for k in keys}, sources=sources)
    with (work/'prepared-checkout.json').open('x') as out:
        json.dump(row, out)


def prepare(kit, work, revision):
    subprocess.run([sys.executable, '-B', Path(__file__).resolve(), kit, work, revision], check=True)
    row = json.loads((work/'prepared-checkout.json').read_bytes())
    project = Path(HOSTED).resolve(strict=True)
    sys.path.insert(0, str(project/'tools/rust-qa'))
    return project, {**os.environ, **row['worker']}, {**os.environ, **row['desktop']}, row['sources']


def verify(proof, revision=PREVIOUS):
    mount = proof['mount']
    volume = proof['volume']
    if (revision not in (PREVIOUS, REVISION, *CANDIDATES) or proof['revision'] != revision or proof['checkout'] != str(HOSTED)
            or volume['filesystem'] != 'NTFS' or volume['label'] != 'IFWCHECKOUT'
            or not re.fullmatch(r'\\Device\\HarddiskVolume[0-9]+', volume['device'])
            or type(volume['serial']) is not int or mount['disk'] != 0
            or mount['osPartition'] != 3 or mount['checkoutPartition'] != 4
            or mount['letter'] != 'D' or mount['fileSystem'] != volume['filesystem']
            or mount['volumeLabel'] != volume['label'] or mount['differentPhysicalVolumes'] is not True
            or set(proof['packages']) != set(ROOTS)):
        raise ValueError('Insufficient physical checkout evidence')
    for role in ROOTS:
        rows = [{'name':name, 'id':p['id'], 'manifest_path':p['manifest'], 'source':None}
                for name,p in proof['packages'][role].items()]
        paths_from_metadata({'packages':rows}, role)


if __name__ == '__main__':
    stage(Path(sys.argv[1]).resolve(strict=True), Path(sys.argv[2]).resolve(strict=True), sys.argv[3])
