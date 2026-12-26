"""Reconcile an encrypted Server Core shutdown offline. No guest slot or disk is opened."""
import argparse
import json
from pathlib import Path
import re

from cleanup import CORE_RECEIPTS
from install import GIB, ISO_SHA, PYTHON_SHA, digest, encrypted


def require(condition, message):
    if not condition:
        raise ValueError(message)


def resources(path):
    rows = [json.loads(line) for line in path.read_bytes().splitlines()]
    require(rows, 'Missing Core resource samples.')
    fields = ('seconds', 'allocatedDiskBytes', 'fileLength', 'freeDiskBytes',
              'availableHostBytes', 'freeTmpfsBytes')
    last = -1
    for row in rows:
        require(all(type(row.get(k)) is int for k in fields) and last < row['seconds']
                and row['availableHostBytes'] >= 4.25*GIB and row['freeTmpfsBytes'] >= 3*GIB
                and 0 < row['allocatedDiskBytes'] <= 9.5*GIB and 0 < row['fileLength'] <= 11*GIB
                and row['freeDiskBytes'] >= 8*GIB, 'Unexpected encrypted Core resource sample.')
        last = row['seconds']
    return dict(samples=len(rows), lastSecond=last,
                minAvailableHostBytes=min(r['availableHostBytes'] for r in rows),
                minFreeTmpfsBytes=min(r['freeTmpfsBytes'] for r in rows),
                minFreeDiskBytes=min(r['freeDiskBytes'] for r in rows),
                maxAllocatedDiskBytes=max(r['allocatedDiskBytes'] for r in rows),
                maxFileLength=max(r['fileLength'] for r in rows))


def completed_jobs(path, exits):
    """Check the LocalService session and all transitions. Case results have separate readers."""
    data = path.read_bytes()
    ready = b'IFW-CORE READY S-1-5-19 10.0.26100.0\n'
    require(data.count(b'IFW-CORE READY') == 1 and ready in data and data.endswith(b'\n')
            and b'IFW-CORE ERROR' not in data, 'Unexpected or interrupted Core worker session.')
    prefix, _, log = data.partition(ready)
    require(b'IFW-CORE START' not in prefix and b'IFW-CORE EXIT' not in prefix,
            'Core job before worker startup.')
    active, jobs = None, []
    for line in log.splitlines():
        if line.startswith(b'IFW-CORE START'):
            match = re.fullmatch(rb'IFW-CORE START ([a-f0-9]{64})', line)
            require(active is None and match, 'Unexpected Core job start.')
            active = match[1].decode('ascii')
            require(active not in jobs, 'Repeated Core job.')
        elif line.startswith(b'IFW-CORE EXIT'):
            require(active and line == f'IFW-CORE EXIT {active} 0'.encode('ascii'),
                    'Unmatched or unsuccessful Core job exit.')
            jobs.append(active)
            active = None
    require(jobs and active is None and exits == [f'IFW-CORE EXIT {job} 0' for job in jobs],
            'Missing or inconsistent Core job receipts.')
    return jobs


def verify(evidence):
    for name in (*CORE_RECEIPTS, 'cleanup.json'):
        path = evidence/name
        require(path.is_file() and not path.is_symlink(), 'Missing or linked Core receipt: ' + name)

    def read(name):
        return json.loads((evidence/name).read_bytes())

    cleanup = read('cleanup.json')
    hashes = {name: digest(evidence/name) for name in CORE_RECEIPTS}
    require(cleanup['evidenceSha256'] == hashes, 'Changed Core evidence.')
    installation = read('installation.json')
    expected = dict(format='ifw-ephemeral-core-v1', provenance='created-before-installation',
                    storage='encrypted-local', machine='q35,accel=kvm', ramMiB=2048, vcpus=2,
                    virtualDiskBytes=42*GIB, network='none', isoSha256=ISO_SHA, pythonSha256=PYTHON_SHA)
    require(cleanup['installation'] == installation and all(installation[k] == value for k, value in expected.items()),
            'Unexpected Core installation.')
    closed = encrypted()['verify_receipt'](read('encrypted-core.json'))
    require(closed['installationSha256'] == hashes['installation.json']
            and closed['completed'] is closed['removed'] is closed['keyDestroyed'] is True
            and closed['imageCheck'] == cleanup['imageCheck'] and closed['imageCheck']['code'] == 0
            and closed['imageCheck']['output'].startswith('No errors'),
            'Incomplete encrypted Core disposal or image verification.')
    require(cleanup['guestSlotAvailable'] is cleanup['temporaryTreeRemoved'] is True
            and cleanup['allocatedBytesReleased'] > 0 and cleanup['missingObservations'] == []
            and cleanup['malformedQmpLine'] is False, 'Incomplete Core cleanup.')
    events = [json.loads(line) for line in (evidence/'qmp.jsonl').read_bytes().splitlines()]
    shutdown = [e['data'] for e in events if e['event'] == 'SHUTDOWN']
    require(shutdown == cleanup['qmpShutdown'] == [dict(guest=True, reason='guest-shutdown')]
            and read('shutdown-request.json')['windowsReceived'] is True and cleanup['blockErrors'] == []
            and not any('ERROR' in e['event'] or e['event'] == 'GUEST_PANICKED' for e in events),
            'Unexpected Core shutdown or disk failure.')
    jobs = completed_jobs(evidence/'serial.log', cleanup['guestJobExits'])
    trays = [e['data'] for e in events if e['event'] == 'DEVICE_TRAY_MOVED']
    require(trays == [{'device': 'tests', 'id': 'test-disc', 'tray-open': opened}
                      for _ in jobs for opened in (True, False)], 'Unexpected Core job disc changes.')
    return dict(storage=installation['storage'], cleanupSha256=digest(evidence/'cleanup.json'),
                evidenceSha256=hashes, resources=resources(evidence/'resources.jsonl'), jobs=jobs)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('evidence', type=Path)
    print(json.dumps(verify(parser.parse_args().evidence), sort_keys=True))
