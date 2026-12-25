"""Recheck the raw Windows first-launch and restart UIA lines on the host."""

# Earlier packages displayed English counters in both languages. Original
# receipts from before the observer change did not record the heading.
LEGACY = frozenset({
    'fea47882d9e42d8743e26b331e1b099eb1ec18bf',
    '6d89e7d45497f7c485250cc57811d31cc8cd56e1',
    '6fb3f71156456944769cf20107ff49a8e343a022',
    '659dcc94dbef2d72ad33e375680aad1db17186ba',
    '473eca1e0359b33561aef7531243c9dc78895991',
    '79b81cc357eaf7b8f952a1cf05a1045775029d1c',
    '182d21a443d1ee9abe0ae5043bfc22d1c87e9c1d',
    '2261254c5fcbe74cb27efbfa78b8369025fac108',
    '81f5b6b017b1d6f78c35fee884c9349f79d9ddec',
    'f283d0e6a8b43f4bc7ac0f4132429d6e5c676a1c',
    '585aef446109c60de744f2f714b605a5a689c3d1',
    '56dfbd890bf3690a614017fdc23fbe450294cb2a',
    '232be0d66636c77c5d8ce756a8c21a63bbc0bd8b',
    'e581dd7649281132d55694a34c761c8917df1f6a',
    '289cac03b18a168014c4303bb42b8476f55056c2',
    '27e52c1f04b6fb208b27ff4e3ff0ab1c4e753e64',
})


def verify(revision, first, restarted):
    legacy = revision in LEGACY
    heading = first.get('scanHeading')
    if heading not in ('Last scan', 'Letzter Durchlauf'):
        if not legacy or 'scanHeading' in first or 'scanHeading' in restarted:
            return False
    if restarted.get('scanHeading') != heading:
        return False
    labels = ('uploaded', 'downloaded', 'unchanged', 'pending', 'deleted', 'failed')
    if heading == 'Letzter Durchlauf' and not legacy:
        labels = ('hochgeladen', 'heruntergeladen', 'unverändert', 'ausstehend', 'gelöscht', 'fehlgeschlagen')
    for session, uploaded in ((first, 1), (restarted, 0)):
        counts = (uploaded, 0, 1 - uploaded, 0, 0, 0)
        parts = [f'{count} {key}' for count, key in zip(counts, labels, strict=True)]
        if session.get('overview') not in ('  ·  '.join(parts), '  ·  '.join(parts[:4] + parts[5:])):
            return False
    return True
