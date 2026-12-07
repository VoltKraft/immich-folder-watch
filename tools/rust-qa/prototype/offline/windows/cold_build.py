"""Run a cold, serial native Windows build inside the disposable offline guest."""
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tarfile
import zipfile

REVISION = '6dc70469977e364a35faf196b97430897ff9f048'
PACKAGE = '3ae545dd2ea8533ea7365c0a47857fb12cb3d5c9ed310f299c261720123056f0'
SDK = '10.0.26100.0'
TARGET = 'x86_64-pc-windows-msvc'


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def package(project, programs, kit, work, env):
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
                    '--notices', project / 'artifacts/rust/combined-profile/qualified-notices-7517e3b/first/windows-x64.zip',
                    '--output', work / 'portable'], cwd=project, env=env, check=True)
    artifact = work / 'portable/immich-folder-watch-windows-x64.zip'
    original = read(kit / 'reference/portable-package.json')
    with zipfile.ZipFile(artifact) as packed:
        members = {n.rsplit('/',1)[1]:hashlib.sha256(packed.read(n)).hexdigest() for n in packed.namelist()}
    members.pop('SHA256SUMS')
    actual = sha(artifact)
    return dict(expected=PACKAGE, actual=actual, identical=actual==PACKAGE,
                sameUncompressedMembers=members==original['entries'],
                differentMembers=sorted(n for n in members.keys() | original['entries'].keys()
                                        if members.get(n) != original['entries'].get(n)))


def main(media, work):
    if os.name != 'nt' or platform.machine().lower() not in ('amd64','x86_64'):
        raise ValueError('Run the build inside native Windows x64')
    if set(p.name.lower() for p in work.iterdir()) != {'python'}:
        raise ValueError('Expected only the freshly extracted private Python in the workspace')
    record = read(media/'inputs.json')
    if record['revision'] != REVISION:
        raise ValueError('The source kit belongs to another build')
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
    subprocess.run([sys.executable,'-B',kit/'replay.py','--work',build,'--compile'],cwd=work,env=env,check=True)
    programs = read(build/'pe-comparison.json')
    if set(programs) != {'worker','starter','desktop'} or not all(p['identical'] for p in programs.values()):
        raise ValueError('At least one native executable differs from the original')
    result = package(build/'project',build/'programs',kit,work,env)
    with (work/'result.json').open('x') as stream:
        json.dump(dict(revision=REVISION, cpu=platform.machine(), compilerJobs=1, programs=programs,
                       sourcesSha256=sha(build/'sources.json'), tools=tools_used, package=result),stream,indent=2)
    if not result['identical'] or not result['sameUncompressedMembers']:
        raise SystemExit('Rebuilt portable ZIP differs; see result.json and the original source kit')
    print(work/'result.json')


if __name__ == '__main__':
    main(Path(__file__).resolve().parent,Path(sys.argv[1]).resolve())
