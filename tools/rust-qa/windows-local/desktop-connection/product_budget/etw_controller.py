"""One disposable product-budget run. SYSTEM owns ETW, never launches a product.

The controller receives a PID and, for scans, a corpus identifier. It never
opens a subject path. Its binaries and all output names are under an
administrator-provisioned tree that the console user can only read.
"""
from collections import Counter
from contextlib import contextmanager
import ctypes as c
from hashlib import file_digest
import json
import os
from pathlib import Path
import re
import secrets
import socket
import subprocess
import sys
import time

ROOT = Path(r'C:\ifw-runtime\budget-etw')
GUI = r'C:\ifw-ui\app\immich-folder-watch.exe'
WORKER = r'C:\ifw-ui\app\immich-folder-watch-worker.exe'
WPF = r'C:\Program Files\Immich Folder Watch\bin\ImmichFolderWatch.exe'
PINS = {
    'present.exe': 'f160721d55aa64041c1a0ba13b0ce79e5d0289855079b3f1c8f5cf830f2b5ce2',
    'file-observer.exe': '3ba756d434a0c3eabb9db5cd4a7a57b3380ad549bb24e93088f8ea2151550a27',
}


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def digest(path):
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


def token(process):
    """Use the process's primary token, without impersonation or token adjustment."""
    kernel, security = c.windll.kernel32, c.windll.advapi32
    handle, sid, size = c.c_void_p(), c.c_wchar_p(), c.c_ulong()
    require(security.OpenProcessToken(process, 8, c.byref(handle)), 'Missing process token')  # TOKEN_QUERY
    try:
        # TOKEN_USER begins with the pointer inside its SID_AND_ATTRIBUTES.
        user = c.create_string_buffer(256)
        elevated = c.c_ulong()
        require(security.GetTokenInformation(handle, 1, user, c.sizeof(user), c.byref(size))
                and security.GetTokenInformation(handle, 20, c.byref(elevated), c.sizeof(elevated), c.byref(size))
                and security.ConvertSidToStringSidW(c.c_void_p.from_buffer(user), c.byref(sid)),
                'Cannot verify process token')
        try:
            return sid.value, bool(elevated.value)
        finally:
            kernel.LocalFree(sid)
    finally:
        kernel.CloseHandle(handle)


def session(pid):
    value = c.c_ulong()
    require(c.windll.kernel32.ProcessIdToSessionId(pid, c.byref(value)), 'Missing process session')
    return value.value


@contextmanager
def subject(pid, standard):
    kernel = c.windll.kernel32
    kernel.OpenProcess.restype = c.c_void_p
    # PROCESS_QUERY_LIMITED_INFORMATION | SYNCHRONIZE. No manipulation rights.
    process = c.c_void_p(kernel.OpenProcess(0x101000, False, pid))
    require(process.value, 'No such product PID')
    try:
        def check():
            number = session(pid)
            require(number not in (0, 0xffffffff) and number == kernel.WTSGetActiveConsoleSessionId()
                    and kernel.WaitForSingleObject(process, 0) == 258
                    and token(process) == (standard, False), 'Expected a live standard console process')
        check()
        image = c.create_unicode_buffer(512)
        length = c.c_ulong(len(image))
        require(kernel.QueryFullProcessImageNameW(process, 0, image, c.byref(length)), 'No process image')
        yield image.value, check
    finally:
        kernel.CloseHandle(process)


def request(line):
    found = re.fullmatch(r'(present|wpf|rust) ([1-9][0-9]{0,9})(?: ([0-9a-f]{32}))?', line)
    require(found, 'Invalid capture request')
    kind, pid, corpus = found.groups()
    require(int(pid) < 2**32 and (kind == 'present') == (corpus is None), 'Invalid PID or corpus')
    return kind, int(pid), corpus


def admit(counts, kind, image):
    # A missing decoder or insufficient guest space can leave all six file
    # captures unavailable. Never switch after a partial reference scan set.
    scans = counts['wpf', 'wpf']
    candidate = (counts['rust', 'present'] or counts['rust', 'rust']
                 or (counts['wpf', 'present'] == 3 and
                     (scans == 3 or (scans == 0 and image.casefold() == GUI.casefold()))))
    expected = 'rust' if candidate else 'wpf'
    if kind == 'present':
        target = WPF if expected == 'wpf' else GUI
    else:
        require(kind == expected and (kind == 'wpf' or scans == 3), 'Unexpected scan phase')
        target = WPF if expected == 'wpf' else WORKER
    require(image.casefold() == target.casefold() and counts[expected, kind] < 3,
            'Unexpected product image or trial count')
    counts[expected, kind] += 1


def capture(kind, pid, corpus, folder):
    name = ('IFW-RW02-' if kind == 'present' else 'IFW-Files-') + folder.name
    if kind == 'present':
        etl = folder / 'subject.etl'
        return [ROOT / 'present.exe', str(pid), etl, name], etl, name, 'READY'
    etl = folder / 'files.etl'
    # This string is only a comparison prefix in the historical native decoder.
    media = rf'C:\ifw-ui\ifw-rw02-{corpus}\files'
    return ([ROOT / 'file-observer.exe', str(pid), name, etl, media, kind],
            etl, name, f'READY {pid} {kind}')


def line(path):
    with path.open('rb') as src:
        return src.readline(128).decode('ascii').strip()


