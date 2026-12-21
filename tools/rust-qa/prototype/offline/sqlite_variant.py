"""Exercise a filtered SQLite source build against the e2845a6c persistence contract."""
import argparse
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tomllib
import zipfile

search = sys.path[:]
try:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import sqlite_recipient as sqlite
finally:
    sys.path[:] = search

WORKSPACE = 'b41bb7a59b213a36cfe7fb9b73f9304be127e2dce1b7be6f02af1189cae9188e'
VENDOR = 'artifacts/rust/workspace-sources/8b43400a9b4ff6882ab8ffdc9fc49aacc357d1c34d4f7023f4e285199a7e9937/vendor'
HYPER = 'artifacts/rust/realtime-sources/hyper-util'
CRATE = 'libsqlite3-sys-0.40.0'
BASE = '2026-10-16 14:45:20 ' + sqlite.CHECKIN.decode()
ALT = BASE[:-4] + 'alt1'
BINDINGS = 'sqlite3/bindgen_bundled_version.rs'
RUST_BINDINGS = 'a25057a06d8cb5053a61c8f0ff746cc3d81b3bd778fbd3199ba12c8a6ee2945d'
SCHEMA = 'crates/ifw-persistence/src/schema.rs'
SCOPE = ('rust/Cargo.toml', 'rust/Cargo.lock', 'rust/.cargo/config.toml', 'rust/crates',
         'rust/apps/immich-folder-watch/Cargo.toml', 'rust/tests/fixtures',
         'tools/rust-qa/yaml/Cargo.toml', 'tools/rust-qa/yaml/src')

# Reuse a single synthetic file, first created by the original build.
PROBE = r'''
use ifw_persistence::{Snapshot, SnapshotError};
use rusqlite::{Connection, ffi};
use std::env;

#[test]
fn variant_contract() {
    let path = env::temp_dir().join("variant.db");
    let phase = env::var("PHASE").unwrap();
    let db = Connection::open(&path).unwrap();
    if phase == "product" {
        db.execute_batch(include_str!("../../../tests/fixtures/legacy/linux/sqlite/sensitive.sql")).unwrap();
    }
    let id: String = db.query_one("SELECT sqlite_source_id()", [], |r| r.get(0)).unwrap();
    assert_eq!(id, env::var("RUNTIME_ID").unwrap());
    assert_eq!(ffi::SQLITE_SOURCE_ID.to_str().unwrap(), env::var("BINDING_ID").unwrap());
    assert_eq!(rusqlite::version_number(), ffi::SQLITE_VERSION_NUMBER);
    assert_eq!(rusqlite::version(), "3.54.1");
    assert!(db.db_config(rusqlite::config::DbConfig::SQLITE_DBCONFIG_DEFENSIVE).unwrap());
    let options: bool = db.query_one(
        "SELECT sqlite_compileoption_used('OMIT_LOAD_EXTENSION')
         AND sqlite_compileoption_used('ENABLE_DBPAGE_VTAB')
         AND NOT sqlite_compileoption_used('ENABLE_LOAD_EXTENSION')", [], |r| r.get(0)).unwrap();
    assert!(options);
    let status: String = db.query_one("PRAGMA integrity_check", [], |r| r.get(0)).unwrap();
    assert_eq!(status, "ok");
    drop(db);
    if phase == "product" || phase == "trial" {
        assert!(Snapshot::open(&path).unwrap().has_account_status_table());
    } else {
        assert_eq!(Snapshot::open(&path).err(), Some(SnapshotError::UnqualifiedBuild));
    }
}
'''


def verify(ok, label):
    if not ok:
        raise ValueError(label)


def project_files(root):
    data = io.BytesIO()
    with zipfile.ZipFile(data, 'w') as archive:
        for name in SCOPE:
            item = root / name
            paths = [item] if item.is_file() else sorted(item.rglob('*'))
            for path in paths:
                if path.is_file():
                    archive.writestr(zipfile.ZipInfo(path.relative_to(root).as_posix()), path.read_bytes())
    return data.getvalue()


