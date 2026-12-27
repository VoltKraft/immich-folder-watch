"""Observe a fresh grouped mirror in the signed Linux .NET 3.0.4 worker."""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import time

from duplicate_album_titles import photo, running_peer, settings
from overlapping_uploads import compile_oracle


def stored_paths(database):
    if not database.exists():
        return {}
    with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)) as db:
        if not db.execute("SELECT 1 FROM sqlite_schema WHERE name='sync_entries'").fetchone():
            return {}
        return dict(db.execute('SELECT relative_path, asset_id FROM sync_entries'))


def observe(worker, sdk, package, home, peer, donor=None):
    """Run the shipping mirror or seed a retained Flatpak profile with the two separator spellings."""
    mirror, profile = home / 'mirror', home / 'rust-settings'
    mirror.mkdir()
    peer.albums = {'direct': '.IFW-internal-private', 'nested': 'Inbox/.ifw-internal-work',
                   'nested-backslash': r'Inbox\.ifw-internal-photos', 'literal': r'Family\2026',
                   'underscore': 'Family_2026', 'slash': 'Trips/2026'}
    peer.assets = {key: photo(key, 'photo.jpg', key) for key in peer.albums}
    peer.assets['root'] = photo(None, 'root.jpg', 'root')
    expected = {r'Family\2026/photo.jpg': 'literal', 'Family_2026/photo.jpg': 'underscore',
                'Trips_2026/photo.jpg': 'slash', 'root.jpg': 'root'}
    if donor is not None:
        # Isolate the two distinct spellings for the profile handover trial.
        peer.albums = {key: peer.albums[key] for key in ('literal', 'underscore')}
        peer.assets = {key: peer.assets[key] for key in peer.albums}
        expected = {path: key for path, key in expected.items() if key in peer.albums}
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
    env.update(HOME=str(home), XDG_CONFIG_HOME=str(home / 'config'), XDG_DATA_HOME=str(home / 'data'),
               XDG_STATE_HOME=str(home / 'state'), NO_PROXY='127.0.0.1')
    argv = [worker, '--profile', profile]
    draft = json.loads(subprocess.check_output([*argv, 'describe'], env=env))
    subprocess.run([*argv, 'save'], env=env, input=json.dumps(settings(draft, mirror, peer)),
                   text=True, capture_output=True, check=True, timeout=30)
    command, assemblies = compile_oracle(sdk, package, home / 'shipping')
    config = profile / 'active/config.yaml'
    database = home / 'shipping.db'
    if donor is not None:
        donor.mkdir(parents=True, mode=0o700)
        config = donor / 'config.yaml'
        config.write_bytes((profile / 'active/config.yaml').read_bytes())
        database = donor / 'sync-state.db'
    with subprocess.Popen([*command, config, database], env=env, text=True,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as child:
        try:
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline:
                if child.poll() is not None:
                    raise RuntimeError('The signed worker exited before committing the healthy originals')
                if stored_paths(database) == expected:
                    break
                time.sleep(.05)
            else:
                raise AssertionError((stored_paths(database), peer.events, peer.mutations))
            child.communicate('stop\n', timeout=15)
            assert child.returncode == 0
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()
    assert stored_paths(database) == expected
    files = {path.relative_to(mirror).as_posix() for path in mirror.rglob('*.jpg')}
    assert files == set(expected)
    for path, key in expected.items():
        assert (mirror / path).read_bytes() == peer.assets[key]['bytes']
    assert sorted(peer.originals) == sorted(expected.values()) and not peer.mutations
    return dict(signedAssemblies=assemblies, titles=peer.albums, paths=expected,
                originalRequests=list(peer.originals), mutations=list(peer.mutations))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path, help='packaged worker used to save the private YAML')
    parser.add_argument('--sdk', required=True, type=Path)
    parser.add_argument('--signed-package', required=True, type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as work, running_peer() as server:
        print(json.dumps(observe(args.worker.resolve(strict=True), args.sdk.resolve(strict=True),
                                 args.signed_package.resolve(strict=True), Path(work), server), indent=2))
