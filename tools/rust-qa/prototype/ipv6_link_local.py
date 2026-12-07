"""Compare saved IPv6 link-local profiles on Linux with the signed 3.0.4 connection action.

Run with WORKER PREVIOUS_WORKER DOTNET_SDK SIGNED_FLATPAK_PAYLOAD OUTPUT.json.
Two network namespaces serve the same link-local address and port on separate links.
"""
import argparse
from contextlib import ExitStack, contextmanager
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import runpy
import socket
import sqlite3
import ssl
import subprocess
import sys
import tempfile
import threading

HERE = Path(__file__).resolve().parent
REFERENCE = runpy.run_path(str(HERE/'offline_connection_check.py'))
FLOW = REFERENCE['FLOW']
IP = 'fe80::a'
PORT = 28473


def sha(path):
    return REFERENCE['digest'](path)


def ip(*args):
    subprocess.run(['ip', *args], check=True, timeout=8)


def private_namespace(parent):
    assert os.readlink('/proc/self/ns/net') != parent
    assert socket.if_nameindex() == [(1, 'lo')]


def serve(device, report, parent, tls_dir):
    private_namespace(parent)
    print('waiting', flush=True)
    assert input() == 'start'
    ip('link', 'set', 'lo', 'up')
    ip('link', 'set', device, 'up')
    ip('-6', 'addr', 'add', IP+'/64', 'dev', device, 'nodad')

    class Server(ThreadingHTTPServer):
        address_family = socket.AF_INET6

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
            if self.command == 'POST' and self.path == '/api/assets' and code == 201:
                record['originalSha256'] = hashlib.sha256(self.server.uploads[-1]).hexdigest()
            with open(report, 'a', encoding='utf-8') as stream:
                stream.write(json.dumps(record)+'\n')
            return super().respond(code, payload)

    with Server((IP, PORT, 0, socket.if_nametoindex(device)), Peer) as server:
        if tls_dir != '-':
            tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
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
def separate_peer(number, work, tls_dir):
    remote, local = f'ifwpeer{number}', f'ifwlan{number}'
    log = work/(remote+'.jsonl')
    log.touch()
    args = ['unshare', '--net', '--', sys.executable, '-B', str(Path(__file__).resolve()), '--peer',
            remote, str(log), os.readlink('/proc/self/ns/net'), str(tls_dir or '-')]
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
        peers = [stack.enter_context(separate_peer(n, work, work if args.https else None)) for n in (1, 2)]
        proxy = stack.enter_context(proxy_observer())
        scheme = 'https' if args.https else 'http'
        configured_proxy = {scheme+'_proxy': f'http://127.0.0.1:{proxy.server_port}'}
        reader = REFERENCE['shipping_reader'](args.sdk, args.package, work/'reader')
        env = dict(PATH=os.environ['PATH'], HOME=name, XDG_CONFIG_HOME=name+'/config', XDG_DATA_HOME=name+'/data',
                   XDG_STATE_HOME=name+'/state', DOTNET_MULTILEVEL_LOOKUP='0', DOTNET_EnableDiagnostics='0')
        if args.https:
            env.update(SSL_CERT_FILE=str(work/'ca.crt'), SSL_CERT_DIR=str(work/'certs'))
        results = []
        for position, (device, log) in enumerate(peers):
            other = peers[1-position][1]
            before_other = records(other)
            profile, media = work/(device+'-profile'), work/(device+'-photos')
            media.mkdir()
            account_url = f'{scheme}://[{IP}%{device}]:{PORT}/api'
            base = [args.worker, '--profile', profile]

            def call(command, *, draft=None, extra_env=None):
                return subprocess.run(['setpriv', '--bounding-set=-all', '--inh-caps=-all', '--ambient-caps=-all',
                                       '--no-new-privs', *command], env=env | (extra_env or {}), capture_output=True,
                                      text=True, timeout=24, input=json.dumps(draft) if draft is not None else '')

            def successful(command, **kwargs):
                proc = call(command, **kwargs)
                assert proc.returncode == 0, (command, proc.stderr)
                return json.loads(proc.stdout)

            initial = successful([*base, 'describe'])
            draft = dict(initial, serverUrl=account_url, apiKey=FLOW['KEY'], allowInsecureHttp=not args.https,
                         sources=[dict(mode='uploadAll', albumName='', path=str(media), extensions=['.jpg'])])
            saved = successful([*base, 'save'], draft=draft)
            cfg = profile/'active/config.yaml'
            original_hash = sha(cfg)
            assert account_url in cfg.read_text() and saved['serverUrl'] == account_url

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

            photo = media/(device+'.jpg')
            photo.write_bytes(b'\xff\xd8synthetic-v6-'+device.encode()+b'\xff\xd9')
            first = successful([*base, 'scan'])
            second = successful([*base, 'scan'])
            assert (first['uploaded'], first['failed'], second['uploaded'], second['unchanged'], second['failed']) == (1, 0, 0, 1, 0)
            assert [r['originalSha256'] for r in records(log) if 'originalSha256' in r] == [sha(photo)]
            with sqlite3.connect(f'{(profile/"active/sync-state.db").as_uri()}?mode=ro', uri=True) as db:
                rows = db.execute('SELECT asset_id,relative_path FROM sync_entries').fetchall()
            assert rows == [('synthetic-photo-id', photo.name)] and sha(cfg) == original_hash
            assert records(other) == before_other
            results.append(dict(zone=device, signedRoutes=signed_calls, rustRoutes=rust_calls, oldExit=old.returncode,
                                proxyRefusal=wrong_proxy.returncode, proxyRequests=proxy.requests-proxy_before, unknownIssuer=unknown_issuer,
                                signedAndRustExplicitProxyBypass=True, unselectedLinkRequests=0, storedConfigUnchanged=True,
                                uploadSha256=sha(photo), rows=rows, firstScan=first['uploaded'], restartUnchanged=second['unchanged']))
    return dict(passed=True, scheme=scheme, linkLocalIp=IP, port=PORT, signedAssemblies=REFERENCE['SIGNED'],
                workerSha256=sha(args.worker), olderWorkerSha256=sha(args.previous), results=results)


def main():
    if sys.argv[1:2] == ['--peer']:
        serve(*sys.argv[2:])
        return
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('worker', 'previous', 'sdk', 'package', 'output'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--https', action='store_true', help='Require the correct IP certificate and reject a separate CA.')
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
