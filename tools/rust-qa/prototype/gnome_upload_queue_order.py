"""Observe live queue counts in the GNOME Overview with the same loopback trial as the worker."""
from contextlib import contextmanager
import json
import os
import re
import subprocess

import upload_queue_order as fixture


def verify(exe, work, output, scenario, launch, click, nodes, worker_pid, wait, stale_node, control):
    worker = exe.with_name('immich-folder-watch-worker')
    sessions = []
    cases = {}

    @contextmanager
    def start(profile, database, env):
        app = launch(profile, f'queue-editor-{len(sessions)}.log')
        watcher = wait(worker_pid, 'the private GNOME editor watcher')
        readings = []
        if scenario == 'batch-interval' and sessions:
            click('Settings')
            control('Upload batch interval (seconds)')
            control('Files per batch')
            click('Overview')

        def observe():
            try:
                labels = [node.get_name() for node in nodes() if node.get_role_name() == 'label']
            except stale_node:
                return readings
            current = {}
            if 'Last scan' in labels:
                # The activity history also contains summaries of older scans.
                scan = labels.index('Last scan')
                summary = labels[scan + 1] if scan + 1 < len(labels) else ''
                if re.match(r'^\d+ uploaded', summary):
                    current['visibleSummary'] = summary
                    current.update({k: int(v) for v, k in
                                    re.findall(r'(\d+) (uploaded|downloaded|unchanged|pending|failed)', summary)})
                labels = labels[:scan]
            for label in labels:
                if match := re.fullmatch(r'\((\d+) of (\d+)\)', label):
                    current['operation'] = dict(direction='upload', processed=int(match[1]), total=int(match[2]))
                    current['visibleCounter'] = label
            if current and (not readings or current != readings[-1]):
                readings.append(current)
            return readings

        try:
            yield observe
        finally:
            assert worker_pid() == watcher
            click('Quit')
            assert app.wait(timeout=15) == 0
            sessions.append(dict(editorPid=app.pid, watcherPid=watcher, overview=readings))

    if scenario == 'batch-interval':
        import upload_batch_interval
        cases[scenario] = upload_batch_interval.run(worker, work / 'batch', start=start)
        expected = 2
    else:
        for order in fixture.ORDERS:
            area = work / order
            area.mkdir()
            cases[order] = fixture.trial(worker, area, order, previous=scenario == 'previous', start=start)
        expected = 4
    assert len({s['editorPid'] for s in sessions}) == len({s['watcherPid'] for s in sessions}) == expected
    evidence = dict(revision=exe.with_name('REVISION.txt').read_text().strip(),
                    executableSha256={p.name: fixture.shared.digest(p) for p in (exe, worker)},
                    gnome=subprocess.check_output(['gnome-shell', '--version'], text=True).strip(),
                    session=os.environ['XDG_SESSION_TYPE'], trials=cases, sessions=sessions)
    (output / 'result.json').write_text(json.dumps(evidence, indent=2) + '\n')
