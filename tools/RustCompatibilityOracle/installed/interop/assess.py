"""Check the XDG path and process identity prerequisites of the installed old/new Linux pairing.

Run python3 -B tools/RustCompatibilityOracle/installed/interop/assess.py --same-id or --different-id.
Use --gui-build artifacts/rust/GUI_BUILD to exercise the actual candidate against the installed old GUI.
Add --inventory-subject artifacts/rust/performance/subjects/SUBJECT to run its reviewed worker on synthetic read-only inputs.
Add --tray-worker-restart to restart and quit that installed worker through the original GUI's tray menu.
Append --shipping-upload to exercise the original signed worker's upload while a worker-enabled Rust launch is refused.
After --shipping-upload, supply --rust-backup artifacts/rust/storage-native/BUILD to return a live Rust backup to the installed worker.
Use the published 3.0.4 bundle, detached signature and native Platform and GL deployments from ../launch/run.py.
On Ubuntu CI, pass --hosted-runtime PATH to the verified native Platform. The separate probe uses Fedora x64.
"""

import argparse
from contextlib import ExitStack
import configparser
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import select
import shutil
import subprocess
import stat
import sys
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
PROBE = 'org.example.IfwInteropProbe'
EXPECTED_PROBE = '941d9567ad6c827e1b3b668aef6933d93133421b1de25c87c73f7fad75cb341b'
EXPECTED_WORKER = '1df5522e13556332eb87523337eb4178f28765e4caa67d5945c3a4b38d94f5b0'
FEDORA_45_WORKER = '942448297284a54eb6d4c97288a8689ef63c342c14595582f513ffaff6623034'
PROFILE_LOCK_SOURCES = 'd4dec0c8afdd71fb1b49723ec9817b5a27ad036354e86d61971f0c6b00ce7430'
SETTINGS_RESERVATION_SOURCES = '68e3b01ce234b236b09804d11f4d086b73dc1112734fd7ba65995a8ff617134c'
SETTINGS_STAGE_SOURCES = '9847d1700635a9327f8cac833cddc48010ac9847794dadb2cbdc6fc72ba599ca'
SETTINGS_DISCARD_SOURCES = '1b4379efedbd963fd33f59fc9f4159a6d6f6251f0c69514870aff315f0cb76cc'
SETTINGS_PUBLICATION_SOURCES = '81df7b9e92771dbc17b7060de74888c12956291e15c6b1da3ef2bd5af5f8813c'
WINDOWS_STAGE_WITNESS_SOURCES = '6a8e3bafcfeece11ce8036663c5bbc4658b7b964c3a96c228936deb5e7f2980a'
WINDOWS_ORIGINAL_WITNESS_SOURCES = '8a6db4e7678ec6cc0ae24f1c672e29e898d74bc81d98adf2b4b29f695c3d4a02'
WINDOWS_SETTINGS_APPLY_SOURCES = '79f6fcce4ea7808a7bc24c1dd613dae6755d07369bda38d331207fd3ae153b1e'
HELD_DIRECTORY_SOURCES = '1dc287e8e1dbaf9445d019de9122f76a77f8547e73ed51570d331a8955b34945'
SERVICE_DEFAULT_SOURCES = '003e641181a31f9c548842aed483bcbdf481aa153663d9f9e4d42405f26ac087'
UPLOAD_NEW_WATCH_SOURCES = '649b48cae1f0adb8f3c918879c96b928100a8a91615b03f6a11ee33868f5c950'
RECURSIVE_UPLOAD_NEW_WATCH_SOURCES = '189b8fdbe03e5501a2f1a583353957898428b3ea2776b51687b533d6cbf27f8e'
FOLDER_CHECK_SOURCES = 'dc20c4a1d06819174765e5a8ea45a3955ee2ed8d86ba164c583d75a75982ab2e'
APPLICATION_PATH_SOURCES = '2032d7103c376fcdf13a45ee52cbf8b1dc569336a96a141f189f2215fb0cbf17'
WAL_FLUSH_SOURCES = '064812983d3d67031f72b9aefd77c98f4cc193aa5e142d16cadb20460f4c31fe'
FEDORA_45_WORKERS = {
    WAL_FLUSH_SOURCES: '9e8d3ebdccfaa4ed47881a094ff45c4816955351f0ae3c874ae93eb98a39da74',
    APPLICATION_PATH_SOURCES: 'c6f2581f41490777be3408a17be843e2d7dbb966e04914ce8abf78f42f76046a',
    FOLDER_CHECK_SOURCES: 'a218d82e4adc32058f1df9e08a6e9519688ef329b8331cd6b907677861ae410e',
    RECURSIVE_UPLOAD_NEW_WATCH_SOURCES: '47bee26f7dfdff5266693f050ac82fcce3a0581521f374e83e99a9016122b326',
    UPLOAD_NEW_WATCH_SOURCES: 'b31934d91dfd16c2c2db880bc2d011a6ae80b6e81e9c1aa9001b187bf4c98af1',
    SERVICE_DEFAULT_SOURCES: '059b21bc4e0c9fda82c915d8460874d59ce3f933bf9e23e99e71d7baccbb4a6e',
    '272b655cf3040790c2e89456de23ced39598004ff6a0bcfa05bd6a8ebfeda422': FEDORA_45_WORKER,
    '0f76098b7aca7ba46cd27679ab6ddb39ce5659a9014d176ae1174913bf13935d': FEDORA_45_WORKER,
    PROFILE_LOCK_SOURCES: 'f921134ed1650ade654d8021a457426dc4033875799237a58dbd367e5e358f0d',
    SETTINGS_RESERVATION_SOURCES: '8d53d4f8cf36604db8440856d9b43bf4c71af3767cdbd7db8b769ee75dbc89f4',
    SETTINGS_STAGE_SOURCES: 'b8c0b377b1892342cec60ff0fefe962e4f23c6354c7cec50ba19f1f5a875c811',
    SETTINGS_DISCARD_SOURCES: '81407d3a0c7d65b1f1af5293f0bfd4108fe55a660968d2a81fbbe3db5415ef9c',
    SETTINGS_PUBLICATION_SOURCES: '5ca46960f7003d9d2f2e6ba5616efcad1de553232b6511a8b7b6140a57e32bbf',
    WINDOWS_STAGE_WITNESS_SOURCES: '5ca46960f7003d9d2f2e6ba5616efcad1de553232b6511a8b7b6140a57e32bbf',
    WINDOWS_ORIGINAL_WITNESS_SOURCES: '5ca46960f7003d9d2f2e6ba5616efcad1de553232b6511a8b7b6140a57e32bbf',
    WINDOWS_SETTINGS_APPLY_SOURCES: '7532ab9a3c241168587bca31070b5a6919ee3b1c48c3aef78434a9dfcb5fbf4b',
    HELD_DIRECTORY_SOURCES: '9768fb3e31978a1088299c55d1d0e6ef3394fb032cac2941a329ce0a27840e31',
}
HOSTED_WORKERS = {
    'x86_64': 'b6dca5baf73e334819c5aa7984b163b5ced423f0be8f43927e3622982caf0650',
    'aarch64': '18cffe1c63a297d1ac3cc533609ba1281d5cf556bd1299c9e407e8e1b8fdd2ba',
}
PROFILE_LOCK_HOSTED_WORKERS = {
    'x86_64': 'e5172a5747a7e37d87fa7ab35e695b1469a76431016d4dfd6160f3be5907259a',
    'aarch64': '8dadab35ab1e63ddb46a89d04bc20a915b8265b749388eacd7ff7b1734e638c8',
}
SETTINGS_RESERVATION_HOSTED_WORKERS = {
    'x86_64': '2387fb68896541b77837ac039403da46080460028d1cfce731615493cf3866d8',
    'aarch64': 'cc957b05a5de2b1b35ed2caa152d96f3cb604556ed56e968f2addcc7e6909c8a',
}
SETTINGS_STAGE_HOSTED_WORKERS = {
    'x86_64': '47bdc5a80a6f8250ad83608eeaf270f610267105b69e36d25570692878ac789e',
    'aarch64': 'b0d141f0460f5a745d0fb3c8d6e201e6309d1cf5ff7d9f0b627f9e73c7af3e8a',
}
SETTINGS_DISCARD_HOSTED_WORKERS = {
    'x86_64': '2c8bc5af661d30161381cc4b2683fd34e04a04dc31ad25d11949bff828f0f2ab',
    'aarch64': 'bca5192eb6dd5a466676eb22e4149f37fcf9d09890002965397b4a3696544086',
}
SETTINGS_PUBLICATION_HOSTED_WORKERS = {
    'x86_64': '5f062042f1dc0ddf49754466e6c8ccd55c7bdd471fea79fb5539d43c490ae826',
    'aarch64': 'd55a08e0cbf0a9390e631dc9e729ccacea3dd01b73b18ae80c3136993c3cda04',
}
WINDOWS_SETTINGS_APPLY_HOSTED_WORKERS = {
    'x86_64': '77994ff38150d7fb84729d7061e5411d17db5cde3a76485bf2fe1a5af7f64bfe',
    'aarch64': '2ca4cca18cab8bdcee62c8eca44966b69e03e2441f20dd3ffb5eaf90f8599b95',
}
HELD_DIRECTORY_HOSTED_WORKERS = {
    'x86_64': 'e633010e25e36b5048dc198ac59cea776901c963e77a2da6932cdd531f2c2b2d',
    'aarch64': 'ed390ecd59c6f23a3a9b6f84e88a85c52f275e5796eea2a95ac0b35fce7ef711',
}
SERVICE_DEFAULT_HOSTED_WORKERS = {
    'x86_64': '0baab70877211d2af00f361203c54e66d199033ef4314dce4df6de074d1eb41e',
    'aarch64': 'f1be1532175fdc3c91c46cd7e72664a9f656800b1328320d0b8193cc2e86af6a',
}
UPLOAD_NEW_WATCH_HOSTED_WORKERS = {
    'x86_64': 'bcf1fc5d5f9d05586fef580e936dee1c672f12fecd967f9b30318eca0a15f883',
    'aarch64': '8ee54092e5767fe1755da4db6ecc33bbbd26e42de508d3e3a4c75c89662f8ca6',
}
# Native Ubuntu worker receipts from runs 48986273605 and 48988315593.
RECURSIVE_UPLOAD_NEW_WATCH_HOSTED_WORKERS = {
    'x86_64': '9ff04c6689be7fe43b31d9ac574fc45736f81379cd304f676521ba39836534e5',
    'aarch64': '3bc8e397a2d39540f96cbd4bd7939cb8a5d092aff1c71dbaf3fe6737f0ee0fa3',
}
# Both native Ubuntu runs 49226662894 and 49229749065 recorded these workers.
FOLDER_CHECK_HOSTED_WORKERS = {
    'x86_64': '5397291ce20fa73380eb9bd9b74ad5a2aeb84208bd756d34bb7ecc05e8c4f7da',
    'aarch64': 'd1ae412376d6580df5d2f53aa88d96f69e1cdcf5a9c328834c658e565ce7eb10',
}
# Ubuntu runs 50350670222 and 50352348927 reproduced both application-path workers.
APPLICATION_PATH_HOSTED_WORKERS = {
    'x86_64': '0ef13040d99f1e765e4506a09adf54ea80a6e37c8f00c644c9dea707c5dba71e',
    'aarch64': '93e438741c29b8ad044dda67883a8d3c2a7a6ab3b355b4f29a82d8072a73a985',
}
# Native Ubuntu assessment 51698755172 measured both WAL flush workers.
WAL_FLUSH_HOSTED_WORKERS = {
    'x86_64': 'f058876cfdd582e699627148c5d84c0edae7de7520648b61ad4b60a8f0b57726',
    'aarch64': 'a906fd259e4479aace015264e6950c66942e8cd23eb6755ab8666408430c5c19',
}
WORKER_CONFIG = '/qa/worker-profile/config'
WORKER_LAUNCH = '#!/bin/sh\nset -eu\nexport XDG_CONFIG_HOME=' + WORKER_CONFIG + '\nexec /app/bin/ifw-performance-worker\n'
QUALIFIED_SOURCES = {
    'main.rs': 'e93bde61c0577364043dbdfd55f9693358558d5099898942fc8d91afe6e67ecc',
    'unix.rs': '4feef97f3358d45b344bd93a83f4358df07be284e07103b0957609aad2646092',
}


