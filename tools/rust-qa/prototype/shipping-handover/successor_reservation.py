"""Reconcile both reservations during a synthetic second import."""
from contextlib import ExitStack, contextmanager
import hashlib
import json
from pathlib import Path
import re
import stat
import subprocess
import tempfile


NAME = 'pending-successor-v1.json'
ROOT_ONLY = {
    'e05f68b46d86c6e71e28a9600c3e2c5902e3e47a6720e4141afaf5a50c02a956',  # Windows 0bbaf0d7
    '9a5250a9b738069a5f55a15469993cd474b1b17b43575a2b8e16cf3acde4c01a',  # Linux 0bbaf0d7
}

# Only archived controls and earlier candidate workers predate the root
# reservation. An absent observation must never classify an unknown worker.
PRE_RESERVATION = {
    # Windows x64 repeat-import and guided-repeat trials
    '908439c4c37095fee2f6bb4744def9d30b649338f49b0425bb72ffe1d61c3854',  # cbf4e116
    'ac095bdf1fcecec12d0ed1a098d1284d1b926497a123a88f3c3b942b7d9f6a54',  # f9f89daa
    '8d7729c04309ac289e354e0e0addcf272e35d57ae00373401f6844af2f591b55',  # 5b4bdbea
    '6b1772cc81f9ca8099348a84593d9562226b5e36ee32d2b0273d15763b4dc577',  # c7e85051
    '5548da4d4333f81164fa34c2b41f76d4ede63c3294f9e36aaaf813bb4c5b4d9e',  # 87319f0b
    '2288c28bfb121a5b0b925b366b080921737f4766d39893723292625e9448c50e',  # 76d04ef1
    '62cc39e192dd2e36dfd299a07bf9aa1c30ffe9310ffda53916f5a9970866c768',  # 182d21a4
    '3c90202e48d0ea92eb3106f92ed33da851a048eb898e8ee4a978ce927fb1ea7d',  # a531bdfd, bfeb00c3
    '1e1b0f13811b73059aed0e86ee6b1565a136a5a6d7aa45b3c2e3c9ee390587ca',  # 485cd259
    'fcb34de1b3af3a631a9331be7da32afb0201e4037e5bc7ce829fa7647e25542f',  # 448d53b9
    '7387784d40167814485854a4c1fe58df69a53e635479b27e9f2159ca7556ba17',  # 08551812
    # Linux x64
    'ea5012aee07bcfe39b30edd3cf6d0ae4fa4da33da03a78f2f312cc3691f3bd4f',  # 9c6c81e
    'd2f515d03a2753813f581d16e35ee660617caf9907807a3457972ff915a3c07b',  # 182d21a4
    'b2b7eefa4f9e7153d47b2a89bfcaec15111d972e50efc0b4db7620ff80b6b904',  # a531bdfd
    '089f5e30fd4f458cbabd086f41a0a2d17e684c139521d0aa28e5081c45873e0c',  # bfeb00c3
    '78ed52ef16af6668593a064aa8984705730d35b7030c3508728efce3a5d8e46b',  # 485cd259
    'e481c4cf268cc248d70ac3526bdba284325ba65fc652ecd1b5fe4d244653e9ff',  # 448d53b9
    'b9b0a87dcdb5ed0105218456613f26eeb55808f1c3882104f304892722d033e1',  # 08551812
}


