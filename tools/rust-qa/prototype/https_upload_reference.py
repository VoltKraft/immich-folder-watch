"""Compare certificates for the selected HTTPS address during a packaged Linux upload."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import ssl
import subprocess
import sys
import tempfile

from overlapping_uploads import KEY, Peer, call, compile_oracle, digest, rows, serving


HERE = Path(__file__).resolve().parent
TLS = runpy.run_path(str(HERE.parent / 'realtime/verify.py'))


class UploadPeer(Peer):
    def handle(self):
        try:
            super().handle()
        except (BrokenPipeError, ConnectionResetError):
            # .NET can close the socket immediately after checking the peer name.
            if not self.server.wrong_address:
                raise

    def log_request(self, code='-', size='-'):
        self.server.requests.append((self.command, self.path, code, self.connection.version()))


def compare(worker, sdk, package, root, video):
    oracle, assemblies = compile_oracle(sdk, package, root / 'oracle')
    result = {'shippingAssemblies': assemblies, 'workerSha256': digest(worker)}
    if video:
        from video_sample import NAME, inspect
        assert video.name == NAME and inspect(video) == json.loads(video.with_name('video.json').read_bytes())
        name, content = NAME, video.read_bytes()
    else:
        name, content = 'root.jpg', b'Private HTTPS original from the selected Camera folder.'
    result['sample'] = dict(name=name, bytes=len(content), sha256=hashlib.sha256(content).hexdigest())
    for application in ('shipping', 'rust'):
        for label, leaf in [('wrong-address', 'peer-4.crt'), ('correct-address', 'peer-3.crt')]:
            work = root / (application + '-' + label)
            photo = work / 'Pictures' / name
            profile = work / 'profile'
            photo.parent.mkdir(parents=True)
            photo.write_bytes(content)
            context = TLS['server_context'](root / leaf, root / 'peer.key')
            hellos = []
            context.set_servername_callback(lambda sock, name, ctx: hellos.append(name))
            with serving(handler=UploadPeer, tls=context) as peer:
                peer.requests = []
                peer.wrong_address = label == 'wrong-address'
                peer.originals[name] = content
                state = call(worker, profile, 'describe')
                assert state['allowInsecureHttp'] is False
                call(worker, profile, 'save', dict(state, serverUrl=f'https://127.0.0.1:{peer.server_port}/api',
                     apiKey=KEY, batchIntervalSeconds=1, maxAttempts=1,
                     sources=[dict(path=str(photo.parent), mode='uploadAll', albumName='Parent', extensions=[photo.suffix])]))
                if application == 'shipping':
                    database = work / 'shipping.db'
                    proc = subprocess.run([*oracle, profile/'active/config.yaml', database, '--download-status'],
                                          text=True, capture_output=True, check=True, timeout=30)
                    observed = json.loads(proc.stdout)
                    assert bool(observed['lastSuccessfulSync']) == (label == 'correct-address'), observed
                else:
                    database = profile / 'active/sync-state.db'
                    proc = subprocess.run([worker, '--profile', profile, 'scan'], text=True, capture_output=True, timeout=45)
                    assert proc.returncode == int(label == 'wrong-address'), (proc.returncode, proc.stderr)
                    report = json.loads(proc.stdout.splitlines()[-1])
                    observed = {k: report[k] for k in ('uploaded', 'failed', 'syncError')}
                actual = rows(database)
                assert hellos and not peer.unexpected and KEY not in proc.stdout + proc.stderr
                if label == 'wrong-address':
                    assert not (peer.requests or peer.posts or peer.membership or actual)
                    assert observed.get('syncError') or observed.get('failed'), observed
                else:
                    assert peer.posts == [name] and peer.membership == {('Parent', name)}, observed
                    assert actual == [('pictures', name, 'Parent', 'id-' + name)]
                    assert all(r[3] in ('TLSv1.2', 'TLSv1.3') for r in peer.requests)
                leaf_der = ssl.PEM_cert_to_DER_cert((root/leaf).read_text('ascii'))
                result[work.name] = dict(clientHellos=len(hellos), leafDerSha256=hashlib.sha256(leaf_der).hexdigest(), requests=peer.requests,
                                         rows=actual, postedOriginals=peer.posts, result=observed)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('worker', 'sdk', 'signed_package'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--video', type=Path, help='synthetic prototype-camera.mp4 next to its video.json receipt')
    parser.add_argument('--inside', type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    paths = [p.resolve(strict=True) for p in (args.worker, args.sdk, args.signed_package)]
    defaults = ssl.get_default_verify_paths()
    bundle = Path(defaults.openssl_cafile)
    if not bundle.is_file():
        bundle = Path('/etc/ssl/certs/ca-certificates.crt')
    bundle = bundle.resolve(strict=True)
    if args.inside:
        root = args.inside.resolve(strict=True)
        assert bundle.samefile(root/'ca.crt')
        data = compare(*paths, root, args.video)
        args.output.write_text(json.dumps(data, indent=2) + '\n')
        return
    with tempfile.TemporaryDirectory(prefix='ifw-https-reference-') as name:
        root = Path(name)
        env = TLS['proxy_environment'](root)
        for variable in ('SSL_CERT_FILE', 'SSL_CERT_DIR'):
            env.pop(variable, None)
        env['TMPDIR'] = str(root)
        env['DOTNET_CLI_HOME'] = str(root)
        TLS['make_trust'](root)
        (root/'ca.key').unlink()
        (root/'other.key').unlink()
        certs = root/'certs'
        certs.mkdir()
        shutil.copyfile(root/'ca.crt', certs/'test-ca.pem')
        subprocess.run(['openssl', 'rehash', certs], check=True)
        report = root/'result.json'
        subprocess.run(['bwrap', '--unshare-user', '--unshare-net', '--die-with-parent',
                        '--ro-bind', '/', '/', '--dev', '/dev', '--proc', '/proc', '--bind', root, root,
                        '--ro-bind', certs, Path(defaults.openssl_capath).resolve(strict=True),
                        '--ro-bind', root/'ca.crt', bundle, sys.executable, '-B', Path(__file__).resolve(),
                        *paths, '--inside', root, '--output', report,
                        *(['--video', args.video.resolve(strict=True)] if args.video else [])],
                       env=env, check=True, timeout=200)
        args.output.write_bytes(report.read_bytes())


if __name__ == '__main__':
    main()
