"""Compare portable packages from two independently identified native Windows x64 compiler runs."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import zipfile

import windows_codegen


ROOT = Path(__file__).resolve().parents[3]
REPO = 'VoltKraft/immich-folder-watch'
WORKFLOWS = {'desktop': 'rust-windows-x64-gui-build.yaml', 'worker': 'rust-windows-x64-build.yaml'}
NOTICES = ROOT / 'artifacts/rust/combined-profile/qualified-notices-7517e3b/first/windows-x64.zip'
BINS = {'desktop': [('immich-folder-watch.exe', 'compiler.json', 'executableSha256')],
        'worker': [('immich-folder-watch-worker.exe', 'build.json', 'sha256'),
                   ('Start-Immich-Folder-Watch.exe', 'launcher-compiler.json', 'sha256')]}


def api(endpoint):
    return subprocess.check_output(['gh', 'api', f'repos/{REPO}/actions/{endpoint}'], timeout=120)


def original(role, run_id, revision, dest):
    run = json.loads(api(f'runs/{run_id}'))
    name = f'rust-prototype-{role}-windows-x64-{revision}'
    workflow = '.github/workflows/' + WORKFLOWS[role]
    if (run['head_sha'] != revision or run['head_repository']['full_name'] != REPO
            or run['head_branch'] != 'rewrite/rust' or run['path'] != workflow
            or run['event'] not in ('push', 'workflow_dispatch')):
        raise ValueError(f'Unexpected compiler workflow or source in {run_id}')
    items = json.loads(api(f'runs/{run_id}/artifacts?name={name}&per_page=100'))['artifacts']
    if len(items) != 1 or items[0]['name'] != name or items[0]['expired']:
        raise ValueError(f'Missing original compiler artifact {name} in run {run_id}')
    artifact = items[0]
    raw = api(f"artifacts/{artifact['id']}/zip")
    checksum = 'sha256:' + hashlib.sha256(raw).hexdigest()
    if len(raw) != artifact['size_in_bytes'] or checksum != artifact['digest']:
        raise ValueError(f'Original artifact differs from GitHub digest in {run_id}')
    binaries = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        for exe, receipt, field in BINS[role]:
            if archive.namelist().count(receipt) != 1 or archive.namelist().count(exe) != 1:
                raise ValueError(f'Missing or repeated {exe} or {receipt}')
            record = json.loads(archive.read(receipt))
            image = archive.read(exe)
            sha = hashlib.sha256(image).hexdigest()
            if (record['revision'], record['target'], record[field]) != (revision, windows_codegen.TARGET, sha):
                raise ValueError(f'Compiler receipt does not identify {exe}')
            pe = windows_codegen.inspect_pe(image)
            codegen = record['codegen']
            if (any(codegen[key] != value for key, value in pe.items())
                    or codegen['linkerSha256'] != windows_codegen.LLD_SHA256
                    or codegen['linkFlags'] != windows_codegen.LINK_FLAGS):
                raise ValueError(f'Unexpected PE or linker recipe for {exe}')
            binaries[exe] = sha
    (dest / f'{role}.zip').write_bytes(raw)
    return {'workflow': workflow, 'run': run_id, 'event': run['event'], 'status': run['status'],
            'conclusion': run['conclusion'], 'id': artifact['id'], 'digest': checksum, 'programs': binaries}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--desktop-runs', type=int, nargs=2, required=True)
    parser.add_argument('--worker-runs', type=int, nargs=2, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if not re.fullmatch('[a-f0-9]{40}', args.revision) or len(set(args.desktop_runs + args.worker_runs)) != 4:
        parser.error('Supply one complete Git revision and four distinct native workflow runs')
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    receipts = []
    for i, (desktop, worker) in enumerate(zip(args.desktop_runs, args.worker_runs, strict=True), 1):
        dest = root / str(i)
        dest.mkdir()
        builds = {role: original(role, run, args.revision, dest) for role, run in [('desktop', desktop), ('worker', worker)]}
        subprocess.run([sys.executable, '-B', str(Path(__file__).with_name('package.py')), 'windows-x64',
                        '--desktop', dest/'desktop.zip', '--worker', dest/'worker.zip', '--notices', NOTICES,
                        '--output', dest], cwd=ROOT, check=True)
        bundle = dest/'immich-folder-watch-windows-x64.zip'
        receipts.append({'builds': builds, 'packageSha256': windows_codegen.sha(bundle)})
    result = {'revision': args.revision, 'attempts': receipts, 'identical': receipts[0]['packageSha256'] == receipts[1]['packageSha256']}
    (root/'comparison.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    if not result['identical']:
        raise ValueError(f'The two independently compiled packages differ; see {root / "comparison.json"}')
    print(root/'comparison.json', receipts[0]['packageSha256'])


if __name__ == '__main__':
    main()
