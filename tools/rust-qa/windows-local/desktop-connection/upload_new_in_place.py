"""Stage, run and verify the MSI/portable uploadNew comparison in an offline Windows guest."""
import argparse
from collections import Counter
import ctypes
import hashlib
import json
import os
from pathlib import Path
import platform
import runpy
import shutil
import subprocess
import sys
import tempfile
import traceback


HERE = Path(__file__).resolve().parent
WORKER = 'immich-folder-watch-worker.exe'
MODE = 'upload-new-in-place'
KIT_FILES = ('shipping-worker.json', 'msi-worker.zip', 'runtime.zip', 'queue-observer.json', 'QueueReference.dll')
MSI_INVENTORY = 'e76b89282d1d2eb9ff0fb9bc9aca08925d6d274961545cb4884107a8f253d1ed'
OBSERVER_INVENTORY = 'add6c1dcc13413eef9b146d4a0a4941788a3740b8131ab9c9786173bd9a8869d'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def stage(job, qa, kit, preflight, package, receipt, files):
    expected = json.loads(preflight.read_bytes())
    if expected['inputsOnly'] is not True or expected['portable'] != dict(
            revision=receipt['revision'], zipSha256=receipt['packageSha256'], workerSha256=receipt['entries'][WORKER]):
        raise ValueError('The NTFS input receipt belongs to a different portable package.')
    if digest(kit/'shipping-worker.json') != MSI_INVENTORY or digest(kit/'queue-observer.json') != OBSERVER_INVENTORY:
        raise ValueError('Expected the verified MSI file inventory and queue-observer build receipt.')
    destination = job/'kit'
    destination.mkdir()
    scripts = ('shipping-handover/windows/upload_new_ntfs.py', 'shipping-handover/windows/upload_order.py',
               'shipping-handover/windows/remote_time.py', 'windows_editor.py', 'windows_guest.py',
               'upload_queue_order.py', 'upload_new_replacement.py', 'overlapping_uploads.py', 'dotnet/OverlapReference.cs')
    for source in [*(qa/name for name in scripts), *(kit/name for name in KIT_FILES)]:
        target = destination/source.name
        shutil.copyfile(source, target)
        files['kit/' + target.name] = digest(target)
    target = destination/'candidate.zip'
    shutil.copyfile(package, target)
    files['kit/candidate.zip'] = digest(target)
    checked = subprocess.check_output([sys.executable, '-IB', destination/'upload_new_ntfs.py', target,
                                       '--shipping', destination, '--observer', destination, '--check-inputs'])
    if json.loads(checked) != expected:
        raise ValueError('The staged MSI assemblies, observer, runtime or portable worker differ from the input receipt.')
    return expected


def verify(inputs, report, qa):
    expected = inputs['ntfsInputs']
    if (report['portable'] != expected['portable'] or report['msiInputs'] != expected['msiInputs']
            or report['inputsOnly'] is not False):
        raise ValueError('The native result does not refer to the verified MSI and ZIP inputs.')
    fixture = runpy.run_path(str(qa/'shipping-handover/windows/upload_new_ntfs.py'))
    originals = fixture['ORIGINALS']
    hashes = {n: hashlib.sha256(body).hexdigest() for n, body in originals.items()}
    for side in ('shipping', 'rust'):
        case = report[side]
        if 'error' in case:
            raise ValueError(f"{side}: {case['error']}")
        ids = case['baselineIdentities']
        if (set(ids) != set(fixture['BEFORE']) or len({i['file'] for i in ids.values()}) != len(ids)
                or any(not i['file'] or i['size'] != len(originals[n]) or i['mtimeNs'] != fixture['STAMP']
                       for n, i in ids.items()) or case['originalSha256'] != hashes):
            raise ValueError(f'{side} did not retain the expected NTFS originals.')
        admitted = case['admitted']
        rows = case['committedBeforeRestart']
        final = case['finalRows']
        restart = 'after-restart.jpg'
        if (admitted != sorted(set(admitted)) or not {'arrival.jpg', 'after-events.jpg'} <= set(admitted)
                or not set(admitted) <= hashes.keys() - {'untouched.jpg', restart}
                or case['editedOriginalAdmitted'] != ('edited.jpg' in admitted)
                or Counter(case['uploaded']) != Counter([*admitted, restart]) or case['repeatedUploads'] != 0
                or Counter(r[1] for r in rows) != Counter(admitted)
                or Counter(r[1] for r in final) != Counter(case['uploaded'])
                or any(r[2] != 'id-' + r[1] or r[3] != len(originals[r[1]]) for r in final)
                or [r for r in final if r[1] != restart] != rows
                or len(case['beforeClock']) != 1 or len(case['finalClock']) != 1):
            raise ValueError(f'{side} returned unexpected uploads or SQLite history across restart.')
    if report['sameAdmissions'] is not True or report['shipping']['admitted'] != report['rust']['admitted']:
        raise ValueError('The MSI and portable workers admitted different files. Both native observations were saved.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('editor', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    work = Path(r'C:\ifw-ui')
    if (os.name != 'nt' or platform.machine().upper() != 'AMD64' or ctypes.windll.shell32.IsUserAnAdmin()
            or os.environ.get('COMPUTERNAME', '').upper() != 'IFW-DESKTOP-QA' or os.environ.get('USERNAME', '').lower() != 'ifw-ui'
            or args.editor != work/'app/immich-folder-watch.exe' or args.output.parent != work):
        parser.error('Expected the disposable Windows x64 standard-user desktop.')
    job = json.loads((HERE/'manifest.json').read_bytes())
    pair = {n: digest(args.editor.parent/n) for n in (args.editor.name, WORKER)}
    if job['mode'] != MODE or pair != job['packageExecutables']:
        raise ValueError('Different worker or job on the standard desktop.')
    kit = HERE/'kit'
    fixture = runpy.run_path(str(kit/'upload_new_ntfs.py'))
    with tempfile.TemporaryDirectory(dir=work, prefix='upload-new-') as name:
        area = Path(name)
        fixture['require_local_ntfs'](area)
        worker, portable = fixture['portable'](kit/'candidate.zip', area)
        with fixture['shipping_command'](kit, kit, area) as (command, msi):
            if dict(portable=portable, msiInputs=msi, inputsOnly=True) != job['ntfsInputs']:
                raise ValueError('The executable inputs on the guest differ from the checked host inputs.')
            result = dict(sourceRevision=job['sourceRevision'], sha256=pair, standardUser=True,
                          architecture=platform.machine(), portable=portable, msiInputs=msi, inputsOnly=False)
            for side, observer in (('shipping', command), ('rust', None)):
                try:
                    result[side] = fixture['case'](worker, area/side, observer)
                except Exception:
                    result[side] = dict(error=traceback.format_exc()[-3000:])
            result['sameAdmissions'] = (all('admitted' in result[side] for side in ('shipping', 'rust'))
                                        and result['shipping']['admitted'] == result['rust']['admitted'])
    args.output.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
