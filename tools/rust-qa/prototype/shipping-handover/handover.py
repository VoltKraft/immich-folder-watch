"""Resume an ordinary post-deletion Rust checkpoint in two installed .NET desktop sessions."""
from contextlib import contextmanager
from copy import deepcopy
from email import message_from_bytes, policy
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import runpy
import shutil
import threading
import time


DELETION = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'checkpoint_deletion.py'))
FLOW, CHECK = DELETION['FLOW'], DELETION['CHECK']
sha, database, ticks = CHECK['sha'], CHECK['database'], CHECK['utc_ticks']
ADDED_ID = 'post-handover-id'
ADDED_NAME = 'after-handover.jpg'
ADDED_BYTES = b'original only introduced after Rust stopped\n'


class Peer(DELETION['Peer']):
    """Serve real loopback requests, separating permission probes from product mutations."""

    def do_GET(self):
        if self.path == '/api/server/ping':
            return self.reply(200, {'res': 'pong'})
        return super().do_GET()

    def _shipping_request(self):
        # The installed UI checks permissions alongside its ordinary worker. Limit
        # non-read operations to the precise invalid payloads sent by that check.
        body = self.rfile.read(int(self.headers.get('Content-Length', 0)))
        if self.headers.get('x-api-key') != FLOW['KEY']:
            return self.reply(401, {})
        invalid = 'not-a-valid-id'
        request = (self.command, self.path)
        content_type = self.headers.get('Content-Type', '')
        payload = json.loads(body) if body and 'json' in content_type else None
        if request == ('POST', '/api/search/metadata') and isinstance(payload, dict):
            if payload.get('albumIds') == [FLOW['COLLECTION']] and payload.get('page') == 1:
                result = [{'id': identifier, 'originalFileName': row['name'],
                           'fileCreatedAt': row.get('created', FLOW['CREATED']),
                           'fileModifiedAt': row.get('modified', FLOW['MODIFIED'])}
                          for identifier, row in self.server.assets.items()
                          if row['album'] == FLOW['COLLECTION'] and not row['trashed']]
                self.server.inventory_reads += 1
                self.server.inventory_times.append(time.monotonic())
                return self.reply(200, {'assets': {'items': result, 'nextPage': None}})
            if payload == {'isNotInAlbum': True, 'size': 1}:
                return self.reply(200, {'assets': {'items': [], 'nextPage': None}})
        probes = {('POST', '/api/albums'): {}, ('PUT', f'/api/albums/{invalid}/assets'): {'ids': [invalid]},
                  ('DELETE', '/api/assets'): {'ids': [invalid], 'force': False},
                  ('DELETE', f'/api/albums/{invalid}/assets'): {'ids': [invalid]},
                  ('DELETE', f'/api/albums/{invalid}'): None,
                  ('PATCH', f'/api/albums/{invalid}'): {'albumName': 'probe'}}
        if request in probes and payload == probes[request]:
            self.server.rejected_probes.append(request)
            return self.reply(400, {'message': 'Invalid permission probe input'})
        if request == ('POST', '/api/assets') and content_type.startswith('multipart/form-data'):
            message = message_from_bytes(b'Content-Type: ' + content_type.encode() + b'\r\n\r\n' + body,
                                         policy=policy.default)
            if not any(part.get_param('name', header='content-disposition') for part in message.iter_parts()):
                self.server.rejected_probes.append(request)
                return self.reply(400, {'message': 'Asset data is required'})
        self.server.unexpected.append({'method': self.command, 'path': self.path, 'json': payload})
        return self.reply(400, {'message': 'Unexpected request during handover'})

    def do_POST(self):
        return self._shipping_request() if self.server.shipping else super().do_POST()

    def do_PUT(self):
        return self._shipping_request() if self.server.shipping else super().do_PUT()

    def do_PATCH(self):
        return self._shipping_request() if self.server.shipping else super().do_PATCH()

    def do_DELETE(self):
        return self._shipping_request() if self.server.shipping else super().do_DELETE()


@contextmanager
def serving_peer(handler=Peer, *, port=0):
    with ThreadingHTTPServer(('127.0.0.1', port), handler) as peer:
        peer.assets = {'remote-id': {'name': 'remote.jpg', 'bytes': FLOW['EXISTING'], 'trashed': False, 'album': FLOW['COLLECTION']}}
        peer.albums = {FLOW['COLLECTION']: 'Summer'}
        peer.broken = peer.shipping = False
        peer.inventory_reads = 0
        peer.inventory_times = []
        for name in ('details', 'uploads', 'originals', 'trash', 'deletions', 'requests', 'renames', 'removals', 'creates', 'rejected_probes', 'unexpected'):
            setattr(peer, name, [])
        thread = threading.Thread(target=peer.serve_forever, daemon=True)
        thread.start()
        try:
            yield peer
        finally:
            peer.shutdown()
            thread.join()


def trial(worker, dotnet, reader, root, peer, launch, *, shipping_profile=None):
    """Run on one native host. launch(profile, media) provides a cleanly stopped desktop context."""
    root = root.resolve(strict=True)
    result, dates = generate(worker, dotnet, reader, root, peer)
    return resume(dotnet, reader, root, peer, launch, result, dates, shipping_profile=shipping_profile)


def generate(worker, dotnet, reader, root, peer):
    result = DELETION['trial'](worker, dotnet, reader, root, peer)
    dates = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'checkpoint_dates.py'))['after_deletion'](
        worker, dotnet, reader, root, peer, result)
    return result, dates