def sha(path):
    with path.open('rb') as file:
        return hashlib.file_digest(file, 'sha256').hexdigest()


def require(value, message):
    if not value:
        raise RuntimeError(message)


def verify_paths(same_id, first_directory, second_directory, first_socket, observation):
    visible = re.fullmatch(r'NORMAL_ENDPOINT visible (\d+) (\d+)', observation)
    if same_id:
        require(first_directory == second_directory and visible and list(map(int, visible.groups())) == first_socket,
                'The two branches of the same application ID did not see the same runtime directory and socket')
    else:
        require(first_directory != second_directory and observation == 'NORMAL_ENDPOINT absent',
                'The control application ID must have a distinct runtime directory and no shipping endpoint')


def verify_siblings(observer, first, second):
    for process in (first, second):
        pids = process['namespacePids']
        require(len(pids) == 2 and pids[0] == process['gui']['pid'] and pids[1] > 0,
                'Expected a process in a direct child PID namespace of the common observer')
        require(all(process['namespaces'][n] != observer[n] for n in ('mnt', 'pid'))
                and process['namespaces']['net'] == observer['net'], 'Expected private PID and mount namespaces on the isolated network')
    require(first['gui']['pid'] != second['gui']['pid'] and first['instance'] != second['instance']
            and all(first['namespaces'][n] != second['namespaces'][n] for n in ('mnt', 'pid')),
            'The two live refs must be in distinct sibling namespaces')


