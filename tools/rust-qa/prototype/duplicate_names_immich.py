"""Download two real same-name originals in both transfer orders from a disposable Immich."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import time

import duplicate_names as d
import immich_server
from large_album_unassign_immich import inventory


def trial(worker, area, api, refusal):
    token, (key,) = immich_server.create_api_keys(api, immich_server.PERMISSIONS)
    headers = {'x-api-key':key}
    version = api.call('GET','/server/version',headers=headers)
    assert (version['major'],version['minor'],version['patch']) == (3,4,2)
    title = 'Shared camera filenames'
    album = api.call('POST','/albums',{'albumName':title},headers)['id']
    env = {k:v for k,v in os.environ.items() if not k.lower().endswith('_proxy')}
    same, different = 'IMG_0001.png', 'IMG_0002.png'
    def run(profile, command, draft=None):
        completed = subprocess.run([worker,'--profile',profile,command], input=json.dumps(draft) if draft else None,
                                   capture_output=True,encoding='utf-8',timeout=90,env=env)
        assert token not in completed.stdout + completed.stderr and key not in completed.stdout + completed.stderr
        result = json.loads(completed.stdout)
        assert completed.returncode == int(bool(result.get('failed'))), (command,completed.returncode,completed.stderr)
        return result
    def setup(profile, media, mode, order='oldestFirst'):
        run(profile,'save',dict(run(profile,'describe'),serverUrl=api.url,apiKey=key,allowInsecureHttp=True,
                                transferOrder=order,maxBatchSize=10,maxAttempts=1,batchIntervalSeconds=1,
                                sources=[dict(path=str(media),mode=mode,albumName=title,extensions=['.png'])]))
    photos = {}
    for index,name in enumerate((same,same,different)):
        root, profile = area/f'camera-{index}', area/f'sender-{index}'
        root.mkdir()
        image = immich_server.png()
        (root/name).write_bytes(image)
        os.utime(root/name,(1577836800+index*86400,1577836800+index*86400))
        setup(profile,root,'uploadAll')
        assert run(profile,'scan')['uploaded'] == 1
        row = d.state(profile)[0][name]
        photos[row[1]] = (name,image)
        # Distinguish filesystems where the upload adapter uses actual birth time.
        if index == 0:
            time.sleep(1.1)
    assert len(photos) == 3 and len({d.digest(content) for _,content in photos.values()}) == 3
    query = api.call('POST','/search/metadata',{'albumIds':[album], 'size':100,'page':1},headers)['assets']
    assert not query['nextPage'] and {r['id'] for r in query['items']} == photos.keys()
    stamps = {r['id']:r['fileCreatedAt'] or r['fileModifiedAt'] for r in query['items'] if r['originalFileName'] == same}
    assert len(stamps) == len(set(stamps.values())) == 2, stamps
    control, = (i for i,(name,_) in photos.items() if name == different)
    results = {}
    for order, winner in [('oldestFirst',min(stamps,key=stamps.get)), ('newestFirst',max(stamps,key=stamps.get))]:
        profile,media = area/(order+'-profile'), area/order
        media.mkdir()
        setup(profile,media,'sync',order)
        first = run(profile,'scan')
        before, clock = d.state(profile)
        expected = {different:control} if refusal else {different:control,same:winner}
        assert {k:v[1] for k,v in before.items()} == expected and clock
        assert first['downloaded'] == len(expected) and first['failed'] == (2 if refusal else 0)
        assert {p.name for p in media.iterdir() if p.is_file()} == set(expected)
        ids = {n:(media/n).stat().st_ino for n in expected}
        assert all((media/n).read_bytes() == photos[i][1] for n,i in expected.items())
        restart = run(profile,'scan')
        assert not (restart['uploaded'] or restart['downloaded'] or restart['pending']) and restart['failed'] == first['failed']
        assert d.state(profile) == (before,clock) and all((media/n).stat().st_ino == ids[n] for n in expected)
        assert all((media/n).read_bytes() == photos[i][1] for n,i in expected.items())
        results[order] = dict(mapped=before,clock=clock,originalFileIds=ids,
                              restart={k:restart[k] for k in ('uploaded','downloaded','unchanged','pending','failed')})
    assert inventory(api,headers,album) == inventory(api,headers) == photos.keys()
    for asset,(_,content) in photos.items():
        assert not api.call('GET','/assets/'+asset,headers=headers)['isTrashed']
        assert api.call('GET','/assets/'+asset+'/original',headers=headers,raw=True) == content
    return dict(server=version,image=immich_server.SERVER,workerSha256=d.digest(worker.read_bytes()),album=album,
                originalTimes=stamps,serverOriginals={i:{'filename':n,'sha256':d.digest(b)} for i,(n,b) in photos.items()},orders=results)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--expect-refusal', action='store_true')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    with immich_server.disposable_server() as (root, peer):
        report = trial(args.worker.resolve(strict=True),root,peer,args.expect_refusal)
    args.output.parent.mkdir(exist_ok=True,parents=True)
    args.output.write_text(json.dumps(report,indent=2)+'\n')
