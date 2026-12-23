"""Start one private bind-mount probe or an isolated GNOME comparison."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from volume import Drive, digest, identity, lock_errno, require_absent, require_private

HERE = Path(__file__).resolve().parent
LOCAL_REVISION = '20c5c34db724969e0a8f744ecb28a091fcebbca8'
RECOVERY_REVISION = '107e3955b6c62560ca9f5c94031367e427d46303'
MAPPING_REVISION = '38ed921dfec50b5d487bc96c90ce2124aba99f7a'
BUSY_REVISION = '0e2739813656741a71b6a1222638ae322f29e89a'
INCOMPLETE_REVISION = '98cc6afe2fbe5bb306585a733a246aff424912af'
BATCH_REVISION = '44fb4fa42b348de1486359c37bc80fbe2d0d8920'
PROFILE_REVISION = 'd20952e97b6760df008c3c2ed99d5b7e6c6dc17d'
PRIVATE_REVISIONS = (LOCAL_REVISION, RECOVERY_REVISION, MAPPING_REVISION, BUSY_REVISION,
                     INCOMPLETE_REVISION, BATCH_REVISION, PROFILE_REVISION)
PACKAGES = {
    PROFILE_REVISION: {
        'immich-folder-watch': 'bfec8351732aa5f2dd48eda2f9cd457a6eebdecd8a0a49aa6210149d3f5778e4',
        'immich-folder-watch-worker': 'd0f1604ec388baf59e4c98d149625acf370352b487bddf705bb3b549bcb711df',
    },
    BATCH_REVISION: {
        'immich-folder-watch': 'eea3f8e574208be21cd6c4eec733096f32c0d5083909f869e9a420cb072c1c40',
        'immich-folder-watch-worker': 'ad55c527660a2306d919dfcdce3ada7dd525558ffbbd62e627cebbb778d595c2',
    },
    INCOMPLETE_REVISION: {
        'immich-folder-watch': '1c19375f25a5475b59a85b15549d6a9a6739bbdf4833e04e359fdc6d0b90169c',
        'immich-folder-watch-worker': 'e067d84ad42722f106a70463c87aee8588af07abc7cabca02608d0c4cfa1b83b',
    },
    BUSY_REVISION: {
        'immich-folder-watch': 'c9758a90fba83981199d65319480bf125cd3b219ce06cd9ae36bcb2ddf7d71fe',
        'immich-folder-watch-worker': '343c63120e9391c1ca39abb026f951385b04454c6ac6ed439b8ebea3f475d915',
    },
    MAPPING_REVISION: {
        'immich-folder-watch': '25c8548cf828640280c0e6c7d543dae65453efecfae26c1a365e266f55da082b',
        'immich-folder-watch-worker': 'a141e96a2762b8364ea7f3a014ad58e336f6936ed0d0b6722c91b00b42e34c47',
    },
    RECOVERY_REVISION: {
        'immich-folder-watch': '2672995ef838cb42f0ce32777e18de7e7a4a280e79d1da95542cdaf3721418b9',
        'immich-folder-watch-worker': 'ba784c0a45bece78956add0ebbd666cfe0695ca9b19b00be5760401a9d1fc4c7',
    },
    LOCAL_REVISION: {
        'immich-folder-watch': '246a7f2f75f144dc6b99f56bc762c714e19fdc00cf3f96f3f91f1ee1c58d9bc9',
        'immich-folder-watch-worker': '1f208db8a1aeeaa679e475846ca97c804740abd38b1dc2e982e9a929f34080c0',
    },
    'e2845a6cfe4b4f342c2170cfa41317ab2933a243': {
        'immich-folder-watch': '269e3df86cfe7b3376d09b3cdfa730ee11d58b339a37037425feeb46797bd53e',
        'immich-folder-watch-worker': '9b1cef208f68fe0c070483793d03996ea7703dbfba73fc5cb6046068293f679f',
    },
    '6860e9607a6d1a4e52ca5ead4f8699ad35b927c0': {
        'immich-folder-watch': 'b30291e5ad95c4a737f99881969ac6a25855dc0df10133d18db0cf818903a483',
        'immich-folder-watch-worker': 'e1fe35934accc14da9a20f5f8284e953fbb47939fc8f4dcb767ea7dc6933d2d2',
    },
    '35097ab0763ca096a4f72f31693caed26507bf6c': {
        'immich-folder-watch': '48a565eb26bcd117da42f923893bb0b9c4ba551aeab95bda5526718a6be2a5d7',
        'immich-folder-watch-worker': '09c7ad5313845671d0adf899dd82d874fa9e4d9f4b1cb79b5cd7f28f484d9007',
    },
    'c77a5a00379ad3899d7860458a85ad81f07f77d2': {
        'immich-folder-watch': '3d1b5d4a2da6cfff0e69db0785aba5dfa95461a942ca299dbe2dd90367d214d7',
        'immich-folder-watch-worker': 'e0db9126197c80eab6e2ab64784827a6b18e3503c62d3d7d9e653cfe3194b5d2',
    },
    'af03720db80a6bea63d3183c8def3a8851b4f468': {
        'immich-folder-watch': 'cf9da884c1a67f8995765d75cf5617bdb6a193c456351ac3f2f44ed773644a84',
        'immich-folder-watch-worker': 'dacdd617adbb78b939f6d0eaca11e28cd3499a864ee5f24fd5d24fc4aa95e955',
    },
    '07e3a7efc245916cccf2236985b6cb91d56fd93c': {
        'immich-folder-watch': '71e7f256f51fc938a9948662d924df7b8d70dffc1434909d2368adda9941a4a4',
        'immich-folder-watch-worker': 'eeb322300b685aff6f16ce06bb6df38fe0f451fc6093be9b0ed6659e1fed7dfb',
    },
}
PROVIDER = {
    'documents': 'd58417869c6961c5ea318744b563ec728fa6101af9e228a83dd332ac371f90b6',
    'stock-38': 'dd0b626dd10ac8673482fb00f7dcd733dad723aba0781dd8bd4966eaa1b753b1',
}


def expected_provider(revision, mode):
    if revision in PRIVATE_REVISIONS and mode == 'stock-38':
        # Fedora 45 xdg-desktop-portal-1.22.2-1.fc45.x86_64.
        return '600a70bdcc94b678053664807fb7b82850b0f2a7d1e2487a3283b296a03f8e2f'
    return PROVIDER.get(mode)


def package(exe):
    revision = exe.with_name('REVISION.txt').read_text().strip()
    images = PACKAGES.get(revision)
    if exe.name != 'immich-folder-watch' or not images or any(
            digest(exe.with_name(name)) != expected for name, expected in images.items()):
        raise ValueError('Expected a reviewed Linux x64 package with both matching programs')
    return revision, images


def probe(work):
    drive = Drive(work)
    photo = drive.camera/'old.jpg'
    photo.write_bytes(b'isolated bind mount check')
    source = drive.slot/'Camera'
    with drive.mounted() as first:
        old = source/photo.name
        assert not lock_errno(old) and old.samefile(photo)
        with old.open('rb') as held:
            drive.detach()
            require_absent(source)
            assert held.read() == photo.read_bytes()
            second = drive.attach()
            assert first != second and old.samefile(photo)
            assert os.path.samestat(old.stat(), os.fstat(held.fileno()))
    return dict(probeOnly=True, mountIds=[first, second], restored=identity(photo),
                sha256=digest(photo), detached=True)


def inside(args):
    require_private()
    work = Path(os.environ['HOME']).parent
    if args.mode == 'probe':
        result = probe(work)
    else:
        assert os.readlink('/proc/self/ns/net') != os.environ['IFW_BEFORE_NET']
        assert os.environ.get('DBUS_SESSION_BUS_ADDRESS') and os.environ['XDG_RUNTIME_DIR'] == str(work/'xdg_runtime_dir')
        sys.path.insert(0, str(HERE.parents[1]))
        import gnome_desktop
        import gnome_upload_queue_order
        from unittest.mock import patch
        from observer import observe
        revision, images = package(args.exe)
        result = dict(revision=revision, executables=images, mode=args.mode)
        def trial(*parameters):
            observe(*parameters, evidence=result, expected_provider=expected_provider(revision, args.mode))
        # Reuse the deferred-launch observer slot so no default watcher starts.
        with patch.object(gnome_upload_queue_order, 'verify', trial):
            gnome_desktop.private_trial(args.exe, args.output, work, False, False, False, None, False,
                                        queue_order=args.mode)
        assert result['finished']
    (args.output/'result.json').write_text(json.dumps(result, indent=2) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=['probe', 'native', *PROVIDER], required=True)
    parser.add_argument('--exe', type=Path)
    parser.add_argument('--patched-documents', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--inside', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if not __debug__ or not os.getuid():
        parser.error('Use an unprivileged account and keep Python assertions enabled')
    if (args.mode != 'probe') != bool(args.exe) or (args.mode == 'documents') != bool(args.patched_documents):
        parser.error('Supply --exe for desktop trials and --patched-documents only for documents')
    if args.inside:
        inside(args)
        return
    if args.exe:
        args.exe = args.exe.resolve(strict=True)
        package(args.exe)
    if args.patched_documents:
        provider = args.patched_documents.resolve(strict=True)
        assert digest(provider) == PROVIDER['documents']
    args.output = args.output.resolve()
    args.output.mkdir(mode=0o700, parents=True)
    os.umask(0o077)
    with tempfile.TemporaryDirectory(dir=args.output if not args.exe else '/tmp', prefix='ifw-mount-') as name:
        work = Path(name)
        env = dict(PATH='/usr/bin:/usr/sbin:/bin', LC_ALL='C.UTF-8', PYTHONDONTWRITEBYTECODE='1',
                   GSETTINGS_BACKEND='keyfile', GIO_USE_VFS='local', XDG_CURRENT_DESKTOP='GNOME',
                   XDG_SESSION_TYPE='wayland', ATSPI_DBUS_IMPLEMENTATION='dbus-daemon', NO_PROXY='127.0.0.1')
        for key in ('HOME', 'XDG_CONFIG_HOME', 'XDG_DATA_HOME', 'XDG_CACHE_HOME', 'XDG_STATE_HOME', 'XDG_RUNTIME_DIR'):
            path = work/key.lower()
            path.mkdir(mode=0o700)
            env[key] = str(path)
        if args.patched_documents:
            launcher = work/'test-documents'
            launcher.symlink_to(provider)
            service = Path(env['XDG_DATA_HOME'])/'dbus-1/services/org.freedesktop.portal.Documents.service'
            service.parent.mkdir(parents=True)
            service.write_text(f'[D-BUS Service]\nName=org.freedesktop.portal.Documents\nExec={launcher}\n')
        for ns in ('mnt', 'user', 'net'):
            env['IFW_BEFORE_' + ns.upper()] = os.readlink('/proc/self/ns/' + ns)
        command = ['unshare', '--user', '--map-current-user', '--keep-caps', '--mount', '--propagation', 'private',
                   '--pid', '--fork', '--kill-child', '--mount-proc']
        if args.exe:
            command += ['--net', '--', 'sh', '-ec', 'ip link set lo up && exec dbus-run-session -- "$@"', 'mount-session']
        command += [sys.executable, '-B', str(HERE/'run.py'), '--inside', '--mode', args.mode,
                    '--output', str(args.output)]
        if args.exe:
            command.extend(['--exe', str(args.exe)])
        if args.patched_documents:
            command.extend(['--patched-documents', str(provider)])
        with (args.output/'session.log').open('x') as log:
            subprocess.run(command, env=env, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=220)
    print(args.output/'result.json')


if __name__ == '__main__':
    main()
