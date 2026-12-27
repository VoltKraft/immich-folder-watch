"""Verify WARP retry and device loss in a separate diagnostic build on an offline guest."""
import argparse
import ctypes
from ctypes import wintypes
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
import time
import traceback

HERE = Path(__file__).resolve().parent
MODE = 'device-recovery'
GUI = 'immich-folder-watch.exe'
WORKER = 'immich-folder-watch-worker.exe'
DIAGNOSTIC = 'device-editor.exe'
RECEIPT = 'device-compiler.json'
SIZE = 96 * 1024**2
CASES = ('ordinary', 'retry', 'limit', 'visible', 'hidden')
FIRST, SECOND = 'mmmmmmmm', 'iiiiiiii'
LOCK = '37f9211466c4f3b37e736b0c56a934e98013dc1e79809e4e2feb62cfe694fe21'
REGISTRY = '6a169a3b2c15a259d24ee23f10fc4625876808ae121e2edd15469ab1e96d0478'
FILTERED_REVISION = 'e2845a6cfe4b4f342c2170cfa41317ab2933a243'
FILTERED_RECEIPT = 'f7f05007f210980ef8350d2488d547503907003e7a37515ebf440c451dff2ae6'
RUST_2930_RECEIPT = 'dce8d528c77dfcc75461a7e2d2e4e0014ca2abac4aa453defc84674b8143ae36'
RUST_2930_BUILDER = 'd01c5e8ae427b5737c430ca68d6eeb51617c3d249d64daf52910c92b7b058177'
RUST_2930_COMPILER = 'b390b4cf255793e6413f18bb4bde959aad432264f2a3dd35debf0abc3cf9557a'
RUST_2862_RECEIPT = 'ff1885f2d15a2258670d1158a72957d9a486b6bbb50376e7f2384347030d6b27'
RUST_2862_BUILDER = '0a7ae0d3e1f8406216203362598a2024f563c9e3abca9046b3ff06c0d57cb356'
RUST_2862_COMPILER = '0d41c8a8e76315c7251c81198fc7af12092c2f7732a43e79a168ce187469b450'
LOCAL_RECEIPT = '38724ce9a03558fa8143e8949427072d5d7a02a38b1758000a92864af9f764fa'
LOCAL_BUILDER = '9aec0e6f106cca9a468506358c0422660c911dbe11dbed34cb826f71d1b1f98c'
LOCAL_COMPILER = '6e3c0d3f639a0cecde7893e626415ec8b5fb983d657e5b20e5aaf8b26114eea7'
EDIT_RECEIPT = 'f01d86cd49cf51ebcb178a670afc0d7090b3058718bafca8ec758655e619bca8'
EDIT_BUILDER = '024a120f8a26db539cd69ac4a2e42bb76667d96badf58bb68857f8402a945db8'
EDIT_COMPILER = 'c42ca896ed8b67c9b056c40d8dda8e3f599ca2e07de30214fa5a9de30f8bed39'
COMMIT_RECEIPT = 'f0fd346b74653809cc70811414edd3bbdb1077a03d11827ac32cef26e34b4cdd'
COMMIT_BUILDER = 'eb364d6d99f3c0cbe42c9b3acddabfac4ca0d7fd1708283e11944428504de80a'
COMMIT_COMPILER = '8b8710fe0c0a351c7ae231a8e793b50d15b69d7de2e622aad1153bc3f5b5af60'
MAPPING_RECEIPT = '730c9c8c2be4fefd22de416d5b94bc1ee60974d942de34f192ce55e4b609303a'
MAPPING_BUILDER = '8154a21bef77ddaf77a8e1b307a7c1f59abe2628986f471cae2ba73cb131d090'
MAPPING_COMPILER = 'b08f0f56ab7e852fa3f4e5d96c7fdd0202eca8d2acf831b94631504cc48d6d39'
INCOMPLETE_RECEIPT = '185221e04674e417576842517746e2029a74dcda32cac9d3abe7d892f959c2b7'
INCOMPLETE_BUILDER = 'fb81ef86657161c321c9440ccf7bf5aba5623c3a653e44c6685f4cdbb7e1bce4'
INCOMPLETE_COMPILER = 'e84696e3bbf1bcb6b96b52baab0d3b64159fae34fa0ce397443f5d0608875ac1'
BATCH_RECEIPT = '9fcd08c235fa6c2ac5ce37c0e6ae3ab61a5c1c553e07ff1594102a463ae00c19'
BATCH_BUILDER = '415798d5b7b6a95cee5510e3444b9f4adeb585ee031f88be65cad2f8326b6961'
BATCH_COMPILER = 'cdcdf7a3d6b6c9aba9762917295764e05c044027e16e986211a7d0a542b9e3d4'
PARENT_RECEIPT = '653fb4b618c74592716eb4e2d863c0fa9ad22697d3168d9f786f2775fdfbb36c'
PARENT_BUILDER = '87ac3d42a348d2ff3af1fd7e36491e272787a3ce883d2ead75058755ecadfa92'
PARENT_COMPILER = '46fe26a55e8fb78130eb751068ed90c2f0873ead7646a584a93504c7e3412858'
CLOSE_RECEIPT = '31b2f647e3ac1c365459db3704a01c8241e019c651334d8cec7910044f74ef6e'
CLOSE_BUILDER = 'df1a12a4c922d55e66e8ae55ba2f8c5209e4750fa28d9063ea1cbc59404ff1b8'
CLOSE_COMPILER = '48aac89aace5ecd17019994a5e78abd0c5bf19ad17c84383a7dc47abc01f702d'
PUBLICATION_RECEIPT = '4a0bca87f07fc4c9ac656cbf62ec515846e088a9a38f0d80dad9540b2b6c5dbe'
PUBLICATION_BUILDER = '690df1c6f5031a4954f681001a8dcab7846271d109e30fa61904bc97bdb1b87a'
PUBLICATION_COMPILER = '6da38bfcf5d4d999c41bf842f41f11be5ab89549f2eaa7bde686b8fd8bab5cd3'
HANDOFF_RECEIPT = 'a52f828cacedb76ee8ae363e054f38634dcea0ea9cdf294a7ffa03525c9716a9'
HANDOFF_BUILDER = '7bcdf9e267063572b3397d1fd05ad61d8cbe4e00c9b47caa1bf06423c1e47c56'
HANDOFF_COMPILER = 'd07021f12716513e4019a8dde8d2fa6ae183ad677d4992f927f471921b382eed'
SEPARATION_RECEIPT = '863667c3b3a99179e6c3cc4fdbf664f5fa7f7d8b87854e81e18f095692f62a60'
SEPARATION_BUILDER = '403827d0b3c7fe8c58742c2564537d8b7194ad794ee0ab78b4d5ac17f08c3c51'
SEPARATION_COMPILER = '2f52ac48459263642b4841074f61f8e43df5029b507de90ff4b60747eff26e8b'
WAL_RECEIPT = 'b59ac3b7c32e36d791de6faeeb7633ca2dce774754d17781202cc9298b90ba84'
WAL_BUILDER = '4ad592d30553b360890325023898fb5f649f440d2abe2dc1b52e83d5cd573408'
WAL_COMPILER = '5f2aba9ea48cebbfd92278c7ae095672cb1bdb5c38f25b10c32789c8cc547ea8'
NTFS_RECEIPT = '1c55ce4fe41ca70f0ab9632ac829cea1c556aceb24699339e5fd5f457d722272'
NTFS_BUILDER = 'adbfaa9a149221e2e03ef79a37a681482844a31c7885d66671afdfa8ec3731fd'
NTFS_COMPILER = '7efe19871da8fa3ba9417f71d1089f74cf6f83f9b747034ceeac2a63480284c8'


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(path):
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


