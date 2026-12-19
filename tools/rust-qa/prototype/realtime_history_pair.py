"""Compare portable workers from a verified Windows update in its standard user session."""
import argparse
import json
from pathlib import Path
import platform
import re
import sys

# The isolated Windows embedded interpreter does not add the test DVD to sys.path.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from realtime_history_worker import CASES, CONTROLS, expected, observe


WORKER = 'immich-folder-watch-worker.exe'


def verify(inputs, report):
    previous = inputs['portableUpdate']
    identities = [('previous', previous['controlRevision'], previous['controlExecutables'][WORKER]),
                  ('current', inputs['revision'], inputs['files']['app/' + WORKER])]
    assert identities[0][1] in CONTROLS and identities[1][1] not in CONTROLS
    assert identities[0][2] != identities[1][2]
    assert report['system'] == 'Windows' and report['machine'].lower() in ('amd64', 'x86_64')
    for name, revision, sha256 in identities:
        item = report[name]
        old = name == 'previous'
        assert item['case'] == 'realtime-history' and item['previous'] is old and item['tempRemoved'] is True
        assert item['sourceRevision'] == revision and item['workerSha256'] == sha256
        assert [(row['level'], row['scenario']) for row in item['cases']] == CASES
        for row in item['cases']:
            level, scenario = row['level'], row['scenario']
            target = [list(line) for line in expected(old, level, scenario)]
            assert row['reopenedActivity'] == target and row['stopCode'] == 0
            refused = scenario == 'rejected'
            assert row['peer'] == dict(modernRouteRefused=1, engineOpened=1, namespaceJoins=1, polls=1 if refused else 3,
                                       **({'rejectedSessionClosed': 1} if refused else {'localStopReceived': 1}))
            assert set(row['checkedLogs']) == {'profile', 'fileTarget'}
            for files in row['checkedLogs'].values():
                assert not target or files
                assert all(re.fullmatch(r'[0-9a-f]{64}', digest) for digest in files.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('previous', type=Path)
    parser.add_argument('current', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    assert sys.platform == 'win32' and sys.maxsize > 2**32
    report = dict(system=platform.system(), machine=platform.machine(), ntBuild=sys.getwindowsversion().build,
                  previous=observe(args.previous, True), current=observe(args.current, False))
    args.output.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
