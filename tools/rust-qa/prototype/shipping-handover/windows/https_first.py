"""Serve the guest's isolated API relay with a one-day leaf and inspect native user trust."""
from contextlib import closing, contextmanager
import hashlib
import json
from pathlib import Path
import sqlite3
import ssl
import subprocess
import time


class HttpsTrial:
    def __init__(self, disk, spec):
        self.root, self.pem, self.key = [disk/n for n in ('qa-root.der', 'qa-server.pem', 'qa-server.key')]
        for p in (self.root, self.pem, self.key):
            assert hashlib.sha256(p.read_bytes()).hexdigest() == spec['files'][p.name]
        self.context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self.context.minimum_version = ssl.TLSVersion.TLSv1_2
        self.context.load_cert_chain(self.pem, self.key)
        self.hellos, self.alerts, self.versions, self.requests = [], [], [], []
        self.context.set_servername_callback(lambda sock, name, ctx: self.hellos.append(name))
        leaf = ssl.PEM_cert_to_DER_cert(self.pem.read_text('ascii'))
        self.report = dict(rootDerSha256=spec['files'][self.root.name], leafPemSha256=spec['files'][self.pem.name],
                           leafDerSha256=hashlib.sha256(leaf).hexdigest(), serverName='localhost')

    def listener(self, server):
        accept = server.get_request
        def handshake():
            plain, address = accept()
            plain.settimeout(8)
            try:
                secure = self.context.wrap_socket(plain, server_side=True)
            except ssl.SSLError as error:
                self.alerts.append(error.reason)
                plain.close()
                raise
            self.versions.append(secure.version())
            secure.settimeout(60)
            return secure, address
        server.get_request = handshake
        server.after_forward = lambda method, path, raw, reply: self.requests.append((method, path, reply['status']))

    @contextmanager
    def user_trust(self, work, env):
        here = Path(__file__).resolve().parent
        helper = here.parents[2]/'config-validation/apply-connection/windows-trust.ps1'
        script = work/'trust.ps1'
        controls = (here/'https_first.ps1').read_text('utf-8')
        script.write_text("$ErrorActionPreference='Stop'\n[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)\n"
                          + controls + "\nInvoke-UserRoot $env:IFW_ROOT_OPERATION\n", encoding='utf-8-sig')
        env.update(IFW_TLS_WORK=str(work), IFW_ROOT_DER=str(self.root), IFW_ROOT_SHA=self.report['rootDerSha256'],
                   IFW_ROOT_HELPER=str(helper), IFW_HTTPS_TRIAL='1')
        def operation(stage):
            result = subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass',
                                     '-File',script], env=dict(env, IFW_ROOT_OPERATION=stage), capture_output=True,
                                    encoding='utf-8', errors='replace', timeout=145)
            if result.returncode:
                raise RuntimeError(f'{stage} user certificate: {result.stderr[-1800:]}')
            return json.loads(result.stdout)
        self.trust = operation
        before = operation('absent')
        try:
            yield
        finally:
            removal = operation('remove')
            after = operation('absent')
            self.report['trust'] = dict(store='CurrentUser/Root', absentBefore=True, absentAfterCleanup=True,
                                        presentAfterAdd=hasattr(self, 'added'), operations=[before, *getattr(self, 'added', []), removal, after])

    def observe_upload(self, command, env, server, profile, describe):
        work = Path(env['IFW_TLS_WORK'])
        receipt = work/'untrusted-ui.json'
        with subprocess.Popen(command, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              encoding='utf-8', errors='replace') as child:
            try:
                deadline = time.monotonic() + 100
                while not receipt.exists():
                    if child.poll() is not None:
                        _, stderr = child.communicate()
                        raise RuntimeError('HTTPS editor before trust: '+stderr[-2000:])
                    if time.monotonic() > deadline:
                        raise TimeoutError('No untrusted URL observation from the ordinary editor.')
                    time.sleep(.15)
                refused = json.loads(receipt.read_text('utf-8-sig'))
                assert refused['reason'] and refused['httpOff'] and refused['watchers'] == 0
                state = describe()
                assert not state['sources'] and not state['hasApiKey'] and not state['lastSuccessfulSync']
                assert not state['serverUrl'] and state['allowInsecureHttp'] is False
                uri = (profile/'active/sync-state.db').as_uri()+'?mode=ro'
                with closing(sqlite3.connect(uri, uri=True)) as db:
                    mappings, = db.execute('select count(*) from sync_entries').fetchone()
                    clocks, = db.execute('select count(*) from sync_account_status').fetchone()
                assert mappings == clocks == 0
                assert len(self.hellos) == len(self.alerts) > 0 and set(self.hellos) == {'localhost'}
                assert set(self.alerts) == {'TLSV1_ALERT_UNKNOWN_CA'} and not self.versions and not self.requests, self.alerts
                self.report['untrusted'] = dict(alerts=self.alerts.copy(), clientHellos=self.hellos.copy(), accepted=0,
                                                requests=0, mappings=mappings, clocks=clocks, savedSources=0, ui=refused)
                assert server.exchange({'check':'untrusted'}) == {'verified':'untrusted'}
                self.added = [self.trust('add'), self.trust('present')]
                (work/'user-trust-ready').touch()
                stdout, stderr = child.communicate(timeout=150)
                if child.returncode:
                    raise RuntimeError('HTTPS editor after trust: '+stderr[-2000:])
                return json.loads(stdout)
            finally:
                if child.poll() is None:
                    (work/'abort-https-observer').touch()
                    try:
                        child.wait(timeout=12)
                    except subprocess.TimeoutExpired:
                        child.kill()

    def finish(self):
        assert self.versions and set(self.versions) <= {'TLSv1.2','TLSv1.3'} and self.requests
        assert set(self.hellos) == {'localhost'} and self.alerts == self.report['untrusted']['alerts']
        self.report['accepted'] = dict(handshakes=len(self.versions), protocols=sorted(set(self.versions)),
                                      clientHellos=self.hellos[len(self.alerts):], requests=len(self.requests))
        assert len(self.report['accepted']['clientHellos']) == len(self.versions)
        return self.report