def check_package(revision, package, entries):
    runpy.run_path(str(HERE/'candidate_pair.py'))['check_package'](revision, package, entries)


def diagnostic(revision):
    # Each archived editor must retain its own builder and ordinary worker.
    pins = runpy.run_path(str(HERE/'candidate_pair.py'))
    qa = HERE.parents[1]/'windows-device-recovery'
    sources = {n: sha256((qa/n).read_text('utf-8').encode()).hexdigest() for n in ('build.py', 'device_qa.rs')}
    fixture, target = 'windows-device-recovery-v1', 'x86_64-pc-windows-msvc'
    lock, registry = LOCK, REGISTRY
    local = {
        pins['RUST_2930']: (RUST_2930_RECEIPT, RUST_2930_BUILDER, RUST_2930_COMPILER),
        pins['RUST_2862']: (RUST_2862_RECEIPT, RUST_2862_BUILDER, RUST_2862_COMPILER),
        pins['LOCAL_RECOVERY']: (LOCAL_RECEIPT, LOCAL_BUILDER, LOCAL_COMPILER),
        pins['QUEUED_EDIT']: (EDIT_RECEIPT, EDIT_BUILDER, EDIT_COMPILER),
        pins['PUBLICATION_EDIT']: (PUBLICATION_RECEIPT, PUBLICATION_BUILDER, PUBLICATION_COMPILER),
        pins['HANDOFF_EDIT']: (HANDOFF_RECEIPT, HANDOFF_BUILDER, HANDOFF_COMPILER),
        pins['SEPARATION_EDIT']: (SEPARATION_RECEIPT, SEPARATION_BUILDER, SEPARATION_COMPILER),
        pins['WAL_EDIT']: (WAL_RECEIPT, WAL_BUILDER, WAL_COMPILER),
        pins['NTFS_EDIT']: (NTFS_RECEIPT, NTFS_BUILDER, NTFS_COMPILER),
        pins['CLOSE_EDIT']: (CLOSE_RECEIPT, CLOSE_BUILDER, CLOSE_COMPILER),
        pins['PARENT_EDIT']: (PARENT_RECEIPT, PARENT_BUILDER, PARENT_COMPILER),
        pins['BATCH_EDIT']: (BATCH_RECEIPT, BATCH_BUILDER, BATCH_COMPILER),
        pins['INCOMPLETE_EDIT']: (INCOMPLETE_RECEIPT, INCOMPLETE_BUILDER, INCOMPLETE_COMPILER),
        pins['MAPPING_EDIT']: (MAPPING_RECEIPT, MAPPING_BUILDER, MAPPING_COMPILER),
        pins['COMMIT_EDIT']: (COMMIT_RECEIPT, COMMIT_BUILDER, COMMIT_COMPILER),
    }.get(revision)
    if local or revision == FILTERED_REVISION:
        fixture, target = 'windows-device-recovery-gnullvm-v1', 'x86_64-pc-windows-gnullvm'
        observer = revision
        sources['filtered.py'] = digest(qa/'filtered.py')
        lock = 'a64064e5eab61ad723b6e8c3cbca368b66778bf16bd898b1179a0e039030398f'
        registry = '5beb13199662f9f654c636124bbb149feac3a723ef7c0e2d035f479f2e55de02'
        if local:
            fixture = 'windows-device-recovery-gnullvm-local-v1'
            registry = 'adbbb53211d380ec9862c22434c06ee02b643b6d570b44ae47f0f453bdd9c1f7'
    elif revision == pins['PREVIOUS']:
        observer = '0cc5ec4dd63d1ddb0f2d3f93075d678e0f9bd41a'
        sources['build.py'] = '8d5f523e74f1aa5e13eda748292fedb287bff09a4b68af2ae16595ed4d20ff57'
    elif revision == pins['DISCONNECT']:
        observer = '56c7a1626d61d739ceaa9a386e63e0be9b863213'
        sources['build.py'] = '72f215d0108b2faf224ffd6f70fac5c0204248d47682c492ccda40f3ad290e03'
    elif revision == pins['SESSION_MONITOR']:
        observer = '66de92e0eae58adcded6509f907bab42bb1e7801'
        sources['build.py'] = '8cc571d667a78c0604232ef30cc873858029cddd77a7598bd3af1142634b9de7'
    elif revision == pins['DIRECTORY_RECHECK']:
        observer = '8673b9ac6e7876a23422fcdc8aa2da10414a96cd'
        sources['build.py'] = 'c3a6394f1d183fa80ede39fc1f09148f324780b7617dee3f4e9423007a224145'
    elif revision == pins['STOP_CONTROL']:
        observer = '464b78a6cca10a61ae73cbe08b4190b7049bd4a2'
        sources['build.py'] = '2be2cbccfa4da8a7e2ccf340e389f820a17f403787b5ceb91d2454cdf3aedfbf'
    else:
        require(revision == pins['STOP_FIX'], 'No matching device recovery compiler for this revision.')
        observer = '2507487f1b9b52620a4eb63839a48be9ee4b0c46'
    folder = Path(os.environ['IFW_QA_DEVICE_INPUT'])
    receipt, exe = folder/'compiler.json', folder/GUI
    require(not folder.is_symlink() and not receipt.is_symlink() and not exe.is_symlink()
            and receipt.is_file() and exe.is_file()
            and receipt.stat().st_size + exe.stat().st_size <= SIZE, 'Wrong diagnostic input.')
    raw = receipt.read_bytes()
    checksum = sha256(raw).hexdigest()
    require(checksum == os.environ['IFW_QA_DEVICE_COMPILER_SHA256'], 'Wrong diagnostic input.')
    if local or revision == FILTERED_REVISION:
        require(checksum == (local[0] if local else FILTERED_RECEIPT), 'Different filtered diagnostic receipt.')
    info = json.loads(raw)
    require(info['fixture'] == fixture and info['target'] == target
            and info['revision'] == revision and info['observerRevision'] == observer
            and info['lockSha256'] == lock and info['registryReceiptSha256'] == registry
            and info['qaSha256'] == sources and digest(exe) == info['executableSha256']
            and all(info['executableSha256'] != pair[GUI] for _, pair in pins['PACKAGES'].values()),
            'Unexpected recovery compiler receipt.')
    if local:
        require((info.get('localBuilderSha256'), info.get('originalCompilerSha256')) == local[1:],
                'Different local diagnostic builder or original compiler receipt.')
    if local or revision == FILTERED_REVISION:
        require(info['originalEditorSha256'] == pins['PACKAGES'][revision][1][GUI]
                and info['gnullvm']['replaySha256'] == info['executableSha256'],
                'Different original editor or diagnostic link.')
    return receipt, exe, info


