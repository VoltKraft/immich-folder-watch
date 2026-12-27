"""One orderly guest restart between two standard-account MSI observations."""
import base64
import hashlib
import json
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
SESSION = 'c721bf15d63ca0f32307babf3278df71315fd256773c331519cc3cc4e45ec9b0'
RESET = {'guest': True, 'reason': 'guest-reset'}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def session_script(source):
    """Reuse the pinned initial console, login and media checks only on this seed."""
    require(hashlib.sha256(source).hexdigest() == SESSION, 'Unexpected standard console script.')
    head = source.split(b"    if ($job.mode -ceq 'session-end')", 1)[0]
    ready = b"    $port.WriteLine('IFW-DESKTOP READY "
    boot = b"    $ready.boot=(Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToUniversalTime().ToFileTimeUtc()\n"
    require(head.count(ready) == 1 and len(head) < len(source), 'Unexpected session dispatch.')
    return head.replace(ready, boot + ready) + b"""    if ($job.mode -cne 'prototype-msi' -or $job.msiReboot -ne $true -or $job.msiSystemUcrt -ne $true -or
        -not $job.files.'msi_resume_console.ps1' -or -not $job.files.'prototype_msi_reboot_user.py' -or
        (Get-FileHash -LiteralPath $PSCommandPath).Hash -ine $job.msiRebootSessionSha256) {
        throw 'Unexpected restart observer or console.'
    }
    & (Join-Path $jobs 'msi_resume_console.ps1') -Ready $ready -Port $port
} catch {
    if ($port.IsOpen) {
        $details = [Text.Encoding]::UTF8.GetBytes($_.Exception.Message)
        $port.WriteLine('IFW-DESKTOP ERROR64 ' + [Convert]::ToBase64String($details))
    }
    throw
} finally { $port.Close() }
"""


def session_sha256():
    return hashlib.sha256(session_script((HERE/'session.ps1').read_bytes())).hexdigest()


def stage(seed):
    script = seed/'session.ps1'
    require(not script.is_symlink() and script.stat().st_nlink == 1 and not script.samefile(HERE/'session.ps1'),
            'Expected the disposable seed copy.')
    script.write_bytes(session_script(script.read_bytes()))
    digest = hashlib.sha256(script.read_bytes()).hexdigest()
    require(digest == session_sha256(), 'Restart console changed during staging.')
    return digest


def resets(output):
    events = [json.loads(line) for line in (output/'qmp.jsonl').read_text().splitlines()]
    return [event['data'] for event in events if event['event'] == 'RESET']


def desktop(details):
    data = json.loads(details)
    require(data['user'].lower() == 'ifw-ui' and data['administrator'] is False
            and data['logonCleanup'] is True and data['preparationMediumAbsent'] is True
            and data['session'] > 0 and data['explorer'] > 0 and data['boot'] > 0
            and data['fs'] == 'NTFS' and data['label'] == 'IFWDesktop', 'Unexpected restart desktop.')
    return data


def poll(output, inputs, stats, records):
    """COM1 is replayed each poll. Accept only the ordered pair of console sessions."""
    signals = [(key, raw) for key, raw in records if key in (b'READY', b'MSI-REBOOT', b'RESULT', b'RELOGIN')]
    sequence = [b'READY', b'MSI-REBOOT', b'READY', b'RESULT']
    require([key for key, _ in signals] == sequence[:len(signals)], 'Unexpected MSI restart order.')
    if not signals:
        return
    first = desktop(signals[0][1])
    events = resets(output)
    if 'msiReboot' not in stats:
        stats['msiReboot'] = dict(firstDesktop=first, resetsBefore=len(events))
    proof = stats['msiReboot']
    require(proof['firstDesktop'] == first and len(events) >= proof['resetsBefore'], 'Changed initial MSI boot.')
    later = events[proof['resetsBefore']:]
    require(not later or later == [RESET], 'Unexpected guest reset.')
    if len(signals) < 2:
        require(not later, 'Restart before MSI result.')
        return
    raw = base64.b64decode(signals[1][1], validate=True)
    require(0 < len(raw) <= 131072, 'Unexpected first MSI receipt length.')
    path = output/'native-com1-before.json'
    if 'firstResultSha256' not in proof:
        with path.open('xb') as stream:
            stream.write(raw)
        before = json.loads(raw)
        runpy.run_path(str(HERE/'prototype_msi_reboot_user.py'))['verify_before'](inputs, first, before)
        upgrade = before['stages']['upgrade']
        require(before['restartRequired'] is True and upgrade['exitCode'] == 3010 and upgrade['boot'] == first['boot'],
                'Expected a pending reboot after upgrade on the initial desktop.')
        proof['firstResultSha256'] = hashlib.sha256(raw).hexdigest()
    require(hashlib.sha256(raw).hexdigest() == proof['firstResultSha256'], 'Changed first MSI receipt.')
    if later and 'guestReset' not in proof:
        proof['guestReset'] = later[0]
        stats['reloginRequested'] = {key: first[key] for key in ('user', 'sid', 'explorer')}
        with (output/'relogin-requested.json').open('x') as stream:
            json.dump(stats['reloginRequested'], stream)
    if len(signals) < 3:
        return
    second = desktop(signals[2][1])
    require(later and proof.get('loginSent') is True and second['boot'] > first['boot']
            and all(second[k] == first[k] for k in ('sid', 'edition', 'ntBuild', 'runtimeSha256')),
            'Expected one new boot and the original standard account.')
    stats['desktop'] = second
    if len(signals) == 4:
        final = json.loads(base64.b64decode(signals[3][1], validate=True))
        require(final['before'] == json.loads(raw) and final['stages']['resume']['boot'] == second['boot'],
                'The final MSI receipt does not match both consoles.')


def confirm_login(stats, marker):
    proof = stats['msiReboot']
    require(proof.get('guestReset') == RESET and 'loginSent' not in proof
            and not marker.is_symlink() and marker.is_file() and marker.stat().st_size == 0,
            'Expected one empty operator marker after the verified MSI guest reset.')
