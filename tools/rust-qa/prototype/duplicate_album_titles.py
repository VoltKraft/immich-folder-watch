"""Verify isolation and recovery for distinct Immich albums selecting the same local directory."""
import argparse
from contextlib import contextmanager
from email import policy
from email.parser import BytesParser
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading

sys.path.insert(0, str(Path(__file__).resolve().parent))
import download_order
import duplicate_names

LEFT, RIGHT, FAMILY = 'left', 'right', 'family'
FIRST, SECOND, CONTROL, ROOT = 'first-holiday', 'second-holiday', 'family-photo', 'root-photo'
BEFORE = {'Holiday/first.jpg': FIRST}
UNRELATED = {'Family/family.jpg': CONTROL, 'root.jpg': ROOT}
ALL = {**BEFORE, **UNRELATED, 'Holiday 2/second.jpg': SECOND}
CASES = ('empty', 'existing', 'local-guard', 'case-only', 'named-conflict', 'named-family', 'uploads')


class Peer(download_order.OrderedPeer):
    def reject_mutation(self):
        self.body()
        self.server.mutations.append([self.command, self.path])
        self.reply(409, {})

    def do_POST(self):
        if self.path == '/api/assets' and self.server.allowed_uploads:
            data = self.body()
            message = BytesParser(policy=policy.default).parsebytes(
                b'Content-Type: '+self.headers['Content-Type'].encode()+b'\r\n\r\n'+data)
            parts = {p.get_param('name',header='content-disposition'):p for p in message.iter_parts()}
            name, content = parts['assetData'].get_filename(), parts['assetData'].get_payload(decode=True)
            self.server.mutations.append(['POST',name,duplicate_names.digest(content)])
            permitted = self.server.allowed_uploads.get(name)
            if self.headers.get('x-api-key') != download_order.KEY or not permitted or content != permitted[0]:
                return self.reply(409,{})
            asset = 'uploaded-' + name
            self.server.assets[asset] = dict(album=None, name=name, bytes=content, trashed=False,
                created=parts['fileCreatedAt'].get_content().strip(), modified=parts['fileModifiedAt'].get_content().strip())
            return self.reply(201,{'id':asset,'status':'created'})
        if self.path != '/api/search/metadata':
            return self.reject_mutation()
        return super().do_POST()

    def do_PUT(self):
        if not self.server.allowed_uploads:
            return self.reject_mutation()
        body = json.loads(self.body())
        self.server.mutations.append(['PUT',self.path,body])
        ids = body.get('ids',[])
        for asset in ids:
            row = self.server.assets.get(asset,{})
            permitted = self.server.allowed_uploads.get(row.get('name'))
            if self.headers.get('x-api-key') != download_order.KEY or not permitted or self.path != f'/api/albums/{permitted[1]}/assets':
                return self.reply(409,{})
            row['album'] = permitted[1]
        self.reply(200,[dict(id=a,success=True) for a in ids])

    do_PATCH = do_DELETE = reject_mutation


def photo(folder, name, key):
    return dict(download_order.asset(folder or 'unassigned', name, 2024), album=folder,
                bytes=('private original ' + key).encode())


def initialize(peer):
    peer.albums = {LEFT:'Holiday'}
    peer.assets = {FIRST:photo(LEFT,'first.jpg',FIRST)}
    peer.events, peer.originals, peer.details, peer.mutations = [], [], [], []
    peer.album_reads, peer.unavailable, peer.after_listing = 0, set(), None
    peer.allowed_uploads = {}


def introduce_conflict(peer, other_title='Holiday'):
    peer.assets = {**peer.assets, SECOND:photo(RIGHT,'second.jpg',SECOND), CONTROL:photo(FAMILY,'family.jpg',CONTROL),
                   ROOT:photo(None,'root.jpg',ROOT)}
    peer.albums = {**peer.albums, RIGHT:other_title, FAMILY:'Family'}


def resolve_conflict(peer):
    peer.albums = {**peer.albums, RIGHT:'Holiday 2'}


@contextmanager
def running_peer(handler=Peer):
    with ThreadingHTTPServer(('127.0.0.1', 0), handler) as peer:
        initialize(peer)
        thread = threading.Thread(target=peer.serve_forever, daemon=True)
        thread.start()
        try:
            yield peer
        finally:
            peer.shutdown()
            thread.join()


