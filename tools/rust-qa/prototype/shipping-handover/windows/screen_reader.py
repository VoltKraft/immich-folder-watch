"""Observe portable NVDA on the two localized Connection pages of the x64 product."""
import argparse
import ctypes
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import platform
import re
import runpy
import shutil
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
QA = HERE.parents[2]
VERSION = '2026.3.1'
ASSET = f'nvda_{VERSION}.exe'
SIZE = 69_896_584
DIGEST = '6f80a5b0ca720a7d0d314b5be212f37388bbe81a1107ac3298c1821a1cd3f052'
TEMPLATE = 'rust/tests/fixtures/legacy/windows/config/defaults.written.yaml'
EDITOR = 'immich-folder-watch.exe'
WORKER = 'immich-folder-watch-worker.exe'
LABELS = {'en': ('Immich API URL', 'API key', 'Show API key'),
          'de': ('Immich-API-Adresse', 'API-Schlüssel', 'API-Schlüssel anzeigen')}
STEPS = ('address', 'password', 'mask-1', 'mask-2', 'mask-3', 'reveal')
STAGES = {'support', 'identity', 'reader-image', 'reader-session', 'language', 'editor-start',
          'editor-window', 'foreground', 'page-point', 'page-aim', 'page-click',
          'select-page', 'page-focus', 'cue-ready', 'input',
          'focus', 'speech', 'providers', 'toggle', 'quit', 'discard', 'exit'}
ERROR_TYPES = {'RuntimeException', 'InvalidOperationException', 'ElementNotAvailableException',
               'MethodInvocationException', 'ParameterBindingException', 'CommandNotFoundException',
               'ActionPreferenceStopException', 'UnauthorizedAccessException', 'IOException',
               'PSInvalidOperationException', 'COMException', 'Win32Exception'}
READER = runpy.run_path(str(QA/'windows-reader/speech.py'))
CLEAR = re.compile(r'(?<!\w)[xyz]+(?!\w)', re.I)
CONFIG = """schemaVersion = 25
[general]
showWelcomeDialogAtStartup = false
playStartAndExitSounds = false
[update]
autoCheck = false
allowUsageStats = false
askedAllowUsageStats = true
[speech]
synth = espeak
[keyboard]
speakTypedCharacters = 2
speakTypedWords = 0
[remote]
enabled = false
[addonStore]
automaticUpdates = disabled
"""


def digest(path):
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


def check_installer(path):
    """Reject missing or changed NVDA media before staging and again before use."""
    if path.is_symlink() or not path.is_file() or path.stat().st_size != SIZE or digest(path) != DIGEST:
        raise ValueError('Expected the pinned portable NVDA input')


def stage(job):
    """Add only the verified offline input, empty fixture and fixed observers to a new DVD."""
    installer = ROOT/'artifacts/rust/windows-reader/input'/ASSET
    check_installer(installer)
    files = {}
    for source in (installer, ROOT/TEMPLATE, QA/'windows-reader/speech.py', QA/'windows-reader/run.py',
                   QA/'windows_observer.py', QA/'prototype/windows_editor.py', HERE/'launch_controls.ps1',
                   HERE/'settings_controls.ps1', HERE/'screen_reader.ps1', HERE/'screen_reader.py'):
        name = ASSET if source == installer else source.relative_to(ROOT).as_posix()
        dest = job/name
        dest.parent.mkdir(parents=True, exist_ok=True)
        with source.open('rb') as src, dest.open('xb') as out:
            shutil.copyfileobj(src, out)
        files[name] = digest(dest)
    if files[ASSET] != DIGEST:
        raise ValueError('NVDA changed during staging')
    return files


def settings(language):
    data = (ROOT/TEMPLATE).read_bytes()
    if data.count(b'language: auto') != 1 or b'apiKey: ""' not in data or b'sources: []' not in data:
        raise ValueError('Expected the empty synthetic Windows fixture')
    return data.replace(b'language: auto', b'language: ' + language.encode('ascii'))


