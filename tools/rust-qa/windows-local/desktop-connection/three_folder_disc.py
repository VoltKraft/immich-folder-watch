"""Prepare media and observer files for a private Windows trial of the three folder modes."""
import hashlib
import json
import runpy
import shutil
import sys


LOCAL = ('all-initial.png', 'all-paused.png', 'new-initial.png', 'new-paused.png', 'new-live.png')
REMOTE = ('mirror-initial.png', 'mirror-paused.png')
SCRIPTS = ('windows_guest.py', 'windows_editor.py', 'shipping-handover/windows/three_folders.py',
           'shipping-handover/windows/three_folders.ps1', 'shipping-handover/windows/real_immich_guest.py',
           'shipping-handover/windows/first_immich_controls.ps1', 'shipping-handover/windows/launch_controls.ps1')


def assemble(qa, job, output, runtime_control=False, portable_update=False, check_build_language=False):
    sys.path.insert(0, str(qa))
    try:
        scenario = runpy.run_path(str(qa/'three_modes.py'))
    finally:
        sys.path.pop(0)
    if set(scenario['PHOTOS']) != set(LOCAL + REMOTE):
        raise ValueError('Windows and the common fixture must refer to the same seven originals.')
    samples = output/'media'
    samples.mkdir(exist_ok=True)
    job.mkdir(parents=True, exist_ok=True)
    digests, files = {}, {}
    for name in (*LOCAL, *REMOTE):
        photo = scenario['original'](name)
        if not photo.startswith(b'\x89PNG\r\n\x1a\n'):
            raise ValueError('Expected a synthetic PNG.')
        stored = samples/name
        if stored.exists() and stored.read_bytes() != photo:
            raise ValueError(f'The retry changed a fixture original: {name}')
        stored.write_bytes(photo)
        digests[name] = hashlib.sha256(photo).hexdigest()
        if name in LOCAL:
            (job/name).write_bytes(photo)
            files[name] = digests[name]
    if len(set(digests.values())) != len(digests):
        raise ValueError('All seven synthetic originals must be distinct.')
    (output/'media-digests.json').write_text(json.dumps(digests, indent=2) + '\n')
    extra = ('shipping-handover/windows/portable_runtime.py', 'shipping-handover/windows/runtime_dialog.ps1') if runtime_control else ()
    if portable_update:
        extra = tuple('shipping-handover/windows/' + name for name in ('portable_runtime.py', 'portable_update.py', 'portable_update.ps1', 'portable_signin.ps1', 'portable_launch_aliases.ps1'))
    if check_build_language:
        extra += ('shipping-handover/windows/build_language.py', 'shipping-handover/windows/build_language.ps1')
        fixtures = qa.parents[2]/'rust/tests/fixtures/legacy/windows'
        for name in ('config/defaults.written.yaml', 'sqlite/insensitive.sql'):
            target = job/'language-fixtures'/name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(fixtures/name, target)
            files[target.relative_to(job).as_posix()] = hashlib.sha256(target.read_bytes()).hexdigest()
    for source in (*SCRIPTS, *extra):
        name = 'tools/rust-qa/prototype/' + source
        dest = job/name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(qa/source, dest)
        files[name] = hashlib.sha256(dest.read_bytes()).hexdigest()
    return files
