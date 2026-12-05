"""Run the guided desktop and two ordinary worker trials in the same disposable NTFS session."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('editor', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    disc = Path(__file__).parent
    work = Path(r'C:\ifw-ui')
    if (os.name != 'nt' or os.environ.get('USERNAME', '').lower() != 'ifw-ui'
            or args.editor.parent != work/'app' or args.output.parent != work):
        parser.error('Expected the ordinary packaged editor in its disposable standard-account session.')
    manifest = json.loads((disc/'manifest.json').read_bytes())
    inventory = 'syncInventoryControl' in manifest
    assert manifest['mode'] == 'guided-repeat' and inventory != ('albumControl' in manifest)
    control = manifest['syncInventoryControl' if inventory else 'albumControl']
    dirname = 'sync-inventory-control' if inventory else 'album-control'
    qa = disc/'tools/rust-qa/prototype'
    verified_gui = work/'guided-completed.json'
    fresh = not verified_gui.exists()
    if fresh:
        runpy.run_path(str(qa/'shipping-handover/windows/fresh_guided.py'), run_name='__main__')
    gui = json.loads((args.output if fresh else verified_gui).read_bytes())
    assert gui['sourceRevision'] == manifest['sourceRevision'] and gui['packageSha256'] == manifest['packageSha256']
    assert gui['standardUser'] and gui['repeat']['rows']['reopened'] == gui['repeat']['rows']['latest']
    first_clock = gui['rows']['seed']['sync_account_status'][0]['last_successful_sync_utc']
    assert gui['rust']['imported']['clock'].endswith(first_clock), (gui['rust']['imported']['clock'], first_clock)
    if fresh:
        # Observer retries resume after the full guided switch.
        args.output.replace(verified_gui)
    shutil.copyfile(verified_gui, args.output)

    tests = {}
    with tempfile.TemporaryDirectory(dir=work, prefix=dirname + '-') as name:
        private = Path(name)
        for kind in ('previous', 'current'):
            old = kind == 'previous'
            worker = (work/dirname if old else args.editor.parent) / 'immich-folder-watch-worker.exe'
            revision = worker.with_name('REVISION.txt').read_text(encoding='ascii').strip()
            with worker.open('rb') as exe:
                sha = hashlib.file_digest(exe, 'sha256').hexdigest()
            assert revision == (control['revision'] if old else manifest['sourceRevision'])
            assert sha == (control['workerSha256'] if old else manifest['packageExecutables'][worker.name])
            fixture = private/kind
            fixture.mkdir()
            receipt = private/(kind+'.json')
            script = 'large_sync_inventory.py' if inventory else 'large_album_directories.py'
            command = [sys.executable, '-X', 'utf8', '-IB', str(qa/script), str(worker),
                       '--temp-root', str(fixture), '--output', str(receipt)]
            if old:
                command.append('--previous')
            subprocess.run(command, cwd=private, check=True, timeout=1200 if inventory else 300)
            tests[kind] = json.loads(receipt.read_bytes())
            assert tests[kind]['sourceRevision'] == revision and tests[kind]['workerSha256'] == sha
            assert tests[kind]['previous'] is old and not any(fixture.iterdir())
            tests[kind]['tempRemoved'] = True
    assert not private.exists()
    if inventory:
        results = dict(nonce=control['nonce'], guidedSha256=hashlib.sha256(verified_gui.read_bytes()).hexdigest(),
                       runs=tests)
        args.output.with_suffix('.inventory.json').write_text(json.dumps(results), encoding='utf-8')
    else:
        args.output.with_suffix('.albums.json').write_text(json.dumps(tests), encoding='utf-8')


if __name__ == '__main__':
    main()
