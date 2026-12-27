"""Compare saved IPv6 link-local profiles on Linux with the signed 3.0.4 connection action.

Run with WORKER PREVIOUS_WORKER DOTNET_SDK SIGNED_FLATPAK_PAYLOAD OUTPUT.json.
Two network namespaces serve the same link-local address and port on separate links.
Use --numeric with the earlier named-zone worker as PREVIOUS_WORKER to compare
the decimal kernel index, its zero-padded spelling and unreachable numeric zones.
Use --live-rename to exchange the names while the same numeric-profile watcher runs.
All modes also accept --https.
"""
import argparse
from contextlib import ExitStack, contextmanager, nullcontext
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import queue
import runpy
import socket
import sqlite3
import ssl
import subprocess
import sys
import tempfile
import threading
import time

HERE = Path(__file__).resolve().parent
REFERENCE = runpy.run_path(str(HERE/'offline_connection_check.py'))
FLOW = REFERENCE['FLOW']
IP = 'fe80::a'
PORT = 28473
UNPRIVILEGED = ['setpriv', '--bounding-set=-all', '--inh-caps=-all', '--ambient-caps=-all', '--no-new-privs']


def sha(path):
    return REFERENCE['digest'](path)


def ip(*args):
    subprocess.run(['ip', *args], check=True, timeout=8)


def private_namespace(parent):
    assert os.readlink('/proc/self/ns/net') != parent
    assert socket.if_nameindex() == [(1, 'lo')]


def serve(device, report, parent, tls_dir, sockets=''):
    private_namespace(parent)
    print('waiting', flush=True)
    assert input() == 'start'
    ip('link', 'set', 'lo', 'up')
    ip('link', 'set', device, 'up')
    ip('-6', 'addr', 'add', IP+'/64', 'dev', device, 'nodad')

    class Server(ThreadingHTTPServer):
        address_family = socket.AF_INET6

        def process_request_thread(self, request, address):
            super().process_request_thread(request, address)
            if sockets:
                # ThreadingMixIn has now called shutdown_request and closed the socket.
                with open(sockets, 'a', encoding='utf-8') as stream:
                    stream.write(json.dumps(address[1])+'\n')

    class Peer(FLOW['Peer']):
        def handle(self):
            try:
                super().handle()
            except (BrokenPipeError, ConnectionResetError):
                # The .NET client can drop a TLS connection before sending a request.
                pass

        def respond(self, code, payload):
            record = dict(method=self.command, path=self.path, status=code, host=self.headers.get('Host'),
                          authenticated=self.headers.get('x-api-key') == FLOW['KEY'])
            if sockets:
                record['clientPort'] = self.client_address[1]
            if self.command == 'POST' and self.path == '/api/assets' and code == 201:
                record['originalSha256'] = hashlib.sha256(self.server.uploads[-1]).hexdigest()
            with open(report, 'a', encoding='utf-8') as stream:
                stream.write(json.dumps(record)+'\n')
            return super().respond(code, payload)

    with Server((IP, PORT, 0, socket.if_nametoindex(device)), Peer) as server:
        if tls_dir != '-':
            tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            tls.minimum_version = ssl.TLSVersion.TLSv1_2
            tls.load_cert_chain(Path(tls_dir)/'link.crt', Path(tls_dir)/'peer.key')
            server.socket = tls.wrap_socket(server.socket, server_side=True)
        server.rejected_key_requests, server.uploads = 0, []
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        print('serving', flush=True)
        try:
            sys.stdin.read()
        finally:
            server.shutdown()
            thread.join()


