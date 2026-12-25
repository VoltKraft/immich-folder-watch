"""Observe an actual signed Avalonia Save and a later start with a reserved config.yaml."""
from contextlib import contextmanager, ExitStack
import csv
import ctypes
from http.server import ThreadingHTTPServer
import io
import os
from pathlib import Path
import runpy
import sqlite3
import threading

from PIL import ImageGrab
from run import sha
from same_profile import rows, worker
from session import wait_for
from x11 import WindowAttributes, bind


PARKED = 'ifw-retired-config-v1'


@contextmanager
def api(asset_id):
    fixture = runpy.run_path('/prototype/worker_flow.py')

    class ObservedPeer(fixture['Peer']):
        def respond(self, code, data):
            self.server.requests.append((self.command, self.path, code))
            return super().respond(code, data)

    with ThreadingHTTPServer(('127.0.0.1', 0), ObservedPeer) as peer, ExitStack() as stack:
        peer.uploads, peer.rejected_key_requests, peer.upload_receipt = [], 0, dict(id=asset_id)
        peer.requests = []
        thread = threading.Thread(target=peer.serve_forever)
        thread.start()
        stack.callback(thread.join)
        stack.callback(peer.shutdown)
        yield peer, fixture['KEY']


def files(profile):
    return {p.name: [p.stat().st_ino, sha(p)] for p in profile.iterdir()
            if p.is_file() and (p.name in ('config.yaml', PARKED) or p.name.startswith('sync-state.db'))}


def footer(display, xid):
    attr = WindowAttributes()
    assert display.attributes(display.display, xid, ctypes.byref(attr)) and attr.map_state == 2
    bounds = (attr.x, attr.y + attr.height - 140, attr.x + attr.width, attr.y + attr.height)
    image = ImageGrab.grab(xdisplay=os.environ['DISPLAY']).crop(bounds).convert('RGB')
    return image, bounds


def words(image):
    # Read only this synthetic window's footer. The PID and visible XID are
    # independently verified by the signed apphost observer before this call.
    lib = ctypes.CDLL('libtesseract.so.5.5')
    ptr = ctypes.c_void_p
    create = bind(lib, 'TessBaseAPICreate', ptr)
    init = bind(lib, 'TessBaseAPIInit3', ctypes.c_int, ptr, ctypes.c_char_p, ctypes.c_char_p)
    set_image = bind(lib, 'TessBaseAPISetImage', None, ptr, ctypes.c_char_p, *([ctypes.c_int] * 4))
    text = bind(lib, 'TessBaseAPIGetTsvText', ptr, ptr, ctypes.c_int)
    delete_text = bind(lib, 'TessDeleteText', None, ptr)
    delete = bind(lib, 'TessBaseAPIDelete', None, ptr)
    handle = create()
    assert handle
    try:
        assert init(handle, b'/usr/share/tesseract/tessdata', b'eng') == 0
        image = image.resize((image.width * 2, image.height * 2))
        pixels = image.tobytes()
        set_image(handle, pixels, image.width, image.height, 3, image.width * 3)
        raw = text(handle, 0)
        assert raw
        try:
            data = ctypes.string_at(raw).decode('utf-8')
        finally:
            delete_text(raw)
    finally:
        delete(handle)
    # Tesseract's C API emits TSV without the column header.
    keys = 'level page block para line word left top width height conf text'.split()
    return [r for r in csv.DictReader(io.StringIO(data), fieldnames=keys, delimiter='\t')
            if r['level'] == '5' and r['text']]


def click_footer(display, xid, name):
    def locate():
        image, bounds = footer(display, xid)
        found = [r for r in words(image) if r['text'].strip('.,').lower() == name.lower()]
        return (found, bounds) if found else None
    found, bounds = wait_for(locate, 16, f'No visible {name} button in the signed desktop footer')
    # The button is in the top row of the footer, above any operation message.
    target = min(found, key=lambda row: int(row['top']))
    x = bounds[0] + (int(target['left']) + int(target['width']) // 2)//2
    y = bounds[1] + (int(target['top']) + int(target['height']) // 2)//2
    xtest = ctypes.CDLL('libXtst.so.6')
    motion = bind(xtest, 'XTestFakeMotionEvent', ctypes.c_int, ctypes.c_void_p, *([ctypes.c_int] * 3), ctypes.c_ulong)
    button = bind(xtest, 'XTestFakeButtonEvent', ctypes.c_int, ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong)
    assert motion(display.display, -1, x, y, 0) and button(display.display, 1, 1, 0) and button(display.display, 1, 0, 0)
    display.sync(display.display, 0)
    return [x, y]


def save_refused(root, handle, *, empty=False):
    display, xid, session = handle
    session['useVisibleFooter'] = True
    click = click_footer(display, xid, 'Save')
    def message():
        image, _ = footer(display, xid)
        value = ' '.join(r['text'] for r in words(image))
        summary = value.casefold()
        if empty:
            observed = any(error in summary for error in ('is required', 'at least one', 'valid url'))
        else:
            observed = 'regular file' in summary and 'save failed' in summary
        if observed:
            filename = 'signed-empty-draft.png' if empty else 'signed-save-refusal.png'
            image.save(root / filename)
            return value
        return None
    return dict(click=click, message=wait_for(message, 20, 'The signed editor did not show the expected Save refusal.'))


def control(root, profile, launch):
    media = root / 'media'
    media.mkdir()
    photo = media / 'signed.jpg'
    photo.write_bytes(b'original photo from the signed desktop\n')
    profile.mkdir(mode=0o700, parents=True)
    config, kept = profile / 'config.yaml', profile / PARKED
    db = profile / 'sync-state.db'
    with api('signed-first-id') as (peer, key):
        setup = ['/worker', '--profile', str(root / 'setup')]
        draft, = worker(setup, 'describe')
        worker(setup, 'save', draft=dict(draft, serverUrl=f'http://127.0.0.1:{peer.server_port}/api', apiKey=key,
               allowInsecureHttp=True, batchIntervalSeconds=1,
               sources=[dict(path=str(media), mode='uploadAll', extensions=['.jpg'])]))
        config.write_bytes((root / 'setup/active/config.yaml').read_bytes())
        original_yaml = (config.stat().st_ino, sha(config))
        with launch(profile, media) as handle:
            def mapping():
                try:
                    saved = rows(db, immutable=False)
                except sqlite3.OperationalError as error:
                    if 'no such table' not in str(error):
                        raise
                    return None
                return saved if [r['asset_id'] for r in saved['sync_entries']] == ['signed-first-id'] else None
            before = wait_for(mapping, 35, 'The signed watcher did not map A.')
            # Dedicated stale-open Save control. The real upgrade must refuse
            # this open process; we park the disposable YAML directly so its
            # already loaded, valid draft really reaches the signed file writer.
            config.rename(kept)
            config.mkdir(mode=0o700)
            (config / 'prepared.json').write_text('{}\n')
            save = save_refused(root, handle)
            assert (kept.stat().st_ino, sha(kept)) == original_yaml and config.is_dir()
        snapshot = files(profile)
        assert rows(db, immutable=True) == before and list(snapshot) and peer.uploads == [photo.read_bytes()]
        with launch(profile, media):
            assert files(profile) == snapshot and rows(db, immutable=True) == before
        assert files(profile) == snapshot and rows(db, immutable=True) == before and peer.uploads == [photo.read_bytes()]
    return dict(oldSave=save, originalYaml=original_yaml, stopped=snapshot, mapping=before,
                coldOpenFilesUnchanged=True, uploadCount=len(peer.uploads))
