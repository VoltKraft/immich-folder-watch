"""Exercise the installed WPF handover and interrupted NTFS recoveries in the same standard session."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys


def run_rollback_replay(disc, work, manifest):
    worker = 'immich-folder-watch-worker.exe'
    previous = work/'rollback-control'
    candidate = work/'app'
    control = manifest['rollbackControl']
    for binary, ident, revision in ((previous/worker, control['workerSha256'], control['revision']),
                                    (candidate/worker, manifest['packageExecutables'][worker], manifest['sourceRevision'])):
        with binary.open('rb') as stream:
            assert hashlib.file_digest(stream, 'sha256').hexdigest() == ident
        assert binary.with_name('REVISION.txt').read_text(encoding='ascii').strip() == revision
    for name, checksum in control['files'].items():
        with (previous/'family'/name).open('rb') as stream:
            assert hashlib.file_digest(stream, 'sha256').hexdigest() == checksum
    script = disc/'tools/rust-qa/prototype/rollback_recovery.py'
    run = subprocess.run([sys.executable, '-X', 'utf8', '-IB', str(script), str(candidate/worker),
                          str(previous/'family'), '--previous', str(previous/worker)],
                         cwd=work, stdout=subprocess.PIPE, timeout=180, check=True)
    return dict(control=control, candidateWorkerSha256=manifest['packageExecutables'][worker],
                report=json.loads(run.stdout))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('editor', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    disc = Path(__file__).parent
    work = Path(r'C:\ifw-ui')
    if os.name!='nt' or args.editor!=work/'app/immich-folder-watch.exe' or args.output.parent!=work:
        parser.error('Expected the private test desktop and a result in its standard-account directory.')
    manifest = json.loads((disc/'manifest.json').read_bytes())
    if manifest['mode']!='guided-handover' or not manifest['membershipControl']['nonce']:
        parser.error('Expected the paired handover job with a pinned previous worker.')
    guided = work/'guided-completed.json'
    if not guided.exists():
        runpy.run_path(str(disc/'tools/rust-qa/prototype/shipping-handover/windows/fresh_guided.py'),
                       run_name='__main__')
        args.output.replace(guided)
    gui=json.loads(guided.read_bytes())
    assert gui['sourceRevision']==manifest['sourceRevision'] and gui['packageSha256']==manifest['packageSha256']
    assert gui['standardUser'] and gui['sha256']==manifest['packageExecutables']
    shutil.copyfile(guided,args.output)
    comparison = disc/'membership_interruption.py'
    saved = work/'membership-completed.json'
    if not saved.exists():
        temporary = work/'membership-in-progress.json'
        subprocess.run([sys.executable,'-X','utf8','-IB',str(comparison),str(args.editor),
                        '--output',str(temporary)],cwd=work,check=True,timeout=420)
        temporary.replace(saved)
    # A corrected GUI observer may resume in the same standard account. Bind
    # the earlier private test result to this job and both packaged executables.
    result = json.loads(saved.read_bytes())
    runpy.run_path(str(comparison))['verify'](
        dict(trial=manifest['mode'],revision=manifest['sourceRevision'], packageSha256=manifest['packageSha256'],
             membershipControl=manifest['membershipControl']), result)
    assert result['sha256']==manifest['packageExecutables']
    paired = args.output.with_suffix('.membership.json')
    if 'rollbackControl' in manifest:
        result['rollbackReplay'] = run_rollback_replay(disc, work, manifest)
        paired.write_text(json.dumps(result, separators=(',', ':'))+'\n', encoding='utf-8')
    else:
        shutil.copyfile(saved,paired)


if __name__=='__main__':
    main()
