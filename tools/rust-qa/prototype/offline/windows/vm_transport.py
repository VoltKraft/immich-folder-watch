"""Private VM transport and optional per-user proxy trials for vm_guest.py."""
import hashlib
import json
from pathlib import Path
import re
import runpy
import subprocess
import sys

ACCESS = set('''reverse-prefix key-rejected key-accepted-forbidden fallback fallback-bounded fallback-rejected
fallback-redirect all-missing redirect utf8-bom latin1 unknown-charset bounded-unfinished-chunk untrusted-tls
http-without-opt-in http-opt-in nonascii-key'''.split())
COMMON = set('''polling websocket tls untrusted-tls wrong-host-tls http-default upgrade-redirect probe-refused
upgrade-http-503 redirect exact-size opening-size poll-size ws-size reconnect reconnect-namespace reconnect-refused
reconnect-redirect reconnect-polling reconnect-no-max-payload cancel-poll missed-heartbeat stop-before-ack
close-timeout ack-after-upgrade stalled-probe server-disconnect-poll server-disconnect-ws server-disconnect-then-close
engine-close-poll engine-close-ws peer-close-root peer-close-namespace escaped-namespace escaped-root-api
namespace-refused-poll namespace-refused-upgrade namespace-refused-rejoin namespace-refused-rejoin-poll'''.split())
WIRE = COMMON | {'windows-' + case for case in '''https-proxy https-proxy-bypass https-proxy-priority
https-proxy-untrusted-tls https-proxy-wrong-host-tls http-proxy http-proxy-bypass http-proxy-connect-redirect
http-proxy-upgrade-redirect http-proxy-reconnect http-proxy-cgi http-proxy-opposite-scheme system-proxy-empty
system-proxy-invalid'''.split()}
SYSTEM = {'pac'} | {scheme + '-' + mode for scheme in ('http', 'https')
                    for mode in ('direct', 'manual', 'bypass', 'wildcard', 'local', 'protocol',
                                 'environment-first', 'wpad-without-script')}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def supervised(connection, operation):
    # A timeout may terminate the child before its own finally. Never persist the user's settings.
    def normalized(values):
        return [v or None for v in values]

    saved = connection.settings()
    try:
        operation()
    finally:
        if normalized(connection.settings()) != normalized(saved):
            connection.settings(saved)
        require(normalized(connection.settings()) == normalized(saved), 'Proxy settings were not restored')


def run(suite, fixtures, programs, output):
    """Called after vm_guest has verified the host, archive, sources and selected images."""
    output.mkdir()
    probe = programs[-1]

    def step(name, command, timeout):
        with (output / (name + '.txt')).open('xb') as log:
            subprocess.run(command, cwd=fixtures, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                           check=True, timeout=timeout)

    def exercise(name, script, timeout):
        # The embedded interpreter may omit the script directory from sys.path.
        bootstrap = ('import runpy,sys;sys.path.insert(0,sys.argv.pop(1));sys.argv.pop(0);'
                     'runpy.run_path(sys.argv[0],run_name="__main__")')
        step(name, [sys.executable, '-IB', '-c', bootstrap, fixtures, fixtures / script,
                    '--probe', probe, '--output', output / (name + '.json')], timeout)

    if suite == 'system-proxy':
        before = sys.path[:]
        try:
            namespace = runpy.run_path(str(fixtures / 'windows_system_fixture.py'))
            require(Path(sys.modules['verify'].__file__).resolve() == fixtures / 'verify.py', 'Wrong proxy observer')
            supervised(namespace['Connection'](), lambda: exercise('system-proxy', 'windows_system_fixture.py', 240))
        finally:
            sys.path[:] = before
        (output / 'supervisor.json').write_bytes(b'{"settingsRestored":true}\n')
    else:
        http, unit, _ = programs
        step('http-unit', [http], 90)
        step('unit', [unit], 90)
        exercise('access-check', 'access_check.py', 240)
        exercise('sessions', 'verify.py', 600)
    return verify(suite, [digest(p) for p in programs], output)


def unit_passes(raw):
    counts = re.findall(rb'^test result: ok\. ([1-9]\d*) passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;',
                        raw, re.MULTILINE)
    require(len(counts) == 1 and raw.count(b'test result:') == 1, 'Expected one complete unit suite')
    passed = int(counts[0])
    require(len(re.findall(rb'^test .+ \.\.\. ok\r?$', raw, re.MULTILINE)) == passed, 'Missing unit observations')
    return passed


def read_cases(output, name, probe, expected):
    report = json.loads((output / (name + '.json')).read_bytes())
    require(report['probeSha256'] == probe and 'failure' not in report and report['cases'].keys() == expected
            and all(isinstance(row, dict) and row for row in report['cases'].values()), 'Changed ' + name + ' trial')
    return report


def check_access(cases):
    require(all(row['redirectConnected'] is False for row in cases.values()), 'Redirect followed')
    require(cases['untrusted-tls']['clientHello'] == 3 and not cases['untrusted-tls']['requests']
            and not cases['nonascii-key']['connections'] and not cases['http-without-opt-in']['connections']
            and cases['http-without-opt-in']['result'] == {'refused': 'Origin'}, 'Wrong access refusals')


def verify(suite, hashes, output):
    if suite == 'system-proxy':
        probe, = hashes
        system = read_cases(output, 'system-proxy', probe, SYSTEM)
        pac = system['cases']['pac']
        require(system['settingsRestored'] is True
                and json.loads((output / 'supervisor.json').read_bytes())['settingsRestored'] is True,
                'Missing proxy cleanup')
        require(pac['selection'] == 'AutomaticProxy' and pac['originConnections'] == pac['relayConnections'] == 0,
                'Unexpected PAC routing')
        return dict(probeSha256=probe, systemProxyCases=len(SYSTEM), settingsRestored=True)
    http, unit, probe = hashes
    access = read_cases(output, 'access-check', probe, ACCESS)
    wire = read_cases(output, 'sessions', probe, WIRE)
    check_access(access['cases'])
    require(access['platform'] == 'Windows' and wire['platform'].startswith('Windows')
            and access['machine'].lower() == wire['machine'].lower() == 'amd64', 'Different transport host')
    require(wire['redirectTargetCredentials'] == wire['redirectTargetRequests'] == 0, 'Request reached redirect')
    for key in ('windows-system-proxy-empty', 'windows-system-proxy-invalid'):
        require(wire['cases'][key] == dict(selection='SystemProxy', originConnections=0, relayConnections=0),
                'Unexpected proxy selection')
    lines = (output / 'sessions.txt').read_text(encoding='utf-8').splitlines()
    require(len(lines) == len(WIRE) and set(lines) == {'Passed ' + case for case in WIRE}, 'Incomplete session log')
    require((output / 'access-check.txt').read_text().strip() == f'Passed {len(ACCESS)} access-check cases',
            'Incomplete access log')
    return dict(probeSha256=probe, httpUnitSha256=http, realtimeUnitSha256=unit,
                httpTests=unit_passes((output / 'http-unit.txt').read_bytes()),
                realtimeTests=unit_passes((output / 'unit.txt').read_bytes()),
                accessChecks=len(ACCESS), sessions=len(WIRE))
