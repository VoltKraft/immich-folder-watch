"""Verify cancellation and commitment through the ordinary Windows album editor."""
import argparse
from contextlib import contextmanager
import ctypes
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import platform
import re
import runpy
import shutil
import subprocess
import tempfile
import threading
import time


HERE = Path(__file__).resolve().parent
WORK = Path(r'C:\ifw-ui')
READY = Path(r'C:\ifw-runtime\product-ime-capability.json')
GUI, WORKER = 'immich-folder-watch.exe', 'immich-folder-watch-worker.exe'
CAB = 'Microsoft-Windows-LanguageFeatures-Basic-ja-jp-Package~31bf3856ad364e35~amd64~~.cab'
CAB_SHA256 = '1e2f24108e78da689d1a7607110e9c5bd564ec35119ba5e5b754cb8e059a385a'
FEATURE = 'Language.Basic~~~ja-JP~0.0.1.0'
SEED = 'Album'
COMMITTED = SEED + '\u3042'
INPUTS = ('product_ime.py', 'product_ime.ps1', 'product_ime_capability.ps1', 'launch_controls.ps1',
          'language-list.ps1', 'product_ime_keys.cs', 'product_ime_editor.ps1')


def check(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def stage(job):
    """The host separately admits and adds the sole optical CAB."""
    job.mkdir(exist_ok=True)
    ime = HERE.parents[2] / 'windows-ime'
    bridge = runpy.run_path(str(HERE.parents[1] / 'windows_editor.py'))['EDITOR_INPUT']
    keys = (ime / 'Ime.cs').read_text('utf-8')
    enter = 'case "enter": key = 0x0d; break;'
    check(keys.count(enter) == 1, 'The IME gesture observer changed')
    # Keep the original ownership, modifier and SendInput checks for Escape.
    keys = keys.replace(enter, enter + '\n                case "escape": key = 0x1b; break;')
    generated = {'product_ime_editor.ps1': bridge.encode('ascii'), 'product_ime_keys.cs': keys.encode('ascii'),
                 'language-list.ps1': (ime / 'language-list.ps1').read_bytes()}
    files = {}
    for name in INPUTS:
        data = generated[name] if name in generated else (HERE / name).read_bytes()
        with (job / name).open('xb') as output:
            output.write(data)
        files[name] = hashlib.sha256(data).hexdigest()
    return files


def verify_ready(record, revision):
    check(record['sourceRevision'] == revision and record['capability'] == FEATURE
          and record['cabSha256'] == CAB_SHA256 and record['state'] == 'ready'
          and record['originalCapability'] in ('Installed', 'NotPresent') and record['finalCapability'] is None
          and record['system'] is True and type(record['controllerSession']) is int and record['controllerSession'] == 0
          and record['addNeedsRestart'] is False and record['removeNeedsRestart'] is False
          and isinstance(record['installedPackages'], list) and record['installedPackages']
          and all(re.fullmatch(re.escape(CAB[:-4]) + r'10\.0\.26100\.\d+', name, re.I)
                  for name in record['installedPackages']), 'Unverified Japanese capability preparation')


def verify_reference(ui, two_keys):
    """Only a measured candidate close followed by cancellation licenses a second Escape."""
    probe = ui.get('reference')
    check(isinstance(probe, dict) and set(probe) == {'samples', 'japaneseLayout', 'layoutRestored'}
          and probe['layoutRestored'] is True and probe['japaneseLayout'] == ui.get('japaneseLayout'),
          'Unverified native reference layout')
    samples = probe['samples']
    counts = ('starts', 'ends', 'results', 'candidateOpens', 'candidateCloses')
    check(isinstance(samples, list) and len(samples) in (4, 5, 7, 8)
          and all(isinstance(row, dict) and set(row) == {'key', 'value', *counts}
                  and all(type(row[name]) is int for name in counts) for row in samples),
          'Missing native IME observations')
    keys = [row['key'] for row in samples]
    if two_keys:
        check(keys == ui['gestures'][:-2], 'Different native and editor cancellation gestures')
    prefix = ['end', 'ime-on']
    if len(samples) >= 7:
        prefix.extend(['a', 'backspace', 'alt-backquote'])
    opened = samples[len(prefix)]['candidateOpens']
    dismissed = len(samples) == len(prefix) + 3
    check(opened in (0, 1) and (not dismissed or opened == 1) and (not two_keys or dismissed)
          and keys == prefix + ['a', 'escape'] + (['escape'] if dismissed else []),
          'Unexpected native cancellation sequence')
    expected = [(SEED + 'a' if key == 'a' else SEED, 0, 0, 0, 0, 0) for key in prefix]
    expected.append((SEED, 1, 0, 0, opened, 0))
    if dismissed:
        expected.append((SEED, 1, 0, 0, 1, 1))
    expected.append((SEED, 1, 1, 0, opened, opened))
    check([tuple(row[name] for name in ('value', *counts)) for row in samples] == expected,
          'Native composition did not cancel cleanly')


def verify_composition(ui):
    """The guest and host must both see the packaged editor cancel and commit."""
    gestures = ui.get('gestures')
    check(isinstance(gestures, list), 'Missing keyboard gestures')
    two_keys = gestures.count('escape') == 2
    tail = ['a', 'escape'] + (['escape'] if two_keys else []) + ['a', 'enter']
    check(ui.get('status') == 'passed' and ui.get('phase') == 'reopen' and ui.get('editorStopped') is True
          and not any(key.startswith(('reference', 'failure')) and key != 'reference' for key in ui)
          and gestures in (['end', 'ime-on', *tail], ['end', 'ime-on', 'a', 'backspace', 'alt-backquote', *tail])
          and ui.get('observations') == [SEED, COMMITTED, SEED, COMMITTED, COMMITTED, COMMITTED],
          'Expected a cancellable preedit, a repeated composition, commit and persisted album')
    if two_keys or 'reference' in ui:
        verify_reference(ui, two_keys)
    check(('firstEscapeSample' in ui) == two_keys, 'Unexpected or missing first Escape observation')
    samples = [('preeditSample', COMMITTED), ('cancelSample', SEED)]
    if two_keys:
        samples.append(('firstEscapeSample', COMMITTED))
    for key, expected in samples:
        sample = ui.get(key)
        check(isinstance(sample, dict) and set(sample) == {'value', 'selection'}
              and sample['value'] == expected and sample['selection'] in ('unknown', 'caret', 'kana', 'other'),
              'Missing or inconsistent editor evidence for ' + key)


def verify(inputs, desktop, result):
    """Reconcile the raw standard-user observation with independent SYSTEM cleanup."""
    if result.get('error'):
        raise RuntimeError(result['error'])
    pair = {name: inputs['files']['app/' + name] for name in (GUI, WORKER)}
    check(inputs['trial'] == 'product-ime' and result['sourceRevision'] == inputs['revision']
          and result['packageSha256'] == inputs['packageSha256'] and result['sha256'] == pair
          and inputs['files']['LanguagesAndOptionalFeatures/' + CAB] == CAB_SHA256
          and result['observer'] == {name: inputs['files'][name] for name in INPUTS}
          and result['standardUser'] is True and result['architecture'] == 'AMD64'
          and desktop['user'].lower() == 'ifw-ui' and desktop['administrator'] is False
          and desktop['label'] == 'IFWDesktop' and desktop['fs'] == 'NTFS', 'Different product, observer or guest')
    ready = result['capabilityReady']
    verify_ready(ready, inputs['revision'])
    check(ready['helperSha256'] == inputs['files']['product_ime_capability.ps1'], 'Different SYSTEM helper')
    restored = dict(ready, state='restored', finalCapability=ready['originalCapability'])
    check(json.dumps(result['capabilityRestored'], sort_keys=True) == json.dumps(restored, sort_keys=True),
          'Missing or inconsistent SYSTEM restoration')
    ui = result['ui']
    verify_peer(result)
    check(result['status'] == ui['status'] == 'passed' and result['profileRemoved'] is True
          and result['savedAlbum'] == COMMITTED
          and len(set(result['revisions'])) == len(result['revisions']) == 2
          and all(re.fullmatch('[a-f0-9]{64}', rev) for rev in result['revisions']),
          'The private profile, saved revision or cleanup differs')
    check(ui['field'] == 'Immich album' and type(ui['session']) is int and ui['session'] == desktop['session'] > 0
          and ui['quitCodes'] == [0, 0] and all(type(code) is int for code in ui['quitCodes'])
          and len(ui['windows']) == 2
          and all(type(window[key]) is int and window[key] > 0 for window in ui['windows'] for key in ('pid','hwnd'))
          and ui['windows'][0]['pid'] != ui['windows'][1]['pid'], 'Expected two editor visits in the test session')
    check(all(type(ui[key]) is int for key in ('initialLayout','japaneseLayout','finalLayout'))
          and ui['initialLayout'] == ui['finalLayout'] != 0 and ui['initialLayout'] & 65535 != 0x411
          and ui['japaneseLayout'] & 65535 == 0x411 and ui['layoutRestored'] is True
          and (ui['immIme'] is True or type(ui['enabledTsf']) is int and ui['enabledTsf'] > 0)
          and ui['languageListRestored'] is True and ui['originalLanguages'] and ui['currentLanguages']
          and not set(ui['originalLanguages']) & {'ja', 'ja-JP'}
          and ui['requestedLanguages'] == ui['originalLanguages'] + ['ja-JP']
          # Server 2025 returns the activated Japanese entry as "ja" in some builds.
          and ui['currentLanguages'][:-1] == ui['originalLanguages'] and ui['currentLanguages'][-1] in ('ja','ja-JP'),
          'Japanese keyboard activation or original language restoration unconfirmed')
    verify_composition(ui)


# The worker checks permissions on a saved connection even with an empty
# folder. Match only the synthetic checks and never implement a mutation.
PROBES = {
    'POST /api/assets': 'multipart',
    'POST /api/albums': b'{}',
    'PUT /api/albums/not-a-valid-id/assets': b'{"ids":["not-a-valid-id"]}',
    'POST /api/search/metadata': b'{"isNotInAlbum":true,"size":1}',
    'DELETE /api/assets': b'{"ids":["not-a-valid-id"],"force":false}',
    'DELETE /api/albums/not-a-valid-id/assets': b'{"ids":["not-a-valid-id"]}',
    'DELETE /api/albums/not-a-valid-id': b'',
    'PATCH /api/albums/not-a-valid-id': b'{"albumName":"probe"}',
}
READS = {'GET /api/server/ping': b'{"res":"pong"}', 'GET /api/albums': b'[]',
         'GET /api/assets/not-a-valid-id/original': b'{}'}


def verify_peer(result):
    check(type(result['unexpectedRequests']) is int and result['unexpectedRequests'] == 0,
          'Unexpected request to the empty IME folder peer')
    probes = result.get('permissionProbes')
    check(isinstance(probes, list) and probes and probes == list(PROBES) * (len(probes) // len(PROBES)),
          'Incomplete or unexpected IME permission checks')


def is_probe(route, body, types):
    expected = PROBES.get(route)
    if expected == 'multipart':
        pattern = r'multipart/form-data; boundary="([0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12})"'
        marker = re.fullmatch(pattern, types[0]) if len(types) == 1 else None
        return marker is not None and body == f"--{marker[1]}\r\n\r\n--{marker[1]}--\r\n".encode()
    return expected == body and types == (['application/json; charset=utf-8'] if body else [])


class Peer(BaseHTTPRequestHandler):
    """Only the disposable empty upload folder needs to start watching."""
    def log_message(self, *_):
        pass

    def dispatch(self):
        lengths = self.headers.get_all('Content-Length', ['0'])
        if (len(lengths) != 1 or not re.fullmatch('[0-9]{1,3}', lengths[0]) or int(lengths[0]) > 256
                or 'Transfer-Encoding' in self.headers
                or self.headers.get_all('x-api-key') != ['synthetic-ime-album-key']):
            return self.reject()
        route = f'{self.command} {self.path}'
        body = self.rfile.read(int(lengths[0]))
        if route in READS and not body:
            status, data = 200, READS[route]
        elif is_probe(route, body, self.headers.get_all('Content-Type', [])):
            self.server.probes.append(route)
            status, data = (200, b'{"assets":{"items":[]}}') if route == 'POST /api/search/metadata' else (400, b'{}')
        else:
            return self.reject()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def reject(self):
        self.server.refusals.append(self.command)
        self.send_error(403)

    do_GET = do_POST = do_DELETE = do_PUT = do_PATCH = dispatch


def trial(editor, area, report, peer):
    profile, media = area/'profile', area/'Pictures'
    media.mkdir()
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
    env.update(NO_PROXY='127.0.0.1', IFW_IME_AREA=str(area), IFW_IME_REVISION=report['sourceRevision'])

    def worker(verb, draft=None):
        response = subprocess.run([editor.with_name(WORKER), '--profile', profile, verb], env=env,
                                  input=json.dumps(draft) if draft else '', encoding='utf-8',
                                  capture_output=True, timeout=16)
        check(response.returncode == 0, 'Worker failed during ' + verb)
        return json.loads(response.stdout)

    draft = worker('describe')
    draft.update(serverUrl=f'http://127.0.0.1:{peer.server_port}/api', apiKey='synthetic-ime-album-key',
                 allowInsecureHttp=True, batchIntervalSeconds=1,
                 sources=[dict(path=str(media), albumName=SEED, mode='uploadAll', extensions=['.jpg'])])
    draft['localization']['language'] = 'en'
    initial = worker('save', draft)['revision']
    run = subprocess.run(['powershell.exe', '-NoLogo', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
                          '-File', HERE / 'product_ime.ps1'], env=env, capture_output=True, timeout=175)
    if (area/'ui.json').is_file():
        report['ui'] = json.loads((area/'ui.json').read_bytes())
    if run.returncode:
        report['observerExit'] = run.returncode
        report['diagnosticSha256'] = hashlib.sha256(run.stderr).hexdigest()
    check(run.returncode == 0, 'IME observer failed during ' + report.get('ui', {}).get('phase', 'startup'))
    verify_composition(report.get('ui', {}))
    saved = worker('describe')
    source, = saved['sources']
    check(source['path'] == str(media) and source['albumName'] == COMMITTED and initial != saved['revision']
          and not any(media.iterdir()), 'Saved profile does not contain the committed album')
    report.update(savedAlbum=source['albumName'], revisions=[initial, saved['revision']])


@contextmanager
def private_profile(directory, report):
    """Measure removal even if the UI failed. Allow a short wait for closing NTFS handles."""
    area = Path(tempfile.mkdtemp(prefix='ime-', dir=directory))
    report['profileRemoved'] = False
    try:
        yield area
    finally:
        for attempt in range(21):
            try:
                shutil.rmtree(area)
            except OSError as error:
                if isinstance(error, PermissionError) and attempt < 20:
                    time.sleep(0.25)
                    continue
            try:
                area.lstat()
            except FileNotFoundError:
                report['profileRemoved'] = True
            except OSError:
                pass
            break
    check(report['profileRemoved'], 'Could not verify removal of the private IME profile')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('editor', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    check(os.name == 'nt' and platform.machine().upper() == 'AMD64'
          and os.environ.get('COMPUTERNAME', '').upper() == 'IFW-DESKTOP-QA'
          and os.getlogin().lower() == 'ifw-ui' and not ctypes.windll.shell32.IsUserAnAdmin()
          and not os.getenv('GITHUB_ACTIONS') and args.editor == WORK/'app'/GUI
          and args.output == WORK/'result-1.json', 'Requires the disposable Windows x64 standard account')
    job = json.loads((HERE/'manifest.json').read_bytes())
    pair = {name: digest(args.editor.with_name(name)) for name in (GUI, WORKER)}
    observer = {name: digest(HERE/name) for name in INPUTS}
    check(job['mode'] == 'product-ime' and pair == job['packageExecutables']
          and args.editor.with_name('REVISION.txt').read_text('ascii').strip() == job['sourceRevision']
          and observer == {name: job['files'][name] for name in INPUTS}, 'Different product or optical observer')
    report = dict(sourceRevision=job['sourceRevision'], packageSha256=job['packageSha256'], sha256=pair,
                  observer=observer, standardUser=True, architecture='AMD64', status='error', profileRemoved=False)
    try:
        ready = report['capabilityReady'] = json.loads(READY.read_bytes())
        verify_ready(ready, job['sourceRevision'])
        with private_profile(WORK, report) as area:
            with ThreadingHTTPServer(('127.0.0.1', 0), Peer) as peer:
                peer.refusals, peer.probes = [], []
                thread = threading.Thread(target=peer.serve_forever, daemon=True)
                thread.start()
                try:
                    trial(args.editor, area, report, peer)
                finally:
                    peer.shutdown()
                    thread.join(5)
                    report['unexpectedRequests'] = len(peer.refusals)
                    report['permissionProbes'] = peer.probes
            verify_peer(report)
        report['status'] = 'passed'
    except Exception as error:
        report['error'] = str(error)[:240] if isinstance(error, ValueError) else type(error).__name__
    with args.output.open('x', encoding='utf-8') as output:
        json.dump(report, output, separators=(',', ':'))


if __name__ == '__main__':
    main()
