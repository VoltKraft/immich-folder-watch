"""Revisit an update target after a signed intermediate release superseded its first attempt."""
import json
from pathlib import Path

from guarded_flatpak import deployment
from installed_profile_successor import HOST, command, identity, publish_bundle, transition, witness_files
from ordinary_profile_update import interrupt_after_witness
from signed_origin import select_ref, publish


OLD_HOST = Path('/unused-target-updater')
OLD_UPDATE = [*HOST[:-1], str(OLD_HOST), '--update-imported-profile', '--from-origin']


def abandon_before_intent(marker, first, intermediate, latest):
    publish_bundle('/following.flatpak', latest)
    name = f"source-deployment-{latest['commit']}.json"
    saved = interrupt_after_witness(marker, name, host_image=OLD_HOST, update=OLD_UPDATE)
    intent = saved['source']['intent']
    assert (intent['fromCommit'], intent['toCommit']) == (first['commit'], latest['commit'])
    assert deployment()['commit'] == first['commit'] and not (marker / 'returning.json').exists()
    select_ref(intermediate['commit'])
    publish()
    return saved


def previous_refusal(marker, first, intermediate, latest, saved):
    # The original host can finish the interrupted intermediate installation,
    # but fails on the unused deployment receipt when revisiting the latest one.
    refusal = command(OLD_UPDATE, expect_success=False)
    assert 'handover receipt changed' in refusal['message'], refusal
    ready = transition(marker, 'ready', first, intermediate)
    name = f"source-deployment-{latest['commit']}.json"
    assert deployment()['commit'] == intermediate['commit']
    assert witness_files(marker, [name])[name] == saved['sourceFile']
    assert not (marker / f"intent-{latest['commit']}.json").exists()
    return dict(refusal=refusal, ready=ready)


def verify_replaced(marker, saved, intermediate, latest):
    history, = marker.glob('unused-source-*.json')
    assert witness_files(marker, [history.name])[history.name] == saved['sourceFile']
    assert json.loads(history.read_bytes()) == saved['source']
    new = json.loads((marker / f"source-deployment-{latest['commit']}.json").read_bytes())
    assert new['intent']['fromCommit'] == intermediate['commit']
    assert new['intent']['toCommit'] == latest['commit']
    assert new['installation'] == saved['source']['installation']
    assert new['predecessorRef'] != saved['source']['predecessorRef']
    return dict(oldFile=history.name, oldIdentity=identity(history), current=new)