class Speech:
    """Arm exactly one announcement per input. Retain ordinals and labels, never speech text."""
    def __init__(self):
        self.header = False
        self.utterances = 0
        self.armed = None
        self.events = []
        self.protected = False

    def arm(self, language, step):
        if self.armed is not None or self.header:
            raise RuntimeError('Previous NVDA observation incomplete')
        self.armed = language, step
        if step == 'password':
            self.protected = True

    def line(self, text):
        if not self.header or not text.startswith('Speaking ['):
            self.header = bool(READER['SPEECH_HEADER'].match(text))
            return
        self.header = False
        self.utterances += 1
        if self.protected and (CLEAR.search(text) or '\ufffd' in text):
            raise ValueError('Unexpected clear or undecodable protected speech')
        masks = READER['MASK'].findall(text)
        if self.protected and masks and (not self.armed or not self.armed[1].startswith('mask-') or len(masks) != 1):
            raise ValueError('Unexpected or repeated protected echo')
        if not self.armed:
            return
        language, step = self.armed
        address, password, reveal = LABELS[language]
        label = {'address': address, 'password': password, 'reveal': reveal}.get(step)
        if label:
            if not re.search(r'(?<!\w)' + re.escape(label) + r'(?!\w)', text) or (step == 'password' and reveal in text):
                return
        elif not masks:
            return
        self.events.append(dict(step=step, heard=label or 'mask', utterance=self.utterances))
        self.armed = None
        # Keep checking for delayed clear echoes through discard and reader exit.


def verify(inputs, desktop, result):
    """Replay the redacted ordered observations against this specific package and console."""
    pair = {name: inputs['files']['app/'+name] for name in (EDITOR, WORKER)}
    if (inputs['trial'] != 'screen-reader' or inputs['files'][ASSET] != DIGEST
            or inputs['files'][TEMPLATE] != digest(ROOT/TEMPLATE)
            or result['sourceRevision'] != inputs['revision'] or result['sha256'] != pair
            or result['architecture'] != 'AMD64' or result['standardUser'] is not True
            or result['installerSha256'] != DIGEST or result['nvda'] != VERSION
            or result['synth'] not in ('espeak', 'oneCore') or result['initialized'] is not True
            or result['readerShutdown'] != 'owned reader window quit' or result['profileRemoved'] is not True
            or not re.fullmatch('[a-f0-9]{64}', result['portableSha256'])
            or not re.fullmatch('[a-f0-9]{64}', result['logSha256'])
            or result['readerPid'] <= 0 or result['session'] != desktop['session'] or not desktop['session']
            or [case['language'] for case in result['cases']] != list(LABELS)):
        raise ValueError('NVDA, private desktop or input mismatch')
    ordinal = 0
    for case in result['cases']:
        language = case['language']
        address, password, reveal = LABELS[language]
        if (case['session'] != desktop['session'] or case['readerPid'] != result['readerPid']
                or case['editorPid'] <= 0 or case['editorPid'] == result['readerPid']
                or case.get('selection') not in ('initial', 'page-click')
                or case['revealChecked'] is not False or case['quitExit'] != 0
                or case['configBefore'] != case['configAfter']
                or case['configAfter'] != sha256(settings(language)).hexdigest()
                or case['configFileId'] <= 0 or case['readerActive'] is not True
                or set(case['providers']) != {'Text', 'Value'}
                or not set(case['providers'].values()) <= {'unavailable', 'refused', 'empty', 'three-masks'}):
            raise ValueError('Failed Connection masking, identity, draft discard or Quit')
        expected = [(address, 'Edit', 'Focus'), (password, 'Edit', 'Tab'), (reveal, 'CheckBox', 'Tab')]
        for row, (name, role, action) in zip(case['focus'], expected, strict=True):
            if row != dict(action=action, name=name, role='ControlType.'+role, masked=name == password,
                           focused=True, pid=case['editorPid']):
                raise ValueError('Unexpected focused product control')
        for event, step, heard in zip(case['speech'], STEPS, (address, password, 'mask', 'mask', 'mask', reveal), strict=True):
            if (set(event) != {'step', 'heard', 'utterance'} or event['step'] != step or event['heard'] != heard
                    or type(event['utterance']) is not int
                    or not ordinal < event['utterance'] <= result['utterances']):
                raise ValueError('Missing ordered NVDA speech evidence')
            ordinal = event['utterance']


def marker(path):
    """Read only the small ASCII status markers, never UI or speech logs."""
    try:
        with path.open('rb') as stream:
            return stream.read(80).decode('ascii')
    except (OSError, UnicodeError):
        return ''


def driver_error(cues, step, driver=None, reader=None, speech=None):
    """Allow only fixed status words, line numbers and counts on the guest's serial output."""
    language = cues.name if cues.name in LABELS else 'unknown'
    step = step if step in (*STEPS, 'discard') else 'unknown'
    stage = marker(cues/'stage')
    if stage not in STAGES:
        stage = 'unreported'
    fault = re.fullmatch(r'([A-Za-z]+):([0-9]{1,6})', marker(cues/'failure'))
    reason = 'no UI diagnostic'
    if fault:
        kind = fault[1] if fault[1] in ERROR_TYPES else 'Exception'
        reason = f'{kind}:{fault[2]}'
    details = [f'stage={stage}', reason]
    for label, process in [('driver', driver), ('reader', reader)]:
        if process is not None:
            code = process.poll()
            details.append(f'{label}={int(code) if code is not None else "running"}')
    if speech is not None:
        state = next((name for name in ('spoken', 'go', 'ready') if (cues/(step+'.'+name)).is_file()), 'none')
        details.extend((f'cue={state}', f'armed={speech.armed is not None}',
                        f'utterances={speech.utterances}', f'matched={len(speech.events)}'))
    window = marker(cues/'window')
    if re.fullmatch(r'(changed|hidden|iconic|visible)/(none|editor|sibling|reader|other)', window):
        details.append('window/foreground='+window)
    return RuntimeError(f'{language}: failed awaiting {step} ({", ".join(details)})')


