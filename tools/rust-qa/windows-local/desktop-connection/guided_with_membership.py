"""Exercise NTFS recovery and its Stop checkpoint, then run the ordinary installed WPF handover."""
import argparse
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys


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
    shutil.copyfile(saved,args.output.with_suffix('.membership.json'))
    runpy.run_path(str(disc/'tools/rust-qa/prototype/shipping-handover/windows/fresh_guided.py'),
                   run_name='__main__')


if __name__=='__main__':
    main()