def verify_reservation(files, worker_sha256, prior, successor, previous=None):
    """Remove only an authenticated addition before comparing the full retained tree."""
    if worker_sha256 in PRE_RESERVATION:
        assert NAME not in files
        return None
    assert NAME in files, 'Missing successor reservation in the previous profile'
    file_id, digest = files[NAME]
    assert file_id > 0
    active = prior.get('activeId')
    if previous is not None:
        # Both synthetic profiles keep active on the root volume. The old
        # WPF rollback fixture can lack activeId in its original Rust claim.
        inode = (previous / 'active').stat().st_ino
        observed = prior['destinationId'][:8] + list(inode.to_bytes(16, 'big'))
        assert inode > 0 and (active is None or active == observed)
        active = observed
    assert isinstance(active, list) and len(active) == 24 and any(active[8:])
    assert all(type(b) is int and 0 <= b <= 255 for b in active)
    # serde_json::Value uses sorted keys and compact UTF-8. Reconstruct the
    # exact bytes on the host as well, using only the two independent claims.
    expected = json.dumps({'activeId': active, 'successor': successor},
                          ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')
    assert hashlib.sha256(expected).hexdigest() == digest
    del files[NAME]
    return digest


def reservation_index(link):
    """Observe the second copy beside the published link, without following a substituted path."""
    directory = link.parent / 'pending-v1'
    entry = directory / link.name
    try:
        parent = directory.lstat()
        assert stat.S_ISDIR(parent.st_mode) and not directory.is_junction()
        info = entry.lstat()
    except FileNotFoundError:
        return None
    assert stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and 0 < info.st_size <= 65536
    return dict(name=entry.name, directoryId=parent.st_ino, fileId=info.st_ino,
                sha256=hashlib.sha256(entry.read_bytes()).hexdigest())


def verify_index(worker_sha256, token, reservation_sha256, before, after):
    if worker_sha256 in PRE_RESERVATION or worker_sha256 in ROOT_ONLY:
        assert before is None and after is None
        return
    assert before and before == after, 'Missing or replaced reservation index entry'
    assert before['name'] == 'successor-' + token + '.json'
    assert before['fileId'] > 0 and before['directoryId'] > 0
    assert reservation_sha256 and before['sha256'] == reservation_sha256


@contextmanager
def parked(path):
    """Keep the original on its volume. Never replace an unexpected occupant."""
    identity = path.stat().st_ino
    directory = Path(tempfile.mkdtemp(prefix='ifw-qa-offline-', dir=path.parent))
    backup = directory / 'original'
    path.rename(backup)
    try:
        yield
    finally:
        assert not path.exists() and not path.is_symlink() and backup.stat().st_ino == identity
        backup.rename(path)
        assert path.stat().st_ino == identity
        directory.rmdir()


def offline_trial(worker, link, previous, destination):
    """Only on the stopped private desktop, after its first completed switch."""
    if reservation_index(link) is None:
        return None
    original = link.with_name('installed-profile-v1.json')
    receipt = json.loads(link.read_bytes())
    token = hashlib.sha256(original.read_bytes()).hexdigest()
    assert link.name == 'successor-' + token + '.json' and receipt['previousSelection'] == token
    assert receipt['previousDestination'] == str(previous) and receipt['destination'] == str(destination)
    assert re.fullmatch('ifw-import-[0-9-]+', receipt['stagingName'])
    stage = destination.with_name(receipt['stagingName'])
    assert not stage.exists() and destination.parent == link.parent.parent and previous != destination
    slot = reservation_index(link)
    report = {}
    with ExitStack() as stack:
        for path in (previous, destination, link):
            stack.enter_context(parked(path))
        for state in ('previousOffline', 'claimOffline'):
            if state == 'claimOffline':
                stack.enter_context(parked(original))
            refused = []
            for name, args in [('offer', ['select-profile', '--offer-import']),
                               ('destination', ['--profile', destination / 'child', 'describe']),
                               ('stage', ['--profile', stage / 'child', 'describe'])]:
                result = subprocess.run([worker, *args], capture_output=True, timeout=35)
                assert result.returncode == 1 and not result.stdout and json.loads(result.stderr)['error'], (state, name)
                assert all(not path.exists() for path in (stage, previous, destination, link))
                assert reservation_index(link) == slot
                refused.append(name)
            report[state] = refused
    assert reservation_index(link) == slot
    verify_offline(report)
    return report


def verify_offline(report):
    assert report == {state: ['offer', 'destination', 'stage'] for state in ('previousOffline', 'claimOffline')}
