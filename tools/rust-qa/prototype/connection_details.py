"""Verify the ordinary desktop's connection checks before the first transfer."""
from contextlib import closing, contextmanager
from http.server import ThreadingHTTPServer
import json
import sqlite3
import threading
import time

from worker_flow import KEY, Peer


ROUTES = ('server/ping', 'server-info/ping', 'server-info')
PRIVATE_BODY = 'private-ifw-diagnostic-response'


@contextmanager
def receiver(recovered):
    class DiagnosticPeer(Peer):
        def do_GET(self):
            route = self.path.removeprefix('/api/')
            if route not in ROUTES:
                return super().do_GET()
            healthy = recovered.is_file()
            status = (404 if route == ROUTES[0] else 200) if healthy else 503
            with self.server.lock:
                self.server.probes.append(dict(route=route, recovered=healthy, status=status,
                                               authenticated=self.headers.get('x-api-key') == KEY,
                                               observed=time.time()))
            self.respond(status, {'res': 'pong'} if status == 200 else {'message': PRIVATE_BODY})

    with ThreadingHTTPServer(('127.0.0.1', 0), DiagnosticPeer) as peer:
        peer.probes, peer.uploads, peer.rejected_key_requests = [], [], 0
        peer.lock = threading.Lock()
        thread = threading.Thread(target=peer.serve_forever)
        thread.start()
        try:
            yield peer
        finally:
            peer.shutdown()
            thread.join()


def prepare(invoke, peer, media, language):
    draft = invoke('describe')
    draft.update(serverUrl=f'http://127.0.0.1:{peer.server_port}/api', apiKey=KEY, allowInsecureHttp=True,
                 sources=[dict(path=str(media), mode='uploadAll', extensions=['.jpg'])])
    draft['localization']['language'] = language
    draft['logging']['level'] = 'none'
    saved = invoke('save', draft)
    if saved['logging']['level'] != 'none' or saved['localization']['language'] != language:
        raise AssertionError('The desktop did not save the requested log level and language')


def verify(invoke, profile, peer, media, outage, recovery):
    with peer.lock:
        probes = peer.probes.copy()
    for healthy, displayed, expected in [(False, outage, list(zip(ROUTES, (503, 503, 503)))),
                                         (True, recovery, list(zip(ROUTES[:2], (404, 200))))]:
        responses = [p for p in probes if p['recovered'] == healthy]
        observed = [(p['route'], p['status']) for p in responses]
        if not any(observed[i:i + len(expected)] == expected for i in range(len(observed))):
            raise AssertionError(f'Missing expected fallback sequence from the private peer: {observed}')
        # The worker samples the clock after the final response. Allow a second boundary
        # between the peer and worker samples; both run in the same native timezone.
        completed_times = {time.strftime('%H:%M:%S', time.localtime(p['observed'] + offset))
                           for p in responses if p['route'] == expected[-1][0] for offset in (0, 1)}
        if displayed['checked'] not in completed_times:
            raise AssertionError(f'Overview time {displayed["checked"]} differs from peer times {completed_times}')
    if outage['checked'] == recovery['checked'] or not all(p['authenticated'] for p in probes):
        raise AssertionError('Missing a new authenticated connection check')
    state = invoke('describe')
    rows = json.dumps(state['activity'])
    if (state['logging']['level'] != 'none' or peer.uploads or list(media.iterdir())
            or state['lastSuccessfulSync'] is not None
            or any(s in rows for s in (*ROUTES, 'HTTP 503', KEY, PRIVATE_BODY))):
        raise AssertionError('Unexpected transfer, connection log entry or diagnostic disclosure')
    with closing(sqlite3.connect((profile / 'active/sync-state.db').as_uri() + '?mode=ro', uri=True)) as db:
        mappings, clocks = db.execute('SELECT (SELECT count(*) FROM sync_entries),'
                                      ' (SELECT count(*) FROM sync_account_status)').fetchone()
    if mappings or clocks:
        raise AssertionError('The empty inbox acquired a transfer mapping or an account clock')
    return dict(outage=outage, recovery=recovery, probes=probes, logging='none', uploads=0,
                mappings=mappings, accountClocks=clocks, lastSuccessfulSync=state['lastSuccessfulSync'])
