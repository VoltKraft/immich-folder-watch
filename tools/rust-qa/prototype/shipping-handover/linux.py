"""Execute the writable .NET handover inside a disposable Linux desktop and network."""
import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import platform
import runpy
import ssl
import subprocess
from zipfile import ZIP_DEFLATED, ZipFile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
QA = ROOT / 'tools/rust-qa'
HOST = runpy.run_path(str(QA / 'instance/flatpak-apphost/check.py'))

# Each direct import compares the previous helper and a different signed
# successor with the package now offered by the private test origin.
PROFILE_A75C82DC = 'aa8a8822c5d41b043d263283965e183af92b96391ab67b91382fbbfffa14c7d7'
PROFILE_D5D06CB0 = '33e9016ba963a9f051306e394189cd14f980b66ac496ca4002e7e05ba4dad769'
PROFILE_6DB0F777 = '3f228449cc03d221cfffeff60abf395dc57fa42923d0810fc8cc57002ddc4e89'
PROFILE_A9CC62D9 = 'fa95e8cb5a8493af45bf3292d0f5ff61a7d4f5b44a1432f97ff431f1c001d420'
PROFILE_170EB55A = '7ea6833a31e87174c9aaea5f767366d8cdc5c42373271a0025ad1542b4d990fe'
PROFILE_89770BE3 = 'ac8ccf2a752e779aa55ffe673819f4ec432fbf973376ae5d8670d8eae2e6bbc3'
PROFILE_586C6C36 = 'ee46eaa196816c2f83b6e885f4fa977eb2f5fb8724f0e976ce4f07edb227da8f'
PROFILE_BC7B7918 = 'e7898ae7d0f69f21fd3a1251bfa9a5f02e5a306f3ec9714ba86778e1c716f106'
PROFILE_D0E8D92E = '9a985807fcd626d972c688535b8723ca984dcbca1eb491076e41d104b6d313cf'
PROFILE_BCB582C1 = '4faffd4eb8c92d4def38bd8705bfcbdf3f83b134f7e880df5cc5095afb60dbeb'
PROFILE_6DB1B8EC = 'e39ff2ddedce3e6ba6d02ca5f2b001bc2ac415c9e6baa0b726b39c7e08c41a95'
PROFILE_E2845A6C = '36d76b91576309fd4e709c0d754842abf15066a47c7577555ac3d181da532525'
PROFILE_6860E960 = '3acf0ed84af66de63734c80fca007be3fd62a200550e62caab6dd791140ee67b'
PROFILE_35097AB0 = 'c0b60abe71e410e2433f87d92bdb0c9f811e955f10a5de2367b7e50222f9ccaa'
PROFILE_C77A5A00 = '8faf1dfbd9dcb11eda6fd788934e51421f541d90614862d181b9a7120d5d5297'
PROFILE_AF03720D = 'bed94374e30a3d6f2e53f377af2d7b76ea0d03339c3aa6a4b081db79ad4d9336'
PROFILE_07E3A7EF = '4f720ee5a9c50303e6d61eb1405742ecf6320ace86689e44dbd1fad234d77e40'
PROFILE_56A25007 = '6671ea4a7897c008d5042012cdb26e3a433c07161678554157064219a34c4d8a'
DIRECT_CONTROLS = {
    PROFILE_D5D06CB0: (
        '8b4edb1fa64a102c242179bb588828c5a735bcda164cef86bff701b8d88274eb',
        PROFILE_A75C82DC,
        '783fae6e1c430d9f0536a28ffdf17583663fca6d9f1fae675925b31293620880'),
    PROFILE_6DB0F777: (
        '8e894fb67d5d85e187dfd51af0589b4594932d7762ced0284046a267e90daa71',
        PROFILE_D5D06CB0,
        '6af766e9060aa30c8767ed583f520e06045991c8d38d1d1bb271c97e83de1ba6'),
    PROFILE_A9CC62D9: (
        'a2a28eccf1ddb3ddd970a374084a45fbe05e3e10f728f7ce0555ff53112a923a',
        PROFILE_6DB0F777,
        'f3886cacf470ff6e66535539f5e40189b0795bac652e978585aaf03843e4c1e7'),
    PROFILE_170EB55A: (
        '154ece3463ab43ab9358edc3da8b5c1996f4bf91325890d52873a0b935bd8c5e',
        PROFILE_A9CC62D9,
        '6aeaaad66d2c909b8486b4532a2d5bde965db84338307863d32f41a966f4b55d'),
}