def pidfd(stack, pid):
    descriptor = os.pidfd_open(pid)
    stack.callback(os.close, descriptor)
    poll = select.poll()
    poll.register(descriptor, select.POLLIN)
    return poll


def gui_source_snapshot(root, recorded, revision=None):
    from gui.compiler_inputs import linux_project_sources
    allowed = {p.relative_to(root).as_posix(): p for p in linux_project_sources(root)}
    require(isinstance(recorded, dict) and recorded.keys() == allowed.keys()
            and 'tools/rust-qa/gui/src/linux_legacy.rs' in allowed,
            'The native GUI source inventory differs from the expected local sources')
    snapshot = {}
    for name, path in allowed.items():
        require(path.resolve(strict=True) == path and path.is_file(), 'Expected a regular local GUI source')
        contents = path.read_bytes()
        require(hashlib.sha256(contents).hexdigest() == recorded[name], 'The native GUI source binding differs')
        if revision is not None:
            require(contents == subprocess.check_output(['git', 'show', revision + ':' + name], cwd=root),
                    'The native GUI source differs from the selected revision: ' + name)
        snapshot[name] = contents
    return snapshot


def worker_digest(manifest, arch, hosted):
    """Select a measured native executable for the Git-archived worker profile."""
    source = hashlib.sha256(manifest).hexdigest()
    if hosted:
        workers = {
            PROFILE_LOCK_SOURCES: PROFILE_LOCK_HOSTED_WORKERS,
            SETTINGS_RESERVATION_SOURCES: SETTINGS_RESERVATION_HOSTED_WORKERS,
            SETTINGS_STAGE_SOURCES: SETTINGS_STAGE_HOSTED_WORKERS,
            SETTINGS_DISCARD_SOURCES: SETTINGS_DISCARD_HOSTED_WORKERS,
            SETTINGS_PUBLICATION_SOURCES: SETTINGS_PUBLICATION_HOSTED_WORKERS,
            WINDOWS_STAGE_WITNESS_SOURCES: SETTINGS_PUBLICATION_HOSTED_WORKERS,
            WINDOWS_ORIGINAL_WITNESS_SOURCES: SETTINGS_PUBLICATION_HOSTED_WORKERS,
            WINDOWS_SETTINGS_APPLY_SOURCES: WINDOWS_SETTINGS_APPLY_HOSTED_WORKERS,
            HELD_DIRECTORY_SOURCES: HELD_DIRECTORY_HOSTED_WORKERS,
            SERVICE_DEFAULT_SOURCES: SERVICE_DEFAULT_HOSTED_WORKERS,
            UPLOAD_NEW_WATCH_SOURCES: UPLOAD_NEW_WATCH_HOSTED_WORKERS,
            RECURSIVE_UPLOAD_NEW_WATCH_SOURCES: RECURSIVE_UPLOAD_NEW_WATCH_HOSTED_WORKERS,
            FOLDER_CHECK_SOURCES: FOLDER_CHECK_HOSTED_WORKERS,
            APPLICATION_PATH_SOURCES: APPLICATION_PATH_HOSTED_WORKERS,
            WAL_FLUSH_SOURCES: WAL_FLUSH_HOSTED_WORKERS,
        }.get(source, HOSTED_WORKERS)
        require(arch in workers, 'The matching native Ubuntu worker must be measured first')
        return workers[arch]
    if source in FEDORA_45_WORKERS:
        release = platform.freedesktop_os_release()
        require((platform.system(), arch, release.get('ID'), release.get('VERSION_ID')) == ('Linux', 'x86_64', 'fedora', '45'),
                'This inventory worker was qualified on Fedora 45 x64')
        return FEDORA_45_WORKERS[source]
    return EXPECTED_WORKER


