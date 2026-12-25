"""Use only the source-built compiler to bind inert fixtures. Never install a package."""
from contextlib import contextmanager
import ctypes
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import uuid
from zipfile import ZipFile

import candidate
import wix_microsoft
import wix_sdk_text
from inventory import check_upgrade_rows, guard_registration, guard_search, require, sha

build = candidate.build
HOST = 'tools/net472/x64/'
VERSION = '0.2.1234'
CREATOR = 'WiX Dev Build (6.0.2.0)'
# Isolated CLI measured in both layouts at 6e28e922.
BINDER = 'a4f739ab7144cf1c420dcf3d2c377ea992fedfb72f0abb6b535bd537c5bb6b94'


def canonical(data):
    return sha(json.dumps(data, sort_keys=True, separators=(',', ':')).encode())


def extract(archive, report, destination):
    """Bind from the verified NuGet payload, independent of the original build directory."""
    require(build.digest(archive) == report['sha256'], 'Different SDK archive')
    files = report['files']
    require(not any(k.lower().endswith(('mergemod.dll', '.cub')) for k in files),
            'Merge or validation assets in binder')
    selected = {k[len(HOST):]: v for k, v in files.items() if k.startswith(HOST) and '/' not in k[len(HOST):]}
    require(len(selected) == 34 and {'wix.exe', 'wixnative.exe', 'wix.exe.config'} <= selected.keys()
            and sum(k.endswith('.dll') for k in selected) == 31, 'Unexpected CLI inventory')
    destination.mkdir()
    with ZipFile(archive) as package:
        for name, digest in selected.items():
            require(Path(name).name == name and not any(c in name for c in ':\\'), 'Invalid CLI name')
            data = package.read(HOST + name)
            require(sha(data) == digest, 'Different CLI file ' + name)
            with (destination / name).open('xb') as f:
                f.write(data)
    return selected


def fixture(work, arch, tools_hash):
    work.mkdir()
    payload = work / 'files'
    payload.mkdir()
    template = candidate.source(work, arch, guarded=True, private=True)
    wix_microsoft.check_template(template.read_bytes(), arch)
    guard = work / 'process-guard.dll'
    files = [payload / name for name in sorted(build.FILES)] + [work / build.EVENT_DLL, guard]
    stamp = time.mktime((2000, 1, 1, 12, 0, 0, 0, 0, -1))
    for path in files:
        path.write_bytes(f'Inert IFW fixture {arch} {path.name}\n'.encode())
        os.utime(path, (stamp, stamp))
    inputs = {path.name: build.digest(path) for path in files}
    product = build.guid('inert SDK qualification ' + arch)
    source = build.digest(template)
    package = build.guid(canonical([product, VERSION, source, tools_hash, inputs]))
    return dict(architecture=arch, template=source, product=product, package=package, inputs=inputs), template


def checked(code):
    if code:
        raise OSError(code, 'Windows Installer readback failed')


@contextmanager
def handle(api, function, *args):
    value = ctypes.c_uint()
    checked(function(*args, ctypes.byref(value)))
    try:
        yield value
    finally:
        api.MsiCloseHandle(value)


def query(api, db, table, columns, binary=False):
    """Read the limited schema of our own synthetic packages without opening an installer session."""
    fields = columns.split()
    sql = 'SELECT ' + ', '.join(f'`{name}`' for name in fields) + f' FROM `{table}`'
    if table == '_Streams':
        sql += " WHERE `Name` = 'prototype.cab'"
    rows = []
    with handle(api, api.MsiDatabaseOpenViewW, db, sql) as view:
        checked(api.MsiViewExecute(view, 0))
        while True:
            record = ctypes.c_uint()
            code = api.MsiViewFetch(view, ctypes.byref(record))
            if code == 259:  # ERROR_NO_MORE_ITEMS
                return rows
            checked(code)
            try:
                row = {}
                for index, name in enumerate(fields, 1):
                    size = ctypes.c_uint(4096)
                    if binary and index == len(fields):
                        data = ctypes.create_string_buffer(size.value)
                        checked(api.MsiRecordReadStream(record, index, data, ctypes.byref(size)))
                        require(size.value < len(data), 'Oversized synthetic stream')
                        row[name] = data.raw[:size.value]
                    else:
                        text = ctypes.create_unicode_buffer(size.value)
                        checked(api.MsiRecordGetStringW(record, index, text, ctypes.byref(size)))
                        row[name] = text.value
                rows.append(row)
            finally:
                api.MsiCloseHandle(record)


def check_summary(facts, summary):
    require(summary[6] == wix_sdk_text.NOTICE, 'Unexpected MSI comment')
    require(summary[7].lower() == facts['architecture'] + ';1033' and summary[9] == facts['package']
            and summary[18] == CREATOR, f'Unexpected platform, package or creator: {summary}')


def check_descriptions(columns):
    keys = {(r['Table'], r['Column']) for r in columns}
    require(len(keys) == len(columns) == 106 and all(r['Description'] == '' for r in columns),
            'Unexpected WiX validation rows or descriptions')