def check_profile_successor(receipt, later, successor):
    known_pair = receipt['commit'] == PROFILE_A75C82DC or (receipt['commit'], later['commit']) in {
        (PROFILE_D5D06CB0, PROFILE_6DB0F777),
        (PROFILE_6DB0F777, PROFILE_A9CC62D9),
        (PROFILE_A9CC62D9, PROFILE_170EB55A),
        (PROFILE_89770BE3, PROFILE_586C6C36),
        (PROFILE_586C6C36, PROFILE_BC7B7918),
        (PROFILE_BC7B7918, PROFILE_D0E8D92E),
        (PROFILE_D0E8D92E, PROFILE_BCB582C1),
        (PROFILE_BCB582C1, PROFILE_6DB1B8EC),
        (PROFILE_6DB1B8EC, PROFILE_56A25007),
        (PROFILE_56A25007, PROFILE_07E3A7EF),
        (PROFILE_07E3A7EF, PROFILE_AF03720D),
        (PROFILE_AF03720D, PROFILE_C77A5A00),
        (PROFILE_C77A5A00, PROFILE_35097AB0),
        (PROFILE_35097AB0, PROFILE_6860E960),
        (PROFILE_6860E960, PROFILE_E2845A6C),
    }
    if (not known_pair
            or later['ref'] != receipt['ref'] or later['commit'] == receipt['commit']
            or later['bundleSha256'] != HOST['sha'](successor)):
        raise ValueError('The second update requires a known installed-copy package and a distinct same-ID successor')


