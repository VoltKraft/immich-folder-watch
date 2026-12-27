"""Exhaust the serialized handover history using actual imports in private Linux tmpfs."""
import argparse
import hashlib
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from first_claim import private_environment, snapshot


LIMIT = 65536
GENERATIONS = 28
BASE = 'immich-folder-watch-imported'
OLD_ERROR = 'The successor receipt exceeds the import registry size limit.'
NEW_ERROR = 'The import history is too large. Keep the existing profiles and choose a shorter destination path.'


def encoded_size(value):
    return len(json.dumps(value, ensure_ascii=False, separators=(',', ':')).encode())


def long_home(home):
    # Keep SQLite filenames below the bundled Unix VFS limit of 512 bytes.
    # U+0001 is valid in a Linux filename and takes six bytes in a JSON string.
    component = '\x01' * 177
    parent = home/component/component
    extra = 2178 - (encoded_size(str(parent/BASE)) - 2)
    assert 0 <= extra <= 20
    parent = parent.with_name(component + 'x' * extra)
    assert len(bytes(parent)) + 100 < 512
    parent.mkdir(parents=True, mode=0o700)
    return parent


def trial(home, worker, control):
    env = private_environment(home)
    short = Path(env['XDG_DATA_HOME'])
    long = long_home(home)
    store = home/'.local/share/immich-folder-watch-imports'
    donor = home/'.var/app/io.github.voltkraft.immich-folder-watch/config/immich-folder-watch'
    donor.mkdir(mode=0o700, parents=True)
    paths = []
    selections = []
    sizes = []

    def call(parent, *args, error=None):
        run = subprocess.run([worker, *args], env=dict(env, XDG_DATA_HOME=str(parent)),
                             capture_output=True, timeout=60, stdin=subprocess.DEVNULL)
        assert run.returncode == int(error is not None), (len(paths), args[0], run.returncode)
        if error is not None:
            assert not run.stdout and json.loads(run.stderr)['error'] == error
            return
        return json.loads(run.stdout)

    def advance():
        number = len(paths) + 1
        language = 'de' if number % 2 else 'en'
        (donor/'config.yaml').write_text(f'# Generation {number}\nlocalization: {{language: {language}}}\n',
                                         encoding='utf-8')
        return snapshot(donor)

    def proposal(parent):
        answer = call(parent, 'select-profile', '--offer-import')
        offer = answer['importOffer']
        assert offer['source'] == str(donor) and offer['resume'] is False
        leaf = BASE if not paths or parent == short else f'{BASE}-{len(paths) + 1}'
        assert offer['destination'] == str(parent/leaf) and not (parent/leaf).exists()
        if paths:
            assert offer['previousDestination'] == paths[-1] and answer['selection'] == selections[-1]
        else:
            assert 'previousDestination' not in offer and answer['selection'] == 'default'
        return offer

    def confirm(parent, offer, error=None):
        return call(parent, '--profile', offer['destination'], 'import-legacy', donor,
                    '--expect-offer', offer['token'], error=error)

    def publish(parent, donor_files):
        offer = proposal(parent)
        dest = Path(offer['destination'])
        result = confirm(parent, offer)
        assert result['alreadyImported'] is False and result['selection'] not in selections
        record = result['importedProfile']
        assert record['source'] == str(donor) and record['destination'] == str(dest)
        assert record.get('retainedDestinations', []) == paths
        if paths:
            assert record['previousSelection'] == selections[-1] and record['previousDestination'] == paths[-1]
            registrations = [f'successor-{selections[-1]}.json']
        else:
            registrations = ['installed-profile-v1.json', 'first-import-v1.json']
        receipt = (dest/'legacy-import.json').read_bytes()
        assert len(receipt) <= LIMIT and json.loads(receipt) == record
        assert all((store/name).read_bytes() == receipt for name in registrations)
        assert (dest/'active/config.yaml').read_bytes() == (donor/'config.yaml').read_bytes()
        assert snapshot(donor) == donor_files and not list(parent.glob('ifw-import-*'))
        sizes.append(len(receipt))
        paths.append(str(dest))
        selections.append(result['selection'])

    for _ in range(GENERATIONS):
        publish(long, advance())
    assert call(long, 'select-profile') == dict(path=paths[-1], selection=selections[-1])
    assert sizes == sorted(set(sizes))
    changed = advance()
    before, registry = snapshot(long), snapshot(store)
    stamp = long.stat().st_ctime_ns
    offer = proposal(long)
    minimum = encoded_size(dict(destination=offer['destination'], previousDestination=paths[-1],
                                retainedDestinations=paths))
    assert minimum > LIMIT
    confirm(long, offer, OLD_ERROR if control else NEW_ERROR)
    assert not Path(offer['destination']).exists() and snapshot(store) == registry
    assert snapshot(donor) == changed
    stages = list(long.glob('ifw-import-*'))
    report = dict(control=control, publishedBeforeRefusal=len(paths), rejectedPathFieldsBytes=minimum,
                  previousReceiptBytes=sizes[-1], receiptLimit=LIMIT, remainingStages=len(stages),
                  registryAndDonorPreserved=True, previousProfilesPreserved=True)
    if control:
        assert len(stages) == 1
        stage = stages[0]
        leftover = (stage/'legacy-import.json').read_bytes()
        record = json.loads(leftover)
        assert len(leftover) > LIMIT and record['stagingName'] == stage.name
        assert record['destination'] == offer['destination'] and record['retainedDestinations'] == paths
        assert record['previousSelection'] == selections[-1]
        assert (stage/'active/config.yaml').read_bytes() == (donor/'config.yaml').read_bytes()
        assert {k: v for k, v in snapshot(long).items() if k.parts[0] != stage.name} == before
        return dict(report, strandedReceiptBytes=len(leftover))

    assert not stages and long.stat().st_ctime_ns == stamp and snapshot(long) == before
    assert proposal(long) == offer and snapshot(store) == registry and snapshot(donor) == changed
    publish(short, changed)
    selected = dict(path=paths[-1], selection=selections[-1])
    for parent in (long, short):
        assert call(parent, 'select-profile', '--background') == selected
        assert call(parent, 'select-profile', '--offer-import') == selected
    # The successful retry adds retirement files, leaving every original file intact.
    for old, current in ((before, snapshot(long)), (registry, snapshot(store))):
        assert all(current[k][0] == v[0] and (v[2] is None or current[k] == v) for k, v in old.items())
    assert snapshot(donor) == changed
    return dict(report, originalOfferReopened=True, shortRetryReceiptBytes=sizes[-1],
                shortRetrySelectedInBothDataHomes=True, previousFilesRetainedAfterRetry=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--control', action='store_true', help='require the stranded stage from the earlier worker')
    args = parser.parse_args()
    if not __debug__ or {name for _, name in socket.if_nameindex()} != {'lo'}:
        parser.error('Use a private loopback-only namespace and keep Python assertions enabled.')
    worker = args.worker.resolve(strict=True)
    with worker.open('rb') as binary:
        digest = hashlib.file_digest(binary, 'sha256').hexdigest()
    with tempfile.TemporaryDirectory(dir='/tmp') as tmp:
        result = trial(Path(tmp), worker, args.control)
    print(json.dumps(dict(result, workerSha256=digest), indent=2))