def drain(helper, command, folder, etl, name):
    """Match the pinned observer's own --stop-owned GUID and absolute path rules."""
    try:
        helper.stdin.close()
        # Match the original inventory recorder's native stop and decode allowance.
        helper.wait(timeout=240)
    finally:
        if helper.poll() is None:
            helper.kill()
            helper.wait(timeout=10)
        # A refused StartTrace acquired nothing and must not stop another session.
        if not (helper.returncode == 3 and re.fullmatch(r'START_ERROR [1-9][0-9]*', line(folder/'output.log'))):
            subprocess.run([command[0], '--stop-owned', etl, name], cwd=folder, stdin=subprocess.DEVNULL,
                           check=True, timeout=15)


@contextmanager
def recording(kind, pid, corpus, check):
    folder = ROOT / secrets.token_hex(16)
    folder.mkdir()
    command, etl, name, ready = capture(kind, pid, corpus, folder)
    log = folder / 'output.log'
    try:
        with log.open('xb') as output:
            helper = subprocess.Popen(command, cwd=folder, stdin=subprocess.PIPE, stdout=output,
                                      stderr=subprocess.STDOUT)
            try:
                until = time.monotonic() + 20
                while (first := line(log)) != ready:
                    if re.fullmatch(r'(START_ERROR|ENABLE_ERROR) [0-9]+', first):
                        raise RuntimeError('No ETW admission: ' + first)
                    require(helper.poll() is None and time.monotonic() < until, 'No ETW admission')
                    time.sleep(.025)
                check()
                yield folder
                check()
            finally:
                drain(helper, command, folder, etl, name)
        size = etl.stat().st_size if etl.exists() else 0
        if helper.returncode or not 0 < log.stat().st_size <= 16 * 1024**2 or not 0 < size <= (
                32 if kind == 'present' else 3072) * 1024**2:
            with log.open('rb') as src:
                status = re.search(rb'(?m)^(?:TRACE_ERROR|DECODE_ERROR|ENABLE_ERROR)(?: [0-9]+){1,4}\r?$',
                                   src.read(512))
            code = status[0].decode('ascii').strip() if status else 'no recorder code'
            raise RuntimeError(f'ETW capture failed or outside limits: exit={helper.returncode} bytes={size} {code}')
        lines = log.read_bytes().decode('ascii').splitlines()
        require(lines[0] == ready and lines[-1] == 'COMPLETE', 'Incomplete ETW log')
    except BaseException:
        remove(folder)
        raise


def remove(folder):
    # No recursive deletion, globbing or paths selected by the client.
    for name in ('output.log', 'subject.etl', 'files.etl'):
        (folder/name).unlink(missing_ok=True)
    folder.rmdir()


def serve(stream, nonce, standard):
    def receive():
        data = stream.readline(128)
        require(data.endswith(b'\n'), 'Invalid ETW message')
        return data[:-1].decode('ascii')

    def reply(message):
        stream.write((message + '\n').encode('ascii'))
        stream.flush()

    require(secrets.compare_digest(receive(), 'OPEN ' + nonce), 'ETW handshake failed')
    reply('OPEN')
    counts = Counter()
    while (line := receive()) != 'CLOSE':
        kind, pid, corpus = request(line)
        with subject(pid, standard) as (image, check):
            admit(counts, kind, image)
            with recording(kind, pid, corpus, check) as folder:
                reply('READY')
                require(receive() == 'FINISH', 'Missing trace stop')
            try:
                reply(folder.name)
                require(receive() == 'RELEASE', 'Missing trace release')
            finally:
                remove(folder)
            reply('RELEASED')
    reply('CLOSED')


def main():
    require(sys.platform == 'win32' and c.sizeof(c.c_void_p) == 8
            and Path(__file__) == ROOT/'etw_controller.py' and Path.cwd() == ROOT
            and ROOT.resolve(strict=True) == ROOT and Path(sys.executable) == ROOT.parent/'python.exe'
            and sys.flags.isolated and len(sys.argv) == 1, 'Expected the isolated controller task')
    me = os.getpid()
    actor, _ = token(c.c_void_p(-1))
    require(actor == 'S-1-5-18' and session(me) == 0, 'Expected a separate SYSTEM task')
    standard = (ROOT / 'standard.sid').read_text('ascii')
    require(re.fullmatch(r'S-1-5-21-[0-9]+-[0-9]+-[0-9]+-[0-9]+', standard), 'Invalid local test account')
    require(all(digest(ROOT/name) == pin for name, pin in PINS.items()), 'Unexpected recorder image')
    (ROOT / 'claimed').touch(exist_ok=False)
    marker = ROOT / 'ready.json'
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        server.bind(('127.0.0.1', 0))
        server.listen(1)
        server.settimeout(480)
        nonce = secrets.token_hex(32)
        info = dict(port=server.getsockname()[1], nonce=nonce, controllerSid=actor, standardSid=standard,
                    session=0, controllerSha256=digest(Path(__file__)), pid=me, observers=PINS)
        temp = ROOT / 'ready.tmp'
        temp.write_text(json.dumps(info), encoding='ascii')
        temp.rename(marker)
        try:
            wire, _ = server.accept()
        finally:
            marker.unlink()
        with wire:
            # READY to FINISH includes the suspended GUI's first window and two
            # independent 480-second inventories. The task has a separate limit.
            wire.settimeout(1080)
            with wire.makefile('rwb') as stream:
                try:
                    serve(stream, nonce, standard)
                except Exception as exc:
                    detail = str(exc) if isinstance(exc, RuntimeError) else type(exc).__name__
                    stream.write(('ERROR ' + detail[:120] + '\n').encode('ascii'))
                    stream.flush()
                    raise


if __name__ == '__main__':
    main()
