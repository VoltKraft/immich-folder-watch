"""Interrupt the direct signed .NET to Rust update at the actual Flatpak commit."""
import json
from pathlib import Path

from deployment_switch import REMOTE, REPO
from flatpak_fixture import setup_command
from guarded_flatpak import ORIGIN_COMMAND, deployment
from installed_profile_successor import command, interrupted_install, publish_bundle, witness_files
from retired_yaml import files
from signed_origin import USER_REPO, publish, select_ref


def recover(controls, target, config, marker, helper):
    prepare = ['--prepare-profile-update', '--from-origin']
    original = files(config.parent)
    assert config.is_file() and not marker.exists()
    before_install = deployment()
    old = command([*ORIGIN_COMMAND[:-2], '/direct-control-host', *prepare], expect_success=False)
    assert 'does not advertise' in old['message'] and deployment() == before_install
    assert files(config.parent) == original and not marker.exists()

    def pending():
        assert {p.name for p in marker.iterdir()} == {'prepared.json'}
        prepared = json.loads((marker / 'prepared.json').read_bytes())
        assert prepared['successor'] == target['commit'] and prepared['predecessor'] == before_install['commit']
        assert prepared['workerSha256'] == target['files']['bin/immich-folder-watch-worker']
        assert prepared['sourcePolicy'].startswith('origin:') and files(config.parent) == original
        return dict(prepared=prepared, receipt=witness_files(marker, ['prepared.json']))

    interrupted = interrupted_install([*ORIGIN_COMMAND[:-1], *prepare], '/upgrade', target['commit'], pending)
    after_install = deployment()
    assert after_install['commit'] == target['commit'] and after_install['origin'] == before_install['origin']
    blocked = helper('--park-profile', refuse=True)
    assert pending()['receipt'] == interrupted['receipt']
    alternate = controls['alternate']
    publish_bundle('/direct-alternate.flatpak', alternate)
    try:
        # A previously authenticated deployment alone cannot acknowledge the update.
        metadata = REPO / 'objects' / target['commit'][:2] / (target['commit'][2:] + '.commitmeta')
        detached = metadata.read_bytes()
        try:
            metadata.unlink()
            unsigned = helper(*prepare, refuse=True)
            assert 'sign' in unsigned['message'].lower() and pending()['receipt'] == interrupted['receipt']
        finally:
            metadata.write_bytes(detached)
        recovered = helper(*prepare)
        assert deployment() == after_install and target['commit'] in recovered['message']
        assert witness_files(marker, ['prepared.json']) == interrupted['receipt']
        assert json.loads((marker / 'updated.json').read_bytes()) == interrupted['prepared']
        stale = helper(*prepare, refuse=True)
        assert 'does not advertise' in stale['message']
    finally:
        select_ref(target['commit'])
        publish()

    # Keep both signatures enabled while selecting a different local origin URL.
    # The committed package and the original donor must remain untouched.
    setting = ['ostree', f'--repo={USER_REPO}', 'config', 'set', f'remote "{REMOTE}".url']
    before_park = witness_files(marker, ['prepared.json', 'updated.json'])
    setup_command([*setting, Path('/tmp/different-private-origin').as_uri()])
    try:
        changed_origin = helper('--park-profile', refuse=True)
        assert not (marker / 'ready.json').exists() and config.is_file()
        assert witness_files(marker, before_park) == before_park
    finally:
        setup_command([*setting, REPO.as_uri()])
    assert deployment() == after_install and files(config.parent) == original
    return dict(control=old, interrupted=interrupted, beforeAcknowledgement=blocked, signedRefWhilePending=alternate['commit'],
                unsignedHistoricalCommit=unsigned, recovered=recovered, completedWithDifferentRef=stale,
                changedOriginBeforeParking=changed_origin, beforeParking=before_park)
