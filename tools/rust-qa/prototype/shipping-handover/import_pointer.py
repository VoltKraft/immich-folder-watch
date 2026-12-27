"""Click a visible button on the selected first-import or resume dialog in the isolated GNOME fixture."""
from contextlib import ExitStack
from io import BytesIO
from itertools import groupby
import json
import os
from pathlib import Path
import time

from PIL import Image, ImageChops
from gi.repository import Gio, GLib

REMOTE = 'org.gnome.Mutter.RemoteDesktop'
SCREEN = 'org.gnome.Mutter.ScreenCast'
DISPLAY = 'org.gnome.Mutter.DisplayConfig'
W, H = 660, 350
FIRST = ('Import your .NET profile?', 'Vorhandenes .NET-Profil übernehmen?')
RESUME = ('Finish your .NET profile import?', 'Übernahme des .NET-Profils abschließen?')
UPDATED = ('Import the updated .NET profile?', 'Aktualisiertes .NET-Profil übernehmen?')
LABELS = {
    'Quit': ('Quit', 'Beenden'),
    'Review paths again': ('Review paths again', 'Pfade erneut prüfen'),
    'Import profile': ('Import profile', 'Profil übernehmen'),
    'Import updated profile': ('Import updated profile', 'Aktualisiertes Profil übernehmen'),
    'Continue without importing': ('Continue without importing', 'Ohne Übernahme fortfahren'),
    'Finish import': ('Finish import', 'Übernahme abschließen'),
}


