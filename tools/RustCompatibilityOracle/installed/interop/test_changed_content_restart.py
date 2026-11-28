"""Check the distinction between a successful changed upload and its two HTTP attempts."""
from datetime import datetime, timezone
from email.message import EmailMessage
from email.policy import SMTP
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from changed_content_restart import CONTROL, EDITED, ORIGINAL, RESTARTED, digest, legacy_id, verify_posts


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