def exercise(area, exe, language, reader, tail, speech, script):
    """Synchronize each foreground action with a fresh, complete NVDA speech event."""
    cues = area/language
    cues.mkdir()
    profile = cues/'profile'
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
    env.update(IFW_EDITOR_EXE=str(exe), IFW_READER_DIR=str(cues), IFW_READER_PID=str(reader.pid),
               IFW_READER_LANGUAGE=language, HTTPS_PROXY='http://127.0.0.1:1')
    subprocess.run([exe.with_name(WORKER), '--profile', profile, 'describe'], check=True, timeout=30,
                   env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    config = profile/'active/config.yaml'
    config.write_bytes(settings(language))
    before, identity = digest(config), config.stat().st_ino
    start = len(speech.events)
    command = ['powershell.exe', '-NoProfile', '-NonInteractive', '-File', script]
    with (cues/'ui.json').open('xb') as output:
        driver = subprocess.Popen(command, cwd=cues, env=env, stdout=output, stderr=subprocess.DEVNULL)
        try:
            deadline = time.monotonic() + 135
            for index, step in enumerate(STEPS):
                while True:
                    tail.read()
                    if driver.poll() is not None or reader.poll() is not None or time.monotonic() >= deadline:
                        raise driver_error(cues, step, driver, reader, speech)
                    if len(speech.events) == start + index + 1:
                        (cues/(step+'.spoken')).touch(exist_ok=False)
                        break
                    if (not speech.armed and not speech.header and not tail.pending
                            and (cues/(step+'.ready')).is_file()):
                        speech.arm(language, step)
                        (cues/(step+'.go')).touch(exist_ok=False)
                    time.sleep(.04)
            try:
                status = driver.wait(timeout=75)
            except subprocess.TimeoutExpired:
                raise driver_error(cues, 'discard', driver, reader, speech) from None
            if status or reader.poll() is not None:
                raise driver_error(cues, 'discard', driver, reader, speech)
        finally:
            if driver.poll() is None:
                (cues/'abort').touch()
                try:
                    driver.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    driver.kill()
                    driver.wait(timeout=10)
    tail.read()
    case = json.loads((cues/'ui.json').read_text(encoding='utf-8-sig'))
    if config.stat().st_ino != identity:
        raise RuntimeError('Discard replaced the original configuration')
    return dict(case, configBefore=before, configAfter=digest(config), configFileId=identity,
                readerActive=reader.poll() is None, speech=speech.events[start:])


def reader_program(area):
    # Windows can keep IA2 proxy images mapped beyond reader shutdown.
    # Keep program binaries on the disposable guest disk until teardown.
    directory = area.parent/'nvda-program'
    directory.mkdir()
    return directory/'portable'


def installer_options(portable, common):
    # The self-extractor also loads its own copy of IAccessible2proxy.dll.
    # Redirect only its temporary directory, before any speech is observed.
    unpack = portable.parent/'unpack'
    unpack.mkdir()
    return dict(common, env=dict(common['env'], TEMP=str(unpack), TMP=str(unpack)))


def run_reader(area, exe, report, helper):
    config, portable, raw = area/'config', reader_program(area), area/'speech.log'
    for folder in (config, area/'tmp', area/'Local', area/'Roaming'):
        folder.mkdir()
    env = dict(os.environ, USERPROFILE=str(area), HOME=str(area), LOCALAPPDATA=str(area/'Local'),
               APPDATA=str(area/'Roaming'), TEMP=str(area/'tmp'), TMP=str(area/'tmp'))
    common = dict(cwd=area, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    flags = ['--minimal', '--disable-addons', '--no-sr-flag', f'--config-path={config}']
    check_installer(ROOT/ASSET)
    subprocess.run([ROOT/ASSET, '--create-portable-silent', f'--portable-path={portable}', *flags],
                   **installer_options(portable, common), check=True, timeout=240)
    nvda = portable/'nvda.exe'
    if helper['architecture'](nvda) != 'x64' or subprocess.run([nvda, *flags, '--check-running'],
                                                            **common, timeout=25).returncode != 1:
        raise RuntimeError('Expected a private x64 portable NVDA and no existing instance')
    (config/'nvda.ini').write_text(CONFIG, encoding='utf-8')
    script = area/'observe.ps1'
    script.write_text(observer_script(), encoding='utf-8-sig')
    speech = Speech()
    tail = READER['LogTail'](raw, speech)
    reader = subprocess.Popen([nvda, *flags, '--lang=en', '--log-level=12', f'--log-file={raw}'], **common)
    try:
        until = time.monotonic() + 65
        while reader.poll() is None and time.monotonic() < until:
            tail.read()
            if tail.initialized and tail.synth in ('espeak', 'oneCore'):
                break
            time.sleep(.1)
        else:
            synth = tail.synth if tail.synth in ('espeak', 'oneCore', 'silence') else 'unavailable'
            raise RuntimeError(f'NVDA startup failed (synth={synth}, initialized={tail.initialized}, exit={reader.poll()})')
        cases = [exercise(area, exe, lang, reader, tail, speech, script) for lang in LABELS]
    finally:
        shutdown = helper['close_reader'](reader)
    tail.read()
    report.update(nvda=VERSION, installerSha256=DIGEST, portableSha256=digest(nvda),
                  readerPid=reader.pid, readerShutdown=shutdown, initialized=tail.initialized,
                  synth=tail.synth, logSha256=digest(raw), utterances=speech.utterances, cases=cases)


def observer_script():
    """Compose the same script for local parsing and guest UI Automation."""
    start = """$ErrorActionPreference='Stop'
$cues=$env:IFW_READER_DIR
function Set-ReaderStage([string]$name) {
    [IO.File]::WriteAllText((Join-Path $cues 'stage'),$name,[Text.Encoding]::ASCII)
}
function Save-ReaderFault($failure) {
    $reason=$failure.Exception.GetType().Name+':'+$failure.InvocationInfo.ScriptLineNumber
    [IO.File]::WriteAllText((Join-Path $cues 'failure'),$reason,[Text.Encoding]::ASCII)
}
Set-ReaderStage 'support'
try {"""
    return '\n'.join([start, runpy.run_path(str(QA/'prototype/windows_editor.py'))['EDITOR_INPUT'],
                      *((HERE/name).read_text(encoding='utf-8') for name in
                        ('launch_controls.ps1', 'settings_controls.ps1')),
                      '}catch{Save-ReaderFault $_;throw}',
                      (HERE/'screen_reader.ps1').read_text(encoding='utf-8')])


def observe(exe, output):
    if (os.name != 'nt' or platform.machine().upper() != 'AMD64' or ctypes.sizeof(ctypes.c_void_p) != 8
            or os.environ.get('USERNAME', '').lower() != 'ifw-ui' or os.environ.get('GITHUB_ACTIONS')
            or os.environ.get('COMPUTERNAME', '').upper() != 'IFW-DESKTOP-QA'
            or ctypes.windll.shell32.IsUserAnAdmin() or ctypes.windll.kernel32.GetDriveTypeW(str(ROOT)) != 5
            or exe.resolve(strict=True) != Path('C:/ifw-ui/app')/EDITOR or output.parent != Path('C:/ifw-ui')
            or not re.fullmatch(r'result-[1-4]\.json', output.name) or output.exists()):
        raise RuntimeError('Expected the isolated standard-user Windows x64 observer DVD')
    manifest = json.loads((ROOT/'manifest.json').read_bytes())
    pair = {name: digest(exe.with_name(name)) for name in (EDITOR, WORKER)}
    revision = exe.with_name('REVISION.txt').read_text(encoding='ascii').strip()
    if (manifest['mode'] != 'screen-reader' or manifest['packageExecutables'] != pair
            or not re.fullmatch('[a-f0-9]{40}', revision) or revision != manifest['sourceRevision']):
        raise ValueError('Expected the original product and matching observer disc')
    report = dict(architecture='AMD64', sourceRevision=revision, sha256=pair, standardUser=True,
                  session=ctypes.windll.kernel32.WTSGetActiveConsoleSessionId())
    # Reuse the pinned recipe's private-profile cleanup and owned-window shutdown only.
    sys.path.insert(0, str(QA/'windows-reader'))
    helper = runpy.run_path(str(QA/'windows-reader/run.py'))
    with helper['private_profile'](output.parent, 'speech-', report) as area:
        run_reader(area, exe, report, helper)
    verify(dict(trial='screen-reader', revision=revision, files=manifest['files']),
           dict(session=report['session']), report)
    with output.open('x', encoding='utf-8') as stream:
        json.dump(report, stream, indent=2)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('exe', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    observe(args.exe, args.output)
