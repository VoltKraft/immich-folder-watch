"""Verify the downloaded MSI itself before accepting the companion as installer evidence."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import uuid

import candidate
import inventory
import msi_layout
from license_review import digest, encode, require
from schema_scope import file_hash
from validation_readback import members

# Reproduced from both authenticated targets at 6860e960 and e2845a6c.
# A change to the schema, wording, actions or packaging requires a new review.
TABLES = '521cbe6ceccb5de3cb24500a8e0c45dd0af719200ef4383cfb266310c4d14624'
STRINGS = {
    'x64': '11e3a5d4f78934edf582035bc0596db42bee6bb394d2e8284b1c2a2ede018b88',
    'arm64': '7c132cc316f01949d0a14fd7b37185c455a2c642d1020d02e6a683693cc3aec4',
}
FILES = '378e770c386b8078a844bcbb14beeed5fe5d627118b152d3ef47df5b61aa0bcb'
CAB = 'prototype.cab'


def identity(facts):
    family = candidate.FAMILIES[facts['architecture']]
    recipe = {k: v for k, v in facts.items() if k not in ('packageCode', 'sha256', 'repeatedSha256')}
    product = uuid.uuid5(family, 'product ' + facts['revision'])
    package = uuid.uuid5(family, json.dumps(recipe, sort_keys=True))
    require(facts['upgradeCode'] == str(family) and facts['productCode'] == '{' + str(product).upper() + '}'
            and facts['packageCode'] == '{' + str(package).upper() + '}', 'Different MSI recipe identifiers')


def fixed(streams, facts):
    """Check physical names and references before msiinfo exports any table with binary data."""
    other = {CAB, inventory.GUARD_STREAM, msi_layout.SUMMARY, '!_StringPool', '!_StringData', '!File', '!MsiFileHash'}
    stable = {k[1:]: digest(v) for k, v in streams.items() if k not in other and k.startswith('!')}
    require(len(streams) == 27 and other <= streams.keys() and len(stable) == 20
            and digest(encode(stable)) == TABLES, 'Different fixed installer database tables')
    ids = msi_layout.indexes(streams['!_StringPool'], streams['!_StringData'])
    variable = {facts['version']: '<version>', facts['productCode']: '<product>'}
    normal = {variable.get(k, k): v for k, v in ids.items()}
    require(variable.keys() <= ids.keys() and len(normal) == len(ids) == 234
            and digest(encode(normal)) == STRINGS[facts['architecture']], 'Different installer string assignments')


def files(rows, hashes, contents):
    """The size and four compatibility fields are the only variable data in the two file tables."""
    stable = [{k: v for k, v in r.items() if k != 'FileSize'} for r in rows]
    require(digest(encode(sorted(stable, key=lambda r: r['File']))) == FILES, 'Different installer file selection')
    sizes = {r['File']: int(r['FileSize']) for r in rows}
    require(len(rows) == len(sizes) == 12 and sizes == {k: len(v) for k, v in contents.items()},
            'Different cabinet files or lengths')
    expected = {name: file_hash(data) for name, data in contents.items()}
    actual = {r['File_']: tuple(r['HashPart' + str(i)] for i in range(1, 5)) for r in hashes}
    require(len(actual) == len(hashes) and actual == expected and all(r['Options'] == '0' for r in hashes),
            'Different MSI file hash records')


def compare(report, facts, installed, guard, entries):
    receipt = facts['processGuard']
    action = dict(stream=inventory.GUARD_STREAM, sha256=digest(guard), entryPoints=entries,
                  sourceCommit=facts['revision'], sourceSha256=receipt['sourceSha256'],
                  builderSha256=receipt['builderSha256'], license=inventory.PROJECT_LICENSE,
                  receiptSha256=digest(encode(receipt)))
    require(encode(installed) == encode(report['installed']), 'Different installed cabinet inventory')
    require(encode(action) == encode(report['installerAction']), 'Different embedded installer action')


def verify(raw, facts, report, guard):
    """Use a fresh private Linux directory. Only trusted observer tools read the inert MSI."""
    require(digest(raw) == facts['sha256'] == facts['repeatedSha256'], 'Different installer bytes')
    identity(facts)
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / 'prototype.msi'
        path.write_bytes(raw)
        streams = dict(members(path, 'Compound'))
        fixed(streams, facts)
        for key, name in ((CAB, CAB), (inventory.GUARD_STREAM, inventory.GUARD_STREAM),
                          (msi_layout.SUMMARY, '\x05SummaryInformation')):
            require(streams[key] == inventory.stream(path, name), 'Different MSI stream ' + key)
        require(streams[inventory.GUARD_STREAM] == guard, 'Different embedded guard bytes')
        layout = msi_layout.layout(path, facts['architecture'], facts)
        actions = inventory.guard_registration(inventory.table(path, 'CustomAction'))
        entries = sorted({r['Target'] for r in actions})
        cabinet = Path(tmp) / CAB
        cabinet.write_bytes(streams[CAB])
        files(inventory.table(path, 'File'), inventory.table(path, 'MsiFileHash'), dict(members(cabinet, 'Cab')))
        originals = facts['files'] | {inventory.MESSAGE: facts['eventMessages']['sha256']}
        installed = inventory.cabinet_files(path, originals, inventory.product_directory(path, facts))
        compare(report, facts, installed, guard, entries)
        require(inventory.build.digest(path) == facts['sha256'], 'Installer changed during readback')
    return dict(streams=len(streams), tables=len(layout['tables']), cabinetFiles=len(installed),
                layoutSha256=digest(encode(layout)), cabinetSha256=digest(streams[CAB]), guardSha256=digest(guard))
