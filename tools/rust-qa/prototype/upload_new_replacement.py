"""Replace an unmapped uploadNew baseline file without changing its size or write time."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import overlapping_uploads as shared
from upload_queue_order import state, wait, worker_session


STAMP = 1_720_000_000_000_000_000
TARGET = 'original.jpg'
CONTROL = 'new.jpg'
UNCHANGED = 'untouched.jpg'


def settled(lines, count, shipping):
    if shipping:
        return next((line for line in lines if 'Persistent reconciliation for uploadNew queued 0 changed file(s)' in line), None)
    return next((r for r in lines if r['unchanged'] == count and not (r['pending'] or r['failed'])), None)


def run(worker, root, *, previous=False, oracle=None):
    root.mkdir()
    media, profile = root / 'Pictures', root / 'profile'
    media.mkdir()
    target = media / TARGET
    target.write_bytes(b'AAAA')
    os.utime(target, ns=(STAMP, STAMP))
    before = target.stat()
    (media / UNCHANGED).write_bytes(b'untouched')
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
    env.update(HOME=str(root), XDG_CONFIG_HOME=str(root / 'config'), XDG_DATA_HOME=str(root / 'data'),
               XDG_STATE_HOME=str(root / 'state'), NO_PROXY='127.0.0.1')
    shipping = oracle is not None
    database = root / 'shipping.db' if shipping else profile / 'active/sync-state.db'
    command = ([*oracle, profile / 'active/config.yaml', database, '--observe-queue']
               if shipping else [worker, '--profile', profile, 'watch'])
    with shared.serving(desktop_checks=True) as peer:
        peer.originals = {TARGET: b'BBBB', CONTROL: b'CCCC'}
        draft = dict(shared.call(worker, profile, 'describe'), serverUrl=f'http://127.0.0.1:{peer.server_port}/api',
                     allowInsecureHttp=True, apiKey=shared.KEY, maxBatchSize=1, batchIntervalSeconds=2,
                     sources=[dict(path=str(media), mode='uploadNew', includeSubdirectories=False, extensions=['.jpg'])])
        shared.call(worker, profile, 'save', draft)
        expected = [CONTROL] if previous else [TARGET, CONTROL]
        with worker_session(command, root, env, shipping) as observe:
            baseline = wait(lambda lines: settled(lines, 2, shipping), observe, 'initial baseline', timeout=30)
            if not shipping:
                assert (baseline['nativeWatchSources'], baseline['periodicOnlySources']) == (1, 0), baseline
            assert not state(database)[0] and not peer.posts and not peer.unexpected
            staged = root / 'replacement.tmp'
            staged.write_bytes(peer.originals[TARGET])
            os.utime(staged, ns=(STAMP, STAMP))
            staged.replace(target)
            after = target.stat()
            assert not os.path.samestat(before, after) and before.st_dev == after.st_dev
            assert (after.st_mtime_ns, after.st_size) == (before.st_mtime_ns, before.st_size) == (STAMP, 4)
            (media / CONTROL).write_bytes(peer.originals[CONTROL])
            wait(lambda _: len(state(database)[0]) == len(expected), observe, 'committed receipts', timeout=30)
            if previous:
                # Require another complete inventory after the control has already been committed.
                offset = len(observe())
                wait(lambda lines: settled(lines[offset:], 3, False), observe, 'subsequent scan', timeout=30)
        committed = state(database)
        assert {(r[1], r[2]) for r in committed[0]} == {(n, 'id-' + n) for n in expected}
        assert Counter(peer.posts) == Counter(expected) and not peer.unexpected, (peer.posts, peer.unexpected)
        with worker_session(command, root, env, shipping) as observe:
            wait(lambda lines: settled(lines, 3, shipping), observe, 'restart baseline', timeout=30)
            if not shipping:
                # The existing Rust mapping convention compares size and mtime.
                # A mapped control makes this independent of the unmapped baseline.
                offset = len(observe())
                mapped = media / CONTROL
                stamp = mapped.stat().st_mtime_ns
                staged.write_bytes(b'DDDD')
                os.utime(staged, ns=(stamp, stamp))
                staged.replace(mapped)
                assert mapped.stat().st_mtime_ns == stamp and mapped.read_bytes() == b'DDDD'
                wait(lambda lines: settled(lines[offset:], 3, False), observe, 'mapped control rechecked', timeout=30)
        assert state(database) == committed
        assert Counter(peer.posts) == Counter(expected) and not peer.unexpected, (peer.posts, peer.unexpected)
        assert (media / UNCHANGED).read_bytes() == b'untouched' and target.read_bytes() == peer.originals[TARGET]
        return dict(initialBaseline=baseline, originalFileId=before.st_ino, replacementFileId=after.st_ino,
                    unchangedBytes=after.st_size, unchangedMtimeNs=after.st_mtime_ns, uploaded=list(peer.posts),
                    committedRows=committed[0], accountClock=committed[1], repeatRequestsAfterRestart=0,
                    mappedReplacementRetainedHistory=True if not shipping else None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--previous-worker', type=Path, help='optional older binary expected to miss the replacement')
    parser.add_argument('--sdk', type=Path, help='optional .NET SDK for the signed Linux oracle')
    parser.add_argument('--signed-package', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if bool(args.sdk) != bool(args.signed_package):
        parser.error('--sdk and --signed-package must be supplied together')
    worker = args.worker.resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix='ifw-upload-new-replacement-') as area:
        root = Path(area)
        result = dict(workerSha256=shared.digest(worker), current=run(worker, root / 'current'))
        if args.previous_worker:
            previous = args.previous_worker.resolve(strict=True)
            result.update(previousWorkerSha256=shared.digest(previous), previous=run(previous, root / 'previous', previous=True))
        if args.sdk:
            oracle, release = shared.compile_oracle(args.sdk.resolve(), args.signed_package.resolve(), root / 'package')
            result.update(signedAssemblies=release, shipping=run(worker, root / 'shipping', oracle=oracle))
    content = json.dumps(result, indent=2) + '\n'
    if args.output:
        args.output.write_text(content, encoding='utf-8')
    else:
        print(content, end='')


if __name__ == '__main__':
    main()
