"""Check the real sign-in upload and compare both x64 workers on private NTFS profiles."""
import gzip
import hashlib
import json
from pathlib import Path
import runpy
import sys
import tempfile
from urllib.parse import urlsplit


CONTROL = '589014bd62d2fed1c67958b826e7429aeced0bf1'
WORKER = 'immich-folder-watch-worker.exe'


def compress_reply(observations, method, path, headers, status, data):
    route = urlsplit(path).path
    if not 200 <= status < 300 or (method, route) not in {
        ('GET', '/api/albums'), ('POST', '/api/search/metadata'), ('POST', '/api/assets'),
    }:
        return None, data
    offers = [name.strip().lower() for name in headers.get('Accept-Encoding', '').split(',')]
    if 'gzip' not in offers:
        return None, data
    wire = gzip.compress(data, mtime=0)
    entry = dict(method=method, path=route, plainSha256=hashlib.sha256(data).hexdigest(),
                 wireSha256=hashlib.sha256(wire).hexdigest(), bytes=len(data), wireBytes=len(wire))
    # Bind the successful local upload mapping to the asset ID in the compressed reply.
    if route == '/api/assets':
        entry['assetId'] = json.loads(data)['id']
    if route not in observations or route == '/api/assets':
        observations[route] = entry
    return 'gzip', wire


def compare_workers(spec, report):
    observer = Path(__file__).resolve()
    disc = Path(observer.anchor)
    prototype = observer.parents[2]
    control = spec['portableUpdate']
    assert control['checkEncodedInventory'] and control['controlRevision'] == CONTROL
    assert spec['sourceRevision'] == report['sourceRevision'] and spec['packageSha256'] == report['packageSha256']
    current = Path(report['sessions'][-1]['relocation']['worker'])
    binaries = {'previous': disc/'runtime-control'/WORKER, 'updated': current}
    expected = {'previous': control['controlExecutables'][WORKER], 'updated': spec['packageExecutables'][WORKER]}
    sys.path.insert(0, str(prototype))
    try:
        run = runpy.run_path(str(prototype/'encoded_inventory.py'))['main']
        results = {}
        with tempfile.TemporaryDirectory(prefix='ifw-encoding-results-') as name:
            for role, worker in binaries.items():
                with worker.open('rb') as binary:
                    actual = hashlib.file_digest(binary, 'sha256').hexdigest()
                assert actual == expected[role]
                output = Path(name)/(role+'.json')
                run([str(worker), '--output', str(output), *(['--old'] if role == 'previous' else [])])
                results[role] = json.loads(output.read_bytes())
                assert results[role]['package']['workerSha256'] == actual
        return results
    finally:
        sys.path.pop(0)


def verify(inputs, report):
    control = inputs['portableUpdate']
    assert control['checkEncodedInventory'] and control['controlRevision'] == CONTROL
    online = report['windowsLogin']['online']
    recorded = online['compressedMetadata']
    assert '/api/albums' in recorded or '/api/search/metadata' in recorded
    assert recorded['/api/assets']['assetId'] == online['after']['ids'][online['photo']['name']]
    assert all(r['bytes'] > 0 and r['wireBytes'] > 0 and r['plainSha256'] != r['wireSha256']
               for r in recorded.values())
    for role, matrix in report['encodedInventory'].items():
        old = role == 'previous'
        expected = control['controlExecutables'][WORKER] if old else inputs['files']['app/'+WORKER]
        assert matrix['old'] == old and matrix['package']['workerSha256'] == expected
        assert set(matrix['incomplete']) == ({'identity'} if old else {'identity','gzip','deflate','br'})
        assert set(matrix['rust']) == {'identity-static', *(encoding+'-'+mode
               for encoding in ('gzip','deflate','br') for mode in ('static','negotiated'))}
        for key, case in matrix['rust'].items():
            if old and key in ('gzip-static', 'deflate-static', 'br-static'):
                assert case['failure']['failed'] and not case['originals']
            else:
                assert case['originals'] == ['first','next']
                assert case['afterRestart']['files']['remote.jpg'] == case['first']['files']['remote.jpg']
        for control_case in matrix['incomplete'].values():
            cases = control_case['cases']
            assert cases['truncated']['report']['failed'] and cases['corrupt']['report']['failed']
            assert cases['truncated']['retained'] == cases['corrupt']['retained'] == control_case['before']
            assert not cases['completeEmptyInventory']['after']['files']
            assert cases['completeEmptyInventory']['after']['rows'][0][4] == 1
    assert set(report['encodedInventory']) == {'previous','updated'}
