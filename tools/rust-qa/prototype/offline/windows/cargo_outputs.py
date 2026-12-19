"""Compare two returned Cargo outputs with the verified Windows compiler and COFF receipts."""
import json
import re
import zipfile

from coff_inputs import archive_members, sha

REVISION = 'd0e8d92e854256ad7416fcade700aa41049c9293'
REVISIONS = (REVISION, 'bcb582c189ec9a4f81e98ce75241614e716cdd5d', '6db1b8ece884a478711654c55f791936b1730699',
             '56a250079d0ebbe4f2751c9714648ad801ea706e')
TARGET = 'x86_64-pc-windows-msvc'
LIBRARIES = {'desktop': ('presser', '0.3.1', []), 'worker': ('libc', '0.2.191', ['default', 'std'])}
FILES = {name + suffix for name, _, _ in LIBRARIES.values() for suffix in ('.rlib', '.d', '.json')}


def verify_role(directory, role, index, revision=REVISION):
    """Keep target outputs separate from host units and archives in the final link."""
    name, version, features = LIBRARIES[role]
    compiler = json.loads((directory / (role + '.json')).read_bytes())
    units = compiler['compilerUnits']
    libraries = [u for u in units['units'] if u['targetName'] == name and u['kinds'] == ['lib']
                 and u['compiledFor'] == [TARGET]]
    if (revision not in REVISIONS or compiler['revision'] != revision
            or compiler['target'] != TARGET or units['target'] != TARGET
            or libraries != [dict(package=f'{name} v{version}', targetName=name, kinds=['lib'],
                                  features=features, compiledFor=[TARGET])]):
        raise ValueError('Missing or ambiguous target library for ' + role)

    fingerprint = directory / (name + '.json')
    if json.loads(json.loads(fingerprint.read_bytes())['features']) != features:
        raise ValueError('Different target library features for ' + role)
    deps = directory / (name + '.d')
    # Rust dep-info lists separate rules for the .d, .rlib and .rmeta outputs.
    # Ignore drive letters and roots, which can be remapped in these builds.
    rules = [line.partition(': ') for line in re.sub(r'[\\/]+', '/', deps.read_text(encoding='utf-8')).splitlines()]
    targets = [(path, sources) for path, separator, sources in rules if separator and path.endswith('.rlib')]
    if len(targets) != 1:
        raise ValueError('Missing or ambiguous archive in dep-info for ' + role)
    path, sources = targets[0]
    if (not re.search(rf'(?:^|/){TARGET}/release/build/{name}/([0-9a-f]{{16}})/out/lib{name}-\1\.rlib$', path)
            or not any(p.endswith(f'/{name}-{version}/src/lib.rs') for p in sources.split())):
        raise ValueError('Wrong target path or source in dep-info for ' + role)
    archive = directory / (name + '.rlib')
    digest = sha(archive)
    members = archive_members(archive)
    if sum(m['name'] == 'lib.rmeta' and m['bytes'] > 0 for m in members) != 1:
        raise ValueError('Expected Cargo metadata in ' + name)
    files = index['files']
    if not files or any(row['sha256'] == digest or key.rsplit('/', 1)[-1].lower().startswith('lib' + name + '-')
                        for key, row in files.items()):
        raise ValueError('Expected no matching target archive in the captured COFF inputs for ' + role)
    return dict(unit=libraries[0], library=path.rsplit('/', 1)[-1], sha256=digest, members=members,
                fingerprintSha256=sha(fingerprint), depInfoSha256=sha(deps), capturedFiles=len(files),
                inCoffCapture=False)


def verify(directory, revision=REVISION):
    """Use only the closed-disk files already checked against COM1 and the package."""
    with zipfile.ZipFile(directory / 'coff.zip') as archive:
        return {role: verify_role(directory, role, json.loads(archive.read(role + '/index.json')), revision)
                for role in LIBRARIES}
