"""One marked standard-user desktop, one private profile, no installed application."""
import hashlib
import json
import os
from pathlib import Path
import runpy
import stat
import subprocess
import sys

QA = Path(__file__).resolve().parents[3]
CROSS = QA / 'instance/cross-session'
NAME = 'msi-session-endpoint.exe'
ENDPOINT = 'ca193b0fe8ac79452979f956e42a3c248ec250ff8baa4226393d1c9aebe40f21'
SUPPORT = 'c434dd323cd4a33feee594eb0c2825d5403cce9ed34a7da8782ecc06b3bf2cae'
PROFILE = Path('local/Immich Folder Watch')
MARKER = b'synthetic-only\n'
CONFIG = (b'serverApiUrl: "http://127.0.0.1:1/api"\n'
          b'apiKey: "synthetic-installed-upload"\nfolders: []\n')


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def support():
    names = ('fixture', 'batch', 'standard', 'console_levels', 'worker', 'observe', 'existing',
             'msi_sessions', 'config_guard_msi', 'observe_atomic_config')
    paths = [CROSS / (name + '.py') for name in names]
    paths.extend(QA / name for name in ('check-toolchain.py', 'instance/run.py', 'windows-msi-interop/common.py',
                                       'windows-msi-interop/upload/shared.py', 'windows-msi-interop/upload/owners.py'))
    hashes = {p.relative_to(QA).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    require(hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest() == SUPPORT,
            'Changed endpoint observers')
    return hashes


def observers():
    """Use only the existing read-only account, sharing and file-ID observers."""
    paths = support()
    search = sys.path[:]
    try:
        sys.path.insert(0, str(CROSS))
        tools = runpy.run_path(str(CROSS / 'observe_atomic_config.py'))
        from standard import unchanged_authority
        for name in paths:
            if name in ('check-toolchain.py', 'instance/run.py', 'instance/cross-session/observe_atomic_config.py'):
                continue
            require(Path(sys.modules[Path(name).stem].__file__).resolve() == QA / name, 'Wrong observer import')
        require(Path(tools['instance'].__file__).resolve() == QA / 'instance/run.py', 'Wrong child observer')
        tools['unchanged'] = unchanged_authority
        return tools
    finally:
        sys.path[:] = search


def regular(path):
    for parent in (path, *path.parents):
        info = parent.lstat()
        attributes = getattr(info, 'st_file_attributes', 0)
        require(not stat.S_ISLNK(info.st_mode) and not attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT,
                'Unexpected link or reparse point')


def guest(endpoint, output):
    require(sys.platform == 'win32' and not os.environ.get('GITHUB_ACTIONS')
            and not os.environ.get('RUNNER_ENVIRONMENT'), 'Use the local Windows Server 2025 x64 VM')
    tools = observers()
    require(runpy.run_path(str(QA / 'check-toolchain.py'))['native_architecture']() == 'x86_64'
            and sys.getwindowsversion().build == 26100 and sys.getwindowsversion().product_type == 3,
            'Use the local Windows Server 2025 x64 VM')
    home = Path(r'C:\Users\ifw-test')
    require(os.environ.get('COMPUTERNAME', '').upper() == 'IFW-QA25' and os.environ.get('USERNAME', '').lower() == 'ifw-test'
            and Path(os.environ['USERPROFILE']) == home and Path(os.environ['LOCALAPPDATA']) == home / 'AppData/Local'
            and output.is_absolute() and output.is_relative_to(home) and '..' not in output.parts
            and endpoint.is_absolute() and endpoint.name == NAME, 'Use the dedicated standard account and local paths')
    regular(output.parent)
    regular(endpoint)
    require(hashlib.sha256(endpoint.read_bytes()).hexdigest() == ENDPOINT, 'Changed endpoint')
    accounts = tools['Accounts']()
    sid, _, own = accounts.identify(os.getpid())
    desktop = tools['interactive'](own)
    marker = tools['ADMIN'] / 'marker.txt'
    regular(marker)
    require(own['elevationType'] == 1 and desktop['connectionState'] == 0
            and marker.read_bytes() == f'IFW disposable installed MSI session test\n{sid}\n'.encode('ascii'),
            'Missing active marked standard desktop')
    return tools, accounts, sid, own


def release(child, event):
    child.send('RELEASE')
    child.expect(event)
    child.success()
    child.expect(None)  # EOF, no additional activation or hold event
    return child.proc.returncode


def trial(endpoint, output, tools, accounts, sid, own):
    session = own['sessionId']
    profile = output / PROFILE
    profile.mkdir(parents=True, exist_ok=False)
    (profile / '.ifw-instance-fixture').write_bytes(MARKER)
    config = profile / 'config.yaml'
    config.write_bytes(CONFIG)
    env = dict(os.environ, LOCALAPPDATA=str(profile.parent))
    child_class = tools['instance'].Child

    def participant(child):
        identity = tools['ordinary'](accounts, child.proc.pid, sid, endpoint, session)
        require(tools['unchanged'](identity, own), 'Changed desktop authority')
        return identity['pid']

    with child_class([endpoint], output, env) as primary:
        admission = primary.events.get(timeout=30)
        require(admission == f'SESSION_MUTEX session={session} created=true', 'Unexpected primary')
        primary.expect('RUST_PRIMARY')
        primary_pid = participant(primary)
        duplicate = subprocess.run([endpoint], cwd=output, env=env, stdin=subprocess.DEVNULL,
                                   capture_output=True, timeout=15)
        require(duplicate.returncode == 1 and b'existing session primary' in duplicate.stderr
                and duplicate.stdout.splitlines() == [f'SESSION_MUTEX session={session} created=false'.encode()],
                'Unexpected second launch')
        primary_exit = release(primary, 'RUST_RELEASED')

    before = tools['file_id'](config)
    with child_class([endpoint, '--hold-synthetic-config'], output, env) as guard:
        held = guard.events.get(timeout=30)
        require(held == f"CONFIG_HELD volume={before['volume']} id={before['id']}", 'Different native file ID')
        guard_pid = participant(guard)
        read = tools['sharing_violation'](config, 0x80000000)
        write = tools['sharing_violation'](config, 0x40000000)
        guard_exit = release(guard, 'CONFIG_RELEASED')
    # A real read/write open after orderly release must leave the fixture unchanged.
    with config.open('r+b') as stream:
        require(stream.read() == CONFIG, 'Changed released configuration')
    return dict(endpointSha256=ENDPOINT, support=support(), session=session,
                primaryPid=primary_pid, guardPid=guard_pid,
                primary=[admission, 'RUST_PRIMARY', 'RUST_RELEASED'], primaryExit=primary_exit,
                duplicate=duplicate.stdout.decode('ascii').splitlines(), duplicateExit=duplicate.returncode,
                guard=[held, 'CONFIG_RELEASED'], guardExit=guard_exit, readError=read, writeError=write,
                before=before, after=tools['file_id'](config))


def verify(endpoint_sha, output):
    """Check the private record and exact synthetic bytes on any host, without running a program."""
    require(endpoint_sha == ENDPOINT, 'Unexpected endpoint digest')
    profile = output / PROFILE
    for path in (profile / '.ifw-instance-fixture', profile / 'config.yaml', output / 'result.json'):
        regular(path)
    require((profile / '.ifw-instance-fixture').read_bytes() == MARKER
            and (profile / 'config.yaml').read_bytes() == CONFIG, 'Wrong synthetic profile')
    data = (output / 'result.json').read_bytes()
    record = json.loads(data)
    require(record['support'] == support(), 'Changed supporting observer')
    require(all(type(record[k]) is int for k in ('primaryExit', 'duplicateExit', 'guardExit', 'readError', 'writeError')),
            'Invalid result codes')
    session = record['session']
    require(record['endpointSha256'] == endpoint_sha and all(type(n) is int and 0 < n < 2**32
            for n in (session, record['primaryPid'], record['guardPid'])), 'Wrong endpoint or session')
    require(record['primary'] == [f'SESSION_MUTEX session={session} created=true', 'RUST_PRIMARY', 'RUST_RELEASED']
            and record['duplicate'] == [f'SESSION_MUTEX session={session} created=false']
            and record['primaryExit'] == 0 and record['duplicateExit'] == 1, 'Unexpected admission or release')
    identity = record['before']
    volume, number = identity['volume'], identity['id']
    require(type(volume) is int and 0 < volume < 2**64 and type(number) is int and 0 < number < 2**128
            and identity['raw'] == (volume.to_bytes(8, 'little') + number.to_bytes(16, 'little')).hex()
            and identity == record['after'], 'Different file identity')
    require(record['guard'] == [f'CONFIG_HELD volume={volume} id={number}', 'CONFIG_RELEASED']
            and record['guardExit'] == 0 and record['readError'] == record['writeError'] == 32,
            'Expected exclusive hold and orderly release')
    return dict(endpointSha256=ENDPOINT, resultSha256=hashlib.sha256(data).hexdigest(),
                sameSessionRefusal=True, exclusiveConfig=True, crossSessionTested=False, installedMsiTested=False)


def run(endpoint, output):
    context = guest(endpoint, output)
    output.mkdir(exist_ok=False)
    record = trial(endpoint, output, *context)
    with (output / 'result.json').open('xb') as stream:
        stream.write((json.dumps(record, indent=2, sort_keys=True) + '\n').encode())
    return verify(ENDPOINT, output)
