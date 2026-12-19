"""Observe the released .NET worker when SQLite refuses a new, server-accepted upload mapping."""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile

from accepted_clock import state
from overlapping_uploads import KEY, call, compile_oracle, run_shipping, serving


def trial(worker, sdk, package, root):
    profile, folder, db = root / 'settings', root / 'Pictures', root / 'shipping.db'
    folder.mkdir()
    seed, new = 'root.jpg', 'both.jpg'
    cmd, assemblies = compile_oracle(sdk, package, root / 'reference')
    config = profile / 'active/config.yaml'
    with serving() as peer:
        settings = call(worker, profile, 'describe')
        call(worker, profile, 'save', dict(settings, apiKey=KEY, allowInsecureHttp=True,
             serverUrl=f'http://127.0.0.1:{peer.server_port}/api', batchIntervalSeconds=1, maxAttempts=1,
             sources=[dict(path=str(folder), mode='uploadAll', albumName='Parent', extensions=['.jpg'])]))
        def expected(*names):
            return sorted(('pictures', n, 'Parent', 'id-' + n) for n in names)
        (folder / seed).write_bytes(peer.originals[seed])
        run_shipping(cmd, config, db, root, expected(seed), peer, False)
        before = state(db)
        assert len(before['sync_account_status']) == 1 and len(before['sync_entries']) == 1
        with closing(sqlite3.connect(db)) as connection:
            connection.execute("CREATE TRIGGER qa_refuse_new_photo BEFORE INSERT ON sync_entries "
                               "WHEN NEW.relative_path='both.jpg' BEGIN SELECT RAISE(FAIL,'private QA mapping refusal'); END")
        (folder / new).write_bytes(peer.originals[new])
        identity = (folder / new).stat()
        env = dict(os.environ, HOME=str(root), XDG_CONFIG_HOME=str(root / 'config'), NO_PROXY='127.0.0.1')
        refusal = subprocess.run([*cmd, config, db, '--wait-for-mapping-refusal'], env=env,
                                 capture_output=True, text=True, timeout=40, check=True)
        assert 'Shipping worker observed the private QA mapping refusal' in refusal.stdout
        assert peer.posts == [seed, new] and peer.membership == {('Parent', new), ('Parent', seed)}
        refused = state(db)
        assert refused == before
        with closing(sqlite3.connect(db)) as connection:
            connection.execute('DROP TRIGGER qa_refuse_new_photo')
        run_shipping(cmd, config, db, root, expected(seed, new), peer, False)
        recovered = state(db)
        assert before['sync_entries'][0] == recovered['sync_entries'][0] and len(recovered['sync_entries']) == 2
        assert recovered['sync_account_status'][0]['last_successful_sync_utc'] > before['sync_account_status'][0]['last_successful_sync_utc']
        run_shipping(cmd, config, db, root, expected(seed, new), peer, False)
        assert peer.posts == [seed, new, new] and not peer.unexpected
        assert state(db) == recovered and identity.st_ino == (folder / new).stat().st_ino
        assert all((folder / n).read_bytes() == peer.originals[n] for n in (seed, new))
        return dict(signedAssemblies=assemblies, databaseRefusalObserved=True, previous=before, afterRefusal=refused,
                    afterRestart=recovered, uploads=peer.posts, membership=sorted(peer.membership))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path, help='packaged Rust worker used to save the private YAML')
    parser.add_argument('--sdk', required=True, type=Path)
    parser.add_argument('--signed-package', required=True, type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        print(json.dumps(trial(args.worker.resolve(strict=True), args.sdk.resolve(strict=True),
                               args.signed_package.resolve(strict=True), Path(work)), indent=2))