def run(args):
    if platform.machine() != 'x86_64':
        raise RuntimeError('The local prototype requires a native x64 host')
    release = json.loads((HOST['LAUNCH'].parent / 'release.json').read_bytes())['assets']['linux-x64']
    bundle = ROOT / 'artifacts/rust/legacy-installer-inputs/v3.0.4' / release['name']
    signature = ROOT / 'artifacts/rust/shipping-flatpak-launch/signature/3.0.4.commitmeta'
    key = ROOT / 'packaging/flatpak/repository-signing-key.asc'
    sha = HOST['sha']
    if sha(bundle) != release['sha256'] or sha(signature) != HOST['SIGNATURES']['x86_64']:
        raise ValueError('The release or detached signature differs from its pin')
    runtime, platform_pin = HOST['deployment'](args.hosted_runtime, local_refresh=args.local_runtime_update)
    gl, gl_pin = HOST['graphics_deployment'](args.hosted_runtime, local_refresh=args.local_runtime_update)
    area = args.output.resolve()
    area.mkdir(mode=0o700, parents=True)
    worker = args.worker.resolve(strict=True)
    reader_mounts = []
    reader_pins = {}
    deployment_test = (args.deployment_switch or args.same_profile or args.installed_flatpak
                       or args.retired_yaml_control or args.legacy_reentry)
    if not deployment_test and not args.album_poll and not args.realtime_history and not args.import_profile:
        dotnet, reader = (p.resolve(strict=True) for p in (args.dotnet, args.reader))
        reader_pins = dict(readerSha256=sha(reader), dotnetSha256=sha(dotnet))
        reader_mounts = [(reader.parent, '/reader'), (dotnet, '/runtime/dotnet'),
                         (dotnet.parent / 'host', '/runtime/host'), (dotnet.parent / 'shared', '/runtime/shared')]
    test_sources = [HERE / name for name in ('handover.py', 'linux.py', 'linux_desktop.py')]
    if args.checkpoint_uid:
        test_sources += [HERE / 'uid_checkpoint.py', HERE.parent / 'checkpoint_container.py',
                         HERE.parent / 'native_watch_container.py']
    if deployment_test:
        test_sources += [HERE / 'deployment_switch.py', HERE / 'deployment_lock.py', HERE.parent / 'worker_flow.py']
    if args.same_profile:
        test_sources.append(HERE / 'same_profile.py')
    if args.installed_flatpak:
        candidate = args.installed_flatpak.resolve(strict=True)
        receipt = json.loads(candidate.with_name('build.json').read_bytes())
        if (receipt['ref'] != 'app/io.github.voltkraft.immich-folder-watch/x86_64/master'
                or sha(candidate) != receipt['bundleSha256']
                or sha(worker) != receipt['files']['bin/immich-folder-watch-worker']):
            raise ValueError('The installed Rust bundle and worker must match their build receipt')
        reader_pins['installedFlatpak'] = receipt
        reader_mounts.append((candidate, '/candidate.flatpak'))
        test_sources.extend([HERE / 'same_profile.py', HERE / 'installed_flatpak.py'])
        if args.guarded_flatpak_updater:
            updater = args.guarded_flatpak_updater.resolve(strict=True)
            reader_pins['guardedFlatpakUpdater'] = sha(updater)
            reader_mounts.append((updater, '/upgrade'))
            test_sources.append(HERE / 'guarded_flatpak.py')
            if args.signed_origin_update:
                reader_pins['signedOriginUpdate'] = True
                test_sources.append(HERE / 'signed_origin.py')
            if args.signed_origin_summary:
                summary = args.signed_origin_summary.resolve(strict=True)
                signature_file = summary.with_name(summary.name + '.sig')
                reader_pins['signedOriginSummary'] = {'summary': sha(summary), 'signature': sha(signature_file)}
                reader_mounts += [(summary, '/shipping-summary'), (signature_file, '/shipping-summary.sig')]
        if args.portable_after_update or args.guarded_flatpak_updater:
            desktop = worker.with_name('immich-folder-watch')
            if sha(desktop) != receipt['files']['bin/immich-folder-watch']:
                raise ValueError('The portable editor must match the installed Rust bundle')
            reader_pins['portableAfterUpdate'] = args.portable_after_update
            reader_mounts += [(desktop, '/portable/immich-folder-watch'), (worker, '/portable/immich-folder-watch-worker'),
                              (QA / 'gui', '/gui-qa')]
            test_sources += [HERE / name for name in ('import_profile.py', 'import_flush.py', 'import_desktop.py',
                                                     'guided_import.py', 'import_pointer.py', 'flatpak_import_advice.py')]
            # The installed dialog uses gnome_trial.control, which imports role_matches lazily.
            test_sources += [HERE.parent / 'flatpak/gnome_trial.py', HERE.parent / 'gnome_desktop.py']
            test_sources += [QA / 'gui/desktop_input.py', QA / 'gui/native.py']
    if args.retired_yaml_control:
        reader_pins['retiredYamlControl'] = True
        test_sources += [HERE / name for name in ('retired_yaml.py', 'same_profile.py')]
    if args.legacy_reentry:
        reader_pins['legacyReentry'] = args.legacy_reentry
        test_sources += [HERE / name for name in ('legacy_reentry.py', 'retired_yaml.py', 'same_profile.py')]
    if args.installed_profile_copy:
        reader_pins['installedProfileCopy'] = True
        test_sources += [HERE / name for name in ('retired_yaml.py', 'installed_handover.py',
                                                 'installed_handover_ui.py', 'signed_restart.py')]
    if args.check_registered_login:
        reader_pins['checkRegisteredLogin'] = True
        test_sources.extend([HERE / 'installed_login.py', HERE.parent / 'flatpak/login_profiles.py'])
    if args.direct_profile_controls:
        old_host, older_bundle = [p.resolve(strict=True) for p in args.direct_profile_controls]
        old_package = json.loads(older_bundle.with_name('build.json').read_bytes())
        controls = (sha(old_host), old_package['commit'], sha(older_bundle))
        if (old_package['bundleSha256'] != controls[2]
                or DIRECT_CONTROLS.get(receipt['commit']) != controls):
            raise ValueError('The older helper and alternate bundle do not match this direct handover trial.')
        reader_pins['directProfileControls'] = dict(hostSha256=sha(old_host), alternate=old_package)
        reader_mounts += [(old_host, '/direct-control-host'), (older_bundle, '/direct-alternate.flatpak')]
        test_sources += [HERE / 'initial_profile.py', HERE / 'installed_profile_successor.py']
    if args.installed_profile_successor:
        successor = args.installed_profile_successor.resolve(strict=True)
        helper = args.profile_successor_updater.resolve(strict=True)
        later = json.loads(successor.with_name('build.json').read_bytes())
        check_profile_successor(receipt, later, successor)
        reader_pins.update(profileSuccessor=later, profileSuccessorUpdater=sha(helper))
        reader_mounts += [(successor, '/profile-successor.flatpak'), (helper, '/profile-successor-upgrade')]
        test_sources.append(HERE / 'installed_profile_successor.py')
        if args.advance_during_update or args.update_confirmed_profile:
            following = (args.advance_during_update or args.update_confirmed_profile[0]).resolve(strict=True)
            release_info = json.loads(following.with_name('build.json').read_bytes())
            if (release_info['ref'] != later['ref'] or release_info['bundleSha256'] != sha(following)
                    or release_info['commit'] in (receipt['commit'], later['commit'])):
                raise ValueError('The next release must be a distinct bundle for the same signed Flatpak ref')
            reader_pins['followingFlatpak' if args.advance_during_update else 'confirmedProfileUpdate'] = release_info
            reader_mounts.append((following, '/following.flatpak'))
        if args.update_confirmed_profile:
            old_host = args.update_confirmed_profile[1].resolve(strict=True)
            digest = sha(old_host)
            if digest != 'bdc2a23004f6c2ef66a84bfa6cc4905e91cee6cf9a1f6a8f10368d087125d15e':
                raise ValueError('The confirmed-profile comparison requires the archived 13e470e9 Ubuntu host')
            reader_pins['confirmedProfileControlSha256'] = digest
            reader_mounts.append((old_host, '/confirmed-profile-control'))
        if args.unused_target_updater:
            previous = args.unused_target_updater.resolve(strict=True)
            digest = sha(previous)
            if digest != '9e7163abba028668becdc3ba6c0a8d0da81c167b0a99640a2e77b97bc313a6b0':
                raise ValueError('The unused target comparison requires the archived d26da4a7 Ubuntu host')
            reader_pins['unusedTargetUpdater'] = digest
            reader_mounts.append((previous, '/unused-target-updater'))
            test_sources.extend(HERE.parent / 'flatpak' / name for name in ('unused_successor.py', 'ordinary_profile_update.py'))
        if args.recover_ordinary_update:
            reader_pins['recoverOrdinaryUpdate'] = True
            test_sources.append(HERE.parent / 'flatpak/ordinary_profile_update.py')
        if args.interrupted_source_updater:
            previous = args.interrupted_source_updater.resolve(strict=True)
            previous_sha = sha(previous)
            if previous_sha != 'd7320e269e721041a38dddce1a9dd4faecdd8e8a813dfe344dbce7d1dcc2a7d4':
                raise ValueError('The source-receipt control requires the original 3ec1f6a7 host executable')
            reader_pins['interruptedSourceUpdater'] = previous_sha
            reader_mounts.append((previous, '/prior-profile-successor-upgrade'))
    if args.realtime_history:
        reader_pins['realtimeHistory'] = True
        test_sources += [HERE / 'realtime_history.py', HERE.parent / 'immich_server.py', HERE.parent / 'gnome_named_mirror.py']
    if args.album_poll:
        test_sources.append(HERE / 'album_poll.py')
    if args.import_profile:
        desktop = args.import_profile.resolve(strict=True)
        reader_pins['desktopSha256'] = sha(desktop)
        if args.legacy_stage_worker:
            previous = args.legacy_stage_worker.resolve(strict=True)
            digest = sha(previous)
            if digest != '1010aaa37d4209160dac11985dda4f0fc0751837fd273701e7045abebea85586':
                raise ValueError('The legacy staging control requires the original 52b44ec Linux x64 package worker')
            reader_pins['legacyStageWorkerSha256'] = digest
            reader_mounts.append((previous, '/legacy-stage-worker'))
        reader_mounts += [(desktop, '/portable/immich-folder-watch'), (worker, '/portable/immich-folder-watch-worker'),
                          (QA / 'gui', '/gui-qa')]
        fault_source = HERE / 'import_flush.c'
        fault_library = area / 'import-flush.so'
        subprocess.run(['cc', '-shared', '-fPIC', '-Wall', '-Wextra', '-Werror', '-o',
                        fault_library, fault_source], check=True)
        reader_pins['flushObserverSha256'] = sha(fault_library)
        reader_mounts.append((fault_library, '/import-flush.so'))
        test_sources += [HERE / name for name in ('import_flush.c', 'import_flush.py', 'import_profile.py',
                                                 'import_desktop.py', 'guided_import.py', 'import_pointer.py',
                                                 'same_profile.py', 'deployment_switch.py')]
        if args.repeat_import:
            test_sources += [HERE / 'repeat_import.py', HERE / 'retired_login.py', HERE / 'successor_reservation.py']
        if args.desktop_export:
            test_sources.append(HERE / 'desktop_export.py')
        test_sources += [HERE.parent / 'worker_flow.py', QA / 'gui/desktop_input.py', QA / 'gui/native.py']
    test_sources += [HERE.parent / name for name in ('checkpoint.py', 'checkpoint_dates.py', 'checkpoint_deletion.py', 'sync_flow.py')]
    test_sources += [QA / 'instance/flatpak-apphost' / name for name in ('check.py', 'observe_apphost.py')]
    test_sources += [HOST['LAUNCH'] / name for name in ('run.py', 'observe.py', 'graphics.py')]
    test_sources += [QA / 'portal-dialog' / name for name in ('flatpak_fixture.py', 'runtime_pin.py')]
    test_sources += [QA / 'performance' / name for name in ('linux.py', 'observations.py', 'session.py', 'x11.py', 'worker/second_launch.py')]
    test_sources += [key, HOST['LAUNCH'].parent / 'release.json']
    with ZipFile(area / 'source.zip', 'x', compression=ZIP_DEFLATED) as archive:
        for path in sorted(test_sources):
            archive.write(path, path.relative_to(ROOT))
    public_roots = next(Path(path).resolve(strict=True) for path in
                        (ssl.get_default_verify_paths().cafile, '/etc/ssl/cert.pem', '/etc/ssl/certs/ca-certificates.crt')
                        if path and Path(path).is_file())
    inputs = dict(architecture='x86_64', ostree=HOST['COMMITS']['x86_64'], platform=platform_pin,
                  localRuntimeUpdate=args.local_runtime_update,
                  bundle=release, signature=sha(signature), key=sha(key), glRef=gl_pin['ref'],
                  glCommit=gl_pin['commit'], glMetadata=gl_pin['metadata_sha256'],
                  workerSha256=sha(worker), **reader_pins,
                  outerNamespaces=HOST['namespaces'](), sourceArchiveSha256=sha(area / 'source.zip'),
                  publicRootsSha256=sha(public_roots), deploymentSwitch=args.deployment_switch,
                  sameProfile=args.same_profile, albumPoll=args.album_poll, importProfile=bool(args.import_profile),
                  importFileLogs=args.import_file_logs, ordinaryLaunch=args.ordinary_launch,
                  guidedImport=args.guided_import, repeatImport=args.repeat_import, desktopExport=args.desktop_export)
    if args.checkpoint_uid:
        from uid_checkpoint import prepare
        inputs['checkpointUid'] = prepare(area, worker, dotnet, reader, args.checkpoint_uid)
    HOST['save'](area / 'inputs.json', inputs)
    cmd = HOST['namespace'](area, HOST['LAUNCH'], None)
    (area / 'etc/passwd').write_text('root:x:0:0:Synthetic user:/tmp/home:/bin/false\n')
    (area / 'etc/group').write_text('root:x:0:\n')
    private = Path('/tmp/private-flatpak-system')
    mounts = [(runtime, private / platform_pin['ref'] / platform_pin['commit']),
              (gl, private / gl_pin['ref'] / gl_pin['commit']), (bundle, '/original.flatpak'),
              (public_roots, '/trust.pem'), (signature, '/original.commitmeta'), (key, '/public-key.asc'),
              (QA / 'portal-dialog', '/portal-fixture'), (QA / 'instance/flatpak-apphost', '/apphost-fixture'),
              (HERE.parent, '/prototype'), (worker, '/worker'), *reader_mounts]
    cmd[cmd.index('--chdir'):] = [
        '--uid', '0', '--gid', '0', '--cap-add', 'CAP_SYS_ADMIN', '--cap-add', 'CAP_SETFCAP',
        '--cap-add', 'CAP_NET_ADMIN', '--dev-bind', '/dev/fuse', '/dev/fuse', '--tmpfs', '/sys',
        '--dir', '/var/tmp', '--dir', '/tmp/empty-certs', '--setenv', 'SSL_CERT_DIR', '/tmp/empty-certs', '--setenv', 'SSL_CERT_FILE', '/trust.pem', *(a for d in HOST['SYS_DIRS'] for a in ('--dir', d)),
        *(a for src, dst in mounts for a in ('--ro-bind', str(src), str(dst))),
        '--setenv', 'FLATPAK_SYSTEM_DIR', str(private), '--setenv', 'FLATPAK_USER_DIR', '/tmp/home/.local/share/flatpak',
        '--dir', '/run/user/0', '--setenv', 'XDG_RUNTIME_DIR', '/run/user/0', '--chdir', '/qa',
        '--', '/usr/bin/python3', '-B', '/prototype/shipping-handover/linux_desktop.py']
    with ExitStack() as stack, (area / 'namespace.log').open('xb') as log:
        if args.realtime_history:
            from realtime_history import server_bridge
            endpoint = stack.enter_context(server_bridge())
            split = cmd.index('--chdir')
            cmd[split:split] = ['--ro-bind', str(endpoint), '/immich.sock']
        timeout = 640 if args.installed_profile_successor else 480 if args.installed_profile_copy else 360 if args.legacy_stage_worker or args.repeat_import or args.desktop_export else 250
        subprocess.run(cmd, check=True, timeout=timeout, stdout=log, stderr=subprocess.STDOUT)
    with ZipFile(area / 'source.zip') as archive:
        assert all(hashlib.sha256(archive.read(str(p.relative_to(ROOT)))).hexdigest() == sha(p) for p in test_sources)
    result = json.loads((area / 'result.json').read_bytes())
    sessions = 6 if args.installed_profile_copy else 1 if args.deployment_switch or args.album_poll else 2
    if args.legacy_reentry:
        sessions = 3
        from legacy_reentry import verify
        verify(result['legacyReentry'], args.legacy_reentry)
    assert result['completed'] and len(result['desktopSessions']) == sessions
    if args.repeat_import == 'updated' and args.ordinary_launch:
        from repeat_import import verify_login
        verify_login(result['importProfile'])
    print(f'{area}: {sha(area / "result.json")}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--hosted-runtime', type=Path,
                        help='Use the verified private Platform and GL deployments on the disposable Linux runner')
    parser.add_argument('--local-runtime-update', action='store_true',
                        help='Use the pinned December 2 x64 Platform and matching system GL extension')
    parser.add_argument('--direct-profile-controls', nargs=2, type=Path, metavar=('OLD_HOST', 'ALTERNATE_BUNDLE'),
                        help='Interrupt the first direct update, move the signed ref and recover the original target')
    parser.add_argument('--check-registered-login', action='store_true',
                        help='Launch the imported profile through the updated GNOME login entry')
    parser.add_argument('--installed-profile-successor', type=Path,
                        help='Also update the imported Rust profile through this later same-ID Flatpak bundle')
    parser.add_argument('--profile-successor-updater', type=Path,
                        help='Verified host executable for the update from the first installed Rust version')
    parser.add_argument('--advance-during-update', type=Path, metavar='FOLLOWING_BUNDLE',
                        help='Publish another signed release before resuming the interrupted installed update')
    parser.add_argument('--update-confirmed-profile', nargs=2, type=Path, metavar=('FINAL_BUNDLE', 'OLD_HOST'),
                        help='Update again after the intermediate desktop has transferred a photo and reopened it')
    parser.add_argument('--unused-target-updater', type=Path, metavar='OLD_HOST',
                        help='Interrupt the previous host before writer revocation, then update via an intermediate release')
    parser.add_argument('--recover-ordinary-update', action='store_true',
                        help='Recover after the regular Flatpak updater already installed the successor')
    parser.add_argument('--interrupted-source-updater', type=Path, metavar='OLD_HOST',
                        help='interrupt the original host after its source receipt and recover after a signed rollback')
    operation = parser.add_mutually_exclusive_group()
    operation.add_argument('--checkpoint-uid', type=Path, metavar='ICU_SONAME',
                           help='Generate the writable return on a separate inotify quota before starting Flatpak')
    operation.add_argument('--legacy-reentry', choices=('model', 'worker'),
                           help='Reopen signed 3.0.4 before and after releasing a portable import lock')
    operation.add_argument('--retired-yaml-control', action='store_true',
                           help='Open the signed shipping desktop with its YAML preserved under the retirement name')
    parser.add_argument('--installed-profile-copy', action='store_true',
                        help='Use host-approved parking and the installed Rust GNOME desktop for the .NET handover')
    operation.add_argument('--deployment-switch', action='store_true', help='observe competing deployment locks during a private same-ID Flatpak update')
    operation.add_argument('--same-profile', action='store_true', help='resume and return an original shipping database across a private Flatpak update')
    operation.add_argument('--installed-flatpak', type=Path, help='check the actual packaged successor and returned signed desktop on a private same-ID update')
    operation.add_argument('--realtime-history', action='store_true',
                           help='compare .NET realtime file logs and downloads against isolated Immich 3.4.2')
    operation.add_argument('--album-poll', action='store_true', help='time a remote album download with the original shipping desktop')
    operation.add_argument('--import-profile', type=Path, metavar='DESKTOP',
                           help='import a retired 3.0.4 profile and start the supplied Rust desktop twice under GNOME')
    parser.add_argument('--import-file-logs', action='store_true',
                        help='retain the signed desktop daily file and verify Rust logs beside it after import')
    parser.add_argument('--ordinary-launch', action='store_true',
                        help='start without a profile argument after import and check activation and recovery')
    parser.add_argument('--guided-import', action='store_true',
                        help='perform the first import and resume interrupted publication through the real GNOME editor')
    parser.add_argument('--repeat-import', choices=('updated', 'blocked-control'),
                        help='upload in the returned .NET desktop and review its newer generation in the ordinary Rust editor')
    parser.add_argument('--desktop-export', action='store_true',
                        help='prepare the return copy in the GNOME editor and consume it in the signed .NET desktop')
    parser.add_argument('--portable-after-update', action='store_true',
                        help='retain the updated Flatpak data and take it through portable GNOME and back to the signed application')
    parser.add_argument('--guarded-flatpak-updater', type=Path, metavar='EXECUTABLE',
                        help='perform the installed Flatpak update through the host-side Rust command')
    parser.add_argument('--signed-origin-update', action='store_true',
                        help='Update from an isolated origin signed exclusively with its disposable test key')
    parser.add_argument('--signed-origin-summary', type=Path, metavar='SUMMARY',
                        help='install from the signed shipping summary and check the private bundle is refused')
    parser.add_argument('--legacy-stage-worker', type=Path,
                        help='also resume an unpublished import created by the original 52b44ec package')
    parser.add_argument('worker', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--dotnet', type=Path)
    parser.add_argument('--reader', type=Path)
    args = parser.parse_args()
    if args.portable_after_update and not args.installed_flatpak:
        parser.error('--portable-after-update requires --installed-flatpak BUNDLE')
    if args.guarded_flatpak_updater and not args.installed_flatpak:
        parser.error('--guarded-flatpak-updater requires --installed-flatpak BUNDLE')
    if args.signed_origin_summary and (not args.guarded_flatpak_updater or args.portable_after_update):
        parser.error('--signed-origin-summary requires the guarded update refusal trial')
    if args.signed_origin_update and (not args.guarded_flatpak_updater or args.signed_origin_summary or args.portable_after_update):
        parser.error('--signed-origin-update requires the guarded update trial and its own private test origin')
    if args.installed_profile_copy and not args.signed_origin_update:
        parser.error('--installed-profile-copy requires a guarded --signed-origin-update')
    if bool(args.installed_profile_successor) != bool(args.profile_successor_updater):
        parser.error('--installed-profile-successor requires its matching --profile-successor-updater')
    if args.installed_profile_successor and not args.installed_profile_copy:
        parser.error('--installed-profile-successor requires --installed-profile-copy')
    if args.check_registered_login and not args.installed_profile_copy:
        parser.error('--check-registered-login requires --installed-profile-copy')
    if args.direct_profile_controls and (not args.installed_profile_copy or args.installed_profile_successor):
        parser.error('--direct-profile-controls requires a direct --installed-profile-copy operation')
    if args.recover_ordinary_update and not args.installed_profile_successor:
        parser.error('--recover-ordinary-update requires --installed-profile-successor')
    if args.advance_during_update and (not args.installed_profile_successor or args.recover_ordinary_update):
        parser.error('--advance-during-update requires the interrupted --installed-profile-successor trial')
    if args.update_confirmed_profile and (not args.installed_profile_successor or args.advance_during_update):
        parser.error('--update-confirmed-profile requires a separately confirmed --installed-profile-successor')
    if args.unused_target_updater and not args.advance_during_update:
        parser.error('--unused-target-updater requires --advance-during-update')
    if args.interrupted_source_updater and not args.recover_ordinary_update:
        parser.error('--interrupted-source-updater requires --recover-ordinary-update')
    if args.legacy_stage_worker and not args.guided_import:
        parser.error('--legacy-stage-worker requires --guided-import')
    if (args.import_file_logs or args.ordinary_launch or args.guided_import or args.repeat_import or args.desktop_export) and not args.import_profile:
        parser.error('the import test options require --import-profile DESKTOP')
    if not (args.deployment_switch or args.same_profile or args.installed_flatpak or args.retired_yaml_control or args.legacy_reentry or args.album_poll or args.realtime_history or args.import_profile) and not (args.dotnet and args.reader):
        parser.error('The writable shipping handover requires --dotnet and --reader')
    run(args)
