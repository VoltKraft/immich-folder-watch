"""Run a cold, serial native Windows build inside the disposable offline guest."""
import hashlib
import json
import os
from pathlib import Path
import platform
import runpy
import shutil
import subprocess
import sys
import tarfile
import zipfile

REVISION = '6dc70469977e364a35faf196b97430897ff9f048'
PACKAGE = '3ae545dd2ea8533ea7365c0a47857fb12cb3d5c9ed310f299c261720123056f0'
CURRENT = '170eb55a178f121aa570d42730b572cfc4bf9093'
PACKAGE_REFERENCES = {
    REVISION: ('d0bc1c972efab8fd395c7c4810564ec3f1748e53cf08d632427a6890773a907a', PACKAGE),
    '589014bd62d2fed1c67958b826e7429aeced0bf1': (
        '844f61cf10935643b015247f5f705a44665268c18537da030edfa76270eb7008',
        '2aae8a7b1de30c0b4a03389c8b4e2bb9022b8045b4a3af4c66dec699aae08bab'),
    CURRENT: ('4f3164164d952f8c597d7bdb4e6c13c4adc195fe4d463f1989144a515a59e18d',
              'b8fa6dcfc16b6400d06d31f4da1ab8de7a82872d492c2953077ff629b9643db8'),
}
SDK = '10.0.26100.0'
TARGET = 'x86_64-pc-windows-msvc'


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def qualified_package(kit, candidate=None):
    source = kit / 'reference/portable-package.json'
    original = read(source)
    if candidate is None:
        if original['revision'] not in PACKAGE_REFERENCES:
            raise ValueError('Unknown portable build')
        receipt, expected = PACKAGE_REFERENCES[original['revision']]
        matched = original.get('byteIdentical') is True
    else:
        # These pins come from the supervisor-bound DVD manifest, separate
        # from the kit. The two assemblies used one pair of compiler jobs.
        receipt, expected = candidate['reference'], candidate['portable']
        matched = (original['revision'] == candidate['revision'] and
                   original.get('comparison') == 'two portable assemblies from one compiler pair')
    if (sha(source) != receipt or not matched
            or original['packageSha256'] != expected or original['repeatSha256'] != expected):
        raise ValueError('Expected the original qualified portable package receipt')
    return original


def package(project, programs, kit, work, env, *, candidate=None, inventory=None):
    original = qualified_package(kit, candidate)
    if candidate is None:
        inventory = project / 'artifacts/rust/combined-profile/qualified-notices-7517e3b/first/windows-x64.zip'
    elif inventory is None or inventory.name != 'inventory.json':
        raise ValueError('Expected the reviewed candidate inventory')
    names = [('desktop', [('immich-folder-watch.exe', 'compiler.json')]),
             ('worker', [('immich-folder-watch-worker.exe', 'build.json'),
                         ('Start-Immich-Folder-Watch.exe', 'launcher-compiler.json')])]
    archives = {}
    for role, files in names:
        archives[role] = work / (role + '.zip')
        with zipfile.ZipFile(archives[role], 'x') as out:
            for image, record in files:
                for name in (image, record):
                    out.write(programs / name, name)
    qa = project / 'tools/rust-qa/prototype'
    subprocess.run([sys.executable, '-B', qa / 'package.py', 'windows-x64',
                    '--desktop', archives['desktop'], '--worker', archives['worker'],
                    '--notices', inventory,
                    '--output', work / 'portable'], cwd=project, env=env, check=True)
    artifact = work / 'portable/immich-folder-watch-windows-x64.zip'
    with zipfile.ZipFile(artifact) as packed:
        members = {n.rsplit('/',1)[1]:hashlib.sha256(packed.read(n)).hexdigest() for n in packed.namelist()}
    members.pop('SHA256SUMS')
    actual = sha(artifact)
    expected = original['packageSha256']
    return dict(expected=expected, actual=actual, identical=actual==expected,
                sameUncompressedMembers=members==original['entries'],
                differentMembers=sorted(n for n in members.keys() | original['entries'].keys()
                                        if members.get(n) != original['entries'].get(n)))


