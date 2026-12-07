"""Use a disposable key and an offline Flatpak origin in the isolated GNOME trial."""
import os
from pathlib import Path
import re
import shutil
import subprocess

from deployment_switch import REF, REMOTE, REPO
from flatpak_fixture import setup_command
from guarded_flatpak import ORIGIN_COMMAND, deployment
from observe_apphost import output
from run import sha


USER_REPO = Path('/tmp/home/.local/share/flatpak/repo')
SIGNING = Path('/tmp/offline-update-signing')
PUBLIC = Path('/tmp/offline-update-key.gpg')


def fingerprint():
    keys = output(['gpg', '--homedir', str(SIGNING), '--batch', '--with-colons', '--list-secret-keys'])
    value, = [line.split(':')[9] for line in keys.splitlines() if line.startswith('fpr:')]
    assert re.fullmatch('[A-F0-9]{40}', value)
    return value


def sign_commit(commit):
    setup_command(['ostree', f'--repo={REPO}', 'gpg-sign', f'--gpg-homedir={SIGNING}', commit, fingerprint()])


def publish():
    setup_command(['flatpak', 'build-update-repo', '--no-update-appstream', f'--gpg-homedir={SIGNING}',
                   '--gpg-sign=' + fingerprint(), str(REPO)])


def select_ref(commit):
    setup_command(['ostree', f'--repo={REPO}', 'refs', '--force', '--create=' + REF, commit])


def install_original(commit):
    assert Path(os.environ['FLATPAK_USER_DIR']) / 'repo' == USER_REPO
    assert Path.home() == Path('/tmp/home') and REPO == Path('/tmp/release-switch-repo') and not REPO.exists()
    SIGNING.mkdir(mode=0o700)
    setup_command(['gpg', '--batch', '--homedir', str(SIGNING), '--pinentry-mode', 'loopback', '--passphrase', '',
                   '--quick-generate-key', 'Isolated Flatpak Trial <update@example.invalid>', 'rsa2048', 'sign', '0'])
    setup_command(['gpg', '--batch', '--homedir', str(SIGNING), '--output', str(PUBLIC), '--export', fingerprint()])
    setup_command(['ostree', f'--repo={REPO}', 'init', '--mode=archive'])
    setup_command(['flatpak', 'build-import-bundle', '--no-update-summary', str(REPO), '/original.flatpak'])
    assert output(['ostree', f'--repo={REPO}', 'rev-parse', REF]) == commit
    meta = REPO / 'objects' / commit[:2] / (commit[2:] + '.commitmeta')
    shutil.copyfile('/original.commitmeta', meta)
    sign_commit(commit)
    publish()
    setup_command(['flatpak', '--user', 'remote-add', f'--gpg-import={PUBLIC}', REMOTE, REPO.as_uri()])
    setup_command(['flatpak', '--user', 'install', '--noninteractive', '--no-deps', '--no-related', REMOTE, REF])


def policy():
    return {key: output(['ostree', f'--repo={USER_REPO}', 'config', 'get', f'remote "{REMOTE}".{key}'])
            for key in ('gpg-verify', 'gpg-verify-summary')}


def refused(result, label, expected, *, command=ORIGIN_COMMAND):
    before, initial = deployment(), policy()
    keyring = USER_REPO / (REMOTE + '.trustedkeys.gpg')
    digest = sha(keyring)
    process = subprocess.run(command, capture_output=True, text=True, timeout=40)
    assert process.returncode != 0 and expected.lower() in process.stderr.lower(), (label, process)
    assert deployment() == before and policy() == initial and sha(keyring) == digest
    result['originRefusals'][label] = dict(error=process.stderr.strip(), exit=process.returncode, deployment=before,
                                          signingPolicy=initial, keyringSha256=digest)


def prepare_update(result, old, new, *, command=ORIGIN_COMMAND):
    def reject(label, expected):
        refused(result, label, expected, command=command)

    assert deployment()['commit'] == old and deployment()['origin'] == REMOTE
    assert policy() == {'gpg-verify': 'true', 'gpg-verify-summary': 'true'}
    result.update(originRefusals={}, testOrigin=dict(fingerprint=fingerprint(), url=REPO.as_uri(),
                                                  publicKeySha256=sha(PUBLIC), policy=policy()))
    reject('priorRef', 'does not advertise')
    # The genuine shipping signer is known to the independent observer, but the
    # isolated origin explicitly trusts only its private trial signer.
    detached = REPO / 'objects' / old[:2] / (old[2:] + '.commitmeta')
    signed_by_both = detached.read_bytes()
    try:
        shutil.copyfile('/original.commitmeta', detached)
        reject('commitSignedOnlyByAnotherKey', 'public key')
    finally:
        detached.write_bytes(signed_by_both)
    setup_command(['flatpak', 'build-import-bundle', '--no-update-summary', str(REPO), '/candidate.flatpak'])
    assert output(['ostree', f'--repo={REPO}', 'rev-parse', REF]) == new
    publish()
    reject('unsignedCommit', 'signature')
    sign_commit(new)
    select_ref(old)
    publish()
    select_ref(new)
    reject('signedSummaryStillAdvertisesPriorRef', 'does not advertise')
    publish()
    signature = REPO / 'summary.sig'
    saved = SIGNING / 'saved-summary.sig'
    signature.rename(saved)
    try:
        reject('unsignedSummary', 'summary.sig')
    finally:
        saved.rename(signature)
    for key in ('gpg-verify', 'gpg-verify-summary'):
        setting = ['ostree', f'--repo={USER_REPO}', 'config', 'set', f'remote "{REMOTE}".{key}']
        setup_command([*setting, 'false'])
        try:
            reject(key + 'Disabled', 'must verify')
        finally:
            setup_command([*setting, 'true'])


def stale_retry(result, old, new):
    assert deployment()['commit'] == new
    select_ref(old)
    publish()
    try:
        refused(result, 'alreadyInstalledButRefChanged', 'does not advertise')
    finally:
        select_ref(new)
        publish()
