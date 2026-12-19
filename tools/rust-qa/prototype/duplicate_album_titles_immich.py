"""Exercise two real album IDs sharing a title, an unaffected album and an unassigned original."""
import argparse
import json
import os
from pathlib import Path
import subprocess

import duplicate_album_titles as d
import immich_server
from large_album_unassign_immich import inventory


def trial(worker, area, api, old):
    token,(key,) = immich_server.create_api_keys(api,immich_server.PERMISSIONS)
    headers = {'x-api-key':key}
    version = api.call('GET','/server/version',headers=headers)
    assert (version['major'],version['minor'],version['patch']) == (3,4,2)
    seed,mirror = area/'seed',area/'mirror'
    seed.mkdir()
    mirror.mkdir()
    profile,sender = area/'receiver',area/'sender'
    env = {k:v for k,v in os.environ.items() if not k.lower().endswith('_proxy')}
    def run(root,command,draft=None):
        completed = subprocess.run([worker,'--profile',root,command], input=json.dumps(draft) if draft else None,
                                   capture_output=True,encoding='utf-8',timeout=75,env=env)
        assert key not in completed.stdout+completed.stderr and token not in completed.stdout+completed.stderr
        result = json.loads(completed.stdout)
        assert completed.returncode==int(bool(result.get('failed'))), (command, completed.returncode, result)
        return result
    def setup(root,folder,mode):
        run(root,'save',dict(run(root,'describe'),serverUrl=api.url,apiKey=key,allowInsecureHttp=True,batchIntervalSeconds=1,
                             maxAttempts=1,maxBatchSize=10,sources=[dict(path=str(folder),mode=mode,albumName='',
                                                                      includeSubdirectories=True,extensions=['.png'])]))
    def new_album(name):
        return api.call('POST','/albums',{'albumName':name},headers)['id']
    def add(album,asset):
        entry, = api.call('PUT',f'/albums/{album}/assets',{'ids':[asset]},headers)
        assert entry['success'] and entry['id']==asset
    def titles():
        return {r['id']:r['albumName'] for r in api.call('GET','/albums',headers=headers)}
    names = {d.FIRST:'first.png', d.SECOND:'second.png', d.CONTROL:'family.png', d.ROOT:'root.png'}
    originals = {k:immich_server.png() for k in names}
    assert len({d.duplicate_names.digest(b) for b in originals.values()})==4
    (seed/names[d.FIRST]).write_bytes(originals[d.FIRST])
    setup(sender,seed,'uploadAll')
    assert run(sender,'scan')['uploaded']==1
    left=new_album('Holiday')
    first_id=d.state(sender)[0][names[d.FIRST]][1]
    add(left,first_id)
    setup(profile,mirror,'sync')
    initial=run(profile,'scan')
    assert initial['downloaded']==1 and not (initial['uploaded'] or initial['pending'] or initial['failed'])
    first_path='Holiday/first.png'
    before,first_clock=d.state(profile)
    assert first_clock and set(before)=={first_path} and before[first_path][1]==first_id
    existing=(mirror/first_path).stat()
    for key_id in (d.SECOND,d.CONTROL,d.ROOT):
        (seed/names[key_id]).write_bytes(originals[key_id])
    assert run(sender,'scan')['uploaded']==3
    sender_rows,_=d.state(sender)
    ids={k:sender_rows[n][1] for k,n in names.items()}
    assert first_id==ids[d.FIRST] and len(set(ids.values()))==4
    right,family=new_album('Holiday'),new_album('Family')
    add(right,ids[d.SECOND]); add(family,ids[d.CONTROL])
    conflict_titles={left:'Holiday',right:'Holiday',family:'Family'}
    assert titles()==conflict_titles
    expected={first_path: d.FIRST}
    if not old:
        expected.update({'Family/family.png':d.CONTROL,'root.png':d.ROOT})
    phases={}
    def scan(stage, selected, new, conflict):
        report=run(profile,'scan')
        assert bool(report['failed'])==conflict and not (report['uploaded'] or report['pending']) and report['downloaded']==new, report
        saved,clock=d.state(profile)
        assert {k:r[1] for k,r in saved.items()}=={k:ids[i] for k,i in selected.items()}
        local={p.relative_to(mirror).as_posix():p.read_bytes() for p in mirror.rglob('*.png')}
        assert local=={k:originals[i] for k,i in selected.items()}
        assert saved[first_path]==before[first_path] and os.path.samestat((mirror/first_path).stat(),existing)
        phases[stage]=dict(rows=saved,accountClock=clock,report={k:report[k] for k in ('uploaded','downloaded','unchanged','pending','failed')})
        return saved,clock
    persisted=scan('collision',expected,len(expected)-1,True)
    assert scan('restartCollision',expected,0,True)==persisted and titles()==conflict_titles
    api.call('PATCH','/albums/'+right,{'albumName':'Holiday 2'},headers)
    full={first_path:d.FIRST,'Holiday 2/second.png':d.SECOND,'Family/family.png':d.CONTROL,'root.png':d.ROOT}
    resolved=scan('resolved',full,len(full)-len(expected),False)
    assert scan('restartResolved',full,0,False)==resolved
    assert all(resolved[0][p]==r for p,r in persisted[0].items())
    assert titles()=={left:'Holiday',right:'Holiday 2',family:'Family'}
    for album,key_id in ((left,d.FIRST),(right,d.SECOND),(family,d.CONTROL)):
        assert inventory(api,headers,album)=={ids[key_id]}
    assert inventory(api,headers)==set(ids.values())
    unassigned=api.call('POST','/search/metadata',{'isNotInAlbum':True,'page':1},headers)['assets']
    assert not unassigned['nextPage'] and [r['id'] for r in unassigned['items']]==[ids[d.ROOT]]
    for key_id,asset in ids.items():
        assert not api.call('GET','/assets/'+asset,headers=headers)['isTrashed']
        assert api.call('GET','/assets/'+asset+'/original',headers=headers,raw=True)==originals[key_id]
    return dict(server=version,image=immich_server.SERVER,workerSha256=d.duplicate_names.digest(worker.read_bytes()),
                albumTitlesDuringConflict=conflict_titles,albumTitlesAfterRename=titles(),assetIds=ids,initialFileId=existing.st_ino,
                originalSha256={k:d.duplicate_names.digest(b) for k,b in originals.items()},phases=phases)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker',type=Path)
    parser.add_argument('--expect-source-refusal',action='store_true')
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    with immich_server.disposable_server() as (root,peer):
        result=trial(args.worker.resolve(strict=True),root,peer,args.expect_source_refusal)
    args.output.parent.mkdir(exist_ok=True,parents=True)
    args.output.write_text(json.dumps(result,indent=2)+'\n')
