"""Run both packaged membership workers in a disposable Windows standard account."""
import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile


WORKER = 'immich-folder-watch-worker.exe'
CASES = {'removed', 'same-bytes-replacement', 'recreated-album', 'legacy-profile',
         'incomplete-inventory', 'restored-membership', 'uploaded-local'}


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def verify(inputs, result):
    """Bind the portable fixture's complete report to both packages and this VM run."""
    control = inputs['membershipControl']
    if (result['packageSha256'] != inputs['packageSha256'] or result['control'] != control
            or not result['temporaryProfilesRemoved']):
        raise ValueError('The membership run did not use this package and its control.')
    report = result['membership']
    expected = ((report['worker'], inputs['revision'], inputs['files']['app/'+WORKER]),
                (report['previousWorker'], control['revision'], control['workerSha256']))
    for binary, revision, sha256 in expected:
        if binary['sourceRevision'] != revision or binary['workerSha256'] != sha256:
            raise ValueError('The native worker does not match the selected archive.')
    if set(report['cases']) != CASES:
        raise ValueError('The membership report is missing a required native case.')
    for trial in [report['previous'], report['previousUploaded'], *report['cases'].values()]:
        if (trial['assetId'] != report['assetId'] or trial['remoteMutations']
                or any(scan['uploaded'] or scan['downloaded'] for scan in (trial['coldScan'], trial['restartScan']))):
            raise ValueError('The offline membership check changed the remote original.')
    for old in (report['previous'], report['previousUploaded']):
        if not old['coldScan']['failed'] or old['after'] != old['before'] or old['reopened'] != old['before']:
            raise ValueError('The previous worker did not reproduce its cold-start refusal.')
    for case in ('same-bytes-replacement', 'recreated-album', 'legacy-profile', 'incomplete-inventory', 'restored-membership'):
        refused = report['cases'][case]
        if (not refused['coldScan']['failed'] or not refused['after']['local'] or refused['after']['recovery']
                or refused['after']['mappings'] != refused['before']['mappings']
                or refused['after']['survivor'] != refused['before']['survivor']):
            raise ValueError(f'The {case} control did not retain the local file and both mappings.')
    for case in ('removed', 'uploaded-local'):
        removed = report['cases'][case]
        before, after, reopened = (removed[stage] for stage in ('before', 'after', 'reopened'))
        if (not before['local'] or not before['survivor'] or after['local'] is not None
                or before['local'] != after['recovery'] or before['survivor'] != after['survivor']
                or after != reopened or removed['coldScan']['failed'] or removed['restartScan']['failed']):
            raise ValueError(f'The {case} original or surviving NTFS file changed through restart.')
    for trial in (report['previousUploaded'], report['cases']['uploaded-local']):
        if (trial['initialAlbumReadsAfterAssignment'] != 0
                or trial['initialMutations'] != [['POST', '/api/assets', report['assetId']],
                                                  ['PUT', f"/api/albums/{report['albumIds']['first']}/assets", report['assetId']]]):
            raise ValueError('The local-upload case was not stopped directly after album assignment.')
    tail = result['largeAlbum']['cold']
    if (tail['workerSha256'] != report['worker']['workerSha256'] or not tail['platform'].startswith('Windows-')
            or tail['otherOriginalsUnchanged'] != 256 or not tail['recoveryFile'] or tail['initial'][0] != 257
            or tail['after'][:3] != tail['initial'][:3] or tail['after'][3] != 1
            or not tail['initialFileId'] or tail['localFileId'] != tail['initialFileId']
            or tail['originalSha256'] != tail['localSha256'] or tail['mutations'] or not tail['remoteActive']
            or tail['remoteAlbum'] is not None or not tail['originalReads'] or set(tail['originalReads']) != {tail['asset']}
            or tail['liveErrors'] or tail['restart']):
        raise ValueError('The 257th NTFS original was not preserved across the offline membership change.')
    ui = result['desktop']
    if (ui['initial']['editorPid'] == ui['reopened']['editorPid'] or
            ui['initial']['watcherPid'] == ui['reopened']['watcherPid'] or
            any(session['quitExit'] != 0 or not session['quiet'] or
                not session['report'].endswith('0 failed') for session in (ui['initial'], ui['reopened']))
            or ui['remoteMutations'] or ui['assetId'] != report['assetId']
            or ui['memberships'] != [report['albumIds']['survivor']]
            or ui['after']['local'] is not None or ui['before']['local'] != ui['after']['recovery']
            or ui['before']['survivor'] != ui['after']['survivor']
            or ui['before']['clock'] != ui['after']['clock']
            or ui['after']['mappings']['first']['status'] != 1
            or ui['after']['mappings']['second'] != ui['before']['mappings']['second']):
        raise ValueError('The packaged Windows editor did not recover the confirmed local copy on its new launch.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('editor', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    work = Path(r'C:\ifw-ui')
    if (os.name != 'nt' or os.environ.get('USERNAME', '').lower() != 'ifw-ui'
            or args.editor != work/'app/immich-folder-watch.exe' or args.output.parent != work
            or ctypes.windll.shell32.IsUserAnAdmin()):
        parser.error('Expected the packaged editor path in the disposable standard account.')
    dvd = Path(__file__).parent
    job = json.loads((dvd/'manifest.json').read_bytes())
    sha256 = {name: digest(args.editor.parent/name) for name in (args.editor.name, WORKER)}
    control = job['membershipControl']
    old = work/'membership-control'/WORKER
    worker = args.editor.parent/WORKER
    if (job['mode'] != 'offline-membership' or sha256 != job['packageExecutables']
            or digest(old) != control['workerSha256']
            or worker.with_name('REVISION.txt').read_text(encoding='ascii').strip() != job['sourceRevision']
            or old.with_name('REVISION.txt').read_text(encoding='ascii').strip() != control['revision']):
        raise ValueError('Installed worker inputs differ from their immutable DVD manifest.')
    with tempfile.TemporaryDirectory(dir=work, prefix='membership-') as name:
        private = Path(name)
        profiles = private/'profiles'
        profiles.mkdir()
        receipt = private/'membership.json'
        qa = dvd/'tools/rust-qa/prototype'
        script = qa/'cold_album_membership.py'
        subprocess.run([sys.executable, '-X', 'utf8', '-IB', str(script), str(worker),
                        '--previous-worker', str(old), '--temp-root', str(profiles), '--output', str(receipt)],
                       cwd=private, timeout=800, check=True)
        membership = json.loads(receipt.read_bytes())
        if any(profiles.iterdir()):
            raise ValueError('The portable fixture left a test profile on NTFS.')
        large = subprocess.run([sys.executable, '-X', 'utf8', '-IB', str(qa/'large_album_unassign.py'),
                                str(worker), '--case', 'cold'], env=dict(os.environ, TEMP=str(profiles), TMP=str(profiles)),
                               cwd=private, stdout=subprocess.PIPE, timeout=600, check=True)
        large_album = json.loads(large.stdout)
        if any(profiles.iterdir()):
            raise ValueError('The 257-file trial left a test profile on NTFS.')
        observed = private/'desktop'
        observed.mkdir()
        desktop = runpy.run_path(str(dvd/'offline_membership_ui.py'))['trial'](args.editor, observed, dvd)
    result = dict(sourceRevision=job['sourceRevision'], packageSha256=job['packageSha256'], sha256=sha256,
                  standardUser=True, architecture=os.environ['PROCESSOR_ARCHITECTURE'], control=control,
                  temporaryProfilesRemoved=not private.exists(), membership=membership,
                  largeAlbum=large_album, desktop=desktop)
    verify(dict(revision=job['sourceRevision'], packageSha256=job['packageSha256'],
                membershipControl=control, files={'app/'+WORKER:sha256[WORKER]}), result)
    args.output.write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')


if __name__ == '__main__':
    main()