def locate(im, boxes, size=(W, H)):
    """Find a single native client, using its fill, edges and accessible text positions."""
    w, h = size
    if im.size != (1024, 768):
        raise ValueError('Expected the private 1024x768 monitor at scale 1')
    px = im.load()
    candidates = set()
    for y in range(32, im.height, 8):
        x = 0
        for color, group in groupby(px[i, y] for i in range(im.width)):
            length = sum(1 for _ in group)
            if length == w:
                candidates.add((x, color))
            x += length
    found = []
    for left, color in candidates:
        for bottom in range(32+h, im.height):
            probes = [left+w*n//10 for n in (1, 3, 5, 7, 9)]
            if not all(px[x, bottom-1] == color and px[x, bottom] != color for x in probes):
                continue
            top = bottom-h
            if not all(px[x, top] == color and px[x, top-1] != color for x in probes):
                continue
            if not all(px[left+1, y] == px[left+w-2, y] == color for y in range(top+8, bottom-8, 24)):
                continue
            for x, y, width, height in boxes.values():
                if not (0 <= x < x+width <= w and 0 <= y < y+height <= h):
                    break
                # Detect rendered glyphs in the title, field captions and selected button.
                region = im.crop((left+x+2, top+y+2, left+x+width-2, top+y+height-2))
                colors = region.getcolors(region.width*region.height)
                base = max(colors)[1]
                contrast = sum(n for n, c in colors if max(abs(a-b) for a,b in zip(c, base)) >= 40)
                if contrast < 10:
                    break
            else:
                found.append((left, top, color))
    if len(found) != 1:
        raise ValueError(f'Expected exactly one visible client matching the geometry and labels, found {len(found)}')
    return found[0]


def click_dialog_button(app, output, label, *, installed_paths=None):
    """Call inside the existing private display, with a new per-click output directory."""
    from import_desktop import Atspi, check_alive, checked_start, nodes, wait_for
    if os.environ.get('WAYLAND_DISPLAY') != 'ifw-import-test' or not Path('/qa').is_dir():
        raise RuntimeError('Expected the isolated shipping-handover compositor')
    proc = Path('/proc', str(app.pid))
    expected = proc / 'root/app/bin/immich-folder-watch' if installed_paths else Path('/portable/immich-folder-watch')
    if not expected.samefile(proc / 'exe'):
        raise RuntimeError('Expected the packaged desktop in this namespace')
    if label not in LABELS:
        raise ValueError(f'Unsupported import-dialog button: {label}')
    output = Path(output)
    output.mkdir(mode=0o700, exist_ok=False)
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)

    def call(service, path, interface, method, params=None):
        return bus.call_sync(service, path, interface, method, params, None, Gio.DBusCallFlags.NONE, 3000, None).unpack()

    def overview():
        return call('org.gnome.Shell', '/org/gnome/Shell', 'org.freedesktop.DBus.Properties', 'Get',
                    GLib.Variant('(ss)', ('org.gnome.Shell', 'OverviewActive')))[0]

    def current_boxes():
        if installed_paths:
            from gnome_trial import control
            button = control(LABELS[label][0], ('button',))
            # The sandbox's accessibility connection is proxied. Select the
            # button's owning window and check the exact two synthetic paths.
            frame = button
            while frame.get_role_name() not in ('frame', 'window', 'dialog'):
                frame = frame.get_parent()
                if frame is None:
                    raise RuntimeError('The installed button has no owning dialog')
            items = []
            pending = [frame]
            while pending:
                node = pending.pop()
                items.append(node)
                pending.extend(node.get_child_at_index(i) for i in range(node.get_child_count()))
            labels = {item.get_name() for item in items if item.get_role_name() == 'label'}
            if not set(installed_paths).issubset(labels):
                raise RuntimeError('The installed dialog does not show both selected profile paths')
        else:
            items = nodes(app.pid)
        titles = {'Finish import': RESUME, 'Import profile': FIRST, 'Continue without importing': FIRST,
                  'Import updated profile': UPDATED}
        expected = {'title': titles.get(label, FIRST + RESUME + UPDATED),
                    'source': ('Existing .NET profile', 'Vorhandenes .NET-Profil'),
                    'target': ('Rust profile destination', 'Ziel für das Rust-Profil'), 'button': LABELS[label]}
        bounds = {}
        for tag, labels in expected.items():
            roles = ('button', 'push button') if tag == 'button' else ('label',)
            items_for_label = [n for n in items if n.get_name() in labels and n.get_role_name() in roles]
            if len(items_for_label) != 1:
                raise RuntimeError('Expected one visible import dialog with matching heading, source, destination and action')
            if tag == 'button':
                state = items_for_label[0].get_state_set()
                if not all(state.contains(s) for s in (Atspi.StateType.ENABLED, Atspi.StateType.SENSITIVE)):
                    raise RuntimeError(f'{label} is disabled')
            rect = Atspi.Component.get_extents(items_for_label[0], Atspi.CoordType.WINDOW)
            bounds[tag] = (rect.x, rect.y, rect.width, rect.height)
        return bounds

    boxes = current_boxes()
    with ExitStack() as stack:
        session, = call(REMOTE, '/org/gnome/Mutter/RemoteDesktop', REMOTE, 'CreateSession')
        def input_call(method, params=None):
            return call(REMOTE, session, REMOTE+'.Session', method, params)
        monitor = call(DISPLAY, '/org/gnome/Mutter/DisplayConfig', DISPLAY, 'GetCurrentState')[1][0][0][0]
        session_id, = call(REMOTE, session, 'org.freedesktop.DBus.Properties','Get',GLib.Variant('(ss)',(REMOTE+'.Session','SessionId')))
        capture, = call(SCREEN, '/org/gnome/Mutter/ScreenCast', SCREEN, 'CreateSession', GLib.Variant('(a{sv})', ({'remote-desktop-session-id':GLib.Variant('s',session_id)},)))
        stream, = call(SCREEN,capture,SCREEN+'.Session','RecordMonitor',GLib.Variant('(sa{sv})',(monitor,{'cursor-mode': GLib.Variant('u',0)})))
        videos = []
        sub = bus.signal_subscribe(SCREEN, SCREEN+'.Stream','PipeWireStreamAdded',stream,None,Gio.DBusSignalFlags.NONE,lambda *args: videos.append(args[5].unpack()[0]))
        stack.callback(bus.signal_unsubscribe, sub)
        input_call('Start')
        stack.callback(input_call, 'Stop')
        def video_ready():
            ctx = GLib.MainContext.default()
            while ctx.pending(): ctx.iteration(False)
            return videos
        video, = wait_for(video_ready, 8, 'Missing private PipeWire stream')
        capture_log = output/'capture.log'
        gst = checked_start(stack, ['gst-launch-1.0','-q','pipewiresrc',f'path={video}','!','videoconvert','!','pngenc','!','multifilesink','max-files=2','location='+str(output/'frame-%07d.png')],capture_log)

        def frame(after):
            check_alive(gst, capture_log)
            for path in sorted(output.glob('frame-*.png'), reverse=True):
                if path.name <= after:
                    break
                try:
                    data = path.read_bytes()
                except FileNotFoundError:
                    continue
                if data.endswith(b'IEND\xaeB`\x82'):
                    return Image.open(BytesIO(data)).convert('RGB')
            return None

        def motion(x, y):
            input_call('NotifyPointerMotionAbsolute', GLib.Variant('(sdd)', (stream, x, y)))

        after_overview = ''
        def visible_frame():
            nonlocal after_overview
            if overview():
                # ScreenCast can still hold a frame from before the shell covered the dialog.
                after_overview = max((p.name for p in output.glob('frame-*.png')), default='')
                for down in (True, False):
                    input_call('NotifyKeyboardKeysym', GLib.Variant('(ub)', (0xff1b, down)))
                    time.sleep(.06)
                wait_for(lambda: not overview(), 3, 'GNOME Shell did not dismiss its overview')
            image = frame(after_overview)
            if image is None:
                return None
            try:
                geometry = locate(image, boxes)
            except ValueError:
                return None  # The compositor can still be animating the overview.
            return image, geometry

        first = wait_for(visible_frame, 8, 'The monitor did not show the selected import dialog')
        left, top, fill = origin = first[1]
        x, y, w, h = boxes['button']
        target = (left+x+w/2, top+y+h/2)
        # A second launch can leave the import dialog visible without pointer focus.
        # Focus an empty area of this client before checking its button hover.
        neutral = first[0].crop((left+W-32, top+H-32, left+W-18, top+H-18))
        if neutral.getcolors(1) != [(neutral.width * neutral.height, fill)]:
            raise RuntimeError('Expected empty space in the selected import dialog')
        def focus_client():
            motion(left+W-25, top+H-25)
            time.sleep(.12)
            input_call('NotifyPointerButton', GLib.Variant('(ib)', (0x110, True)))
            try:
                time.sleep(.08)
            finally:
                input_call('NotifyPointerButton', GLib.Variant('(ib)', (0x110, False)))
            time.sleep(.35)
            before, geometry = wait_for(visible_frame, 6, 'The dialog did not reappear after pointer motion')
            if geometry != origin or boxes != current_boxes():
                raise RuntimeError('The selected import dialog moved before hit testing')
            return before

        before = focus_client()
        before.save(output/'before.png')
        motion(*target)
        crop = (left+x+2, top+y+2, left+x+w-2, top+y+h-2)
        initial = before.crop(crop)
        last_overview = after_overview
        def hover():
            nonlocal last_overview
            scene = visible_frame()
            if scene is None or scene[1] != origin:
                return None
            if last_overview != after_overview:
                # The exact dialog is visible again. Reposition over the verified button.
                last_overview = after_overview
                motion(*target)
                return None
            image = scene[0]
            changed = ImageChops.difference(initial, image.crop(crop)).convert('L').histogram()
            if sum(changed[4:]) > (w-4)*(h-4)//5 and not overview():
                return image
            return None
        try:
            after = wait_for(hover, 7, f'{label} did not visibly respond to the pointer')
            focus_attempts = 1
        except TimeoutError:
            # A newly mapped client can miss the initial pointer focus. Recheck its
            # geometry and focus only its empty area before attempting hover again.
            if not (scene := visible_frame()) or scene[1] != origin or current_boxes() != boxes:
                raise
            before = focus_client()
            before.save(output/'before-second-focus.png')
            initial = before.crop(crop)
            motion(*target)
            after = wait_for(hover, 7, f'{label} did not visibly respond after refocusing the dialog')
            focus_attempts = 2
        after.save(output/'hover.png')
        if overview() or boxes != current_boxes() or app.poll() is not None:
            raise RuntimeError('The selected import dialog changed before the click')
        (output/'hit.json').write_text(json.dumps({'pid':app.pid,'label':label,'client':[left,top,W,H],
             'fill':fill,'controls':boxes,'pointer':target,'monitor':monitor,'focusAttempts':focus_attempts}, indent=2)+'\n')
        input_call('NotifyPointerButton',GLib.Variant('(ib)',(0x110,True)))
        try:
            time.sleep(.08)
        finally:
            input_call('NotifyPointerButton',GLib.Variant('(ib)',(0x110,False)))