def stage(job, revision=None):
    if revision is None:
        revision = runpy.run_path(str(HERE/'candidate_pair.py'))['PREVIOUS']
    receipt, exe, info = diagnostic(revision)
    clock = runpy.run_path(str(HERE/'clock_notifications.py'))
    files = runpy.run_path(str(HERE/'product_display.py'))['stage'](job)
    for name, src in ((Path(__file__).name, Path(__file__)), (DIAGNOSTIC, exe), (RECEIPT, receipt)):
        with src.open('rb') as source, (job/name).open('xb') as dest:
            shutil.copyfileobj(source, dest)
        files[name] = digest(job/name)
    with (job/'windows_guest.py').open('xb') as f:
        f.write(next(data for name, data in clock['observer_sources']() if name == 'windows_guest.py'))
    files['windows_guest.py'] = digest(job/'windows_guest.py')
    require(files[DIAGNOSTIC] == info['executableSha256']
            and files[RECEIPT] == os.environ['IFW_QA_DEVICE_COMPILER_SHA256'], 'Diagnostic changed during staging.')
    return files


def check_trace(mode, trace):
    if mode == 'ordinary':
        require(trace == [], 'The ordinary package emitted a QA record.')
    elif mode in ('retry', 'limit'):
        end = ['request 2 normal', 'attach 1 WARP'] if mode == 'retry' else ['request 2 reject', 'unavailable']
        require(trace == ['mode '+mode, 'request 1 reject', 'cpu-retry', *end], 'Unexpected CPU retry sequence.')
    else:
        require(mode in ('visible', 'hidden') and len(trace) == 8
                and trace[:4] == ['mode '+mode, 'request 1 normal', 'attach 1 WARP', 'remove '+mode]
                and re.fullmatch(r'removed 0x[89A-F][0-9A-F]{7}', trace[4])
                and trace[5:] == ['callback Unknown', 'request 2 normal', 'attach 2 WARP'],
                'Expected a real device failure, callback and replacement device.')


