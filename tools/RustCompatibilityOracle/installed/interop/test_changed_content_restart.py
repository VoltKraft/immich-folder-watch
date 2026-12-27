"""Check the distinction between a successful changed upload and its two HTTP attempts."""
from copy import deepcopy
from datetime import datetime, timezone
from email.message import EmailMessage
from email.policy import SMTP
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from changed_content_restart import CONTROL, EDITED, ORIGINAL, RESTARTED, digest, legacy_id, verify_posts, verify_snapshots


def post(out, name, status, number, *, identity=None):
    media = Path('/media')
    data, _, ns = RESTARTED[name]
    message = EmailMessage(policy=SMTP)
    message.set_type('multipart/form-data')
    form = dict(assetData=data, filename=name.encode(),
                fileModifiedAt=datetime.fromtimestamp(ns // 10**9, timezone.utc).isoformat().encode())
    if status == 201:
        form.update(deviceId=b'immich-folder-watch', deviceAssetId=identity or legacy_id(media / name, data, ns).encode())
    for key, value in form.items():
        field = EmailMessage(policy=SMTP)
        field.set_content(value, maintype='application', subtype='octet-stream')
        field.add_header('Content-Disposition', 'form-data', name=key)
        message.attach(field)
    _, body = message.as_bytes().split(b'\r\n\r\n', 1)
    output = out / f'{number}.body'
    output.write_bytes(body)
    return dict(phase='restarted', filename=name, kind='matched-image', status=status, bodyFile=output.name,
                contentType=message['Content-Type'], bodySha256=digest(body), bytesRead=len(body), declaredBytes=len(body))


class RestartTraceTests(unittest.TestCase):
    def test_post_quit_mapping_requires_the_new_timestamp_content_and_history(self):
        first_mtime = '2024-02-03T04:05:06.0000000+00:00'
        next_mtime = '2024-02-03T04:06:06.0000000+00:00'
        first_sync = '2026-01-01T00:00:00.0000001+00:00'
        next_sync = '2026-01-01T00:00:00.0000002+00:00'
        first = dict(lastSync=first_sync, entries={})
        for number, (name, (data, asset, _)) in enumerate(ORIGINAL.items(), 1):
            first['entries'][name] = dict(rowid=number, account_scope='scope', source_key='/media', source_path='/media',
                                          relative_path=name, relative_path_key=name, asset_id=asset, file_size=len(data),
                                          direction=0, status=0, last_write_time_utc=first_mtime,
                                          last_synchronized_at_utc=first_sync)
        second = deepcopy(first)
        second['lastSync'] = next_sync
        second['entries'][EDITED].update(asset_id=RESTARTED[EDITED][1], last_write_time_utc=next_mtime,
                                         last_synchronized_at_utc=next_sync)
        verify_snapshots(first, second)
        for name, column, wrong in ((EDITED, 'last_write_time_utc', first_mtime), (EDITED, 'rowid', 3),
                                    (EDITED, 'relative_path_key', 'different'), (EDITED, 'last_synchronized_at_utc', first_sync),
                                    (EDITED, 'asset_id', ORIGINAL[EDITED][1]), (CONTROL, 'file_size', 0),
                                    (CONTROL, 'direction', 1), (CONTROL, 'status', 1)):
            changed = deepcopy(second)
            changed['entries'][name][column] = wrong
            with self.subTest(file=name, column=column), self.assertRaises(ValueError):
                verify_snapshots(first, changed)

    def test_only_the_rewound_changed_file_can_complete_its_challenged_upload(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp)
            modern = post(out, EDITED, 422, 0)
            accepted = post(out, EDITED, 201, 1)
            stale = legacy_id(Path('/media') / EDITED, ORIGINAL[EDITED][0], ORIGINAL[EDITED][2])
            bad = post(out, EDITED, 201, 2, identity=stale.encode())
            control = post(out, CONTROL, 201, 3)
            verify_posts([modern, accepted], 'restarted', RESTARTED, Path('/media'), out)
            for trace in [[accepted], [accepted, modern], [modern, bad], [modern, accepted, control],
                          [modern, accepted, accepted]]:
                with self.subTest(statuses=[row['status'] for row in trace]), self.assertRaises(ValueError):
                    verify_posts(trace, 'restarted', RESTARTED, Path('/media'), out)


if __name__ == '__main__':
    unittest.main()