def resume(dotnet, reader, root, peer, launch, result, dates, *, shipping_profile=None):
    """Measure file identities within the writable desktop phase, including its second start."""
    later = dates['generation']
    original = root / 'profile' / later['copy']
    media = root / 'media'
    live = shipping_profile or root / 'shipping'
    if live.exists() and any(live.iterdir()):
        raise FileExistsError(f'Shipping profile must be empty: {live}')
    live.mkdir(mode=0o700, parents=True, exist_ok=True)
    state = live / 'sync-state.db'
    for filename, field in [('config.yaml', 'configSha256'), (state.name, 'databaseSha256')]:
        with (original / filename).open('rb') as src, (live / filename).open('xb') as dst:
            shutil.copyfileobj(src, dst)
        assert sha(live / filename) == later['receipt'][field]
    assert database(state) == later['rows']

    def donor_hashes():
        files = root / 'profile'
        return {str(p.relative_to(files)): sha(p) for p in files.rglob('*') if p.is_file()}

    captured = donor_hashes()
    database_identity = state.stat()
    corrected = media / 'remote.jpg'
    corrected_identity = corrected.stat()
    corrected_time = int(dates['fileMtimeNsAfter'])
    assert corrected_identity.st_mtime_ns == corrected_time
    previous_config = (root / ('csharp-' + later['receipt']['sequence']) / 'artifacts/rust/read-config-paths/shipping-result.json')
    attempts = json.loads(previous_config.read_bytes())['normalized']['attempts']
    before_clock = later['rows']['sync_account_status'][0]['last_successful_sync_utc']
    baseline = deepcopy(peer.assets)
    added = {'name': ADDED_NAME, 'bytes': ADDED_BYTES, 'trashed': False, 'album': FLOW['COLLECTION']}
    peer.assets[ADDED_ID] = dict(added)
    peer.shipping = True
    initial_originals = list(peer.originals)
    sessions = []
    for number in (1, 2):
        read_start, request_start = peer.inventory_reads, len(peer.requests)
        with launch(live, media):
            deadline = time.monotonic() + 38
            while time.monotonic() < deadline:
                rows = database(state)
                if (peer.inventory_reads > read_start and (media / ADDED_NAME).is_file()
                        and any(row['asset_id'] == ADDED_ID for row in rows['sync_entries'])):
                    break
                if peer.unexpected:
                    raise AssertionError(peer.unexpected)
                time.sleep(0.15)
            else:
                raise TimeoutError(f'No completed handover transfer or inventory read for launch {number}: {peer.requests[request_start:]} {peer.unexpected}')
            # Leave the resumed worker alive for its ordinary five-second local polling sweep.
            time.sleep(6)
        rows = database(state)
        old_rows = later['rows']['sync_entries']
        assert [r for r in rows['sync_entries'] if r['asset_id'] != ADDED_ID] == old_rows, rows
        fresh, = [r for r in rows['sync_entries'] if r['asset_id'] == ADDED_ID]
        account, = rows['sync_account_status']
        assert fresh['source_path'] == str(media) and fresh['account_scope'] == account['account_scope'] == old_rows[0]['account_scope']
        assert (fresh['relative_path'], fresh['album_name'], fresh['direction'], fresh['status'], fresh['file_size']) == (ADDED_NAME, 'Summer', 1, 0, len(ADDED_BYTES))
        assert ticks(account['last_successful_sync_utc']) >= ticks(fresh['last_synchronized_at_utc']) > ticks(before_clock)
        assert rows['owned_albums'] == rows['sync_timestamp_repairs'] == []
        assert peer.assets == {**baseline, ADDED_ID: added} and peer.albums == {FLOW['COLLECTION']: 'Summer'}
        assert peer.originals == initial_originals + [ADDED_ID] and peer.uploads == [FLOW['NEW']] and not peer.unexpected, (peer.originals, peer.unexpected)
        assert not (media / 'local.jpg').exists() and (media / 'remote.jpg').read_bytes() == FLOW['EXISTING']
        assert (media / ADDED_NAME).read_bytes() == ADDED_BYTES and (root / 'witness/local.jpg').read_bytes() == FLOW['NEW']
        assert peer.trash == ['local-id'] and len(peer.deletions) == 1
        assert sha(live / 'config.yaml') == later['receipt']['configSha256'] and donor_hashes() == captured
        metadata = corrected.stat()
        assert os.path.samestat(corrected_identity, metadata) and metadata.st_mtime_ns == corrected_time
        if os.name == 'nt':
            assert getattr(metadata, 'st_birthtime_ns', metadata.st_ctime_ns) == getattr(
                corrected_identity, 'st_birthtime_ns', corrected_identity.st_ctime_ns)
        assert os.path.samestat(database_identity, state.stat())
        readback = CHECK['shipping_readback'](dotnet, reader, root / f'after-shipping-{number}', live,
                                              account['account_scope'], media, rows, attempts)
        assert readback['clockUtcTicks'] == ticks(account['last_successful_sync_utc'])
        sessions.append({'rows': rows, 'shippingReadback': readback, 'correctedMtimeNs': str(metadata.st_mtime_ns),
                         'sameDatabaseAndCorrectedFile': True, 'requests': list(peer.requests[request_start:]), 'originals': list(peer.originals),
                         'databaseSha256': sha(state), 'inventoryReads': peer.inventory_reads - read_start})
    assert sessions[0]['rows'] == sessions[1]['rows']
    return {'rust': result, 'dateCorrection': dates, 'restoredReceipt': later['receipt'], 'donorFiles': captured,
            'shippingSessions': sessions, 'rejectedPermissionProbes': peer.rejected_probes,
            'newFileSha256': sha(media / ADDED_NAME), 'irrelevantOrRepeatedMutations': list(peer.unexpected)}