def settings(draft, media, peer, album=''):
    return dict(draft, serverUrl=f'http://127.0.0.1:{peer.server_port}/api', apiKey=download_order.KEY,
                allowInsecureHttp=True, batchIntervalSeconds=1, maxBatchSize=10, maxAttempts=1,
                sources=[dict(path=str(media),mode='sync',albumName=album,includeSubdirectories=True,extensions=['.jpg'])])


def state(profile):
    rows, clock = duplicate_names.state(profile)
    return {Path(name).as_posix():row for name,row in rows.items()}, clock


def verify_files(media, peer, mappings, expected):
    assert {name:row[1] for name,row in mappings.items()} == expected, (mappings,expected)
    for name,key in expected.items():
        assert (media/name).read_bytes() == peer.assets[key]['bytes']
        assert mappings[name][3:6] == [len(peer.assets[key]['bytes']),1,0]


def local_uploads(call, media, profile, peer, old):
    peer.albums[FAMILY]='Family'
    peer.assets[CONTROL]=photo(FAMILY,'family.jpg',CONTROL)
    assert call('scan')['downloaded']==2
    initial,_=state(profile)
    verify_files(media,peer,initial,{**BEFORE,'Family/family.jpg':CONTROL})
    introduce_conflict(peer)
    new_files = {'local-root.jpg':None, 'Family/local-family.jpg':FAMILY, 'Holiday/local-holiday.jpg':LEFT}
    for path,album in new_files.items():
        content = ('new photo from '+path).encode()
        (media/path).write_bytes(content)
        peer.allowed_uploads[Path(path).name] = (content,album)
    def uploaded(eligible):
        rows,clock=state(profile)
        for path,album in new_files.items():
            name=Path(path).name
            content=peer.allowed_uploads[name][0]
            asset='uploaded-'+name
            assert (media/path).read_bytes()==content
            if path in eligible:
                assert rows[path][1:6]==[asset, peer.albums[album] if album else '',len(content),0,0]
                assert peer.assets[asset]['bytes']==content and peer.assets[asset]['album']==album
            else:
                assert path not in rows and asset not in peer.assets
        posts=[v[1] for v in peer.mutations if v[0]=='POST']
        expected_posts=[Path(p).name for p in eligible]
        puts=[(v[1],v[2]['ids']) for v in peer.mutations if v[0]=='PUT']
        expected_puts=[(f'/api/albums/{new_files[p]}/assets',['uploaded-'+Path(p).name]) for p in eligible if new_files[p]]
        assert sorted(posts)==sorted(expected_posts) and sorted(puts)==sorted(expected_puts),peer.mutations
        assert len(peer.mutations)==len(posts)+len(puts) and all(rows[p]==r for p,r in initial.items())
        return rows,clock
    during = set() if old else {'local-root.jpg','Family/local-family.jpg'}
    phases={}
    peer.unavailable.add(FAMILY)
    outage = call('scan')
    assert outage['failed'] and not outage['uploaded'] and not peer.mutations
    outage_rows, outage_clock = uploaded(set())
    phases['unavailableAlbumPage'] = dict(rows=outage_rows, accountClock=outage_clock, mutations=[],
        report={k:outage[k] for k in ('uploaded','downloaded','unchanged','pending','failed')})
    peer.unavailable.remove(FAMILY)
    for name,eligible,expected_count,blocked in (
        ('collision',during,len(during),True), ('restartCollision',during,0,True),
        ('resolved',set(new_files),len(new_files)-len(during),False), ('restartResolved',set(new_files),0,False)):
        if name=='resolved':
            resolve_conflict(peer)
        report=call('scan')
        assert bool(report['failed'])==blocked and report['uploaded']==expected_count and not report['pending'], (name,report,peer.mutations)
        rows,clock=uploaded(eligible)
        phases[name]=dict(rows=rows,accountClock=clock,mutations=list(peer.mutations),
                          report={k:report[k] for k in ('uploaded','downloaded','unchanged','pending','failed')})
    assert phases['collision']['rows']==phases['restartCollision']['rows'] and phases['resolved']['rows']==phases['restartResolved']['rows']
    return phases


