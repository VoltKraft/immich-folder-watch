"""Preserve non-secret receipts and release the stopped private Core guest from tmpfs."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess

from install import available, digest, encrypted, guest_slot_path, owned_pidfds


OBSERVATIONS = ('qmp.jsonl', 'resources.jsonl', 'serial.log')
CORE_RECEIPTS = ('installation.json', 'shutdown-request.json', *OBSERVATIONS, 'encrypted-core.json')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('scratch', type=Path)
    parser.add_argument('evidence', type=Path, help='new directory outside scratch')
    args = parser.parse_args()
    root = args.scratch
    if not (root.is_absolute() and root.parent == Path('/tmp') and re.fullmatch(r'ifw-core-[A-Za-z0-9_-]+', root.name)
            and root.resolve() == root and root.stat().st_uid == os.getuid() and stat.S_IMODE(root.stat().st_mode) == 0o700
            and subprocess.check_output(['stat', '-f', '-c', '%T', root], text=True).strip() == 'tmpfs'):
        parser.error('Expected an independent, private Core test directory on tmpfs.')
    if args.evidence.resolve().is_relative_to(root):
        parser.error('Choose an evidence directory outside the scratch directory.')
    installation = json.loads((root / 'installation.json').read_bytes())
    identity = root.stat()
    if (installation['format'] != 'ifw-ephemeral-core-v1'
            or (installation['directoryDevice'], installation['directoryInode'], installation['directoryOwner'])
            != (identity.st_dev, identity.st_ino, identity.st_uid)):
        parser.error('The scratch directory identity does not match its creation receipt.')
    slot = guest_slot_path()
    with os.fdopen(os.open(slot, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600), 'r+b') as guard:
        fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for file in root.rglob('*'):
            if file.is_symlink() or file.stat().st_dev != root.stat().st_dev or file.stat().st_uid != os.getuid():
                raise RuntimeError(f'Unexpected file in test directory: {file.name}')
        system_disk = root / 'core.qcow2'
        image_check = None
        local = installation.get('storage') == 'encrypted-local'
        if local:
            # Keep failed diagnostics only after the supervisor has proven disposal.
            closed = encrypted()['verify_closed'](root, allow_failed=True)
            image_check = closed['imageCheck']
        elif (installation.get('storage', 'tmpfs') != 'tmpfs'
              or any((root/name).exists() for name in ('encrypted-core.json', 'encrypted-live.json'))):
            raise RuntimeError('Unexpected Core storage mode or encrypted guest records.')
        elif system_disk.exists():
            held = owned_pidfds(root)
            if held:
                for fd in held:
                    os.close(fd)
                raise RuntimeError('A verified test guest is still running.')
            metadata = subprocess.run(['qemu-img','info','--output=json',system_disk], text=True, capture_output=True)
            if metadata.returncode:
                image_check = dict(code=metadata.returncode,output=metadata.stderr)
            else:
                info = json.loads(metadata.stdout)
                if 'backing-filename' in info:
                    raise RuntimeError('The test disk unexpectedly acquired a backing file.')
                if info['format'] == 'qcow2' and info['virtual-size'] == installation['virtualDiskBytes']:
                    checked = subprocess.run(['qemu-img','check',system_disk], text=True, capture_output=True)
                    image_check = dict(code=checked.returncode, output=checked.stdout+checked.stderr)
                else:
                    image_check = dict(code=None, output='The standalone system disk was not completely initialized.')
        args.evidence.mkdir(mode=0o700, parents=True, exist_ok=False)
        hashes = {}
        for name in CORE_RECEIPTS:
            if (root / name).is_file():
                shutil.copyfile(root / name, args.evidence / name)
                if local:
                    hashes[name] = digest(args.evidence/name)
                    if hashes[name] != digest(root/name):
                        raise RuntimeError('Core evidence changed during collection.')
        if local and (hashes['installation.json'] != closed['installationSha256']
                      or json.loads((args.evidence/'installation.json').read_bytes()) != installation
                      or json.loads((args.evidence/'encrypted-core.json').read_bytes()) != closed):
            raise RuntimeError('Encrypted guest evidence differs from the verified receipts.')
        events = []
        last_partial = False
        for line in (args.evidence / 'qmp.jsonl').read_text(errors='replace').splitlines() if (args.evidence / 'qmp.jsonl').is_file() else []:
            try:
                event = json.loads(line)
                if isinstance(event, dict) and isinstance(event.get('event'), str):
                    events.append(event)
                else:
                    last_partial = True
            except json.JSONDecodeError:
                last_partial = True
        serial_file = args.evidence / 'serial.log'
        results = [l for l in serial_file.read_text(errors='replace').splitlines() if l.startswith('IFW-CORE EXIT ')] if serial_file.exists() else []
        bytes_before = shutil.disk_usage(root.parent).free
        allocated = int(subprocess.check_output(['du','-s','--block-size=1',root], text=True).split()[0])
        shutil.rmtree(root)
        receipt = dict(installation=installation, guestJobExits=results,
                       qmpShutdown=[e.get('data') for e in events if e['event']=='SHUTDOWN'],
                       blockErrors=[e for e in events if e['event']=='BLOCK_IO_ERROR'],
                       missingObservations=[name for name in OBSERVATIONS if not (args.evidence/name).is_file()],
                       malformedQmpLine=last_partial, imageCheck=image_check,
                       guestSlotAvailable=True, temporaryTreeRemoved=not root.exists(), allocatedBytesReleased=allocated,
                       tmpfsFreeBefore=bytes_before, tmpfsFreeAfter=shutil.disk_usage(root.parent).free,
                       availableHostBytes=available())
        if local:
            receipt['evidenceSha256'] = hashes
        (args.evidence / 'cleanup.json').write_text(json.dumps(receipt, indent=2)+'\n')
    print(json.dumps(receipt))


if __name__ == '__main__':
    main()
