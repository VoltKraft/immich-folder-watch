"""Measure the running product window under two installed Windows contrast themes."""
from concurrent.futures import ThreadPoolExecutor
import ctypes as c
import json
import os
from pathlib import Path
import runpy
import struct
import time
import winreg

HERE = Path(__file__).resolve().parent
COLORS = runpy.run_path(str(HERE / 'windows_colors.py'))


def bind(library, name, result, *args):
    f = getattr(library, name)
    f.restype, f.argtypes = result, args
    return f


def checked(ok, label):
    if not ok:
        raise OSError(c.get_last_error(), label)


def theme_path():
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\CurrentVersion\Themes') as key:
        name = winreg.QueryValueEx(key, 'CurrentTheme')[0]
    return Path(os.path.expandvars(name)).resolve(strict=True)


def brightness(rgb):
    return sum(value * weight for value, weight in zip(rgb, (299, 587, 114), strict=True))


def select_theme(system, path, condition):
    os.startfile(str(path.resolve(strict=True)))
    return COLORS['await_state'](system.read, condition, f'Windows did not apply {path.name}', timeout=32)


def frame(folder, phase, state):
    captures = json.loads((folder / (phase + '.json')).read_bytes())
    for name, (paper, ink) in {'label': ('window','text'), 'tab': ('highlight','highlightText'),
                               'disabled': ('button','disabledText')}.items():
        bitmap = folder / f'{phase}-{name}.bmp'
        w, h, hist, digest = COLORS['label_bitmap'](bitmap)
        background, count = hist.most_common(1)[0]
        target = state.colors[ink]
        # The button outline can use the ink color too. Count glyphs only inside the border.
        raw = bitmap.read_bytes()
        start = struct.unpack_from('<I', raw, 10)[0]
        stride = (3*w+3) & ~3
        tolerance = max(2, min(20, max(abs(a-b) for a,b in zip(target,state.colors[paper],strict=True)) // 8))
        glyphs = []
        inset = 4 if name != 'label' else 1
        for y in range(inset,h-inset):
            for x in range(inset,w-inset):
                pixel = start + (h-1-y)*stride + x*3
                rgb = raw[pixel:pixel+3][::-1]
                if max(abs(a-b) for a,b in zip(rgb,target,strict=True)) <= tolerance:
                    glyphs.append((x,y))
        # Count separated text columns so a border fragment or single cursor cannot qualify.
        columns = len({x for x,_ in glyphs})
        matching = tuple(state.colors[paper]) == background
        captures['controls'][name].update(rasterSha256=digest, dominantRgb=background, dominantPixels=count,
            expectedPaper=state.colors[paper], expectedInk=target, inkPixels=len(glyphs), glyphColumns=columns,
            tolerance=tolerance, pixels=w*h, matchesPaper=matching, roleMatched=matching and len(glyphs)>=4 and columns>=3,
            topColors=hist.most_common(5))
    return dict(system=vars(state), **captures)


def trial(work, profile, mode, windows):
    system = COLORS['SystemColors'](bind, checked)
    wait = COLORS['await_state']
    initial = system.read()
    initial_theme = theme_path()
    stock = Path(os.environ['WINDIR']) / 'Resources/Ease of Access Themes'
    area = work / 'contrast-captures'
    area.mkdir()
    report = dict(mode=mode, initial=vars(initial), initialTheme=initial_theme.name)
    script = runpy.run_path(str(HERE/'windows_editor.py'))['EDITOR_HOST'] + (HERE/'contrast.ps1').read_text('ascii')
    env = dict(os.environ, IFW_EDITOR_PROFILE=str(profile), IFW_EDITOR_EXE=str(work/windows['GUI']),
               IFW_CONTRAST_AREA=str(area))
    assert initial.flags & COLORS['AVAILABLE']
    try:
        dark = select_theme(system, stock/'hc1.theme', lambda s: s.enabled and s.scheme and
                            brightness(s.colors['window']) < brightness(s.colors['text']))
        system.set_mode(dark, False)
        normal = wait(system.read, lambda s: not s.enabled, 'Could not establish ordinary colors')
        with ThreadPoolExecutor(1) as pool:
            gui = pool.submit(windows['run_ps'], script, env=env, timeout=250)
            def receive(phase, timeout):
                deadline = time.monotonic() + timeout
                output = area / (phase + '.json')
                while not output.exists():
                    if gui.done():
                        gui.result()
                        raise RuntimeError('Editor exited before ' + phase)
                    if time.monotonic() > deadline:
                        raise TimeoutError('No native capture for ' + phase)
                    time.sleep(.12)
            def observe(phase, state):
                (area / (phase + '.request')).touch()
                receive(phase, 40)
                assert system.read() == state
                report[phase] = frame(area, phase, state)
            try:
                receive('ready', 50)
                observe('ordinary', normal)
                system.set_mode(dark, True)
                live = wait(system.read, lambda s: s.enabled and s.colors == dark.colors, 'Dark contrast did not return')
                observe('dark', live)
                light = select_theme(system, stock/'hcwhite.theme', lambda s: s.enabled and s.scheme != dark.scheme
                                     and brightness(s.colors['window']) > brightness(s.colors['text']))
                observe('light', light)
                select_theme(system, stock/'hc1.theme', lambda s: s.enabled and s.colors == dark.colors)
                system.set_mode(dark, False)
                returned = wait(system.read, lambda s: s == normal, 'Named ordinary baseline was not restored')
                observe('restored', returned)
                report.update(gui.result(timeout=25))
            finally:
                (area/'cancel').touch(exist_ok=True)
    finally:
        select_theme(system, initial_theme, lambda s: s.enabled == initial.enabled and s.colors == initial.colors)
        restored = system.read()
        report['restoredSystem'] = restored.enabled == initial.enabled and restored.colors == initial.colors
        report['afterCleanup'] = vars(restored)
    panels = [report[name]['controls'] for name in ('ordinary','dark','light','restored')]
    report['restoredPortable'] = all(panels[0][name]['rasterSha256'] == panels[-1][name]['rasterSha256'] for name in panels[0])
    assert report['restoredPortable'], 'Returning to ordinary mode changed the static editor crops'
    for name, controls in zip(('dark','light'), panels[1:3], strict=True):
        if mode == 'fixed':
            for key, observed in controls.items():
                assert observed['roleMatched'], (name, key, observed)
        else:
            assert not controls['label']['roleMatched'], (name, controls['label'])
    return report
