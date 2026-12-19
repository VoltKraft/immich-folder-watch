"""Measure upload dispatch in the packaged NTFS worker, native editor and installed MSI desktop."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
import shutil
import sys
import tempfile
import threading
from types import SimpleNamespace


def compare(trial, editor, worker, work, control, saved):
    here = Path(__file__).resolve().parent
    sys.path[:0] = [str(here), str(here.parents[1])]
    import upload_batch_interval as batch
    from upload_order import observed_start

    former = work / 'batch-control' / worker.name
    assert trial['digest'](former) == control['workerSha256']
    assert trial['digest'](trial['APP']) == trial['WPF_HASH']
    assert trial['SOURCE'] == Path(r'C:\Users\ifw-ui\AppData\Local\Immich Folder Watch')

    def test(kind):
        sessions = []
        with tempfile.TemporaryDirectory(dir=work, prefix='batch-') as name:
            area = Path(name)
            image = former if kind == 'previous' else worker
            if kind == 'editor':
                start = observed_start(area, sessions, gui=editor)
                data = batch.run(image, area/'test', start=start)
            elif kind == 'wpf':
                data = shipping(batch, trial, area, image, sessions)
            else:
                data = batch.run(image, area/'test', previous=kind == 'previous')
            return dict(observed=data, sessions=sessions,
                        executableSha256=trial['digest']({'editor':editor, 'wpf':trial['APP']}.get(kind, image)))

    return {kind:saved('upload-batch-'+kind, lambda: test(kind)) for kind in ('previous','worker','editor','wpf')}


def shipping(batch, trial, area, worker, sessions):
    live = trial['SOURCE']
    logs = area / 'logs'
    logs.mkdir()

    @contextmanager
    def start(profile, database, env):
        assert database == live/'sync-state.db'
        if not sessions:
            draft = batch.shared.call(worker, profile, 'describe')
            draft['logging'] = dict(draft['logging'], target='file', logDirectory=str(logs), level='Information')
            batch.shared.call(worker, profile, 'save', draft)
            shutil.copyfile(profile/'active/config.yaml', live/'config.yaml')
        offsets = {p:p.stat().st_size for p in logs.glob('immich-folder-watch-*.log')}
        done = threading.Event()
        with ThreadPoolExecutor(1) as pool:
            result = pool.submit(trial['wpf_visit'], SimpleNamespace(uploads=[]), [], done.is_set, fresh=True)
            def observe():
                if result.done():
                    raise RuntimeError(f'Installed desktop stopped during the batch: {result.result()}')
                return [line for p in sorted(logs.glob('immich-folder-watch-*.log'))
                        for line in p.read_bytes()[offsets.get(p, 0):].decode('utf-8-sig', 'replace').splitlines()]
            try:
                yield observe
            finally:
                done.set()
                sessions.append(result.result(timeout=100))

    # Only the reinstalled WPF application reads this standard account's fixed location.
    # Preserve the closed, already verified handover profile for the rest of the guest run.
    previous = area/'handover'
    live.rename(previous)
    try:
        live.mkdir()
        return batch.run(worker, area/'test', start=start, shipping_database=live/'sync-state.db')
    finally:
        if live.exists():
            live.rename(area/'tested')
        previous.rename(live)


def verify(inputs, proof):
    digests = dict(previous=inputs['batchControl']['workerSha256'],
                   worker=inputs['files']['app/immich-folder-watch-worker.exe'],
                   editor=inputs['files']['app/immich-folder-watch.exe'],
                   wpf='b8354424bd6c6eba133bb7939ce0de42afbe234bcbb77853b30c25dd645f8675')
    assert set(digests) == set(proof)
    for kind, expected in digests.items():
        run = proof[kind]
        observed = run['observed']
        assert run['executableSha256'] == expected
        group = {'batch-one.jpg', 'batch-two.jpg', 'batch-three.jpg'}
        expected_rows = {'first-photo.jpg', *group, 'next-partial.jpg'}
        rows = observed['restartRows']
        assert len(rows) == 5 and {(row[1], row[2]) for row in rows} == {(n, 'id-'+n) for n in expected_rows}
        assert observed['accountClock']
        uploads = [entry['name'] for entry in observed['uploads']]
        assert uploads[0] == 'first-photo.jpg' and set(uploads[1:4]) == group
        assert uploads[4:] == (['next-partial.jpg'] if kind == 'wpf' else ['next-partial.jpg', 'manual-scan.jpg'])
        assert observed['fullAfterFirst'] < 15
        if kind == 'previous':
            assert observed['firstFromArrival'] < 8 and observed['nextPartialFromFull'] < 8
        else:
            assert observed['firstFromLaunch'] >= 15.5 and observed['nextPartialFromFull'] >= 15.5
        if kind == 'wpf':
            assert observed['realtimePolls'] > 0
            assert observed['manualScanSeconds'] is None and len({s['pid'] for s in run['sessions']}) == 2
        else:
            assert 0 <= observed['manualScanSeconds'] < 8
        if kind == 'editor':
            assert len({s['watcherPid'] for s in run['sessions']}) == len({s['editorPid'] for s in run['sessions']}) == 2
            assert all(s['hwnd'] and s['samples'] for s in run['sessions'])
            for stage in ('firstQueue', 'nextQueue'):
                assert observed[stage]['pending'] == 1 and observed[stage]['visibleSummary']