@contextmanager
def separate_peer(number, work, tls_dir, observe_sockets=False):
    remote, local = f'ifwpeer{number}', f'ifwlan{number}'
    log = work/(remote+'.jsonl')
    log.touch()
    args = ['unshare', '--net', '--', sys.executable, '-B', str(Path(__file__).resolve()), '--peer',
            remote, str(log), os.readlink('/proc/self/ns/net'), str(tls_dir or '-')]
    if observe_sockets:
        closed = log.with_suffix('.closed')
        closed.touch()
        args.append(str(closed))
    with subprocess.Popen(args, text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
        try:
            assert child.stdout.readline().strip() == 'waiting'
            ip('link', 'add', local, 'type', 'veth', 'peer', 'name', remote)
            ip('link', 'set', remote, 'netns', str(child.pid))
            ip('link', 'set', local, 'up')
            ip('-6', 'addr', 'add', f'fe80::{100+number}/64', 'dev', local, 'nodad')
            child.stdin.write('start\n')
            child.stdin.flush()
            assert child.stdout.readline().strip() == 'serving'
            yield local, log
        finally:
            child.stdin.close()
            assert child.wait(timeout=8) == 0


def records(log):
    return [json.loads(line) for line in log.read_text().splitlines()]


@contextmanager
def swapped_link_names(peers):
    names = [name for name, _ in peers]
    indices = [socket.if_nametoindex(name) for name in names]
    addresses = [f'fe80::{100+number}/64' for number in (1, 2)]

    def swap(original, renamed):
        for name in original:
            ip('link', 'set', name, 'down')
        temporary = 'ifw-temporary'
        ip('link', 'set', original[0], 'name', temporary)
        ip('link', 'set', original[1], 'name', renamed[1])
        ip('link', 'set', temporary, 'name', renamed[0])
        for name, address in zip(renamed, addresses):
            ip('link', 'set', name, 'up')
            ip('-6', 'addr', 'replace', address, 'dev', name, 'nodad')
        assert [socket.if_nametoindex(name) for name in renamed] == indices

    swapped = names[::-1]
    swap(names, swapped)
    try:
        yield dict(before=dict(zip(names, indices)), after=dict(zip(swapped, indices)))
    finally:
        swap(swapped, names)


@contextmanager
def proxy_observer():
    class ObservedProxy(ThreadingHTTPServer):
        requests = 0

        def get_request(self):
            connection = super().get_request()
            self.requests += 1
            return connection

    class Refused(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(502)
            self.send_header('Content-Length', '0')
            self.end_headers()

        do_CONNECT = do_GET

        def log_message(self, *args):
            pass

    with ObservedProxy(('127.0.0.1', 0), Refused) as proxy:
        worker = threading.Thread(target=proxy.serve_forever)
        worker.start()
        try:
            yield proxy
        finally:
            proxy.shutdown()
            worker.join()


def run_command(argv, env, draft=None):
    return subprocess.run([*UNPRIVILEGED, *argv], env=env, capture_output=True, text=True, timeout=24,
                          input=json.dumps(draft) if draft is not None else '')


@contextmanager
def watch_with_connection_status(base, env):
    with subprocess.Popen([*UNPRIVILEGED, *base, 'watch', '--connection-status'], env=env, text=True,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as worker:
        reports = queue.Queue()

        def read():
            try:
                for line in worker.stdout:
                    reports.put(json.loads(line))
            finally:
                reports.put(None)

        thread = threading.Thread(target=read)
        thread.start()
        try:
            yield worker, reports
        finally:
            if worker.poll() is None:
                worker.kill()
            worker.wait(timeout=10)
            thread.join(timeout=5)


def live_rename(args, work, peers, reader, env, scheme):
    watch = REFERENCE['WATCH']
    results = []
    for position, (device, log) in enumerate(peers):
        other = peers[1-position][1]
        previous_other = records(other)
        index = socket.if_nametoindex(device)
        url = f'{scheme}://[{IP}%{index}]:{PORT}/api'
        profile, media = work/(device+'-profile'), work/(device+'-media')
        media.mkdir()
        cfg = profile/'active/config.yaml'
        sqlite = (profile/'active/sync-state.db').as_uri()+'?mode=ro'
        base = [args.worker, '--profile', profile]
        old = [args.previous, '--profile', profile]

        def success(cmd, draft=None):
            proc = run_command(cmd, env, draft)
            assert proc.returncode == 0, (cmd, proc.stderr)
            return json.loads(proc.stdout)

        def rows():
            with sqlite3.connect(sqlite, uri=True) as db:
                return db.execute('SELECT asset_id,relative_path FROM sync_entries').fetchall()

        draft = dict(success([*old, 'describe']), serverUrl=url, apiKey=FLOW['KEY'],
                     allowInsecureHttp=not args.https, batchIntervalSeconds=1,
                     sources=[dict(mode='uploadAll', path=str(media), extensions=['.jpg'])])
        saved = success([*old, 'save'], draft)
        config_sha = sha(cfg)
        assert saved['serverUrl'] == url and success([*base, 'describe'])['serverUrl'] == url
        before = len(records(log))
        refused = run_command([*old, 'watch', '--connection-status', '--expect-revision', saved['revision']], env)
        assert refused.returncode and len(records(log)) == before
        signed = success([*reader, cfg])
        assert signed == dict(url='Passed', key='Passed', permissions='Passed', count=10)
        baseline = len(records(log))
        assert baseline - before == 12
        with ExitStack() as running:
            with swapped_link_names(peers) as names:
                worker, reports = running.enter_context(watch_with_connection_status(base, env))
                initial = {}

                def connected_and_empty(event):
                    if event.get('serverReachable') is True:
                        initial['connected'] = True
                    if event.get('failed') == 0 and event.get('pending') == 0 and event.get('uploaded') == 0:
                        initial['emptyScan'] = True
                    return len(initial) == 2

                watch['wait_report'](reports, connected_and_empty)
                assert worker.poll() is None and not rows()
                pid = worker.pid
                first_calls = records(log)[baseline:]
                assert any(call['status'] == 200 and call['authenticated'] for call in first_calls)
                first_ports = {call['clientPort'] for call in first_calls}
                deadline = time.monotonic()+5
                while not first_ports.issubset(records(log.with_suffix('.closed'))):
                    assert time.monotonic() < deadline, 'Initial connections remained open'
                    time.sleep(.025)
            assert socket.if_indextoname(index) == device and not list(media.iterdir())
            photo = media/(device+'.jpg')
            photo.write_bytes(b'\xff\xd8live numeric interface '+device.encode()+b'\xff\xd9')
            watch['wait_report'](reports, lambda event: event.get('uploaded') == 1 and event.get('failed') == 0)
            assert worker.pid == pid and worker.poll() is None
            uploads = [row for row in records(log)[baseline:] if 'originalSha256' in row]
            assert len(uploads) == 1 and uploads[0]['originalSha256'] == sha(photo)
            upload = uploads[0]
            assert upload['clientPort'] not in first_ports and upload['host'] == f'[{IP}]:{PORT}' and upload['authenticated']
            mapping = rows()
            assert mapping == [('synthetic-photo-id', photo.name)]
            assert watch['stop'](worker) == 0
        with watch_with_connection_status(base, env) as (reopened, reports):
            restarted = watch['wait_report'](reports, lambda event: event.get('unchanged') == 1)
            assert (restarted['failed'], restarted['uploaded']) == (0, 0)
            assert reopened.pid != pid and watch['stop'](reopened) == 0
        assert rows() == mapping and sha(cfg) == config_sha and records(other) == previous_other
        assert [row for row in records(log)[baseline:] if 'originalSha256' in row] == uploads
        results.append(dict(savedUrl=url, originalIndex=index, watchedPid=pid, stopExit=worker.returncode,
                            watchStartNames=names['after'], uploadNames=names['before'], firstRequests=first_calls,
                            firstSocketsClosed=sorted(first_ports), upload=upload, unselectedRequests=0,
                            signedCheck=signed, previousExit=refused.returncode, initial=initial, mapping=mapping,
                            restartPid=reopened.pid, restartUnchanged=restarted['unchanged'], storedConfigSha256=config_sha))
    return dict(passed=True, liveRename=True, scheme=scheme, workerSha256=sha(args.worker),
                olderWorkerSha256=sha(args.previous), signedAssemblies=REFERENCE['SIGNED'], results=results)


def refused_numeric_zones(args, work, peers, reader, env, scheme):
    before = [records(log) for _, log in peers]
    # System.Net interprets a leading "25" as part of the numeric index.
    indices = [index for index, _ in socket.if_nameindex()]
    missing = ['25'+str(socket.if_nametoindex(device)) for device, _ in peers]
    assert all(int(zone) not in indices for zone in missing)
    cases = []
    for zone in [*missing, '0', '4294967296']:
        profile = work/('unreachable-'+zone)
        cfg = profile/'active/config.yaml'
        old = [args.previous, '--profile', profile]
        initial = run_command([*old, 'describe'], env)
        initial.check_returncode()
        url = f'{scheme}://[{IP}%{zone}]:{PORT}/api'
        draft = dict(json.loads(initial.stdout), serverUrl=url, apiKey=FLOW['KEY'], allowInsecureHttp=not args.https)
        saved = run_command([*old, 'save'], env, draft)
        saved.check_returncode()
        old_profile = json.loads(saved.stdout)
        assert old_profile['serverUrl'] == url and url in cfg.read_text()
        cfg_sha = sha(cfg)
        signed = run_command([*reader, cfg], env)
        signed.check_returncode()
        outcome = json.loads(signed.stdout)
        assert outcome == dict(url='Failed', key='NotChecked', permissions='NotChecked', count=10), outcome
        current = run_command([args.worker, '--profile', profile, 'check', '--expect-revision', old_profile['revision']], env)
        assert current.returncode and [records(log) for _, log in peers] == before and sha(cfg) == cfg_sha
        cases.append(dict(zone=zone, savedUrl=url, signed=outcome, rustExit=current.returncode, peerRequests=[0, 0]))
    return cases


def trials(args):
    with tempfile.TemporaryDirectory(prefix='ifw-ipv6-links-') as name, ExitStack() as stack:
        work = Path(name)
        if args.https:
            fixture = runpy.run_path(str(HERE.parent/'realtime/verify.py'))
            fixture['make_trust'](work)
            (work/'link.ext').write_text(f'basicConstraints=critical,CA:FALSE\nsubjectAltName=IP:{IP}\nextendedKeyUsage=serverAuth\n')
            subprocess.run(['openssl', 'x509', '-req', '-sha256', '-days', '1', '-in', 'peer.csr', '-CA', 'ca.crt',
                            '-CAkey', 'ca.key', '-set_serial', '20', '-extfile', 'link.ext', '-out', 'link.crt'],
                           cwd=work, check=True, capture_output=True)
            (work/'certs').mkdir()
        peers = [stack.enter_context(separate_peer(n, work, work if args.https else None, args.live_rename)) for n in (1, 2)]
        proxy = stack.enter_context(proxy_observer())
        scheme = 'https' if args.https else 'http'
        configured_proxy = {scheme+'_proxy': f'http://127.0.0.1:{proxy.server_port}'}
        reader = REFERENCE['shipping_reader'](args.sdk, args.package, work/'reader')
        env = dict(PATH=os.environ['PATH'], HOME=name, XDG_CONFIG_HOME=name+'/config', XDG_DATA_HOME=name+'/data',
                   XDG_STATE_HOME=name+'/state', DOTNET_MULTILEVEL_LOOKUP='0', DOTNET_EnableDiagnostics='0')
        if args.https:
            env.update(SSL_CERT_FILE=str(work/'ca.crt'), SSL_CERT_DIR=str(work/'certs'))
        if args.live_rename:
            return live_rename(args, work, peers, reader, env, scheme)
        results = []
        cases = []
        for position, (device, _) in enumerate(peers):
            index = socket.if_nametoindex(device)
            for zone in ([str(index), f'{index:03d}'] if args.numeric else [device]):
                cases.append((position, zone))
        refused = refused_numeric_zones(args, work, peers, reader, env, scheme) if args.numeric else []
        for position, zone in cases:
            device, log = peers[position]
            label = f'{device}-{zone}' if args.numeric else device
            other = peers[1-position][1]
            before_other = records(other)
            profile, media = work/(label+'-profile'), work/(label+'-photos')
            media.mkdir()
            account_url = f'{scheme}://[{IP}%{zone}]:{PORT}/api'
            base = [args.worker, '--profile', profile]

            def call(command, *, draft=None, extra_env=None):
                return run_command(command, env | (extra_env or {}), draft)

            def successful(command, **kwargs):
                proc = call(command, **kwargs)
                assert proc.returncode == 0, (command, proc.stderr)
                return json.loads(proc.stdout)

            # Cover both older on-disk spellings and a profile saved by the new product.
            writer = args.previous if args.numeric and zone.startswith('0') else args.worker
            write_base = [writer, '--profile', profile]
            initial = successful([*write_base, 'describe'])
            draft = dict(initial, serverUrl=account_url, apiKey=FLOW['KEY'], allowInsecureHttp=not args.https,
                         sources=[dict(mode='uploadAll', albumName='', path=str(media), extensions=['.jpg'])])
            saved = successful([*write_base, 'save'], draft=draft)
            cfg = profile/'active/config.yaml'
            original_hash = sha(cfg)
            assert account_url in cfg.read_text() and saved['serverUrl'] == account_url
            reopened = successful([*base, 'describe'])
            assert reopened['serverUrl'] == account_url and reopened['revision'] == saved['revision']

            def check(binary, **kwargs):
                return call([binary, '--profile', profile, 'check', '--expect-revision', saved['revision']], **kwargs)

            pre = records(log)
            old = check(args.previous)
            assert old.returncode and records(log) == pre, old
            proxy_before = proxy.requests
            wrong_proxy = check(args.worker, extra_env=configured_proxy)
            assert wrong_proxy.returncode and records(log) == pre and proxy.requests == proxy_before
            unknown_issuer = None
            if args.https:
                unknown = {'SSL_CERT_FILE': str(work/'other.crt')}
                rejected = check(args.worker, extra_env=unknown)
                signed_rejected = successful([*reader, cfg], extra_env=unknown)
                assert rejected.returncode and signed_rejected['url'] == 'Failed'
                assert records(log) == pre
                unknown_issuer = dict(rustExit=rejected.returncode, signedUrl=signed_rejected['url'], httpRequests=0)

            signed = successful([*reader, cfg])
            assert signed == dict(url='Passed', key='Passed', permissions='Passed', count=10), signed
            signed_calls = records(log)[len(pre):]
            assert len(signed_calls) == 12, signed_calls

            positive = check(args.worker)
            assert positive.returncode == 0, positive.stderr
            result = json.loads(positive.stdout)
            assert result['ok'] and result['url'] == result['apiKeyState'] == result['permissionsState'] == 'Passed'
            rust_calls = records(log)[len(pre)+len(signed_calls):]
            assert signed_calls == rust_calls
            assert all(row['host'] == f'[{IP}]:{PORT}' and row['authenticated'] for row in rust_calls)
            bypass = configured_proxy | {'no_proxy': f'[{IP}]'}
            assert successful([*reader, cfg], extra_env=bypass) == signed
            assert check(args.worker, extra_env=bypass).returncode == 0
            assert proxy.requests == proxy_before and records(log)[-24:] == signed_calls * 2

            photo = media/(label+'.jpg')
            photo.write_bytes(b'\xff\xd8synthetic-v6-'+label.encode()+b'\xff\xd9')
            with swapped_link_names(peers) if args.numeric else nullcontext() as renamed:
                if renamed:
                    prior = len(records(log))
                    assert successful([*reader, cfg]) == signed
                    assert check(args.worker).returncode == 0
                    assert records(log)[prior:] == signed_calls * 2 and records(other) == before_other
                first = successful([*base, 'scan'])
            second = successful([*base, 'scan'])
            assert (first['uploaded'], first['failed'], second['uploaded'], second['unchanged'], second['failed']) == (1, 0, 0, 1, 0)
            assert [r['originalSha256'] for r in records(log)[len(pre):] if 'originalSha256' in r] == [sha(photo)]
            with sqlite3.connect(f'{(profile/"active/sync-state.db").as_uri()}?mode=ro', uri=True) as db:
                rows = db.execute('SELECT asset_id,relative_path FROM sync_entries').fetchall()
            assert rows == [('synthetic-photo-id', photo.name)] and sha(cfg) == original_hash
            assert records(other) == before_other
            results.append(dict(zone=zone, device=device, interfaceIndex=socket.if_nametoindex(device), savedUrl=account_url,
                                savedByPreviousWorker=writer == args.previous, renamedInterfaces=renamed,
                                signedRoutes=signed_calls, rustRoutes=rust_calls, oldExit=old.returncode,
                                proxyRefusal=wrong_proxy.returncode, proxyRequests=proxy.requests-proxy_before, unknownIssuer=unknown_issuer,
                                signedAndRustExplicitProxyBypass=True, unselectedLinkRequests=0, storedConfigUnchanged=True,
                                uploadSha256=sha(photo), rows=rows, firstScan=first['uploaded'], restartUnchanged=second['unchanged']))
    return dict(passed=True, scheme=scheme, linkLocalIp=IP, port=PORT, numericZones=args.numeric, refusedNumericZones=refused, signedAssemblies=REFERENCE['SIGNED'],
                workerSha256=sha(args.worker), olderWorkerSha256=sha(args.previous), results=results)


def main():
    if sys.argv[1:2] == ['--peer']:
        serve(*sys.argv[2:])
        return
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('worker', 'previous', 'sdk', 'package', 'output'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--https', action='store_true', help='Require the correct IP certificate and reject a separate CA.')
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--numeric', action='store_true', help='Use the real kernel interface indices, zero-padded forms and invalid numeric zones.')
    modes.add_argument('--live-rename', action='store_true', help='Rename the interfaces during a running numeric-profile watcher.')
    parser.add_argument('--parent-net')
    args = parser.parse_args()
    if args.parent_net is None:
        subprocess.run(['unshare', '--user', '--map-root-user', '--net', '--', sys.executable, '-B', __file__,
                        *sys.argv[1:], '--parent-net', os.readlink('/proc/self/ns/net')], check=True)
        return
    private_namespace(args.parent_net)
    ip('link', 'set', 'lo', 'up')
    for key in ('worker', 'previous', 'sdk', 'package'):
        setattr(args, key, getattr(args, key).resolve(strict=True))
    output = trials(args)
    with args.output.open('x') as stream:
        json.dump(output, stream, indent=2, sort_keys=True)
        stream.write('\n')


if __name__ == '__main__':
    main()
