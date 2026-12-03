"""Compare saved GNOME activity with committed transfers and an accepted, unmapped upload."""
from collections import Counter
import threading

from accepted_clock import clear_mapping_refusal, set_mapping_refusal
from duplicate_names import state
from gnome_named_mirror import digest
from immich_server import png


class TransferLogTrial:
    def __init__(self, profile, album_id, case):
        self.profile = profile
        self.database = profile / 'active/sync-state.db'
        self.album_id = album_id
        self.case = case
        self.armed = threading.Event()
        self.refusal = threading.Event()
        self.refused_id = None

    def assigned(self, album_id, ids):
        if self.armed.is_set() and not self.refusal.is_set():
            assert album_id == self.album_id and len(ids) == 1
            set_mapping_refusal(self.database)
            self.refused_id, = ids
            self.refusal.set()

    def daily_lines(self):
        activity = self.profile / 'active/activity'
        lines = []
        for path in sorted(activity.glob('immich-folder-watch-*.log')):
            header, *records = path.read_text().splitlines()
            assert header == 'Immich Folder Watch prototype activity v1'
            lines.extend(records)
        assert lines, activity
        return lines

    @staticmethod
    def transfers(lines):
        return [s for s in lines if 'Worker: Upload succeeded for ' in s or 'Worker: Downloaded asset ' in s]

    def check_first_session(self, media, ids, downloads, uploads):
        self.first = self.daily_lines()
        self.first_transfers = self.transfers(self.first)
        expected = [f'Downloaded asset {ids[path]} to {media / path}.' for path in downloads]
        expected.extend(f'Upload succeeded for {media / path} (Album: {path.parent.name}, AssetId: {ids[path]}).'
                        for path in uploads)
        if self.case == 'activity-control':
            assert not self.first_transfers and all(not any(asset in line for line in self.first) for asset in ids.values())
        else:
            messages = [s.split('[Information] Worker: ')[1].removesuffix(' System log unavailable. Saved in this profile.')
                        for s in self.first_transfers]
            assert Counter(messages) == Counter(expected), (messages, expected)

    def check_restarted(self, ui, media, api, headers, requests, rows, clock):
        assert self.transfers(self.daily_lines()) == self.first_transfers
        assert ui.state()['logging']['target'] == 'journald'
        ui.click('Open logs')
        ui.control('Close log', ('button',))
        # Also prove the previous session was loaded by the control that has only batch totals.
        batch = next(s for s in self.first if 'Scan finished.' in s and ', downloaded 0,' not in s)
        for line in [batch, *self.first_transfers]:
            ui.control(line, ('label',))
        ui.snapshot('reopenedTransferLog')
        ui.click('Close log')
        self.armed.set()
        album, = {fields[2] for fields in rows.values() if fields[2]}
        failed = media / album / 'unrecorded.png'
        data = png()
        failed.write_bytes(data)
        assert self.refusal.wait(50), 'The extra original did not reach its album'
        def failed_scan():
            return next((n.get_name() for n in ui.nodes() if n.get_role_name() == 'label'
                         and n.get_name().startswith('0 uploaded') and n.get_name().endswith('1 failed')), None)
        scan = ui.wait(failed_scan, 'refused mapping on the overview', 50)
        assert state(self.profile) == (rows, clock) and failed.read_bytes() == data
        assert api.call('GET', '/assets/' + self.refused_id + '/original', headers=headers, raw=True) == data
        album_page = api.call('POST', '/search/metadata', {'page': 1, 'albumIds': [self.album_id]}, headers)['assets']
        assert not album_page.get('nextPage')
        assert any(a['id'] == self.refused_id and a['originalFileName'] == failed.name for a in album_page['items'])
        accepted = [r for r in requests if r.get('id') == self.refused_id and r['method'] == 'POST']
        assert accepted and accepted[0] == dict(method='POST', id=self.refused_id, result='created',
                                                 name=failed.name, sha256=digest(data), status=201)
        lines = self.daily_lines()
        assert all(headers['x-api-key'] not in line for line in lines)
        assert self.transfers(lines) == self.first_transfers
        assert any(str(failed) in s and '[Error]' in s for s in lines), lines
        return dict(case=self.case, committedLines=self.first_transfers, previousBatchLine=batch,
                    refusedScan=scan, refusedPath=str(failed), refusedAssetId=self.refused_id,
                    refusedOriginalSha256=digest(data), acceptedBeforeRefusal=accepted[0],
                    unchangedRowsAndClock=True, successfulEntriesAfterRefusal=len(self.first_transfers))

    def finish(self):
        clear_mapping_refusal(self.database)
        assert self.transfers(self.daily_lines()) == self.first_transfers
