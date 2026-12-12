"""Build the localhost HTTPS observer DVD in the desktop supervisor's private tmpfs."""
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile


TLS_FILES = ('qa-root.der', 'qa-server.pem', 'qa-server.key')


def make_certificates(target):
    target.mkdir(mode=0o700)
    with tempfile.TemporaryDirectory(dir=target) as name:
        work = Path(name)
        config = work/'openssl.cnf'
        config.write_text('[req]\ndistinguished_name=dn\n[dn]\n', encoding='ascii')
        env = dict(PATH=os.environ['PATH'], HOME=name, OPENSSL_CONF=str(config))

        def openssl(*args, check=True):
            return subprocess.run(['openssl', *args], cwd=work, env=env, capture_output=True,
                                  check=check, timeout=30)

        openssl('req', '-x509', '-newkey', 'rsa:2048', '-sha256', '-noenc', '-days', '1',
                '-subj', '/CN=RW02-ca', '-addext', 'basicConstraints=critical,CA:TRUE,pathlen:0',
                '-addext', 'keyUsage=critical,keyCertSign,cRLSign', '-addext', 'subjectKeyIdentifier=hash',
                '-keyout', 'ca.key', '-out', 'ca.pem')
        openssl('req', '-new', '-newkey', 'rsa:2048', '-noenc', '-subj', '/CN=localhost',
                '-keyout', str(target/'qa-server.key'), '-out', 'server.csr')
        (work/'server.ext').write_text('basicConstraints=critical,CA:FALSE\n'
                                      'keyUsage=critical,digitalSignature,keyEncipherment\n'
                                      'subjectAltName=DNS:localhost\nextendedKeyUsage=serverAuth\n'
                                      'subjectKeyIdentifier=hash\nauthorityKeyIdentifier=keyid:always\n', encoding='ascii')
        leaf = str(target/'qa-server.pem')
        openssl('x509', '-req', '-days', '1', '-sha256', '-in', 'server.csr', '-CA', 'ca.pem',
                '-CAkey', 'ca.key', '-extfile', 'server.ext', '-out', leaf)
        openssl('x509', '-in', 'ca.pem', '-outform', 'DER', '-out', str(target/'qa-root.der'))
        verify = ('verify', '-x509_strict', '-no-CApath', '-no-CAstore', '-CAfile', 'ca.pem',
                  '-purpose', 'sslserver', '-verify_hostname')
        openssl(*verify, 'localhost', leaf)
        if openssl(*verify, 'other.invalid', leaf, check=False).returncode == 0:
            raise RuntimeError('The test leaf unexpectedly verifies for a different hostname.')


def stage_video(qa, video, output):
    source = runpy.run_path(str(qa/'video_sample.py'))
    if video.name != source['NAME'] or not 2*1024**2 < video.stat().st_size <= 7*1024**2:
        raise ValueError('Expected the bounded jointly generated prototype-camera.mp4.')
    copied = output/video.name
    shutil.copyfile(video, copied)
    report = source['inspect'](copied)
    if report != json.loads(video.with_name('video.json').read_bytes()):
        raise ValueError('The copied video differs from the native desktop trial input.')
    (output/'video.json').write_text(json.dumps(report,indent=2)+'\n')


def assemble(qa, job, output, scripts, *, video=False):
    root = job.parent
    certificates = root/'https-certificates'
    if not certificates.exists():
        make_certificates(certificates)
    # Reuse the same leaf for an observer retry in this guest. Only its digest leaves tmpfs.
    members = {name: certificates/name for name in TLS_FILES}
    if video:
        members.update({name: output/name for name in ('prototype-camera.mp4','video.json')})
        scripts = (*scripts, 'shipping-handover/windows/video_guest.py', 'shipping-handover/windows/video_ui.ps1')
    else:
        sample = output/'sample.png'
        image = runpy.run_path(str(qa/'immich_server.py'))['https_first_png']()
        if sample.exists():
            if sample.read_bytes() != image:
                raise RuntimeError('The HTTPS trial sample changed.')
        else:
            sample.write_bytes(image)
        members['sample.png'] = sample
    for path in (*scripts, 'shipping-handover/windows/https_first.py', 'shipping-handover/windows/https_first.ps1'):
        members['tools/rust-qa/prototype/' + path] = qa/path
    trust = 'tools/rust-qa/config-validation/apply-connection/windows-trust.ps1'
    members[trust] = qa.parents[2]/trust
    files = {}
    for name, source in members.items():
        dest = job/name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, dest)
        with dest.open('rb') as stream:
            files[name] = hashlib.file_digest(stream, 'sha256').hexdigest()
    return files