def inventory_inputs(subject, root, revision, gui_hash, release, out, arch, hosted):
    subjects = root / 'artifacts/rust/performance/subjects'
    directory = subject.absolute()
    require(directory.resolve(strict=True) == directory and directory.parent == subjects, 'Expected a local native worker subject')
    worker, receipt = directory / 'ifw-performance-worker', directory / 'worker.inputs.json'
    require(all(p.is_file() and p.resolve(strict=True) == p for p in (worker, receipt)), 'Expected regular worker and build receipt')
    build = json.loads(receipt.read_bytes())
    manifest = 'tools/rust-qa/performance/worker-inputs.json'
    def original(rev, name):
        return subprocess.check_output(['git', 'show', rev + ':' + name], cwd=root)
    contents = original(revision, manifest)
    pins = json.loads(contents)
    expected_worker = worker_digest(contents, arch, hosted)
    require(build['sources'] == pins and build['worker_sha256'] == sha(worker) == expected_worker and
            build['gui_sha256'] == gui_hash, 'The worker, native GUI or pinned source set differs')
    archive_path = out / 'inventory-sources.zip'
    with ZipFile(archive_path, 'x', ZIP_DEFLATED) as archive:
        archive.writestr(manifest, contents)
        for name, expected in sorted(pins.items()):
            blob = original(revision, name)
            require(hashlib.sha256(blob).hexdigest() == expected, 'The reviewed worker source differs: ' + name)
            archive.writestr(name, blob)
        for name in ('App.axaml.cs', 'Platform/UnixSingleInstanceCoordinator.cs'):
            path = 'src/ImmichFolderWatch.App.Linux/' + name
            archive.writestr('shipping/' + path, original(release, path))
    shutil.copyfile(receipt, out / 'worker-build.json')
    return worker, dict(binary=sha(worker), build=sha(out / 'worker-build.json'), sourceArchive=sha(archive_path),
                        launcher=hashlib.sha256(WORKER_LAUNCH.encode()).hexdigest())


