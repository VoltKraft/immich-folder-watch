"""Opt-in clean install, downgrade check, repair and removal before a pinned UCRT upgrade."""
import hashlib
import json
import re
import shutil
import subprocess


if not __debug__:
    raise RuntimeError('The clean installer observer requires assertions.')


PAIR = {
    'old': ('e2845a6cfe4b4f342c2170cfa41317ab2933a243', '0.2.2526',
            'ea46cf2f49b6ba6db53ab561aaaa81f4d3d0571d4f0177fcb2d274a463755eff'),
    'new': ('239ac522b75e520faef213caf4c8eb60f67006d4', '0.2.2862',
            '34c296b611f10e4cd5551d2b04776bc1ab99b871397ab57d5f800da540f0e41a'),
}
RUST_PAIR = {
    'old': PAIR['new'],
    'new': ('55eead6822509b025979cf925052a50540d51928', '0.2.2930',
            '822b32190f066393737042d21202a3510afa72ab3b15262a9cccc8fbbef755c2'),
}
REFUSAL = 'A newer Rust prototype is already installed.'
RUST_REFUSAL = 'The same or a newer Rust prototype is already installed.'
STEPS = (('clean-install', '/i', 'new', 0), ('clean-downgrade', '/i', 'old', 1603),
         ('clean-repair', '/fa', 'new', 0), ('clean-uninstall', '/x', 'new', 0))
WORKER = 'immich-folder-watch-worker.exe'


def require_pair(builds):
    # Both callers first authenticate each MSI and its original build.json with candidate_msi_pair.
    selected = RUST_PAIR if builds['old']['revision'] == RUST_PAIR['old'][0] else PAIR
    for key, identity in selected.items():
        row = builds[key]
        if ((row['revision'], row['version'], row['sha256']) != identity
                or row['upgradeCode'] != '5cc2816a-e16b-505c-9063-12526abf607f'
                or row['applicationTarget'] != 'x86_64-pc-windows-gnullvm'):
            raise ValueError('Expected a pinned clean system UCRT pair.')


def downgrade_condition(old):
    # The predecessor runs its own LaunchCondition during a downgrade.
    if old['revision'] == RUST_PAIR['old'][0]:
        return RUST_REFUSAL, 'IFW_NEWER'
    if old['revision'] == PAIR['old'][0]:
        return REFUSAL, 'WIX_DOWNGRADE_DETECTED'
    raise ValueError('Unexpected downgrade installer.')


def outputs():
    return [step[0] + ext for step in STEPS for ext in ('.json', '.log')]


def digest(directory, sha):
    # The normal installation stage conveys this same digest through both COM1 and the FAT disk.
    data = ''.join(f'{sha(directory/name)}  {name}\n' for name in outputs())
    return hashlib.sha256(data.encode('ascii')).hexdigest()


def run(api, volume, facts, events, resource, runtime):
    """Run only inside the protected SYSTEM task after the normal initial state checks."""
    require_pair(facts)
    state, root, link = api['STATE'], api['BIN'], api['LINK']
    assert not any((area/name).exists() for area in (state, volume) for name in outputs())
    assert not api['products']() and not root.exists() and not link.exists() and not resource.exists()
    new = facts['new']
    for stage, op, version, expected in STEPS:
        msi = state/version/'prototype.msi'
        assert api['sha'](msi) == facts[version]['sha256']
        before = api['products']()
        assert set(before) == (set() if stage == 'clean-install' else {'new'})
        row = dict(stage=stage, actorSid='S-1-5-18', op=op, before=before, msiSha256=facts[version]['sha256'])
        if stage == 'clean-repair':
            # Exercise the same two missing key paths as in the ordinary repair stage.
            for path, pin in [(root/WORKER, new['files'][WORKER]), (resource, new['eventMessages']['sha256'])]:
                assert api['sha'](path) == pin
                path.unlink()
                assert not path.exists()
            row['removedForRepair'] = [WORKER, resource.name]
        log = state/(stage+'.log')
        cmd = [api['SYSTEM']/'msiexec.exe', op, msi, '/qn', '/norestart', '/l*v', log]
        status = subprocess.run(cmd, cwd=state, timeout=240)
        shutil.copyfile(log, volume/log.name)
        if status.returncode != expected:
            raise RuntimeError(f'{stage} returned {status.returncode}.')
        if stage == 'clean-downgrade':
            data = log.read_bytes()
            refusal, _ = downgrade_condition(facts['old'])
            assert any(refusal.encode(enc) in data for enc in ('utf-16le', 'ascii'))
        after = api['products']()
        active = stage != 'clean-uninstall'
        assert set(after) == ({'new'} if active else set())
        assert api['observe_ucrt']() == runtime
        row.update(exitCode=status.returncode, logSha256=api['sha'](log), after=after,
                   systemUcrtSha256=runtime['dllSha256'], files=api['verify_files'](new) if active else {},
                   eventProvider=api['event_provider'](events, resource, new if active else None))
        if active:
            row['installedCheck'] = api['installed_check'](new)
        else:
            assert not root.exists() and not link.exists() and not resource.exists()
        api['protected_result'](stage, row, volume)
    return digest(state, api['sha'])