def verify(inputs, desktop, result):
    files = inputs['files']
    pair = {k: files['app/'+k] for k in (GUI, WORKER)}
    check_package(inputs['revision'], inputs['packageSha256'], pair)
    require(inputs['trial'] == MODE and result['sourceRevision'] == inputs['revision']
            and result['packageSha256'] == inputs['packageSha256'] and result['sha256'] == pair
            and result['compilerSha256'] == files[RECEIPT] and files[DIAGNOSTIC] != pair[GUI]
            and result['session'] == desktop['session'] and result['profilesRemoved'] is True
            and not result['errors'] and set(result['cases']) == set(CASES), 'Incomplete recovery trial.')
    for mode, row in result['cases'].items():
        check_trace(mode, row['trace'])
        require(row['editorSha256'] == (pair[GUI] if mode == 'ordinary' else files[DIAGNOSTIC])
                and row['workerSha256'] == pair[WORKER] and row['unchanged'] is True
                and type(row['exit']) is int and row['exit'] == (1 if mode == 'limit' else 0),
                'Unexpected desktop, worker, exit or configuration.')
        if mode == 'limit':
            continue
        before, after = row['before'], row['after']
        require(before['pid'] == after['pid'] == row['pid'] > 0
                and before['hwnd'] > 0 and after['hwnd'] > 0
                and (before['hwnd'] != after['hwnd']) == (mode in ('visible', 'hidden')),
                'Unexpected replacement window or process.')
        if mode == 'hidden':
            require(row['hiddenUntilOpen'] is True and row['peerExit'] == 0, 'Unexpected hidden recovery.')
        for frame, old, new in ((before, FIRST, SECOND), (after, SECOND, FIRST)):
            require(frame['session'] == desktop['session'] and frame['name'] == 'Immich API URL'
                    and frame['role'] == 'ControlType.Edit' and frame['owned'] is True
                    and frame['focusedBefore'] is True and frame['focusedAfter'] is True
                    and frame['before'] == old and frame['after'] == new and frame['pixels'] > 0
                    and frame['columns'] >= 24 and frame['rows'] >= 8
                    and frame['beforeSha256'] != frame['afterSha256']
                    and all(re.fullmatch('[a-f0-9]{64}', frame[k]) for k in ('beforeSha256', 'afterSha256')),
                    'Expected the focused draft and a visible edit.')


