"""Admit the private GNU LLVM workspace trial independently of the original MSVC archives."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import runpy
import ssl
import sys
import tempfile
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
QA = HERE.parents[2]
search = sys.path[:]
try:
    sys.path.insert(0, str(HERE))
    import workspace_kit as kit
    guest = runpy.run_path(str(QA / 'windows-local/workspace.py'))
finally:
    sys.path[:] = search

SNAPSHOT = 'eb979c5493181c47e766ce4d090d9ec7738f3765b3b2ff9da783677dddd67241'
PEER = '4ee220c94df65ee8218d305cebc37b404466928a3239175d3e55684d1a3c5286'
READER = 'snapshot_rows.exe'
DIGEST = guest['digest']


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def identity(files):
    return sha(json.dumps(files, sort_keys=True).encode())


def stage_sources(product, peer, destination):
    """Copy only the original TLS inputs and the verified SQLite observer and corpus."""
    require(identity(peer) == PEER, 'Different TLS sources in the cross-build')
    files = list((product / 'rust/tests/fixtures/legacy').rglob('*'))
    files.extend(product / 'tools/rust-qa/storage' / name for name in ('product_snapshot.py', 'evidence.py'))
    snapshots = {f.relative_to(product).as_posix(): DIGEST(f) for f in files if f.is_file()}
    require(identity(snapshots) == SNAPSHOT, 'Different snapshot observer or corpus')
    for name, digest in {**snapshots, **peer}.items():
        raw = (product / name).read_bytes()
        require(sha(raw) == digest, 'Different product source ' + name)
        dest = destination / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open('xb') as f:
            f.write(raw)


def programs(report, source):
    for receipt in (report, source):
        require(receipt['revision'] == kit.REVISION and receipt['target'] == kit.TARGET
                and receipt['distributionApproved'] is False, 'Different workspace trial')
    require(source['format'] == kit.FORMAT and source['workspaceSha256'] == kit.WORKSPACE,
            'Unbound workspace comparison')
    rows = {}
    seen = set()
    for row in report['programs']:
        name = row['name']
        require(re.fullmatch(r'[A-Za-z0-9_-]+\.exe', name) and name.casefold() not in seen,
                'Unexpected or duplicate program name')
        seen.add(name.casefold())
        require(row['current']['vc'] == 0 and row['current']['ucrt'] > 0, 'Different runtime imports')
        if name == READER:
            require(row['profile'] == 'release' and row['kind'] == ['example']
                    and row['target'] == 'snapshot_rows', 'Wrong release reader')
        else:
            require(row['profile'] == 'debug', 'Wrong test profile')
            rows[name] = row
    require(len(rows) == 43 and len(seen) == 44, 'Missing test or reader')
    peers = [n for n, r in rows.items() if r['target'] == 'native_http' and r['kind'] == ['test']]
    require(peers == [source['applyPeer']['program']], 'Wrong application TLS program')
    return rows, peers[0]


def prepare(archive, product, stage, *, extract):
    with archive.open('rb') as stream:
        require(hashlib.file_digest(stream, 'sha256').hexdigest() == kit.ARCHIVE,
                'Different GNU LLVM workspace ZIP')
        stream.seek(0)
        with ZipFile(stream) as z:
            raw = z.read('workspace.json')
            inputs = z.read('source.json')
            require(sha(raw) == kit.WORKSPACE and sha(inputs) == kit.SOURCE, 'Changed build or source receipt')
            report, source = json.loads(raw), json.loads(inputs)
            rows, peer = programs(report, source)
            require(sorted(z.namelist()) == sorted([*rows, READER, 'workspace.json', 'source.json']),
                    'Unexpected workspace archive members')
            stage_sources(product, source['applyPeer']['sources'], stage / 'product')
            for row in report['programs']:
                name = row['name']
                with z.open(name) as member:
                    if extract:
                        data = member.read()
                        digest = sha(data)
                        with (stage / name).open('xb') as f:
                            f.write(data)
                    else:
                        digest = hashlib.file_digest(member, 'sha256').hexdigest()
                require(digest == row['sha256'], 'Different executable ' + name)
    reader, = (r['sha256'] for r in report['programs'] if r['name'] == READER)
    return rows, peer, reader


def verify_harnesses(output, result, rows):
    require(set(result['tests']) == set(rows), 'Unexpected harness results')
    total = 0
    for name, row in rows.items():
        log = (output / (name + '.log')).read_bytes()
        counts = guest['test_counts'](log)
        require(counts and counts['failed'] == counts['measured'] == counts['filtered'] == 0
                and counts['ignored'] == {'native_http': 4, 'recovery_set': 3}.get(row['target'], 0)
                and b'test result: ok.' in log, 'Unexpected test counts for ' + name)
        require(result['tests'][name] == dict(exit=0, logSha256=sha(log), counts=counts),
                'Unexpected test log or status for ' + name)
        total += counts['passed']
        if row['target'] == 'handles':
            observations = guest['short_name_observations'](log.decode(errors='replace'))
            require(observations['verified'] and result['windowsDistinctShortName'] == observations,
                    'Missing NTFS short-name observations')
    require(total > 0, 'No tests passed')
    return total


def child_report(output, result, key, name, report):
    raw = (output / report).read_bytes()
    require(result[key] == dict(exit=0, reportSha256=sha(raw), logSha256=DIGEST(output / (name + '.log'))),
            'Different child report or status for ' + name)
    return json.loads(raw)


def verify_tls(output, result, program, trusted, product):
    key, name = ('applyHttp', 'apply-http') if trusted else ('applyHttpUntrusted', 'apply-http-untrusted')
    details = child_report(output, result, key, name, name + '/result.json')
    root = output / name
    require(details['program'] == program and details['peer'] == DIGEST(root / 'peer.json')
            and details['testLog'] == DIGEST(root / 'process.log')
            and details['caPem'] == DIGEST(root / 'ca.crt'), 'Different application TLS evidence')
    qa = product / 'tools/rust-qa'
    peer = qa / 'config-validation/apply-connection'
    require(details['observer'] == DIGEST(peer / 'check.py')
            and details['loopbackFixture'] == DIGEST(qa / 'realtime/verify.py'), 'Different TLS observer')
    der = ssl.PEM_cert_to_DER_cert((root / 'ca.crt').read_text('ascii'))
    require(details['trust']['caDerSha256'] == sha(der), 'Different TLS root certificate')
    expected = ('first', 'second', 'invalid') if trusted else ('untrusted',)
    require(details['files'] == {n: DIGEST(root / n / 'config.yaml') for n in expected},
            'Changed TLS input profiles')
    trust = details['trust']
    require(trust['absentBefore'] is True and trust['absentAfter'] is True, 'Missing trust cleanup')
    if trusted:
        require(trust['scope'] == 'CurrentUser/Root' and trust['publicOnly'] is True
                and trust['helper'] == DIGEST(peer / 'windows-trust.ps1')
                and trust == json.loads((root / 'windows-trust.json').read_bytes())
                and trust['caDerSha256'] == DIGEST(root / 'ca.der')
                and details['requests'] == {'first': 2, 'second': 4, 'invalid': 0}, 'Wrong trusted trial')
        for field, directory in [('permissionCheck', 'permissions'), ('optionalDelete', 'optional-delete')]:
            require(details[field] == {n: DIGEST(root / directory / n)
                                       for n in ('peer.json', 'process.log', 'second/config.yaml')},
                    'Changed permission evidence')
    else:
        case = json.loads((root / 'peer.json').read_bytes())['untrusted']
        require(trust['scope'] == 'system-default' and trust['store'] == 'ROOT'
                and case['clientHellos'] == 3 and case['tlsAlerts'] == ['TLSV1_ALERT_UNKNOWN_CA'] * 3
                and not case['acceptedTls'] and case['requests'] == [], 'Untrusted TLS peer accepted')


def observer():
    paths = [HERE / name for name in ('workspace_guest.py', 'workspace_kit.py')]
    paths.extend(QA / name for name in ('windows-local/workspace.py', 'check-toolchain.py', 'windows_short_names.py'))
    return {p.relative_to(QA).as_posix(): DIGEST(p) for p in paths}


def verify(output, rows, peer, reader, product):
    result = json.loads((output / 'result.json').read_bytes())
    require(result['target'] == kit.TARGET and result['revision'] == kit.REVISION and result['host'] == 'local-vm'
            and result['archiveSha256'] == kit.ARCHIVE and result['suite'] == 'workspace'
            and result['passed'] is True and result['observer'] == observer(), 'Wrong or unsuccessful VM result')
    passed = verify_harnesses(output, result, rows)
    snapshot = child_report(output, result, 'productSnapshot', 'product-snapshot', 'product-snapshot.json')
    more = snapshot['additionalCases']
    require(snapshot['readerSha256'] == reader and snapshot['host'][0] == 'Windows'
            and set(snapshot['corpus']) == {f'{os}-{mode}' for os in ('linux', 'windows')
                                           for mode in ('sensitive', 'insensitive')}
            and more['historicalStoredKeysAndMissingAccountTable'] and more['storedAlbumKeysAndLiteralRepairJson']
            and snapshot['signedWorkerRuns'] == {}
            and len(more['historicalV1Layouts']) == 8 and len(more['malformedOptionalTables']) == 2
            and set(more['refusedWithoutChanges']) == {'unsupportedVersion', 'committedWalOnlyVersion'},
            'Different product snapshot trial')
    for trusted in (False, True):
        verify_tls(output, result, rows[peer]['sha256'], trusted, product)
    return passed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest='mode', required=True)
    for mode in ('check', 'run', 'verify'):
        command = modes.add_parser(mode)
        command.add_argument('archive', type=Path)
        command.add_argument('product', type=Path)
        if mode != 'check':
            command.add_argument('output', type=Path)
        if mode == 'run':
            command.add_argument('--disposable-windows-user', action='store_true', required=True,
                                 help='Permit temporary test CA trust on the disposable local VM')
    args = parser.parse_args()
    run = args.mode == 'run'
    if run:
        guest['require_guest']()
    with tempfile.TemporaryDirectory(prefix='ifw-llvm-') as tmp:
        stage = Path(tmp).resolve()
        rows, peer, reader = prepare(args.archive, args.product, stage, extract=run)
        if args.mode == 'check':
            print('Verified 43 test programs, snapshot reader, TLS sources and snapshot inputs. No execution.')
            return 0
        output = args.output.resolve()
        if run:
            output.mkdir(parents=True, exist_ok=False)
            result = guest['exercise'](stage, output, rows, suite='workspace', revision=kit.REVISION,
                                       expected=kit.ARCHIVE, target=kit.TARGET, project=stage / 'product',
                                       peer_program=(peer, rows[peer]['sha256']),
                                       disposable_windows_user=args.disposable_windows_user)
            result['observer'] = observer()
            (output / 'result.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
            if not result['passed']:
                return 1
        try:
            passed = verify(output, rows, peer, reader, stage / 'product')
        except Exception:
            if run:
                result['passed'] = False
                (output / 'result.json').write_bytes(kit.encode(result))
            raise
        print(f'Checked 43 harness logs with {passed} passes, NTFS observations, snapshots and both TLS trials.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
