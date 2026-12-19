"""Constrain recovery space on one fixed, nonce-bound NTFS removable test disk."""
import ctypes
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import runpy
import secrets
import shutil
import subprocess
import tempfile
import threading

BYTES = 32 * 1024**2
LABEL = 'IFWHOTSPACE'
MARKER = 'IFW-HOT.ID'
YAML_BYTES = 224 * 1024
RESERVE = 128 * 1024


def create(root):
    """Format only this new regular file in the installer's private tmpfs."""
    image = root / 'hot-space.ntfs'
    with image.open('xb') as data:
        data.truncate(BYTES)
    subprocess.run(['mkntfs', '-FQ', '-s', '512', '-c', '4096', '-L', LABEL, image], check=True, capture_output=True)
    tag = secrets.token_hex(16)
    with tempfile.TemporaryDirectory(dir=root) as name:
        marker = Path(name) / MARKER
        marker.write_text(tag, encoding='ascii')
        subprocess.run(['ntfscp', image, marker, '/' + MARKER], check=True, capture_output=True)
        assert subprocess.check_output(['ntfscat', image, '/' + MARKER]) == tag.encode('ascii')
    with image.open('rb') as data:
        boot = data.read(512)
    assert image.stat().st_size == BYTES and boot[3:11] == b'NTFS    ' and boot[510:512] == bytes.fromhex('55aa')
    return dict(nonce=tag, volumeLabel=LABEL, imageBytes=BYTES)


def drive(volume):
    """Authenticate the removable volume again before allocating or releasing the filler."""
    win = ctypes.windll.kernel32
    matches = []
    for path in os.listdrives():
        if path[:2].casefold() == os.environ['SystemDrive'].casefold() or win.GetDriveTypeW(path) not in (2, 3):
            continue
        label = ctypes.create_unicode_buffer(256)
        fs = ctypes.create_unicode_buffer(32)
        serial = ctypes.c_uint32()
        if not win.GetVolumeInformationW(path, label, len(label), ctypes.byref(serial), None, None, fs, len(fs)):
            continue
        if fs.value != 'NTFS' or label.value != volume['volumeLabel'] or label.value != LABEL:
            continue
        root = Path(path)
        capacity = shutil.disk_usage(root).total
        if BYTES-4*1024**2 <= capacity <= BYTES == volume['imageBytes'] and (root / MARKER).read_bytes() == volume['nonce'].encode('ascii'):
            matches.append((root, serial.value, capacity))
    found, = matches
    assert found[1] and (found[0] / 'IFW-HOT-TESTS').is_dir()
    return found


def fill(volume, root, filler, *, reserve=RESERVE):
    assert 8*1024 <= reserve <= RESERVE
    assert drive(volume)[0] == root and filler.parent.parent == root / 'IFW-HOT-TESTS'
    before = shutil.disk_usage(root).free
    assert before > 2 * 1024**2
    # NTFS releases any allocation beyond EOF when the last writing handle closes.
    with filler.open('xb') as file:
        block = os.urandom(65536)
        needed = before - reserve
        while needed:
            size = min(needed, len(block))
            file.write(block[:size])
            needed -= size
        file.flush()
        os.fsync(file.fileno())
    # Account for NTFS metadata allocations on the first write.
    low, high = (96*1024, 152*1024) if reserve == RESERVE else (reserve, reserve + 4095)
    for _ in range(3):
        free = shutil.disk_usage(root).free
        if low <= free <= high:
            return dict(before=before, available=free, fillerBytes=filler.stat().st_size)
        assert drive(volume)[0] == root
        with filler.open('r+b') as file:
            size = filler.stat().st_size + free - reserve
            assert 0 < size < BYTES
            file.truncate(size)
            file.flush()
            os.fsync(file.fileno())
    raise RuntimeError(f'Could not set the space limit on the private NTFS disk: {free}')


def generations(backups):
    return {path.name: {p.name: p.stat().st_size for p in path.iterdir()} for path in backups.iterdir() if path.is_dir()}