def outer(same_id, gui_build=None, inventory_subject=None, shipping_upload=False, backup_build=None, hosted_runtime=None,
          tray_worker_restart=False, *, local_runtime_update=False):
    root = HERE.parents[3]
    art = root / 'artifacts/rust'
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip()
    arch = platform.machine()
    require(arch in HOSTED_WORKERS and (gui_build is not None or arch == 'x86_64' and hosted_runtime is None),
            'Expected native Linux x64 or ARM64 for the GUI, or the qualified local x64 probe')
    target = arch + '-unknown-linux-gnu'
    if hosted_runtime is not None:
        require(revision == os.environ.get('GITHUB_SHA'), 'The hosted fixture must match the checked out revision')
    result_dir = art / 'shipping-flatpak-interop'
    result_dir.mkdir(exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix='same-id-' if same_id else 'different-id-', dir=result_dir))
    print(out, flush=True)
    frozen = out / 'source'
    shared = ['packaging/flatpak/repository-signing-key.asc', 'rust/toolchain-inputs.json',
              'tools/RustCompatibilityOracle/installed/release.json',
              *(f'tools/RustCompatibilityOracle/installed/launch/{name}.py' for name in ('run', 'observe', 'graphics')),
              *(f'tools/rust-qa/{name}' for name in ('check-toolchain.py',
                'gui/watcher.py', 'portal-dialog/flatpak_fixture.py', 'portal-dialog/runtime_pin.py',
                'performance/session.py', 'performance/linux.py', 'performance/observations.py',
                'performance/x11.py', 'performance/worker/second_launch.py'))]
    if gui_build is None:
        shared.extend('tools/rust-qa/instance/' + name for name in QUALIFIED_SOURCES)
    else:
        shared.extend(('rust/audit/gui-profile.json', 'rust/audit/gui-text-inputs.json', 'tools/rust-qa/gui/source_profile.py',
                       'tools/rust-qa/gui/compiler_inputs.py', 'tools/rust-qa/gui/publication.py'))
    snapshot = {}
    with ZipFile(out / 'observer-source.zip', 'x', ZIP_DEFLATED) as archive:
        for name in shared:
            path = frozen / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(subprocess.check_output(['git', 'show', f'{revision}:{name}'], cwd=root))
            archive.write(path, name)
            snapshot[name] = sha(path)
        driver_names = ['assess.py', 'test_assess.py', 'shipping_upload.py', 'installed_backup.py', 'gui_refusal.py',
                        'gui-launch.sh' if gui_build is not None else 'hold.sh']
        for name in driver_names:
            driver = HERE / name
            relative = driver.relative_to(root).as_posix()
            dest = frozen / relative
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(driver, dest)
            if hosted_runtime is not None:
                require(dest.read_bytes() == subprocess.check_output(['git', 'show', revision + ':' + relative], cwd=root),
                        'Hosted interop source differs from the revision: ' + relative)
            archive.write(dest, relative)
            snapshot[relative] = sha(dest)
    frozen_qa = frozen / 'tools/rust-qa'
    legacy = frozen / 'tools/RustCompatibilityOracle/installed/launch'
    sys.path[:0] = [str(legacy), str(frozen_qa / 'portal-dialog'), str(frozen_qa / 'performance'), str(frozen_qa)]
    from run import save, namespaces, APP, COMMITS, SIGNATURES, native_elf_machine
    from graphics import graphics_deployment
    from linux import namespace
    from flatpak_fixture import SYS_DIRS
    from runtime_pin import deployment

    release = json.loads((legacy.parent / 'release.json').read_bytes())
    asset = release['assets']['linux-x64' if arch == 'x86_64' else 'linux-arm64']
    bundle = art / 'legacy-installer-inputs/v3.0.4' / asset['name']
    signed = art / 'shipping-flatpak-launch/signature' / ('3.0.4.commitmeta' if arch == 'x86_64' else '3.0.4-arm64.commitmeta')
    key = frozen / 'packaging/flatpak/repository-signing-key.asc'
    require(sha(bundle) == asset['sha256'] and bundle.stat().st_size == asset['bytes'] and sha(signed) == SIGNATURES[arch],
            'The original release asset and its public detached signature are required')
    runtime, runtime_pin = deployment(hosted_runtime, local_refresh=local_runtime_update)
    gl, graphics = graphics_deployment(hosted_runtime, local_refresh=local_runtime_update)
    pins = dict(asset=asset, release=release['commit'], platform=runtime_pin, signature=SIGNATURES[arch], publicKey=sha(key),
                architecture=arch, ostree=COMMITS[arch], graphics=graphics,
                glRef=graphics['ref'], glCommit=graphics['commit'], glMetadata=graphics['metadata_sha256'])
    if local_runtime_update:
        pins['localRuntimeUpdate'] = True
    compiler = art / 'toolchain/bin/rustc'
    rustc = subprocess.check_output([sys.executable, frozen_qa / 'check-toolchain.py', target, '--rustc', compiler], text=True).strip()
    print(rustc, flush=True)
    if gui_build is None:
        probe_sources = frozen_qa / 'instance'
        require(all(sha(probe_sources / name) == expected for name, expected in QUALIFIED_SOURCES.items()),
                'Source of the prior Fedora interoperability probe changed')
        binary = out / 'instance'
        # The reviewed probe was compiled with checkout-independent source filenames.
        subprocess.run([compiler, '--edition=2024', '-Dwarnings', '-O', 'main.rs', '-o', binary], cwd=probe_sources, check=True)
        require(sha(binary) == EXPECTED_PROBE, 'The compiler did not reproduce the path-independent probe binary')
    gui_hash = None
    gui_files = None
    if gui_build is not None:
        from gui import publication
        build = gui_build.resolve(strict=True)
        require(build.is_relative_to(art.resolve()) and build != art, 'Expected an isolated GUI build')
        if (build / publication.CURRENT).is_symlink():
            build = publication.pin_build(build)
        gui = build / 'release/native-gui-assessment'
        receipt = gui.with_suffix('.inputs.json')
        require(all(p.resolve(strict=True) == p and p.is_file() for p in (gui, receipt)), 'Expected local build files')
        evidence = json.loads(receipt.read_bytes())
        native_elf_machine(gui, arch)
        graph = json.loads((frozen / 'rust/audit/gui-profile.json').read_bytes())
        require(evidence['target'] == target and evidence['binary_sha256'] == sha(gui) and evidence['rustc'] == rustc
                and evidence['graphSha256'] == graph['targetReportSha256'][target]
                and evidence['sources']['tools/rust-qa/gui/Cargo.lock'] == graph['lockSha256']
                and evidence['sourceProfileSha256'] == sha(frozen / 'rust/audit/gui-text-inputs.json')
                and evidence['sourceReconstructionSha256'] == sha(frozen_qa / 'gui/source_profile.py'),
                'The native GUI binary, compiler or reviewed input profile differs')
        gui_sources = gui_source_snapshot(root, evidence['sources'], revision)
        with ZipFile(out / 'gui-sources.zip', 'x', ZIP_DEFLATED) as archive:
            for name, contents in sorted(gui_sources.items()):
                archive.writestr(name, contents)
        shutil.copyfile(receipt, out / 'gui-build.json')
        gui_hash = sha(gui)
        gui_files = {name: sha(out / name) for name in ('gui-build.json', 'gui-sources.zip')}
    worker = worker_files = None
    if inventory_subject is not None:
        require(same_id and gui_hash, 'The installed worker requires the same-ID native GUI trial')
        worker, worker_files = inventory_inputs(inventory_subject, root, revision, gui_hash, release['commit'], out, arch,
                                               hosted_runtime is not None)
        native_elf_machine(worker, arch)
    backup = backup_files = None
    if backup_build:
        from installed_backup import build_input
        backup, backup_files = build_input(backup_build, root, revision, out, target)
        if hosted_runtime is not None:
            require(backup_files['buildRevision'] == revision, 'Hosted backup helper must come from this source revision')
        native_elf_machine(backup, arch)
    save(out / 'inputs.json', dict(base=pins, guiHash=gui_hash, guiEvidence=gui_files, inventory=worker_files, installedBackup=backup_files, namespaces=namespaces(), probeAppId=APP if same_id else PROBE,
                                   sameId=same_id, shippingUpload=shipping_upload, trayWorkerRestart=tray_worker_restart,
                                   revision=revision, rustc=sha(compiler), target=target,
                                   probe=EXPECTED_PROBE if gui_build is None else None,
                                   sources=snapshot, archive=sha(out / 'observer-source.zip')))
    command = namespace(out, frozen / HERE.relative_to(root), None)
    (out / 'etc/passwd').write_text('root:x:0:0:Synthetic user:/tmp/home:/bin/false\n')
    (out / 'etc/group').write_text('root:x:0:\n')
    private = Path('/tmp/private-flatpak-system')
    command[command.index('--chdir'):] = ['--uid', '0', '--gid', '0', '--cap-add', 'CAP_SYS_ADMIN', '--cap-add', 'CAP_SETFCAP', '--cap-add', 'CAP_NET_ADMIN',
        '--dev-bind', '/dev/fuse', '/dev/fuse', '--tmpfs', '/sys', '--dir', '/var/tmp', *(arg for p in SYS_DIRS for arg in ('--dir', p)),
        '--ro-bind', str(runtime), str(private / runtime_pin['ref'] / runtime_pin['commit']), '--ro-bind', str(gl), str(private / pins['glRef'] / pins['glCommit']),
        '--ro-bind', str(bundle), '/original.flatpak', '--ro-bind', str(signed), '/original.commitmeta',
        '--ro-bind', str(key), '/public-key.asc', '--ro-bind', str(legacy), '/legacy-launch',
        '--ro-bind', str(frozen_qa / 'gui/watcher.py'), '/watcher.py', '--ro-bind', str(frozen_qa / 'portal-dialog'), '/portal-fixture',
        '--setenv', 'FLATPAK_SYSTEM_DIR', str(private), '--setenv', 'FLATPAK_USER_DIR', '/tmp/home/.local/share/flatpak',
        '--dir', '/run/user/0', '--setenv', 'XDG_RUNTIME_DIR', '/run/user/0', '--chdir', '/qa', '--', '/usr/bin/python3', '-B', '/app/assess.py', '--inside']
    try:
        if gui_build is not None:
            location = command.index('--chdir')
            command[location:location] = ['--ro-bind', str(gui), '/candidate-gui']
        if worker is not None:
            location = command.index('--chdir')
            command[location:location] = ['--ro-bind', str(worker), '/candidate-worker']
        if backup is not None:
            location = command.index('--chdir')
            command[location:location] = ['--ro-bind', str(backup), '/installed-backup']
        subprocess.run(command, timeout=200 if shipping_upload else 125, check=True)
    finally:
        (out / 'evidence.sha256').write_text(''.join(f'{sha(p)}  {p.name}\n' for p in sorted(out.iterdir()) if p.is_file()))