def verify_log(log, stage, build, code, new_code):
    data = log.read_bytes()
    text = data.decode('utf-16le' if b'M\x00S\x00I\x00' in data else 'latin1')
    assert re.findall(r'(?m)^MSI \(c\) .*?: MainEngineThread is returning (\d+)\r?$', text) == [str(code)]
    fields = dict(re.findall(r'(?m)^Property\(S\): (\w+) = ([^\r\n]*)\r?$', text))
    assert fields['ProductCode'] == build['productCode'] and fields['ProductVersion'] == build['version']
    if stage == 'clean-downgrade':
        refusal, property_name = downgrade_condition(build)
        assert refusal in text and fields[property_name] == new_code
    if stage == 'clean-repair':
        assert fields['REINSTALL'] == 'ALL' and fields['REINSTALLMODE'] == 'a'
    if stage == 'clean-uninstall':
        assert fields['REMOVE'] == 'ALL'
    if stage == 'clean-install':
        assert not {'Installed', 'IFW_PREVIOUS', 'REINSTALL', 'REMOVE'}.intersection(fields)


def verify(directory, builds, media, install, api):
    """Check all four additional FAT records and their binding to the first ordinary receipt."""
    require_pair(builds)
    here, sha = api['HERE'], api['sha']
    scripts = {name: here/name for name in ('prototype_msi_clean.py', 'prototype_msi_system.py',
               'prototype_msi_launch.ps1', 'candidate_msi_pair.py', 'prototype_msi_events.py',
               'prototype_msi_event_read.ps1')}
    scripts.update({n: api['BUILDER'].parent/n for n in ('upload_new_stop.py', 'worker_flow.py')})
    assert media.keys() == scripts.keys() | {'BOUND.ID', 'prototype_msi_installed.ps1',
                                             'old.msi', 'new.msi', 'old-build.json', 'new-build.json'}
    assert all(media[n] == sha(path) for n, path in scripts.items())
    assert {p.name for p in directory.glob('clean-*')} == set(outputs())
    assert install['cleanSha256'] == digest(directory, sha)
    new = builds['new']
    registration = dict(new=dict(name='Immich Folder Watch Rust Prototype (x64)',
                                 productCode=new['productCode'], version=new['version']))
    before, codes = {}, {}
    for stage, op, version, code in STEPS:
        row = json.loads((directory/(stage+'.json')).read_bytes())
        log = directory/(stage+'.log')
        assert row['actorSid'] == 'S-1-5-18' and row['stage'] == stage and row['op'] == op
        assert type(row['exitCode']) is int and row['exitCode'] == code and row['logSha256'] == sha(log)
        assert row['msiSha256'] == builds[version]['sha256']
        assert row['systemUcrtSha256'] == install['systemUcrtSha256']
        verify_log(log, stage, builds[version], code, new['productCode'])
        active = stage != 'clean-uninstall'
        assert row['before'] == before and row['after'] == (registration if active else {})
        assert row['files'] == (new['files'] if active else {})
        api['verify_event_provider'](row['eventProvider'], new if active else None)
        if active:
            api['verify_installed_proof'](row['installedCheck'], new, media)
        else:
            assert 'installedCheck' not in row
        if stage == 'clean-repair':
            assert row['removedForRepair'] == [WORKER, api['EVENT_DLL']]
        before = row['after']
        codes[stage] = code
    assert before == install['before'] == {}
    return dict(returnCodes=codes, cleanSha256=install['cleanSha256'])
