"""Expected Overview labels for the native editor, independent of the worker and activity log."""
from dataclasses import dataclass


# The reserve control and archived candidate packages translated only the
# heading and pending-recheck note. Unknown revisions must use localized counts.
ENGLISH_COUNTS = {
    '182d21a443d1ee9abe0ae5043bfc22d1c87e9c1d',
    '6fb3f71156456944769cf20107ff49a8e343a022',
    'e581dd7649281132d55694a34c761c8917df1f6a',
    '77569b9fdd139e4f13fece40d4d0cf8a87a6ce1e',
    'dab7a4d5637924fb013f96e0e300b31bbb11ae06',
    'db0ade092c6d1b91a3b24a41c5075acbea7eb93c',
    '25221fec504d627563d0a3a29d1b8dc0cbdf080f',
    'c4612411aa52b1e4f570326342305e8452f4096e',
    '473eca1e0359b33561aef7531243c9dc78895991',
    '659dcc94dbef2d72ad33e375680aad1db17186ba',
    '6d89e7d45497f7c485250cc57811d31cc8cd56e1',
    'fea47882d9e42d8743e26b331e1b099eb1ec18bf',
}
COUNTS = {'uploaded': 'hochgeladen', 'downloaded': 'heruntergeladen', 'unchanged': 'unverändert',
          'pending': 'ausstehend', 'deleted': 'gelöscht', 'failed': 'fehlgeschlagen'}


def packaged_revision(exe):
    """A local development build has no package receipt."""
    try:
        return exe.with_name('REVISION.txt').read_text().strip()
    except FileNotFoundError:
        return None


@dataclass(frozen=True)
class ScanLabels:
    german: bool = False
    revision: str | None = None

    @classmethod
    def german_editor(cls, exe):
        return cls(True, packaged_revision(exe))

    def report(self, counts):
        localized = self.german and self.revision not in ENGLISH_COUNTS
        parts = [f'{counts[key]} {translation if localized else key}'
                 for key, translation in COUNTS.items() if key in counts]
        if not parts:
            parts.append('Scanbericht empfangen' if localized else 'Scan report received')
        unchecked = counts.get('uncheckedUploadFailures', 0)
        if unchecked:
            note = 'Lokale Fehler, erneute Prüfung ausstehend' if self.german else 'Local errors awaiting recheck'
            parts.append(f'{note} ({unchecked})')
        return '  ·  '.join(parts)

    def worker(self, *, uploaded=0, downloaded=0, unchanged=0, pending=0, failed=0, unchecked=0):
        """The normal scan and watch responses omit the deletion counter."""
        return self.report(dict(uploaded=uploaded, downloaded=downloaded, unchanged=unchanged,
                                pending=pending, failed=failed, uncheckedUploadFailures=unchecked))

    def match(self, labels, *expected):
        """Only accept the value immediately under the current Overview heading."""
        labels = iter(labels)
        for label in labels:
            if label in ('Activity log', 'Aktivitätsprotokoll'):
                return None
            if label in ('Last scan', 'Letzter Durchlauf'):
                if label != ('Letzter Durchlauf' if self.german else 'Last scan'):
                    return None
                report = next(labels, '')
                return report if report in expected else None
        return None


def read_last_scan(ui, language, *expected):
    """Discard a partial AT-SPI traversal when the language or tab changes."""
    try:
        labels = (node.get_name() for node in ui.nodes() if node.get_role_name() == 'label')
        return language.match(labels, *expected)
    except ui.access_error:
        # ui.wait bounds retries. Each new traversal checks both processes.
        return None
