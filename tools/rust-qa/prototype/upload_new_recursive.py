"""Compare recursive Linux uploadNew events on the packaged Rust and signed .NET workers."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import upload_new_in_place as fixture
from upload_queue_order import state, wait, worker_session


def native_capture(command, directory):
    argv = b'\0'.join(os.fsencode(arg) for arg in command) + b'\0'
    for pid in Path('/proc/thread-self/children').read_text().split():
        try:
            if (Path('/proc')/pid/'cmdline').read_bytes() == argv:
                return dict(pid=int(pid), directoryWatch=fixture.boundaries.registration(pid, directory))
        except FileNotFoundError:
            continue


def trial(root, *, shipping, previous, count):
    root.mkdir()
    media = root/'Pictures'
    media.mkdir()
    for i in range(count):
        (media / f'child-{i:04}').mkdir()
    leaf = media / f'child-{count-1:04}'
    for name, body in fixture.BEFORE.items():
        file = leaf/name
        file.write_bytes(body)
        file.chmod(0o644)
        os.utime(file, ns=(fixture.STAMP, fixture.STAMP))
    outside_link = root/'outside-link.jpg'
    inside_link = leaf/'external-unlink.jpg'
    os.link(inside_link, outside_link)
    before = {name: fixture.identity(leaf/name) for name in fixture.BEFORE}
    ctime_before = inside_link.stat().st_ctime_ns
    worker = Path('/inputs/worker')
    profile = root/'profile'
    env = dict(os.environ, HOME=str(root), XDG_CONFIG_HOME=str(root/'config'), XDG_DATA_HOME=str(root/'data'),
               XDG_STATE_HOME=str(root/'state'), NO_PROXY='127.0.0.1')
    database = root/'shipping.db' if shipping else profile/'active/sync-state.db'
    oracle = Path('/inputs/oracle')
    command = ([Path('/inputs/sdk/dotnet'), 'exec', '--runtimeconfig', oracle/'immich-folder-watch.runtimeconfig.json',
                '--depsfile', oracle/'immich-folder-watch.deps.json', oracle/'OverlapReference.dll',
                profile/'active/config.yaml', database, '--observe-queue']
               if shipping else [worker, '--profile', profile, 'watch'])

    def path(name):
        return (leaf/name).relative_to(media).as_posix()

    def commit(name):
        return any(row[1] == path(name) for row in state(database)[0])

    def ready(observe, files):
        base = wait(lambda lines: fixture.settled(lines, files, shipping), observe, 'settled baseline', 30)
        def captured(_):
            observed = native_capture(command, leaf)
            if (shipping or not previous) and (not observed or not observed['directoryWatch']):
                return None
            return observed
        observation = wait(captured, observe, 'worker and target directory subscription', 15)
        if not shipping:
            observation.update(nativeSources=base['nativeWatchSources'], periodicOnlySources=base['periodicOnlySources'],
                               warnings=base['nativeWatchWarnings'])
            assert observation['nativeSources'] == int(not previous)
            assert observation['periodicOnlySources'] == int(previous)
            assert bool(observation['directoryWatch']) == (not previous)
        return observation

    with fixture.shared.serving(desktop_checks=True) as peer:
        peer.originals = fixture.ORIGINALS
        draft = dict(fixture.shared.call(worker, profile, 'describe'), serverUrl=f'http://127.0.0.1:{peer.server_port}/api',
                    allowInsecureHttp=True, apiKey=fixture.shared.KEY, maxBatchSize=1, batchIntervalSeconds=1,
                    sources=[dict(path=str(media), mode='uploadNew', includeSubdirectories=True, extensions=['.jpg'])])
        fixture.shared.call(worker, profile, 'save', draft)
        with worker_session(command, root, env, shipping) as observe:
            watched = ready(observe, len(before))
            assert not state(database)[0] and not peer.posts
            fixture.make_changes(watched['pid'], leaf, outside_link=outside_link)
            after = {name: fixture.identity(leaf/name) for name in fixture.BEFORE}
            assert after == before and not outside_link.exists() and inside_link.stat().st_nlink == 1
            assert inside_link.stat().st_ctime_ns > ctime_before
            wanted = {'arrival.jpg'}
            if shipping or not previous:
                wanted.update(('edited.jpg','chmod.jpg','utime.jpg'))
            wait(lambda _: all(commit(n) for n in wanted), observe, 'committed arrivals and named edits', 35)
            # A second arrival provides an independent completed scan/batch after
            # the event sequence, including on the previous scan-only worker.
            (leaf/'after-events.jpg').write_bytes(peer.originals['after-events.jpg'])
            wanted.add('after-events.jpg')
            wait(lambda _: commit('after-events.jpg'), observe, 'later arrival', 35)
        saved = state(database)
        assert Counter(peer.posts) == Counter(wanted) and not peer.unexpected, (peer.posts, saved)
        assert {(r[1], r[2]) for r in saved[0]} == {(path(n), 'id-'+n) for n in wanted}
        with worker_session(command, root, env, shipping) as observe:
            restarted = ready(observe, len(before)+2)
            assert state(database) == saved
            (leaf/'after-restart.jpg').write_bytes(peer.originals['after-restart.jpg'])
            wait(lambda _: commit('after-restart.jpg'), observe, 'post-restart arrival', 35)
        final = state(database)
        wanted.add('after-restart.jpg')
        assert Counter(peer.posts) == Counter(wanted) and not peer.unexpected
        assert {(r[1], r[2]) for r in final[0]} == {(path(n), 'id-'+n) for n in wanted}
        assert [r for r in final[0] if r[1] != path('after-restart.jpg')] == saved[0]
        return dict(containerUid=os.getuid(), childDirectories=count, mediaDirectory=leaf.name, nativeBefore=watched, nativeAfter=restarted,
                    identitiesBefore=before, identitiesAfter=after, allThreadsStoppedDuringChanges=True,
                    outsideLinkCount=[2, 1], outsideLinkCtimeNs=[ctime_before, inside_link.stat().st_ctime_ns],
                    unchangedNames=sorted(set(fixture.BEFORE)-{'edited.jpg','chmod.jpg','utime.jpg'}),
                    uploaded=peer.posts,
                    uploadedSha256={n: fixture.shared.digest(leaf/n) for n in sorted(wanted)},
                    beforeRestart=dict(rows=saved[0], accountClock=saved[1]),
                    afterRestart=dict(rows=final[0], accountClock=final[1]), repeatedUploads=0)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path, nargs='?')
    parser.add_argument('--sdk', type=Path)
    parser.add_argument('--signed-package', type=Path)
    parser.add_argument('--previous', action='store_true', help='expect the original scan-only Rust worker to miss byte and attribute events')
    parser.add_argument('--only', choices=('shipping','rust'), help='run one side of the comparison independently')
    parser.add_argument('--directories', type=int, metavar='N', default=256)
    parser.add_argument('--inside', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if args.directories < 1:
        parser.error('--directories must be positive')
    if args.inside:
        result = {name: trial(Path('/tmp')/name, shipping=name=='shipping', previous=args.previous, count=args.directories)
                  for name in ((args.only,) if args.only else ('shipping','rust'))}
    else:
        if not all((args.worker, args.sdk, args.signed_package)):
            parser.error('Supply the packaged worker, --sdk and --signed-package.')
        flags = ['--directories',str(args.directories)] + (['--only',args.only] if args.only else [])
        result = fixture.compare(args, observer=Path(__file__).name, extra_args=flags)
    text = json.dumps(result, indent=2) + '\n'
    if args.output:
        args.output.write_text(text)
    else:
        print(text,end='')