def verify_uninstalled(report):
    report['userInstallationEmpty'] = not subprocess.check_output(['flatpak', '--user', 'list', '--app', '--columns=ref'], text=True, timeout=6).strip()
    require(report['userInstallationEmpty'], 'Installed application remained')
    report['passed'] = True


def inside():
    sys.path[:0] = ['/legacy-launch', '/driver', '/portal-fixture']
    from run import require, save, sha, namespaces, COMMITS, SIGNATURES, native_elf_machine, APP, KEY
    from observe import identity, window, witness
    from session import checked_start, check_alive, wait_for, private_session, stop
    from flatpak_fixture import prepare_runtime, export_install, setup_command, start_launch_bus, LAUNCH_BUS
    from gi.repository import Gio, GLib

    out = Path('/qa')
    i = json.loads((out / 'inputs.json').read_bytes())
    pins = i['base']
    arch = platform.machine()
    probe_app = i['probeAppId']
    r = dict(passed=False, inputs=sha(out / 'inputs.json'), namespaces=namespaces(), sameId=i['sameId'],
             observerSentLegacySignal=False, installedHandoverQualified=False, peerCredentialsMeasured=False)
    try:
        require(arch in COMMITS and pins['architecture'] == arch and i['target'] == arch + '-unknown-linux-gnu'
                and pins['ostree'] == COMMITS[arch] and pins['signature'] == SIGNATURES[arch],
                'Interop target or signed release pins differ from the native host')
        require(os.getuid() == 0 and Path.home() == Path('/tmp/home') and not Path.home().exists() and not Path('/var/lib/flatpak').exists()
                and all(v != i['namespaces'][k] for k, v in r['namespaces'].items()) and not Path('/proc/net/route').read_text().splitlines()[1:]
                and sha(Path('/original.flatpak')) == pins['asset']['sha256'], 'Invalid isolated inputs')
        if i['guiHash'] is None:
            require(arch == 'x86_64' and sha(out / 'instance') == i['probe'] == EXPECTED_PROBE, 'Unexpected standalone probe')
        else:
            require(i['probe'] is None, 'The GUI pairing requires its own executable')
        os.umask(0o077)
        Path.home().mkdir()
        Path('/run/user/0').chmod(0o700)
        prepare_runtime(pins['platform']['commit'], local_refresh=pins.get('localRuntimeUpdate', False))
        gl = Path('/tmp/private-flatpak-system') / pins['glRef'] / pins['glCommit']
        require(sha(gl / 'metadata') == pins['glMetadata'], 'Unexpected GL deployment')
        (gl.parent / 'active').symlink_to(gl.name)
        with ExitStack() as stack:
            display, r['xserver'] = private_session(stack)
            bus = Gio.bus_get_sync(Gio.BusType.SESSION)
            r['launchBus'] = start_launch_bus(stack, bus)
            os.environ['DBUS_SYSTEM_BUS_ADDRESS'] = LAUNCH_BUS
            oldref = f'app/{APP}/{arch}/master'
            setup_command(['flatpak', '--user', 'install', '--noninteractive', '--no-deps', '--no-related', '--bundle', '/original.flatpak'])
            stack.callback(setup_command, ['flatpak', '--user', 'uninstall', '--noninteractive', oldref])
            expected = COMMITS[arch]
            require(subprocess.check_output(['flatpak', '--user', 'info', '--show-commit', oldref], text=True).strip() == expected, 'Unexpected installed old ref')
            repo = Path(os.environ['FLATPAK_USER_DIR']) / 'repo/objects' / expected[:2]
            commit = repo / (expected[2:] + '.commit')
            require(sha(commit) == expected and sha(Path('/original.commitmeta')) == pins['signature']
                    and sha(Path('/public-key.asc')) == pins['publicKey'], 'Installed commit or trust inputs changed')
            metadata = GLib.Variant.new_from_bytes(GLib.VariantType.new('a{sv}'), GLib.Bytes.new(Path('/original.commitmeta').read_bytes()), False)
            signature, = metadata.unpack()['ostree.gpgsigs']
            (out / 'commit.sig').write_bytes(bytes(signature))
            (out / 'original.commit').write_bytes(commit.read_bytes())
            setup_command(['gpg', '--batch', '--dearmor', '--output', '/tmp/keyring.gpg', '/public-key.asc'])
            status = subprocess.check_output(['gpgv', '--status-fd=1', '--keyring', '/tmp/keyring.gpg', str(out / 'commit.sig'), str(commit)],
                                             text=True, stderr=subprocess.STDOUT, timeout=8)
            (out / 'signature.log').write_text(status)
            signatures = [line.split() for line in status.splitlines() if line.startswith('[GNUPG:] VALIDSIG ')]
            require(len(signatures) == 1 and len(signatures[0]) == 12 and signatures[0][2] == signatures[0][-1] == KEY,
                    'The installed original commit does not have the expected signing and primary key')
            r['verifiedSigningKey'] = KEY
            deployment = Path(subprocess.check_output(['flatpak', '--user', 'info', '--show-location', oldref], text=True).strip())
            apphost = deployment / 'files/lib/immich-folder-watch/immich-folder-watch'
            r['apphostElfMachine'] = native_elf_machine(apphost, arch)
            r['apphost'] = sha(apphost)
            app = Path('/tmp/interop-build')
            bin_dir = app / 'files/bin'
            bin_dir.mkdir(parents=True)
            (app / 'var').mkdir()
            (app / 'metadata').write_text(f'[Application]\nname={probe_app}\nruntime=org.freedesktop.Platform/{arch}/26.08\nsdk=org.freedesktop.Sdk/{arch}/26.08\n')
            if i['guiHash']:
                require(sha(Path('/candidate-gui')) == i['guiHash'], 'Unexpected staged GUI')
                shutil.copy2('/candidate-gui', bin_dir / 'native-gui-assessment')
                shutil.copyfile('/app/gui-launch.sh', bin_dir / 'launch')
                if i['inventory']:
                    require(sha(Path('/candidate-worker')) == i['inventory']['binary'], 'The staged worker differs')
                    shutil.copy2('/candidate-worker', bin_dir / 'ifw-performance-worker')
                    launcher = app / 'files/ifw-performance-worker'
                    launcher.write_text(WORKER_LAUNCH)
                    launcher.chmod(0o755)
                    require(sha(launcher) == i['inventory']['launcher'], 'The worker-only configuration launcher differs')
            else:
                shutil.copy2(out / 'instance', bin_dir / 'instance')
                shutil.copyfile('/app/hold.sh', bin_dir / 'launch')
            (bin_dir / 'launch').chmod(0o755)
            finish = ['--command=launch', '--share=ipc', '--share=network', '--socket=x11', '--device=dri', '--talk-name=org.kde.StatusNotifierWatcher']
            installed = r['probeRef'] = export_install(app, probe_app, finish)
            stack.callback(setup_command, ['flatpak', '--user', 'remote-delete', 'fixture'])
            stack.callback(setup_command, ['flatpak', '--user', 'uninstall', '--noninteractive', installed['installed_ref']])
            if i['guiHash']:
                from gui_refusal import run as observe_refusal
                observe_refusal(stack, bus, display, pins, r, out, i['guiHash'], i['inventory'],
                                tray_worker_restart=i['trayWorkerRestart'])
                if i['shippingUpload']:
                    from shipping_upload import observe as observe_upload
                    observe_upload(stack, bus, display, pins, r, out, i['installedBackup'])
                stack.close()
                verify_uninstalled(r)
                return
            tray = out / 'watcher.log'
            peer = checked_start(stack, ['/usr/bin/python3', '-B', '/watcher.py'], tray)
            wait_for(lambda: check_alive(peer, tray) or 'WATCHER_READY' in tray.read_text(), 5, 'Private status watcher unavailable')
            oldlog = out / 'shipping.log'
            old = checked_start(stack, ['flatpak', 'run', '--user', '--branch=master', APP], oldlog)
            xid = wait_for(lambda: check_alive(old, oldlog) or display.visible(), 20, 'Missing original window')
            original = r['original'] = witness(old, window(display, xid), pins, r, out, 'shipping')
            original_lifetime = pidfd(stack, original['gui']['pid'])
            wait_for(lambda: check_alive(old, oldlog) or 'REGISTERED ' in tray.read_text(), 10, 'No original status menu')
            log = out / 'probe.log'
            output = stack.enter_context(log.open('w'))
            probe = subprocess.Popen(['flatpak', 'run', '--user', '--branch=test', probe_app], stdin=subprocess.PIPE, stdout=output, stderr=subprocess.STDOUT, text=True)
            stack.callback(stop, probe)
            stack.callback(probe.stdin.close)
            wait_for(lambda: check_alive(probe, log) or 'WRITER_HELD' in log.read_text().splitlines(), 10, 'Rust writer did not hold its synthetic guard')
            rows = subprocess.check_output(['flatpak', 'ps', '--columns=instance,pid,child-pid,application'], text=True).splitlines()
            instance_row, = [row.split('\t') for row in rows if row.split('\t')[1] == str(probe.pid)]
            instance, wrap, sandbox, app_name = instance_row
            require(app_name == probe_app, 'Unexpected application ID in the process table')
            require(int(wrap) == probe.pid, 'Unexpected probe wrapper')
            children = Path(f'/proc/{sandbox}/task/{sandbox}/children').read_text().split()
            rust, = [Path('/proc') / p for p in children if os.readlink(f'/proc/{p}/exe') == '/app/bin/instance']
            probe_lifetime = pidfd(stack, int(rust.name))
            require(sha(rust / 'exe') == EXPECTED_PROBE, 'Unexpected running probe executable')
            pid_path = [int(p) for p in next(line for line in (rust / 'status').read_text().splitlines() if line.startswith('NSpid:')).split()[1:]]
            info = configparser.ConfigParser(interpolation=None)
            contents = (rust / 'root/.flatpak-info').read_bytes()
            (out / 'probe.flatpak-info').write_bytes(contents)
            info.read_string(contents.decode())
            require(info['Application']['name'] == probe_app and info['Instance']['branch'] == 'test' and
                    info['Instance']['app-commit'] == installed['commit'] and info['Instance']['instance-id'] == instance,
                    'Rust process is outside the installed probe ref')
            directory = re.fullmatch(r'XDG_RUNTIME_DIR (\d+) (\d+) (\d+)', log.read_text().splitlines()[0])
            require(directory, 'Missing in-sandbox runtime directory readback')
            dirs = [int(directory[1]), int(directory[2])]
            subject = r['probe'] = dict(gui=identity(int(rust.name)), namespacePids=pid_path, instance=instance,
                                       namespaces={n: os.readlink(rust / 'ns' / n) for n in ('pid', 'mnt', 'net')},
                                       runtimeDirectory=dirs, runtimeMode=directory[3], normalEndpoint=log.read_text().splitlines()[1],
                                       flatpakPs=rows)
            shipping_proc = Path('/proc') / str(original['gui']['pid']) / 'root'
            socket_path = shipping_proc / original['paths']['XDG_RUNTIME_DIR'].lstrip('/') / 'immich-folder-watch.sock'
            original_socket = socket_path.lstat()
            r['originalEndpoint'] = [original_socket.st_dev, original_socket.st_ino]
            r['firstAndSecondStillRunning'] = [not bool(original_lifetime.poll(0)), not bool(probe_lifetime.poll(0))]
            r['unchangedGuiIdentity'] = [identity(original['gui']['pid']) == original['gui'], identity(int(rust.name)) == subject['gui']]
            r['originalEndpointIsSocket'] = stat.S_ISSOCK(original_socket.st_mode)
            require(r['originalEndpointIsSocket'] and directory[3] == '700' and all(r['firstAndSecondStillRunning'])
                    and all(r['unchangedGuiIdentity']), 'The original socket and both exact native processes must still be present')
            verify_paths(i['sameId'], original['directoryIdentity']['XDG_RUNTIME_DIR'], dirs, r['originalEndpoint'], subject['normalEndpoint'])
            verify_siblings(r['namespaces'], original, subject)
            r['sameEndpointObserved'] = i['sameId']
            r['outcome'] = 'From both live NSpid paths and their distinct PID namespaces, the sibling peer has no positive local PID. '
            r['outcome'] += 'The reviewed activation requires an authenticated positive PID. No connection was attempted.'
            probe.stdin.write('RELEASE\n')
            probe.stdin.flush()
            r['probeExit'] = probe.wait(timeout=8)
            r['probeExitedBeforeOriginalQuit'] = bool(probe_lifetime.poll(1000)) and not original_lifetime.poll(0)
            from gui_refusal import quit_shipping
            r['originalQuit'] = quit_shipping(bus, old, original_lifetime, original, out)
            r['originalExit'] = r['originalQuit']['exit']
            r['originalNativeExited'] = bool(original_lifetime.poll(1000))
            require(r['originalNativeExited'] and r['probeExitedBeforeOriginalQuit'] and r['originalExit'] == r['probeExit'] == 0 and 'WRITER_RELEASED' in log.read_text().splitlines(), 'Original or probe did not quit normally')
            wait_for(lambda: not subprocess.check_output(['flatpak', 'ps', '--columns=application'], text=True, timeout=3).strip(), 6, 'Installed instance remained after quit')
        verify_uninstalled(r)
    except Exception as error:
        r['error'] = str(error)
        raise
    finally:
        save(out / 'result.json', r)