def readback(path, facts):
    api = ctypes.WinDLL('msi')
    with handle(api, api.MsiOpenDatabaseW, str(path), None) as db:
        with handle(api, api.MsiGetSummaryInformationW, db, None, 0) as info:
            summary = {}
            for prop in (6, 7, 9, 18):
                text = ctypes.create_unicode_buffer(256)
                size = ctypes.c_uint(len(text))
                kind = ctypes.c_uint()
                checked(api.MsiSummaryInfoGetPropertyW(info, prop, ctypes.byref(kind), None, None,
                                                       text, ctypes.byref(size)))
                summary[prop] = text.value
            check_summary(facts, summary)

        def rows(table, columns, binary=False):
            return query(api, db, table, columns, binary)

        columns = rows('_Validation', 'Table Column Description')
        check_descriptions(columns)
        properties = rows('Property', 'Property Value')
        values = {r['Property']: r['Value'] for r in properties}
        require(values['ProductCode'] == facts['product'] and values['ProductVersion'] == VERSION,
                'Wrong fixture product identity')
        upgrades = rows('Upgrade', 'UpgradeCode VersionMin VersionMax Language Attributes Remove ActionProperty')
        check_upgrade_rows(facts['architecture'], VERSION, upgrades, properties, rows('LaunchCondition', 'Condition'))
        guard_registration(rows('CustomAction', 'Action Type Source Target'))
        actions = rows('InstallExecuteSequence', 'Action Condition Sequence')
        guard_search(actions, 'ObservePrototype')
        guard_search(rows('InstallUISequence', 'Action Condition Sequence'), 'ExecuteAction')
        sequence = {r['Action']: int(r['Sequence']) for r in actions}
        order = [sequence[action] for action in ('ObservePrototype', 'RefuseActivePrototype', 'InstallValidate',
                                                 'InstallInitialize', 'RemoveExistingProducts', 'InstallFinalize')]
        require(order == sorted(set(order)), 'Wrong transaction order')
        guard, = rows('Binary', 'Name Data', True)
        require(guard['Name'] == 'IfwProcessGuard' and sha(guard['Data']) == facts['inputs']['process-guard.dll'],
                'Different guard bytes')
        require(rows('Media', 'Cabinet') == [{'Cabinet': '#prototype.cab'}], 'Unexpected media')
        cabinets = [r for r in rows('_Streams', 'Name Data', True) if r['Name'] == 'prototype.cab']
        cabinet, = cabinets
        files = rows('File', 'File FileName FileSize')
        names = {r['File']: r['FileName'].rsplit('|', 1)[-1] for r in files}
        require(len(files) == len(names) == 12 and set(names.values()) == build.FILES | {build.EVENT_DLL},
                'Different File table')
        # The input contains only tiny text placeholders. Compare every decompressed byte.
        cab = path.with_suffix('.cab')
        cab.write_bytes(cabinet['Data'])
        dest = path.parent / 'expanded'
        dest.mkdir()
        subprocess.run([Path(os.environ['SystemRoot']) / 'System32/expand.exe', cab, '-F:*', dest],
                       check=True, stdout=sys.stderr, timeout=30)
        require({p.name: build.digest(p) for p in dest.iterdir()} ==
                {key: facts['inputs'][name] for key, name in names.items()}, 'Different cabinet files')
        return dict(creator=summary[18], comment=summary[6], validationRows=len(columns), descriptions=0,
                    platform=summary[7], files=len(files), upgrades=len(upgrades),
                    cabinetSha256=sha(cabinet['Data']), transaction=order, guardSha256=sha(guard['Data']))


def compile_one(work, arch, tools, digest):
    facts, template = fixture(work, arch, digest)
    msi = work / 'prototype.msi'
    command = [tools / 'wix.exe', 'build', '-arch', arch, '-pdbtype', 'none',
               '-d', 'ProcessGuard=' + str(work / 'process-guard.dll'),
               '-d', 'EventMessages=' + str(work / build.EVENT_DLL), '-d', 'Payload=' + str(work / 'files'),
               '-d', 'Version=' + VERSION, '-d', 'ProductCode=' + facts['product'],
               '-intermediateFolder', work / 'obj', '-o', msi, template]
    temp = work / 'temp'
    temp.mkdir()
    env = dict(os.environ, TEMP=str(temp), TMP=str(temp), WIX_EXTENSIONS=str(work / 'extensions'))
    subprocess.run(command, cwd=work, env=env, stdout=sys.stderr, check=True, timeout=120)
    build.normalize_summary(msi, facts['package'])
    build.normalize_root_time(msi)
    facts.update(sha256=build.digest(msi), tables=readback(msi, facts))
    return facts


def qualify(archive, report, root):
    tools = root / 'binder'
    selected = extract(archive, report, tools)
    digest = canonical(selected)
    require(digest == BINDER, 'Unexpected source-built compiler digest: ' + digest)
    results = {}
    for arch in ('x64', 'arm64'):
        print('Binding synthetic ' + arch + ' twice', file=sys.stderr)
        first, second = [compile_one(root / (arch + n), arch, tools, digest) for n in ('1', '2')]
        require(first == second, 'Independent MSI compilations differ for ' + arch)
        results[arch] = dict(first, repeatedSha256=second['sha256'])
    require(selected == {p.name: build.digest(p) for p in tools.iterdir()}, 'Compiler files changed')
    return dict(synthetic=True, installed=False, compilerFiles=len(selected), compilerSha256=digest, targets=results)
