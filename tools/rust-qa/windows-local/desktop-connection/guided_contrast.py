"""Check the ordinary editor and the unconfirmed WPF import prompt on the same console."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
CONTROLS = {
    'label': ('Immich API URL', 'window', 'text'),
    'tab': ('Connection', 'highlight', 'highlightText'),
    'disabled': ('Save changes', 'button', 'disabledText'),
}


def stage(job, proto):
    """Keep the original flat contrast observer layout separate from the guided scripts."""
    windows = proto / 'shipping-handover/windows'
    files = [HERE / 'guided_contrast.py', proto / 'windows_editor.py', proto.parent / 'appearance/windows_colors.py']
    files.extend(windows / name for name in ('contrast.py', 'contrast.ps1', 'contrast_pixels.ps1',
                                             'contrast_startup.ps1', 'launch_controls.ps1'))
    destination = job / 'contrast'
    destination.mkdir(parents=True)
    hashes = {}
    for source in files:
        target = destination / source.name
        shutil.copyfile(source, target)
        hashes[target.relative_to(job).as_posix()] = hashlib.sha256(target.read_bytes()).hexdigest()
    return hashes


def observe(guided, spec, seed, editor):
    trial = guided['TRIAL']
    windows = trial['WINDOWS']
    if (sys.platform != 'win32' or os.environ.get('USERNAME', '').lower() != 'ifw-ui'
            or os.environ.get('COMPUTERNAME', '').lower() != 'ifw-desktop-qa'
            or ctypes.windll.shell32.IsUserAnAdmin() or spec['mode'] != 'guided-handover'
            or spec['contrast'] != 'fixed' or 'wpfRdpGuard' in spec
            or editor != Path(r'C:\ifw-ui\app') / windows['GUI']):
        raise RuntimeError('Expected the disposable standard-user offline handover console.')

    def unclaimed():
        if (trial['APP'].exists() or trial['fingerprints']() != seed['files']
                or any(guided[key].exists() for key in ('DEFAULT', 'DEST', 'REGISTRY'))):
            raise RuntimeError('Expected the stopped, unchanged donor and no Rust import.')
        return guided['donor_snapshot']()

    before = unclaimed()
    session = windows['run_ps']("""
        $session = (Get-Process -Id $PID).SessionId
        $shells = @(Get-Process explorer | Where-Object SessionId -eq $session)
        if (-not $shells) { throw 'Expected the active test desktop.' }
        @{session=$session; explorer=$shells[0].Id} | ConvertTo-Json -Compress
    """)
    if not session['session'] or session['session'] != ctypes.windll.kernel32.WTSGetActiveConsoleSessionId():
        raise RuntimeError('The test account is outside the foreground console.')
    with tempfile.TemporaryDirectory(dir=editor.parent.parent) as scratch:
        profile = Path(scratch) / 'profile'
        description = subprocess.check_output([editor.with_name(windows['WORKER']), '--profile', profile,
                                               'describe'], timeout=20)
        if json.loads(description)['sources'] != []:
            raise RuntimeError('Expected an empty private contrast profile.')
        (profile / 'active/config.yaml').write_text('localization: {language: en}\nwatch: {sources: []}\n',
                                                    encoding='utf-8')
        report = runpy.run_path(str(HERE / 'contrast.py'))['trial'](
            editor.parent, profile, 'fixed', windows, capture_root=Path(scratch))
    after = unclaimed()
    if before != after:
        raise RuntimeError('The unconfirmed prompt changed the stopped WPF donor.')
    return dict(report, console=session, donorBefore=before, donorAfter=after)


def check_crop(crop, name, paper, ink, colors, *, contrast):
    _, _, width, height = crop['rect']
    if (crop['name'] != name or not 7 <= width <= 512 or not 6 <= height <= 96
            or crop['pixels'] != width * height or not re.fullmatch('[a-f0-9]{64}', crop['rasterSha256'])
            or crop['expectedPaper'] != colors[paper] or crop['expectedInk'] != colors[ink]):
        raise ValueError(f'Unexpected UI Automation crop or color assignment for {name}.')
    if contrast and (crop['roleMatched'] is not True or crop['dominantRgb'] != colors[paper]
                     or colors[ink] == colors[paper] or not 3 <= crop['glyphColumns'] <= width
                     or not max(4, crop['glyphColumns']) <= crop['inkPixels'] <= crop['pixels']):
        raise ValueError(f'Missing Windows contrast background or glyph pixels for {name}.')


def verify(inputs, desktop, result):
    proof = result['contrast']
    if (inputs['trial'] != 'guided-handover' or inputs['contrast'] != 'fixed'
            or result['packageSha256'] != inputs['packageSha256'] or proof['mode'] != 'fixed'
            or proof['console'] != {key: desktop[key] for key in ('session', 'explorer')}
            or proof['donorBefore'] != proof['donorAfter']
            or proof['donorBefore'] != result['rust']['imported']['donorBefore']
            or not proof['pid'] or not proof['hwnd'] or proof['quitExit'] != 0
            or proof['mismatches'] != [] or 'startupError' in proof
            or proof['restoredPortable'] is not True or proof['restoredSystem'] is not True):
        raise ValueError('Missing contrast, console, donor or clean exit evidence.')
    initial, restored = proof['initial'], proof['afterCleanup']
    if (initial['colors'] != restored['colors'] or (initial['flags'] ^ restored['flags']) & 1
            or proof['ordinary']['system'] != proof['restored']['system']):
        raise ValueError('The original Windows palette or editor baseline did not return.')
    for phase in ('ordinary', 'dark', 'light', 'restored'):
        frame = proof[phase]
        high = phase in ('dark', 'light')
        if (frame['pid'] != proof['pid'] or frame['hwnd'] != proof['hwnd']
                or frame['foregroundAtCapture'] is not True or frame['resumedFromMinimize'] is not (phase == 'light')
                or bool(frame['system']['flags'] & 1) != high or set(frame['controls']) != set(CONTROLS)
                or frame['controls']['disabled']['enabled'] is not False):
            raise ValueError(f'Unexpected editor, minimize state or controls in {phase}.')
        colors = frame['system']['colors']
        for key, roles in CONTROLS.items():
            crop = frame['controls'][key]
            check_crop(crop, *roles, colors, contrast=high)
            if phase == 'restored' and crop['rasterSha256'] != proof['ordinary']['controls'][key]['rasterSha256']:
                raise ValueError(f'The ordinary {key} pixels did not return.')
        if high:
            def brightness(role):
                return sum(channel * weight for channel, weight in zip(colors[role], (299, 587, 114), strict=True))
            direction = 1 if phase == 'dark' else -1
            if (direction * (brightness('text') - brightness('window')) <= 0
                    or colors['button'] != ([28, 37, 73] if phase == 'dark' else [230, 215, 187])):
                raise ValueError(f'Unexpected {phase} Windows contrast scheme.')
    prompt, frame = proof['startup'], proof['startupFrame']
    if (prompt['heading'] not in ('Vorhandenes .NET-Profil übernehmen?', 'Import your .NET profile?')
            or prompt['quitExit'] != 0 or prompt['verifiedClicks'] != 1 or not 1 <= prompt['aimAttempts'] <= 8
            or not frame['pid'] or not frame['hwnd']
            or not frame['system']['flags'] & 1 or any(frame['system']['colors'][key] != proof['dark']['system']['colors'][key]
                                                         for key in ('window', 'text'))):
        raise ValueError('Missing the ordinary dark WPF import prompt and clean exit.')
    check_crop(frame['controls']['label'], prompt['heading'], 'window', 'text',
               frame['system']['colors'], contrast=True)
