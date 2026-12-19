"""Run the packaged worker on the scratch NTFS volume and report guest results on stdout."""
from contextlib import redirect_stdout
import ctypes
import hashlib
import io
import json
import os
from pathlib import Path
import runpy
import sys
import tempfile


UPLOAD_ALL = ('filtered', 'eligible', 'history')
INVENTORY_TIMEOUT = 900


def upload_all(disc, worker, case, directory, previous):
    script = disc / 'large_upload_inventory.py'
    output = directory / 'result.json'
    sys.argv = [str(script), str(worker), '--case', case, '--temp-root', str(directory),
                '--output', str(output), '--timeout-seconds', str(INVENTORY_TIMEOUT)]
    if previous:
        sys.argv.append('--previous')
    runpy.run_path(str(script), run_name='__main__')
    if list(directory.iterdir()) != [output]:
        raise ValueError('The uploadAll trial left a profile or source on the NTFS test volume.')
    return json.loads(output.read_bytes())


def main():
    disc = Path(__file__).resolve().parent
    work = Path(os.environ['TEMP']).resolve(strict=True)
    assert os.name == 'nt' and work == Path(r'C:\ifw-core-work')
    os.chdir(work)
    fs = ctypes.create_unicode_buffer(64)
    label = ctypes.create_unicode_buffer(256)
    serial = ctypes.c_uint32()
    if not ctypes.windll.kernel32.GetVolumeInformationW(work.anchor, label, len(label), ctypes.byref(serial),
                                                       None, None, fs, len(fs)):
        raise ctypes.WinError()
    assert fs.value == 'NTFS' and label.value == 'IFWCore'
    print('IFW-CORE VOLUME ' + json.dumps(dict(fileSystem=fs.value, label=label.value,
                                               serial=serial.value, nt=list(sys.getwindowsversion()))), flush=True)
    job = json.loads((disc / 'job.json').read_bytes())
    for name, expected in job['files'].items():
        assert Path(name).parent in (Path('.'), Path('legacy'))
        with (disc / name).open('rb') as source:
            assert hashlib.file_digest(source, 'sha256').hexdigest() == expected, name
    worker = disc / 'immich-folder-watch-worker.exe'
    assert (disc / 'REVISION.txt').read_text().strip() == job['revision']
    sys.path.insert(0, str(disc))  # Embedded Python uses isolated imports.
    for case in job['cases']:
        with tempfile.TemporaryDirectory(dir=work, prefix='case-') as tmp:
            out = Path(tmp) / 'result.json'
            print('IFW-CORE CASE ' + case, flush=True)
            if case in UPLOAD_ALL:
                result = upload_all(disc, worker, case, Path(tmp), job['previous'])
                assert result['case'] == case and result['previous'] is job['previous']
                assert result['sourceRevision'] == job['revision'] and result['workerSha256'] == job['files'][worker.name]
            elif case == 'encoded-inventory':
                script = disc / 'encoded_inventory.py'
                sys.argv = [str(script), str(worker), '--output', str(out)]
                if job['previous']:
                    sys.argv.append('--old')
                runpy.run_path(str(script), run_name='__main__')
                result = json.loads(out.read_bytes())
                assert result['package']['workerSha256'] == job['files'][worker.name]
                assert result['old'] == job['previous']
                result.update(case=case, sourceRevision=job['revision'])
            elif case in ('watch', 'stop', 'connection-history', 'connection-stop', 'connection-deadline', 'large-album-directories', 'realtime-history'):
                if case == 'large-album-directories':
                    source = Path(tmp) / 'albums'
                    source.mkdir()
                    script = disc / 'large_album_directories.py'
                    sys.argv = [str(script), str(worker), '--temp-root', str(source), '--output', str(out)]
                elif case.startswith('connection-'):
                    script = disc / (case.replace('-', '_') + '.py')
                    sys.argv = [str(script), str(worker), '--output', str(out)]
                elif case == 'realtime-history':
                    script = disc / 'realtime_history_worker.py'
                    sys.argv = [str(script), str(worker), '--output', str(out)]
                else:
                    script = disc / 'large_upload_new.py'
                    sys.argv = [str(script), str(worker), '--case', case, '--temp-root', tmp, '--output', str(out),
                                '--timeout-seconds', '900']
                if job['previous']:
                    sys.argv.append('--previous')
                runpy.run_path(str(script), run_name='__main__')
                result = json.loads(out.read_bytes())
                if case == 'large-album-directories':
                    assert not any(source.iterdir()), 'The NTFS fixture left a synthetic profile or media behind.'
                    result['tempRemoved'] = True
                if case.startswith('connection-') or case == 'large-album-directories':
                    result['case'] = case
                assert result['case'] == case
                if case != 'connection-deadline':
                    assert result['previous'] == job['previous']
                assert result['sourceRevision'] == job['revision'] and result['workerSha256'] == job['files'][worker.name]
            else:
                script = disc / {'final-inventory':'upload_new_final_inventory.py',
                                 'connection-status':'connection_status.py'}.get(case, 'upload_new_stop.py')
                sys.argv = [str(script), str(worker)]
                if case in ('reorder', 'legacy-scope'):
                    sys.argv += ['--reorder-from' if case == 'reorder' else '--legacy-scope-from',
                                 str(disc / 'legacy' / worker.name)]
                output = io.StringIO()
                with redirect_stdout(output):
                    runpy.run_path(str(script), run_name='__main__')
                result = dict(case=case, sourceRevision=job['revision'], workerSha256=job['files'][worker.name],
                              checks=json.loads(output.getvalue()))
            print('IFW-CORE RESULT ' + json.dumps(result, separators=(',', ':')), flush=True)


if __name__ == '__main__':
    main()