def attempt(qa, worker, captures, volume, peer, *, previous):
    root, serial, capacity = drive(volume)
    test = root / 'IFW-HOT-TESTS'
    with tempfile.TemporaryDirectory(prefix='test-', dir=test) as name, tempfile.TemporaryDirectory(prefix='hot-user-') as user:
        area = Path(name)
        env = {k:v for k,v in os.environ.items() if not k.lower().endswith('_proxy')}
        home = Path(user)
        env.update(HOME=user, LOCALAPPDATA=str(home/'local'), XDG_CONFIG_HOME=str(home/'settings'),
                   XDG_DATA_HOME=str(home/'data'), NO_PROXY='127.0.0.1')
        argv, profile, media = qa['prepare'](worker, area / 'files', env, peer)
        active = profile / 'active'
        backups = profile / 'backups'
        db, journal = active / qa['DB'], active / qa['JOURNAL']
        cap = captures / 'sensitive-replace' / 'interrupted'
        index = captures / 'verified.json'
        assert qa['digest'](index) == qa['CAPTURE_RECEIPT']
        data = json.loads(index.read_bytes())['cases']['sensitive-replace']
        qa['read_pair'](cap, active, data)
        original = qa['qa']['family'](active)
        ident = db.stat().st_ino
        assert ident and journal.exists()
        config = active / 'config.yaml'
        with config.open('ab') as yaml:
            missing = YAML_BYTES-yaml.tell()
            assert missing >= 3
            yaml.write(b'\n#'+b'x'*(missing-3)+b'\n')
        config_hash = qa['digest'](config)
        photo = media / 'after-recovery.jpg'
        photo.write_bytes(qa['FLOW']['NEW'])
        peer.assets, peer.uploads = {}, []
        old_generations = generations(backups)
        filler = area / 'reservation'
        try:
            # Exercise the small disk only. The system volume keeps its normal free space.
            budget = fill(volume, root, filler)
            refusals = []
            for run in range(2):
                result = qa['qa']['invoke'](argv, env, 'scan', '--checkpoint')
                error = json.loads(result.stderr)
                assert result.returncode == 1 and not result.stdout and not peer.uploads, (result.stderr, result.stdout)
                assert error == {'error':'could not access recovery files (source Unchanged)'}, error
                assert qa['qa']['family'](active) == original and db.stat().st_ino == ident and qa['digest'](config) == config_hash
                now = generations(backups)
                additions = {k:v for k,v in now.items() if k not in old_generations}
                if previous and run == 0:
                    generation, = [v for v in additions.values() if 'snapshot.db' in v and 'recovery.manifest' not in v]
                    assert 0 <= generation['config.yaml'] < YAML_BYTES, generation
                    partial_config = dict(bytes=generation['config.yaml'], expectedBytes=YAML_BYTES,
                                          firstWriteStoredNoBytes=generation['config.yaml'] == 0)
                if not previous:
                    assert now == old_generations, (old_generations, now)
                refusal = dict(diagnostic=error, newGenerations=additions, available=shutil.disk_usage(root).free)
                if previous and run == 0:
                    refusal['incompleteConfig'] = partial_config
                refusals.append(refusal)
        finally:
            assert drive(volume) == (root, serial, capacity)
            filler.unlink(missing_ok=True)
        assert shutil.disk_usage(root).free > YAML_BYTES*2
        starts = []
        completed = None
        for expected in (1, 0):
            proc = qa['qa']['invoke'](argv, env, 'scan', '--checkpoint')
            assert proc.returncode == 0, (proc.stderr, proc.stdout)
            scan, stopped = map(json.loads,proc.stdout.splitlines())
            assert scan['uploaded'] == expected and scan['failed'] == scan['pending'] == scan['downloaded'] == 0
            assert peer.uploads == [qa['FLOW']['NEW']] and db.stat().st_ino == ident
            assert qa['digest'](config) == config_hash
            live = qa['inventory'](db)
            entry = live['tables']['sync_entries'][-1]
            assert entry['asset_id'] == 'local-id' and entry['relative_path'] == photo.name
            assert entry['last_synchronized_at_utc'] == live['tables']['sync_account_status'][-1]['last_successful_sync_utc']
            cp = stopped['checkpoint']
            snapshot = backups/f"ifw-backup-{int(cp['sequence']):016x}"/'snapshot.db'
            assert qa['inventory'](snapshot) == live and qa['digest'](snapshot) == cp['databaseSha256']
            if completed is not None:
                assert live == completed
            completed = live
            starts.append(scan['uploaded'])
        return dict(worker=qa['qa']['identity'](worker), volumeSerial=serial, volumeBytes=capacity, budget=budget,
                    previous=previous, refusals=refusals, uploads=starts, sameDatabaseId=str(ident), original=original,
                    assetId=entry['asset_id'], accountTime=entry['last_synchronized_at_utc'], yamlSha256=config_hash,
                    retainedPair=qa['retained_pair'](backups,data))


def compare(disc, control, candidate):
    assert os.name == 'nt' and os.environ['USERNAME'].casefold() == 'ifw-ui'
    qa = runpy.run_path(str(disc / 'tools/rust-qa/prototype/hot_journal_recovery.py'))
    folder = Path(r'C:\ifw-ui\hot-journal-control')
    previous = folder / 'space-worker' / candidate.name
    assert qa['qa']['identity'](previous) == dict(sourceRevision=control['spaceWorker']['revision'],
                                                   workerSha256=control['spaceWorker']['workerSha256'])
    with ThreadingHTTPServer(('127.0.0.1',0),qa['FLOW']['Peer']) as peer:
        peer.albums = {}
        thread = threading.Thread(target=peer.serve_forever, daemon=True)
        thread.start()
        try:
            return {key:attempt(qa,exe,folder/'captures',control['spaceVolume'],peer,previous=key == 'previous')
                    for key,exe in [('previous',previous),('current',candidate)]}
        finally:
            peer.shutdown()
            thread.join()


def verify(inputs, cases):
    control = inputs['hotJournalControl']
    previous, current = cases['previous'], cases['current']
    assert previous['worker'] == dict(sourceRevision=control['spaceWorker']['revision'],
                                      workerSha256=control['spaceWorker']['workerSha256'])
    assert current['worker']['sourceRevision'] == inputs['revision']
    assert previous['volumeSerial'] == current['volumeSerial'] and previous['volumeBytes'] == current['volumeBytes']
    assert BYTES-4*1024**2 <= current['volumeBytes'] <= BYTES and previous['original'] == current['original']
    for case in (previous, current):
        assert case['assetId'] == 'local-id' and case['accountTime'] and case['uploads'] == [1,0]
        assert case['sameDatabaseId'] and set(case['retainedPair']) == set(case['original'].values())
        assert len(case['refusals']) == 2 and 96*1024 <= case['budget']['available'] <= 152*1024
    partial = previous['refusals'][0]['newGenerations']
    generation, = [v for v in partial.values() if 'snapshot.db' in v and 'recovery.manifest' not in v]
    assert 0 <= generation['config.yaml'] < YAML_BYTES
    assert previous['refusals'][0]['incompleteConfig'] == dict(bytes=generation['config.yaml'], expectedBytes=YAML_BYTES,
                                                               firstWriteStoredNoBytes=generation['config.yaml'] == 0)
    assert all(not attempt['newGenerations'] for attempt in current['refusals'])