def wait_for(predicate, process, timeout=30):
    end = time.monotonic() + timeout
    while time.monotonic() < end and process.poll() is None:
        value = predicate()
        if value:
            return value
        time.sleep(.15)
    raise RuntimeError('Expected editor state did not arrive.')


class Window:
    def __init__(self, process):
        self.process = process
        self.api = ctypes.WinDLL('user32', use_last_error=True)
        self.api.GetForegroundWindow.restype = wintypes.HWND
        self.api.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        self.api.IsWindowVisible.argtypes = [wintypes.HWND]
        self.api.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]

    def current(self, exclude=None):
        handle = self.api.GetForegroundWindow()
        pid = wintypes.DWORD()
        if (handle and handle != exclude and self.api.GetWindowThreadProcessId(handle, ctypes.byref(pid))
                and pid.value == self.process.pid and self.api.IsWindowVisible(handle)):
            return handle
        return None

    def close(self, handle):
        require(self.current() == handle and self.api.PostMessageW(handle, 0x10, 0, 0),
                'Could not close the held editor window.')
        wait_for(lambda: not self.api.IsWindowVisible(handle), self.process)


def observe(editor, mode, root, row):
    area = root/mode
    area.mkdir()
    profile, log = root/('profile-'+mode), area/'device.log'
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy') and k != 'IFW_QA_DEVICE'}
    env.update(IFW_EDITOR_EXE=str(editor), HTTPS_PROXY='http://127.0.0.1:1')
    if mode != 'ordinary':
        env['IFW_QA_DEVICE'] = mode
    worker = editor.with_name(WORKER)
    row.update(editorSha256=digest(editor), workerSha256=digest(worker))
    subprocess.run([worker, '--profile', profile, 'describe'], cwd=area, env=env, check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30,
                   creationflags=subprocess.CREATE_NO_WINDOW)
    config = profile/'active/config.yaml'
    template = (HERE/'defaults.written.yaml').read_bytes()
    require(template.count(b'language: auto') == 1 and b'apiKey: ""' in template and b'sources: []' in template,
            'Expected an empty profile.')
    original = template.replace(b'language: auto', b'language: en')
    config.write_bytes(original)
    identity = config.stat().st_ino

    def trace():
        if not log.exists():
            return []
        require(log.stat().st_size <= 1024, 'Excessive device trace.')
        return log.read_text('ascii').splitlines()

    def ui(action, handle):
        vars_ui = dict(env, IFW_DISPLAY_ACTION=action, IFW_DISPLAY_PID=str(app.pid), IFW_DISPLAY_HWND=str(handle))
        proc = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-File', root/'ui.ps1'],
                              env=vars_ui, cwd=area, capture_output=True, timeout=50, check=True,
                              creationflags=subprocess.CREATE_NO_WINDOW)
        frame = json.loads(proc.stdout.decode('utf-8-sig'))
        if 'errorLine' in frame:
            row['uiErrorLine'] = int(frame['errorLine'])
            raise RuntimeError('UI Automation failed.')
        return frame

    app = subprocess.Popen([editor, '--profile', profile], cwd=area, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    row['pid'] = app.pid
    try:
        if mode != 'limit':
            window = Window(app)
            first = ui('prime', 0)['hwnd']
            row['before'] = ui('source', first)
            require(first == row['before']['hwnd'] == window.current(), 'Unexpected first editor.')
            current = first
            if mode in ('visible', 'hidden'):
                if mode == 'hidden':
                    window.close(first)
                (area/'remove-device').touch(exist_ok=False)
                if mode == 'hidden':
                    wait_for(lambda: 'callback Unknown' in trace(), app)
                    time.sleep(2)
                    row['hiddenUntilOpen'] = (not window.current() and not window.api.IsWindowVisible(first)
                                              and 'request 2 normal' not in trace() and app.poll() is None)
                    require(row['hiddenUntilOpen'], 'Editor reopened before activation.')
                    # Activate the existing profile through an ordinary second launch.
                    peer = root/'peer'
                    peer.mkdir()
                    row['peerExit'] = subprocess.run([editor, '--profile', profile], cwd=peer, env=env, timeout=25,
                                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode
                wait_for(lambda: 'attach 2 WARP' in trace(), app)
                current = wait_for(lambda: window.current(exclude=first), app)
            # No click or SetFocus between the two captures.
            row['after'] = ui('destination', current)
            ui('quit', current)
        row['exit'] = app.wait(timeout=30)
        row['unchanged'] = identity != 0 and identity == config.stat().st_ino and config.read_bytes() == original
    finally:
        if app.poll() is None:
            app.kill()
            app.wait(timeout=10)
        row['trace'] = trace()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('editor', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    work = Path(r'C:\ifw-ui')
    require(sys.platform == 'win32' and __debug__ and sys.flags.isolated and args.editor == work/'app'/GUI
            and args.output == work/'result-1.json' and not args.output.exists(), 'Expected one fresh console trial.')
    job = json.loads((HERE/'manifest.json').read_bytes())
    pair = {name: digest(args.editor.parent/name) for name in (GUI, WORKER)}
    require(job['mode'] == MODE and job['packageExecutables'] == pair
            and args.editor.with_name('REVISION.txt').read_text('ascii').strip() == job['sourceRevision']
            and job['files'][DIAGNOSTIC] == digest(HERE/DIAGNOSTIC) != pair[GUI]
            and job['files'][RECEIPT] == digest(HERE/RECEIPT)
            and json.loads((HERE/RECEIPT).read_bytes())['revision'] == job['sourceRevision'], 'Wrong guest input.')
    guest = runpy.run_path(str(HERE/'windows_guest.py'))
    guest['preflight']()
    session = guest['run_ps']('(Get-Process -Id $PID).SessionId | ConvertTo-Json')
    report = dict(standardUser=True, architecture='AMD64', session=session, sourceRevision=job['sourceRevision'],
                  sha256=pair, packageSha256=job['packageSha256'], compilerSha256=digest(HERE/RECEIPT),
                  cases={}, errors={})
    with tempfile.TemporaryDirectory(dir=work, prefix='device-') as name:
        root = Path(name)
        script = runpy.run_path(str(HERE/'product_display_guest.py'))['ui_script'](HERE)
        (root/'ui.ps1').write_text(script, encoding='utf-8-sig')
        diagnostic = root/GUI
        shutil.copyfile(HERE/DIAGNOSTIC, diagnostic)
        shutil.copyfile(args.editor.with_name(WORKER), root/WORKER)
        require(digest(diagnostic) == job['files'][DIAGNOSTIC] and digest(root/WORKER) == pair[WORKER],
                'Diagnostic copy changed.')
        for mode in CASES:
            row = report['cases'][mode] = {}
            try:
                observe(args.editor if mode == 'ordinary' else diagnostic, mode, root, row)
            except Exception as error:
                frames = traceback.extract_tb(error.__traceback__)[-5:]
                report['errors'][mode] = dict(error=type(error).__name__,
                                              frames=[(Path(f.filename).name, f.lineno) for f in frames])
    report['profilesRemoved'] = not root.exists()
    with args.output.open('x', encoding='utf-8') as stream:
        json.dump(report, stream, allow_nan=False, separators=(',', ':'))


if __name__ == '__main__':
    main()
