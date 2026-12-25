"""Reopen two literal tilde source names and a neighboring Linux folder against private Immich."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import tempfile

from first_profile_start import call, digest, state
from gnome_named_mirror import observe_transfers
from immich_server import PERMISSIONS, create_api_keys, disposable_server, png


def run(worker, root, api):
    profile = root / 'profile'
    database = profile / 'active/sync-state.db'
    folders = [root / name for name in ('Camera originals~edited', 'TEST~7', 'Other camera')]
    _, (key,) = create_api_keys(api, PERMISSIONS)
    auth = {'x-api-key': key}
    photos = {}
    for folder in folders:
        folder.mkdir()
        photo = folder / 'photo.png'
        photo.write_bytes(png())
        photos[photo] = photo.read_bytes()

    def configure(url, selected):
        draft = call(worker, profile, root, 'describe')
        draft.update(serverUrl=url, allowInsecureHttp=True, apiKey=key, batchIntervalSeconds=1,
                     sources=[dict(path=str(folder), mode='uploadAll', extensions=['.png']) for folder in selected])
        call(worker, profile, root, 'save', draft=draft)

    def mappings():
        with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)) as db:
            return db.execute('SELECT rowid,source_path,source_key,relative_path,asset_id FROM sync_entries ORDER BY rowid').fetchall()

    with observe_transfers(api) as (url, transfers, _):
        configure(url, folders)
        assert call(worker, profile, root, 'scan')['uploaded'] == 3
        initial = mappings()
        assert {row[1] for row in initial} == {str(folder) for folder in folders}
        assert all(row[1] == row[2] for row in initial)
        clock = state(database)[1]
        assert call(worker, profile, root, 'scan')['uploaded'] == 0
        assert mappings() == initial and state(database)[1] == clock
        configure(url, folders[2:])
        old = folders[0].rename(root / 'retired camera')
        more = folders[2] / 'next.png'
        more.write_bytes(png())
        photos[more] = more.read_bytes()
        assert call(worker, profile, root, 'scan')['uploaded'] == 1
        assert mappings()[:3] == initial
        old.rename(folders[0])
        configure(url, folders)
        final = mappings()
        final_clock = state(database)[1]
        assert len(final) == 4 and len({row[4] for row in final}) == 4
        assert call(worker, profile, root, 'scan')['uploaded'] == 0
        assert mappings() == final and state(database)[1] == final_clock
        assert len(transfers) == 4 and all(t['method'] == 'POST' and t['result'] == 'created' for t in transfers)
        for _, source, _, name, asset in final:
            assert api.call('GET', f'/assets/{asset}/original', headers=auth, raw=True) == photos[Path(source) / name]
    return dict(workerSha256=digest(worker), immich=api.call('GET', '/server/version', headers=auth),
                mappings=final, firstAccountClock=clock, finalAccountClock=final_clock, uploadsByStart=[3, 0, 1, 0])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as home, disposable_server(low_memory=True) as (_, server):
        report = run(args.worker.resolve(strict=True), Path(home), server)
    args.output.parent.mkdir(exist_ok=True, parents=True)
    args.output.write_text(json.dumps(report, indent=2) + '\n')
