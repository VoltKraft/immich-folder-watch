"""Exercise a failed directory flush on each side of import publication."""
import json
import os
from pathlib import Path
import shutil
import subprocess


def trial(original):
    # Keep the second synthetic home at the same depth so the donor's relative
    # media path still resolves to the same test media.
    home = Path('/tmp/flush-home')
    donor = home / original.relative_to(Path.home())
    shutil.copytree(original, donor)
    data = home / '.local/share'
    data.mkdir(parents=True)
    registry = data / 'immich-folder-watch-imports'
    claim = registry / 'installed-profile-v1.json'
    dest = home / 'portable'
    command = ['/worker', '--profile', dest]
    take_over = ['import-legacy', donor]
    env = dict(os.environ, HOME=str(home), XDG_CONFIG_HOME=str(home / '.config'))
    failures = {}

    def fail(label, args, directory, witness):
        test = dict(env, LD_PRELOAD='/import-flush.so', IFW_TEST_FLUSH_DIRECTORY=str(directory),
                    IFW_TEST_FLUSH_WITNESS=str(witness), LC_ALL='C')
        result = subprocess.run([*command, *args], env=test, capture_output=True, text=True, timeout=20)
        assert result.returncode != 0 and not result.stdout, (label, result.stdout)
        message = json.loads(result.stderr)['error']
        assert 'os error 5' in message, (label, message)
        failures[label] = message

    fail('registryParent', take_over, data, registry)
    assert registry.is_dir() and not claim.exists() and not dest.exists()
    assert not list(home.glob('ifw-import-*'))
    fail('claimBeforePublication', take_over, registry, claim)
    record = json.loads(claim.read_bytes())
    stage = home / record['stagingName']
    identity = stage.stat()
    assert not dest.exists() and json.loads((stage / 'legacy-import.json').read_bytes()) == record
    fail('retryWithVisibleClaim', take_over, registry, claim)
    assert stage.is_dir() and not dest.exists()
    fail('destinationAfterRename', take_over, home, dest)
    assert not stage.exists() and os.path.samestat(identity, dest.stat())
    fail('retryWithVisibleDestination', take_over, home, dest)
    fail('ordinaryOpenAfterRename', ['describe'], home, dest)
    repeated = subprocess.run([*command, *take_over], env=env, capture_output=True, text=True,
                              check=True, timeout=20)
    assert json.loads(repeated.stdout) == {'alreadyImported': True, 'importedProfile': record}
    assert os.path.samestat(identity, dest.stat()) and json.loads(claim.read_bytes()) == record
    return dict(rejectedFlushes=failures, resumedSameDirectory=True, claimUnchanged=True)