def filtered_files(data, crate):
    verify(sqlite.sha(data) == sqlite.FILTERED, 'Unexpected filtered ZIP')
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        count, omitted = sqlite.verify_manifest(archive, True)
    verify(count == 2249 and len(omitted) == 38, 'Unexpected SQLite file set')
    return sqlite.expected_files(sqlite.crate_files(crate), omitted)


def check_lock(before, after):
    packages = [item for item in before['package'] if item['name'] == 'libsqlite3-sys']
    verify(len(packages) == 1 and packages[0].get('checksum') == sqlite.CRATE, 'Unexpected original lock')
    original = packages[0]
    local = {key: value for key, value in original.items() if key not in ('source', 'checksum')}
    expected = [local if item is original else item for item in before['package']]
    verify(dict(before, package=expected) == after, 'Unexpected changes to Cargo lock')


def trial_constant(original, header):
    # Both Rust consumers must describe the actual, unchanged generator output.
    ids = re.findall(rb'^#define SQLITE_SOURCE_ID +"([^"]+)"$', header, re.MULTILINE)
    verify(ids == [ALT.encode()] and original.count(BASE.encode()) == 1, 'Unexpected SQLite source ID')
    return original.replace(BASE.encode(), ids[0])


def cargo_test(phase):
    full = phase in ('product', 'trial')
    cases = ['--tests'] if full else ['--test', 'sqlite_variant']
    runtime = BASE if phase == 'product' else ALT
    binding = BASE if phase in ('product', 'stale') else ALT
    cmd = ['cargo', 'test', '--offline', '--locked', '-j2', '-p', 'ifw-persistence',
           *cases, '--', '--test-threads=2']
    result = subprocess.run(cmd, env=dict(os.environ, PHASE=phase, RUNTIME_ID=runtime, BINDING_ID=binding),
                            stdout=subprocess.PIPE, text=True)
    if result.returncode:
        print(result.stdout[-4000:], file=sys.stderr)
        result.check_returncode()
    passed = re.findall(r'^test result: ok\. (\d+) passed; 0 failed; 0 ignored;', result.stdout, re.M)
    verify('test variant_contract ... ok' in result.stdout and
           (len(passed), sum(map(int, passed))) == ((15, 240) if full else (1, 1)),
           'Incomplete persistence tests')
    return dict(phase=phase, runtime=runtime, binding=binding, snapshot='accepted' if full else 'UnqualifiedBuild',
                persistenceTests=239 if full else 0)