def trial(worker, area, peer, case, old):
    profile, media = area/'profile', area/'mirror'
    media.mkdir()
    env = {k:v for k,v in os.environ.items() if not k.lower().endswith('_proxy')}
    env['NO_PROXY'] = '127.0.0.1'
    chosen = {'named-conflict':'Holiday','named-family':'Family'}.get(case,'')
    stages = {}
    def call(command, draft=None):
        result = subprocess.run([worker,'--profile',profile,command], input=json.dumps(draft) if draft else None,
                                env=env,capture_output=True,encoding='utf-8',timeout=50)
        assert download_order.KEY not in result.stdout+result.stderr and result.returncode in (0,1)
        response = json.loads(result.stdout)
        assert result.returncode == int(bool(response.get('failed'))), (command,result.returncode,response)
        return response
    def scan(stage, selected, new, conflict):
        request_start, event_start = len(peer.originals), len(peer.events)
        report = call('scan')
        assert bool(report['failed']) == conflict and not (report['uploaded'] or report['pending']), (stage,report)
        assert report['downloaded'] == len(new) and sorted(peer.originals[request_start:]) == sorted(new), (stage,report,peer.originals[request_start:])
        saved, clock = state(profile)
        verify_files(media,peer,saved,selected)
        assert not peer.mutations and not any(r['trashed'] for r in peer.assets.values())
        stages[stage] = dict(report={k:report[k] for k in ('uploaded','downloaded','unchanged','pending','failed')},
                             errors=[s.replace(str(media)+os.sep,'').replace(str(media),'mirror') for s in report['errors']],
                             rows=saved,accountClock=clock,originalRequests=peer.originals[request_start:],
                             albumQueries=[value for event,value in peer.events[event_start:] if event=='list'])
        return saved,clock
    call('save',settings(call('describe'),media,peer,chosen))
    if case=='uploads':
        return local_uploads(call,media,profile,peer,old)
    initial = case in ('existing','local-guard')
    prior = {}
    if initial:
        prior,_ = scan('previouslyMapped',BEFORE,[FIRST],False)
        identity = (media/'Holiday/first.jpg').stat()
    variant = case == 'case-only'
    introduce_conflict(peer, 'holiday' if variant else 'Holiday')
    if case == 'local-guard':
        # The old mapping disappears from the remote listing while its title is ambiguous.
        peer.assets[FIRST]['album'] = 'not-selected'
        private = media/'Holiday/local-arrival.jpg'
        private.write_bytes(b'local unassigned original in the disputed directory')
        guard_stat = private.stat()
    separate = variant and os.name != 'nt'
    if chosen:
        selected = {'family.jpg':CONTROL} if chosen=='Family' else {}
        conflict = chosen=='Holiday'
    elif separate:
        selected = {**BEFORE,**UNRELATED,'holiday/second.jpg':SECOND}
        conflict = False
    else:
        selected = {**(BEFORE if initial else {}),**({} if old else UNRELATED)}
        conflict = True
    added = set(selected.values()) - {r[1] for r in prior.values()}
    before,clock = scan('collision',selected,added,conflict)
    if initial:
        assert before['Holiday/first.jpg'] == prior['Holiday/first.jpg'] and os.path.samestat((media/'Holiday/first.jpg').stat(),identity)
    peer.albums = dict(reversed(peer.albums.items()))
    again, later = scan('restartCollision',selected,[],conflict)
    assert before == again and clock == later
    if case == 'local-guard':
        assert os.path.samestat(private.stat(),guard_stat) and private.read_bytes()==b'local unassigned original in the disputed directory'
        assert not list((media/'.ifw-internal-album-removals').rglob('first.jpg'))
        private.unlink()
        peer.assets[FIRST]['album'] = LEFT
    if separate:
        assert len({(media/path).stat().st_ino for path in selected}) == 4
        return stages
    resolve_conflict(peer)
    final = {'first.jpg':FIRST} if chosen=='Holiday' else {'family.jpg':CONTROL} if chosen=='Family' else ALL
    expected = set(final.values())-set(selected.values())
    resolved, clock = scan('resolved',final,expected,False)
    for path,row in before.items():
        assert resolved[path] == row
    last,later = scan('restartResolved',final,[],False)
    assert last == resolved and later == clock
    return stages


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--expect-source-refusal', action='store_true',help='check the earlier whole-source refusal')
    parser.add_argument('--case',choices=CASES)
    args = parser.parse_args()
    worker = args.worker.resolve(strict=True)
    result = dict(workerSha256=duplicate_names.digest(worker.read_bytes()), cases={})
    for case in ([args.case] if args.case else CASES):
        with running_peer() as peer, tempfile.TemporaryDirectory() as work:
            try:
                result['cases'][case] = trial(worker,Path(work),peer,case,args.expect_source_refusal)
            except Exception:
                print(json.dumps({**result,'failedCase':case,'requests':peer.originals,'mutations':peer.mutations},indent=2),flush=True)
                raise
    print(json.dumps(result,indent=2))
