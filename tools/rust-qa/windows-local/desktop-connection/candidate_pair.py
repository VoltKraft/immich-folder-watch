"""Windows x64 desktop pairs for standard-console observations."""

REVISION = 'bcb582c189ec9a4f81e98ce75241614e716cdd5d'
PACKAGE = 'f59827ff29f951bce0e74f66c2f27be5fd320954bd9a6b9d9e77127c84b2260f'
PAIR = {'immich-folder-watch.exe': '84d86a7336612bc10271ea706df5b6d8132988cb2d9893e7d87c6fac24cefdca',
        'immich-folder-watch-worker.exe': '0fe65de4ab8369c105112d2722c47b6386e1bc6b355e018cf8ea9e4f60e4b342'}

DISCONNECT = 'd0e8d92e854256ad7416fcade700aa41049c9293'
DISCONNECT_PACKAGE = '46cf2230a718d278574aa541a8336fa477cf81d9b77522676f19ccd8e99fcd8b'
DISCONNECT_PAIR = {'immich-folder-watch.exe': '9ca34d410d71216da2b5d1726f4ce621577dfbef13825fc96757af8f5befaf83',
                   'immich-folder-watch-worker.exe': '0fe65de4ab8369c105112d2722c47b6386e1bc6b355e018cf8ea9e4f60e4b342'}

PREVIOUS = 'bc7b7918849bf5d16f182fd3b583315599b774b5'
PREVIOUS_PACKAGE = 'c2897b09587def96c2a58cb818705985370f635e9aae9ac08824398676e3a57e'
PREVIOUS_PAIR = {'immich-folder-watch.exe': '29b1bd67475950f7b6495b785ac2126187269da95836a7ae458a79c31d869ef4',
                 'immich-folder-watch-worker.exe': 'd0de8ff8b87da88940e57c08a8abc33734a01985e44b2032f3c18446724d4b19'}

PACKAGES = {REVISION: (PACKAGE, PAIR), DISCONNECT: (DISCONNECT_PACKAGE, DISCONNECT_PAIR),
            PREVIOUS: (PREVIOUS_PACKAGE, PREVIOUS_PAIR)}


def check_package(revision, package, entries):
    if revision in PACKAGES:
        expected, pair = PACKAGES[revision]
        if package == expected and all(entries.get(name) == value for name, value in pair.items()):
            return
    raise ValueError('Expected the matching bcb582c1, d0e8d92e or bc7b7918 x64 desktop and worker.')