if __name__ == '__main__':
    if sys.argv[1:] == ['--inside']:
        inside()
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        mode = parser.add_mutually_exclusive_group(required=True)
        mode.add_argument('--same-id', action='store_true')
        mode.add_argument('--different-id', action='store_true')
        mode.add_argument('--gui-build', type=Path)
        parser.add_argument('--inventory-subject', type=Path)
        parser.add_argument('--tray-worker-restart', action='store_true')
        parser.add_argument('--shipping-upload', action='store_true')
        parser.add_argument('--rust-backup', type=Path)
        runtime = parser.add_mutually_exclusive_group()
        runtime.add_argument('--hosted-runtime', type=Path)
        runtime.add_argument('--local-runtime-update', action='store_true',
                             help='Use the pinned updated local x64 Flatpak Platform and GL deployments.')
        args = parser.parse_args()
        if (args.inventory_subject or args.hosted_runtime) and not args.gui_build:
            parser.error('The inventory subject and hosted runtime options require --gui-build')
        if args.shipping_upload and not args.inventory_subject:
            parser.error('--shipping-upload requires --inventory-subject')
        if args.tray_worker_restart and not args.inventory_subject:
            parser.error('--tray-worker-restart requires --inventory-subject')
        if args.rust_backup and not args.shipping_upload:
            parser.error('--rust-backup requires --shipping-upload')
        outer(not args.different_id, args.gui_build, args.inventory_subject, args.shipping_upload,
              args.rust_backup, args.hosted_runtime, args.tray_worker_restart, local_runtime_update=args.local_runtime_update)
