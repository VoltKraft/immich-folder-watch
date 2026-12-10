"""Use the extracted portable worker to replace an uploadNew baseline file on NTFS."""
import argparse
from collections import Counter
import ctypes
import hashlib
import json
import os
from pathlib import Path
import platform
import runpy
import tempfile


HERE = Path(__file__).resolve().parent
WORKER = 'immich-folder-watch-worker.exe'


def verify(report, expected_worker):
    trial = report['current']
    if report['workerSha256'] != expected_worker or report['fileSystem'] != 'NTFS' or report['architecture'] != 'AMD64':
        raise ValueError('The worker, volume or Windows architecture differs from the native test.')
    names = ('original.jpg', 'new.jpg')
    if not (trial['originalFileId'] > 0 and trial['replacementFileId'] > 0 and trial['originalFileId'] != trial['replacementFileId']
            and trial['unchangedBytes'] == 4 and trial['unchangedMtimeNs'] == 1_720_000_000_000_000_000
            and Counter(trial['uploaded']) == Counter(names)
            and len(trial['committedRows']) == 2 and {(r[1], r[2]) for r in trial['committedRows']} == {(n, 'id-' + n) for n in names}
            and trial['initialBaseline']['nativeWatchSources'] == 1 and trial['initialBaseline']['periodicOnlySources'] == 0
            and len(trial['accountClock']) == 1 and trial['repeatRequestsAfterRestart'] == 0
            and trial['mappedReplacementRetainedHistory'] is True):
        raise ValueError('The NTFS identity, uploaded originals or saved restart history differs.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    work = Path(r'C:\ifw-ui')
    if (os.name != 'nt' or platform.machine().upper() != 'AMD64' or ctypes.windll.shell32.IsUserAnAdmin()
            or os.environ['COMPUTERNAME'].upper() != 'IFW-DESKTOP-QA' or os.environ['USERNAME'].lower() != 'ifw-ui'
            or args.output.parent != work):
        parser.error('Run in the disposable Windows x64 standard-user desktop.')
    worker = work / 'Portable Rust Service' / WORKER
    expected = json.loads((HERE / 'manifest.json').read_bytes())['packageExecutables'][WORKER]
    with worker.open('rb') as binary:
        digest = hashlib.file_digest(binary, 'sha256').hexdigest()
    if digest != expected:
        raise ValueError('The extracted worker differs from the supplied portable package.')
    fixture = runpy.run_path(str(HERE / 'upload_new_replacement.py'))
    with tempfile.TemporaryDirectory(dir=work, prefix='upload-new-') as name:
        root = Path(name)
        fs = ctypes.create_unicode_buffer(64)
        if not ctypes.windll.kernel32.GetVolumeInformationW(root.anchor, None, 0, None, None, None, fs, len(fs)):
            raise ctypes.WinError()
        if fs.value != 'NTFS':
            raise ValueError('The disposable test directory must be on NTFS.')
        report = dict(workerSha256=digest, architecture=platform.machine().upper(), fileSystem=fs.value,
                      current=fixture['run'](worker, root / 'current'))
    verify(report, expected)
    args.output.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
