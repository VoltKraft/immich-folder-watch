"""Client for the disposable product-budget console. Only this process writes user files."""
from contextlib import contextmanager
import json
from pathlib import Path
import re
import shutil
import socket
import time

ROOT = Path(r'C:\ifw-runtime\budget-etw')
SESSION = None


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def command(message):
    wire, stream = SESSION
    wire.sendall((message + '\n').encode('ascii'))
    reply = stream.readline(256)
    require(reply.endswith(b'\n') and not reply.startswith(b'ERROR'),
            'ETW controller refused the request: ' + reply[:180].decode('ascii', 'replace').strip())
    return reply[:-1].decode('ascii')


def connect():
    global SESSION
    require(SESSION is None, 'Controller already connected')
    marker = ROOT / 'ready.json'
    deadline = time.monotonic() + 40
    while not marker.is_file():
        require(time.monotonic() < deadline, 'Missing the protected ETW controller')
        time.sleep(.1)
    info = json.loads(marker.read_bytes())
    require(info['controllerSid'] == 'S-1-5-18' and info['session'] == 0
            and re.fullmatch('[a-f0-9]{64}', info['nonce']), 'Unexpected controller')
    # Allow the 240-second native decode, forced drain and owned-session check.
    wire = socket.create_connection(('127.0.0.1', info.pop('port')), timeout=300)
    SESSION = wire, wire.makefile('rb')
    require(command('OPEN ' + info.pop('nonce')) == 'OPEN', 'ETW handshake failed')
    return info


def start(kind, pid, area, media=None):
    """Wait for the PID-specific READY and return a one-shot trace finalizer."""
    require(kind in ('present', 'wpf', 'rust') and type(pid) is int and 0 < pid < 2**32,
            'Invalid ETW request')
    if kind == 'present':
        require(media is None, 'Unexpected presentation input')
        suffix = ''
    else:
        match = re.fullmatch(r'C:\\ifw-ui\\ifw-rw02-([0-9a-f]{32})\\files', str(media))
        require(match, 'Expected the disposable synthetic media tree')
        suffix = ' ' + match[1]
    require(command(f'{kind} {pid}{suffix}') == 'READY', 'No ETW admission')

    def finish():
        tag = command('FINISH')
        require(re.fullmatch('[0-9a-f]{32}', tag), 'ETW completion failed')
        source = ROOT / tag
        label = 'present' if kind == 'present' else 'files'
        try:
            with (source / 'output.log').open('rb') as src, (area / (label + '.log')).open('xb') as dst:
                shutil.copyfileobj(src, dst)
        except Exception:
            release()
            raise
        return source / ('subject.etl' if kind == 'present' else 'files.etl')

    return finish


@contextmanager
def recording(kind, pid, area, media=None, *, diagnostics=None):
    """Unwind before the held subject and its job, even on a measurement deadline."""
    finish = start(kind, pid, area, media)
    requested = False
    etl = None

    def stop():
        nonlocal requested, etl
        require(not requested, 'Duplicate trace stop')
        requested = True
        etl = finish()
        return etl

    try:
        yield stop
        require(requested, 'Measurement omitted its trace stop')
    except BaseException as error:
        if not requested:
            try:
                path = stop()
                if diagnostics is not None:
                    diagnostics(path)
            except Exception as cleanup:
                error.add_note('ETW stop after observation failure: ' + str(cleanup)[:200])
        raise
    finally:
        if etl is not None:
            release()


def release():
    require(command('RELEASE') == 'RELEASED', 'ETW cleanup failed')


def close():
    global SESSION
    wire, stream = SESSION
    try:
        require(command('CLOSE') == 'CLOSED', 'ETW controller did not finish')
    finally:
        stream.close()
        wire.close()
        SESSION = None
