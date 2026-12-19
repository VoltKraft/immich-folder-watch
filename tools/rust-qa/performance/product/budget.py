"""Use the RW-02 Linux limits only on covered, paired product measurements."""
from collections import Counter
import math
from pathlib import Path
import sys
import paint

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from linux import budgets, summarize

SECONDS = 15
TRIALS = 3
SCAN_LAUNCHES = 2
DIRECTORIES = 100
PER_DIRECTORY = 1_000
INTERVAL = .025
METRICS = ['startup_ms', 'scan_close_p95_ms', 'scan_show_p95_ms',
           *(f'{mode}_{field}' for mode in ('shown', 'hidden')
             for field in ('cpu_percent_one_core', 'median_rss_mib', 'damage_rectangles_per_second',
                           'render_passes_per_second'))]


def scan_window(reads, events, started):
    counts = Counter(index for _, index in reads.events)
    if reads.overflow or len(counts) != DIRECTORIES or reads.count != DIRECTORIES:
        raise ValueError('Incomplete directory enumeration or lost directory events')
    first, last = reads.events[0][0], reads.events[-1][0]
    samples = [dict(input=action, at_ms=1000*(before-started), latency_ms=1000*(after-before),
                    finished_during_directory_reads=after <= last)
               for before, after, action in events if first <= before <= last]
    return dict(input_samples=samples, firstReadMs=1000*(first-started), lastReadMs=1000*(last-started),
                directoryCount=len(counts), minimumReadsPerDirectory=min(counts.values()),
                reads=[(round((t-started)*1000, 3), d) for t, d in reads.events])


def paired_scan(windows):
    """Pool only measurements inside each independently witnessed inventory."""
    if len(windows) != SCAN_LAUNCHES:
        raise ValueError('Missing paired scan launch')
    return dict(launches=windows,
                directoryCount=min(w['directoryCount'] for w in windows),
                minimumReadsPerDirectory=min(w['minimumReadsPerDirectory'] for w in windows),
                input_samples=[dict(event, launch=index) for index, window in enumerate(windows, 1)
                               for event in window['input_samples']])


def summary(rows):
    if len(rows) != TRIALS:
        raise ValueError('Require three trials with both visibility states')
    for row in rows:
        if 'paint' in row:
            paint.validate(row['paint'], SECONDS)
        idle = row['idle']
        if (idle['show_control_damage_rectangles'] <= 0 or
                any(idle[k]['seconds'] < SECONDS for k in ('shown', 'hidden'))):
            raise ValueError('Incomplete interval or missing XDamage positive control')
    result = summarize(rows)
    for action in ('close', 'show'):
        for row in rows:
            scan = row['scan']
            if (scan['directoryCount'] != DIRECTORIES or scan['minimumReadsPerDirectory'] < 2 or
                    any(not any(event['input'] == action for event in w['input_samples'])
                        for w in scan.get('launches', [])) or
                    sum(s['input'] == action for s in scan['input_samples']) < 5):
                result.pop('scan_'+action+'_p95_ms', None)
    if any(not math.isfinite(value) or value < 0 for value in result.values()):
        raise ValueError('Invalid measurement')
    return result


def freeze(rows, digest):
    baseline = summary(rows)
    return dict(baseline=baseline, maximums=budgets(baseline, SECONDS), rawSha256=digest)


def compare(fixed, rows):
    actual = summary(rows)
    decisions = {}
    for key in METRICS:
        limit = fixed['maximums'].get(key)
        value = actual.get(key)
        passed = None if limit is None or value is None else value <= limit
        decisions[key] = dict(limit=limit, observed=value, passed=passed)
    missing = [k for k, v in decisions.items() if v['passed'] is None]
    exceeded = [k for k, v in decisions.items() if v['passed'] is False]
    status = 'over-budget' if exceeded else 'partial' if missing else 'within-limits'
    return dict(status=status, comparison=decisions, missing=missing, overBudget=exceeded)
