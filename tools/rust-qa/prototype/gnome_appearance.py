"""Measure the ordinary editor's label and panel under the private GNOME system settings."""
import hashlib
import json
import os
from pathlib import Path
import subprocess

from PIL import Image


def verify(app, exe, profile, peer, output, control, click, focus, picture, worker_pid, wait):
    from gi.repository import Atspi, Gio, GLib

    work = profile.parent
    assert Path(os.environ['XDG_CONFIG_HOME']) == work / 'xdg_config_home'
    assert Path(os.environ['HOME']) == work / 'home' and os.environ['GSETTINGS_BACKEND'] == 'dconf'
    scheme = Gio.Settings.new('org.gnome.desktop.interface')
    contrast = Gio.Settings.new('org.gnome.desktop.a11y.interface')
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    sources = ['org.freedesktop.appearance', 'org.gnome.desktop.a11y.interface']

    def portal_state():
        values = bus.call_sync('org.freedesktop.portal.Desktop', '/org/freedesktop/portal/desktop',
                               'org.freedesktop.portal.Settings', 'ReadAll', GLib.Variant('(as)', (sources,)),
                               None, Gio.DBusCallFlags.NONE, 3000, None).unpack()[0]
        appearance = values.get(sources[0], {})
        return (appearance.get('color-scheme'), appearance.get('contrast', values.get(sources[1], {}).get('high-contrast')))

    control('1 uploaded', ('label',), prefix=True)
    watching = wait(worker_pid, 'watcher before the GNOME settings switch')
    original = (profile / 'active/config.yaml').read_bytes()
    click('Connection')
    focus()
    label = control('Immich API URL', ('label',))
    area = Atspi.Component.get_extents(label, Atspi.CoordType.WINDOW)
    assert area.width > 20 and area.height > 8 and label.get_process_id() == app.pid
    before = (scheme.get_string('color-scheme'), contrast.get_boolean('high-contrast'))
    cases = [('prefer-light', False), ('prefer-dark', False), ('prefer-dark', True),
             ('prefer-light', True), ('prefer-light', False)]
    states = []
    position = None
    try:
        for index, (mode, high) in enumerate(cases):
            assert scheme.set_string('color-scheme', mode) and contrast.set_boolean('high-contrast', high)
            Gio.Settings.sync()
            target = 1 if mode == 'prefer-dark' else 2
            wait(lambda: portal_state() == (target, high), f'portal to report {mode}, contrast {high}')
            name = f'{index}-{mode}-{"contrast" if high else "normal"}'

            def measure():
                nonlocal position
                if not picture(name):
                    return None
                with Image.open(output / (name + '.png')) as frame:
                    image = frame.convert('RGB')
                count, panel = max(image.getcolors(image.width * image.height))
                if count < 200_000 or len(set(panel)) != 1:
                    return None
                level = panel[0]
                dark = mode == 'prefer-dark'
                if high:
                    if level != (0 if dark else 255):
                        return None
                elif not (0 < level <= 80 if dark else 175 <= level < 255):
                    return None
                if position is None:
                    left = next(x for x in range(image.width) if image.getpixel((x, 505)) == panel)
                    top = next(y for y in range(54, image.height) if image.getpixel((left + 55, y)) == panel)
                    position = (left + area.x, top + area.y)
                x, y = position
                crop = image.crop((x, y, x + area.width, y + area.height))
                histogram = crop.getcolors(area.width * area.height)
                # Ordinary dark egui uses gray text. Check its separation from the panel.
                # In the two contrast modes the requested ink is respectively white and black.
                separation = 230 if high else 85
                ink_pixels = sum(n for n, rgb in histogram if
                                 (min(rgb) - level if dark else level - max(rgb)) >= separation)
                if ink_pixels < 8 or sum(n for n, rgb in histogram if rgb == panel) < 40:
                    return None
                ink = (max if dark else min)(rgb for _, rgb in histogram)
                return dict(panelRgb=panel, labelInkPixels=ink_pixels, labelInkRgb=ink,
                            labelSha256=hashlib.sha256(crop.tobytes()).hexdigest(),
                            labelRect=[x, y, area.width, area.height])

            observed = wait(measure, f'visible label and panel for {name}', 12)
            states.append(dict(scheme=mode, contrast=high, portal=list(portal_state()), **observed))
            assert app.poll() is None and worker_pid() == watching and len(peer.uploads) == 1
        assert states[0]['panelRgb'] == states[-1]['panelRgb']
        assert states[0]['labelSha256'] == states[-1]['labelSha256']
    finally:
        assert scheme.set_string('color-scheme', before[0]) and contrast.set_boolean('high-contrast', before[1])
        Gio.Settings.sync()
    click('Quit')
    assert app.wait(timeout=15) == 0 and (profile / 'active/config.yaml').read_bytes() == original
    result = dict(desktop=subprocess.check_output(['gnome-shell', '--version'], text=True).strip(),
                  protocol='Wayland', desktopPid=app.pid, watcherPid=watching, states=states,
                  uploadedOnce=len(peer.uploads) == 1, normalQuit=True,
                  sha256={path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                          for path in (exe, exe.with_name('immich-folder-watch-worker'))})
    (output / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