def inside():
    # Entire function runs under Bubblewrap with only disposable writable storage.
    subprocess.run(['unzip', '-q', '/input.zip'], check=True)
    data = Path('filtered.zip').read_bytes()
    crate = Path('original.crate').read_bytes()
    expected = filtered_files(data, crate)
    project = Path('project.zip').read_bytes()
    verify(sqlite.sha(project) == WORKSPACE, 'Unexpected project inputs')
    subprocess.run(['unzip', '-q', 'project.zip'], check=True)
    subprocess.run(['unzip', '-q', 'filtered.zip'], check=True)
    subprocess.run(['tar', 'xf', 'original.crate'], check=True)
    # Use the same source rule as sqlite_recipient without configure or its helpers.
    Path('build').mkdir()
    subprocess.run(['make', '-f', '/tmp/sqlite-src-3540100/Makefile.linux-generic',
                    'TOP=/tmp/sqlite-src-3540100', 'B.tclsh=/usr/bin/tclsh', '-j2', 'sqlite3.c'],
                   cwd='build', stdout=sys.stderr, check=True)
    local = Path(CRATE).resolve()
    for name in sqlite.FILES:
        built = (Path('build') / name).read_bytes()
        verify(built == expected[name], f'Unexpected generated {name}')
        (local / 'sqlite3' / name).write_bytes(built)
    header = (local / 'sqlite3/sqlite3.h').read_bytes()
    bindings = local / BINDINGS
    verify(sqlite.sha(bindings.read_bytes()) == RUST_BINDINGS, 'Unexpected bundled Rust bindings')
    os.chdir('rust')
    Path('crates/ifw-persistence/tests/sqlite_variant.rs').write_text(PROBE)
    before = tomllib.loads(Path('Cargo.lock').read_text())
    reports = [cargo_test('product')]
    # Use a local path patch for the variant. Keep the vendor and its checksums read-only.
    with Path('.cargo/config.toml').open('a') as config:
        config.write(f'\nlibsqlite3-sys = {{ path = "{local}" }}\n')
    subprocess.run(['cargo', 'update', '--offline', '-p', 'libsqlite3-sys'], check=True)
    check_lock(before, tomllib.loads(Path('Cargo.lock').read_text()))
    reports.append(cargo_test('stale'))
    bindings.write_bytes(trial_constant(bindings.read_bytes(), header))
    # build.rs watches sqlite3.c but copies this Rust file without watching it.
    # Compile the corrected pair in a new directory within the disposable build.
    os.environ['CARGO_TARGET_DIR'] = '/tmp/fresh-pair'
    reports.append(cargo_test('rejected'))
    schema = Path(SCHEMA)
    schema.write_bytes(trial_constant(schema.read_bytes(), header))
    reports.append(cargo_test('trial'))
    print(json.dumps(dict(generated={n: sqlite.sha(data) for n, data in expected.items()},
                          bindingSha256=sqlite.sha(bindings.read_bytes()),
                          schemaSha256=sqlite.sha(schema.read_bytes()), tests=reports), indent=2))


def command(root):
    script = Path(__file__).resolve()
    args = ['/usr/bin/bwrap', '--unshare-all', '--die-with-parent', '--new-session', '--clearenv',
            '--setenv', 'HOME', '/tmp', '--setenv', 'PATH', '/toolchain/bin:/usr/bin:/bin',
            '--setenv', 'LC_ALL', 'C', '--setenv', 'CARGO_HOME', '/tmp/cargo',
            '--setenv', 'CARGO_NET_OFFLINE', 'true', '--setenv', 'CARGO_PROFILE_TEST_DEBUG', '0',
            '--setenv', 'CARGO_INCREMENTAL', '0', '--ro-bind', '/usr', '/usr',
            '--ro-bind', '/etc/alternatives', '/etc/alternatives', '--ro-bind', '/etc/ld.so.cache',
            '/etc/ld.so.cache', '--symlink', 'usr/bin', '/bin', '--symlink', 'usr/lib', '/lib',
            '--symlink', 'usr/lib64', '/lib64', '--tmpfs', '/tmp', '--proc', '/proc', '--dev', '/dev',
            '--ro-bind', str(root / 'artifacts/rust/toolchain'), '/toolchain']
    for name in (VENDOR, HYPER):
        args += ['--ro-bind', str(root / name), '/tmp/' + name]
    for path in (script, script.with_name('sqlite_recipient.py')):
        args += ['--ro-bind', str(path), '/qa/' + path.name]
    return args + ['--ro-bind-data', '0', '/input.zip', '--chdir', '/tmp', '--',
                   '/usr/bin/python3', '-IB', '-c',
                   'import sys; sys.path.insert(0,"/qa"); import sqlite_variant; sqlite_variant.inside()']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('filtered', type=Path)
    parser.add_argument('crate', type=Path)
    parser.add_argument('--root', type=Path, default=Path.cwd())
    args = parser.parse_args()
    root = args.root.resolve()
    project = project_files(root)
    verify(sqlite.sha(project) == WORKSPACE, 'Unexpected project inputs')
    data = io.BytesIO()
    with zipfile.ZipFile(data, 'w') as archive:
        archive.writestr('project.zip', project)
        archive.writestr('filtered.zip', args.filtered.read_bytes())
        archive.writestr('original.crate', args.crate.read_bytes())
    subprocess.run(command(root), input=data.getvalue(), env={}, check=True, timeout=600)


if __name__ == '__main__':
    main()