def compile_captured(kit, work):
    """Run the immutable source-kit compiler and relink each captured final Cargo image."""
    import guest_checkout
    from coff_inputs import index

    replay = runpy.run_path(str(kit/'replay.py'))
    manifest = replay['check_kit'](kit)
    record = read(Path(__file__).with_name('inputs.json'))
    revision = record['revision']
    if (revision not in guest_checkout.CANDIDATES or manifest['revision'] != revision
            or qualified_package(kit, record['candidate'])['revision'] != revision):
        raise ValueError('The source kit and package reference must identify this build')
    work.mkdir()
    project, worker, gui, sources = guest_checkout.prepare(kit, work, revision)
    (work/'sources.json').write_text(json.dumps(sources, indent=2)+'\n', encoding='utf-8')
    # Use the ordinary product workflow's target layout and a private GUI vendor
    # with the same r/registry, h, t structure as gui/windows_build.py.
    from gui.startup import vendor
    from prototype import windows_codegen
    gui_private = work/'gui'
    (gui_private/'r').mkdir(parents=True)
    (work/'registry').rename(gui_private/'r/registry')
    (gui_private/'h').mkdir()
    vendor.configure_cargo_home(gui_private/'h', gui_private/'r/registry/src/reviewed')
    worker = {**worker, 'CARGO_TARGET_DIR':str(project/'artifacts/rust/prototype-worker-build'),
              'LLD_REPRODUCE':str(work/'worker.tar')}
    gui = {**gui, 'CARGO_HOME':str(gui_private/'h'), 'CARGO_TARGET_DIR':str(gui_private/'t'),
           'LLD_REPRODUCE':str(work/'desktop.tar')}
    guest_checkout.observe(project, work, worker, gui, revision)
    pe = replay['native'](project, work, worker, gui, sources)
    (work/'pe-comparison.json').write_text(json.dumps(pe, indent=2)+'\n', encoding='utf-8')
    _, facts, _, linker = windows_codegen.release(worker)
    with zipfile.ZipFile(work/'coff.zip', 'x', compression=zipfile.ZIP_DEFLATED) as evidence:
        for role, name in [('worker','immich-folder-watch-worker.exe'),('desktop','immich-folder-watch.exe')]:
            directory = work/role
            record = index(work/(role+'.tar'), work/'programs'/name, linker, facts['linkerSha256'], directory)
            if record['imageSha256'] != pe[role]['actual']:
                raise ValueError('Captured relink differs from the original native invocation')
            evidence.write(directory/'index.json', role+'/index.json')


