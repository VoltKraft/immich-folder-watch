"""Compare the released managed action and ordinary Rust worker on two Windows scopes."""
import argparse
import ctypes
import hashlib
from http.client import HTTPResponse
import json
import os
from pathlib import Path
import platform
import socket
import subprocess
import tempfile
import time

ADDRESS, PORT = 'fe80::a', 28473
MACS = ['52-54-00-98-76-01', '52-54-00-98-76-02']


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def topology():
    script = r"""
$ErrorActionPreference='Stop'
$adapters=@(Get-NetAdapter | Sort-Object MacAddress | ForEach-Object {
    @{mac=$_.MacAddress;index=$_.ifIndex;status=$_.Status}
})
$routes=@(Get-NetRoute -PolicyStore ActiveStore | Where-Object DestinationPrefix -in @('0.0.0.0/0','::/0'))
$proxy=Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Internet Settings'
@{adapters=$adapters;defaultRoutes=$routes.Count;proxyEnabled=[bool]$proxy.ProxyEnable;autoConfig=[bool]$proxy.AutoConfigURL} | ConvertTo-Json -Compress -Depth 3
"""
    ps = Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
    view = json.loads(subprocess.check_output([ps,'-NoProfile','-NonInteractive','-Command',script], timeout=30))
    cards = view['adapters']
    assert [a['mac'].upper() for a in cards] == MACS and all(a['status']=='Up' for a in cards)
    assert view['defaultRoutes']==0 and not (view['proxyEnabled'] or view['autoConfig'])
    return view


def peer(index):
    with socket.socket(socket.AF_INET6, socket.SOCK_STREAM) as sock:
        sock.settimeout(4)
        sock.connect((ADDRESS, PORT, 0, index))
        request = f'GET /ifw-qa/count HTTP/1.1\r\nHost: [{ADDRESS}]:{PORT}\r\nConnection: close\r\n\r\n'
        sock.sendall(request.encode('ascii'))
        with HTTPResponse(sock) as reply:
            reply.begin()
            assert reply.status == 200
            return json.loads(reply.read())


def run(disc, root):
    if (os.name!='nt' or platform.machine().upper()!='AMD64' or ctypes.windll.shell32.IsUserAnAdmin()
            or os.environ['COMPUTERNAME'].upper()!='IFW-DESKTOP-QA' or os.environ['USERNAME'].lower()!='ifw-ui'):
        raise RuntimeError('Use the disposable x64 standard-user desktop.')
    spec = json.loads((disc/'inputs.json').read_bytes())
    for name,expected in spec['files'].items():
        assert sha(disc/name)==expected
    view = topology()
    indices = [a['index'] for a in view['adapters']]
    def totals():
        states = [peer(index) for index in indices]
        assert [s['peer'] for s in states]==[1,2]
        return states
    ready = time.monotonic()+80
    while True:
        try:
            totals()
            break
        except OSError:
            if time.monotonic()>ready: raise
            time.sleep(.5)
    occupied = {i for i, _ in socket.if_nameindex()} | set(indices)
    unknown = next(i for i in range(60000,60100) if i not in occupied)
    env = {k:v for k,v in os.environ.items() if k.lower() not in ('http_proxy','https_proxy','all_proxy','no_proxy')}
    env.update(DOTNET_MULTILEVEL_LOOKUP='0', DOTNET_EnableDiagnostics='0', DOTNET_CLI_HOME=str(root))
    results = []
    for label, zone, slot in [('first',str(indices[0]),0),('second',str(indices[1]),1),('unknown',str(unknown),None)]:
        path = root/label
        base = [disc/'immich-folder-watch-worker.exe','--profile',path]
        def call(command, draft=None):
            return subprocess.run(command, input=json.dumps(draft).encode() if draft else None,
                                  env=env, capture_output=True, timeout=50)
        def successful(command, draft=None):
            reply=call(command,draft)
            if reply.returncode!=0: raise RuntimeError(f'{Path(command[0]).name} exited with code {reply.returncode}.')
            return json.loads(reply.stdout)
        url = f'http://[{ADDRESS}%{zone}]:{PORT}/api'
        draft = successful([*base,'describe'])
        draft.update(serverUrl=url,apiKey='synthetic-prototype-test-key',allowInsecureHttp=True)
        saved = successful([*base,'save'],draft)
        cfg = path/'active/config.yaml'; original = sha(cfg)
        assert successful([*base,'describe'])['serverUrl']==url
        actions = {}
        for role in ('signed','wpf','rust'):
            before = totals()
            if role=='rust':
                reply = call([*base,'check','--expect-revision',saved['revision']])
                if slot is None:
                    assert reply.returncode!=0
                    outcome=dict(exit=reply.returncode)
                else:
                    outcome=json.loads(reply.stdout)
                    assert reply.returncode==0 and outcome['ok'] and all(outcome[k]=='Passed' for k in ('url','apiKeyState','permissionsState'))
                    outcome={k:outcome[k] for k in ('ok','url','apiKeyState','permissionsState')}
            else:
                folder = disc/role
                outcome=successful([disc/'runtime/dotnet.exe','exec','--depsfile',folder/'ImmichFolderWatch.deps.json',
                                    '--runtimeconfig',folder/'ImmichFolderWatch.runtimeconfig.json',folder/'SavedConnection.dll',cfg])
                expected=spec['receipts'][role]
                assert outcome['assemblies']==expected and outcome['count']==10
                states=[outcome[k] for k in ('url','key','permissions')]
                assert states==(['Failed','NotChecked','NotChecked'] if slot is None else ['Passed']*3)
            after=totals()
            delta=[{k:end[k]-start[k] for k in ('apiRequests','authenticatedRequests')} for start,end in zip(before,after)]
            for i,changes in enumerate(delta):
                n=12 if i==slot else 0
                assert changes==dict(apiRequests=n,authenticatedRequests=n), (role,label,changes)
            assert sha(cfg)==original
            actions[role]=dict(result=outcome,requestsByLink=delta)
        results.append(dict(case=label,scope=zone,savedUrl=url,yamlSha256=original,actions=actions))
    return dict(revision=spec['revision'],packageSha256=spec['packageSha256'],msiSha256=spec['sourceMsiSha256'],
                topology=view,unknownIndex=unknown,results=results)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    base=Path(os.environ['LOCALAPPDATA'])
    if args.output.exists() or not args.output.resolve().is_relative_to(base.resolve()):
        parser.error('Choose a new private result path below LOCALAPPDATA.')
    with tempfile.TemporaryDirectory(prefix='ifw-v6-',dir=base) as temp:
        result=run(Path(__file__).resolve().parent,Path(temp))
    with args.output.open('x',encoding='utf-8') as out:
        json.dump(result,out,indent=2)