def main(media, work):
    if os.name != 'nt' or platform.machine().lower() not in ('amd64','x86_64'):
        raise ValueError('Run the build inside native Windows x64')
    if set(p.name.lower() for p in work.iterdir()) != {'python'}:
        raise ValueError('Expected only the freshly extracted private Python in the workspace')
    record = read(media/'inputs.json')
    for name in ('guest_checkout.py', 'inventory.json', TARGET+'.json'):
        if sha(media/name) != record['files'][name]:
            raise ValueError('Unexpected candidate DVD input: ' + name)
    from guest_checkout import HOSTED, CANDIDATES
    if record['revision'] not in CANDIDATES or record['candidate']['revision'] != record['revision']:
        raise ValueError('The source kit belongs to another build')
    if record.get('hostedCheckout') != str(HOSTED):
        raise ValueError('Unexpected physical checkout path')
    tools = work/'tools'
    tools.mkdir()
    with zipfile.ZipFile(media/'tools.zip') as archive:
        archive.extractall(tools)
    kit = work/'kit'
    kit.mkdir()
    with tarfile.open(media/'sources.tar','r:') as archive:
        archive.extractall(kit,filter='data')
    native = tools/'vc'
    sdk = tools/'sdk'
    rust = tools/'rust'
    vbin = native/'bin/Hostx64/x64'
    sbin = sdk/'bin'/SDK/'x64'
    libs = [native/'lib/x64', sdk/'Lib'/SDK/'ucrt/x64', sdk/'Lib'/SDK/'um/x64']
    headers = [native/'include', *(sdk/'Include'/SDK/d for d in ('ucrt','shared','um','winrt','cppwinrt'))]
    git = tools/'git/cmd'
    py = work/'python'
    system = Path(os.environ['SystemRoot'])
    scratch = work/'temp'
    scratch.mkdir()
    env = {**os.environ, 'PATH':os.pathsep.join(map(str,[rust/'bin', vbin, sbin, git, py, system/'System32', system])),
           'VCINSTALLDIR':str(native), 'VCTOOLSINSTALLDIR':str(native), 'VCTOOLSVERSION':'14.52.37025',
           'VSCMD_ARG_HOST_ARCH':'x64', 'VSCMD_ARG_TGT_ARCH':'x64', 'VSLANG':'1033',
           'WINDOWSSDKDIR':str(sdk), 'WINDOWSSDKVERSION':SDK+'\\',
           'LIB':os.pathsep.join(map(str,libs)), 'INCLUDE':os.pathsep.join(map(str,headers)),
           'TMP':str(scratch), 'TEMP':str(scratch), 'CARGO_BUILD_JOBS':'1', 'CARGO_INCREMENTAL':'0',
           'CARGO_NET_OFFLINE':'true', 'GIT_CONFIG_NOSYSTEM':'1', 'GIT_CONFIG_GLOBAL':'NUL',
           'PYTHONUTF8':'1', 'PYTHONDONTWRITEBYTECODE':'1'}
    for key in ('CC','CFLAGS','CL','_CL_','RUSTFLAGS','CARGO_ENCODED_RUSTFLAGS','RUSTC_WRAPPER','RUSTC_WORKSPACE_WRAPPER'):
        if env.get(key):
            raise ValueError('Unexpected compiler environment override: ' + key)
    tools_used = {}
    for n, directory in [('rustc',rust/'bin'), ('cargo',rust/'bin'), ('cl',vbin), ('lib',vbin),
                         ('link',vbin), ('rc',sbin), ('git',git)]:
        path = directory/(n+'.exe')
        if Path(shutil.which(n+'.exe',path=env['PATH']) or '') != path:
            raise ValueError(f'Native tool absent or at the wrong location: {n}')
        tools_used[n] = sha(path)
    smoke = work/'hello.c'
    smoke.write_text('#include <windows.h>\n#include <stdio.h>\nint main(void){printf("IFW-%u",(unsigned)sizeof(DWORD));return 0;}\n', encoding='ascii')
    subprocess.run([vbin/'cl.exe','/nologo','/MD',str(smoke)],cwd=work,env=env,check=True)
    if subprocess.check_output([work/'hello.exe'],cwd=work,env=env) != b'IFW-4':
        raise ValueError('The staged Visual C++ compiler, headers and CRT did not pass the local native control')
    resource = work/'hello.rc'
    resource.write_text('1 RCDATA { 1, 2, 3 }\n', encoding='ascii')
    subprocess.run([sbin/'rc.exe','/nologo','/fo',str(work/'hello.res'),str(resource)], cwd=work,env=env,check=True)
    if not (work/'hello.res').stat().st_size:
        raise ValueError('The SDK resource compiler did not produce the native smoke-test resource')
    with (work/'compiler-smoke.json').open('x') as out:
        json.dump({'tools':tools_used, 'compilerJobs':1, 'sourceKit':record['files']['sources.tar']},out,indent=2)
    build = work/'build'
    compile_args = [sys.executable, '-B', Path(__file__).resolve(), '--compile', kit, build]
    subprocess.run(compile_args, cwd=work, env=env, check=True)
    programs = read(build/'pe-comparison.json')
    if set(programs) != {'worker','starter','desktop'} or not all(p['identical'] for p in programs.values()):
        raise ValueError('At least one native executable differs from the original')
    result = package(Path(HOSTED),build/'programs',kit,work,env,
                     candidate=record['candidate'], inventory=media/'inventory.json')
    with (work/'result.json').open('x') as stream:
        json.dump(dict(revision=record['revision'], cpu=platform.machine(), compilerJobs=1, programs=programs,
                       sourcesSha256=sha(build/'sources.json'), tools=tools_used, package=result),stream,indent=2)
    if not result['identical'] or not result['sameUncompressedMembers']:
        raise SystemExit('Rebuilt portable ZIP differs; see result.json and the original source kit')
    print(work/'result.json')


if __name__ == '__main__':
    if sys.argv[1:2] == ['--compile']:
        compile_captured(Path(sys.argv[2]).resolve(), Path(sys.argv[3]).resolve())
    else:
        main(Path(__file__).resolve().parent,Path(sys.argv[1]).resolve())
