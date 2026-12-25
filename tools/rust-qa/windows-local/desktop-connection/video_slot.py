"""Prepare and read one preallocated chunk in the private guest's optional USB transport."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess


CHUNK = 32768
IMAGE_BYTES = 8*1024**2


def create(root):
    image = root/'video-slot.fat'
    with image.open('xb') as disk:
        disk.truncate(IMAGE_BYTES)
    subprocess.run(['mkfs.fat', '-F', '12', '-n', 'IFWVIDBUF', image], capture_output=True, check=True)
    slot = root/'SLOT.BIN'
    initial = os.urandom(CHUNK)
    slot.write_bytes(initial)
    subprocess.run(['mcopy', '-i', image, slot, '::SLOT.BIN'],capture_output=True, check=True)
    slot.unlink()
    extent = subprocess.check_output(['mshowfat', '-i', image, '::SLOT.BIN'], text=True).strip()
    first, last = map(int, re.fullmatch(r'::/SLOT.BIN <(\d+)-(\d+)>',extent).groups())
    with image.open('rb') as disk:
        boot = disk.read(512)
        bytes_per_sector = int.from_bytes(boot[11:13], 'little')
        sectors_per_cluster = boot[13]
        reserved = int.from_bytes(boot[14:16], 'little')
        fats = boot[16]
        root_entries = int.from_bytes(boot[17:19], 'little')
        fat_sectors = int.from_bytes(boot[22:24], 'little')
        root_sectors = (root_entries*32 + bytes_per_sector - 1)//bytes_per_sector
        offset = (reserved + fats*fat_sectors + root_sectors + (first-2)*sectors_per_cluster)*bytes_per_sector
        assert first >= 2 and (last-first+1)*sectors_per_cluster*bytes_per_sector == CHUNK
        disk.seek(offset)
        assert 0 < offset <= IMAGE_BYTES-CHUNK and disk.read(CHUNK) == initial
    binding = dict(volumeLabel='IFWVIDBUF', filename='SLOT.BIN', offset=offset, bytes=CHUNK,
                   imageBytes=IMAGE_BYTES, initialSha256=hashlib.sha256(initial).hexdigest(),
                   firstCluster=first, lastCluster=last)
    (root/'video-slot.json').write_text(json.dumps(binding,indent=2)+'\n')
    return binding


class SlotReader:
    def __init__(self, resources, socket_path, *, first_attempt):
        root = Path(socket_path).resolve().parent
        self.binding = json.loads((root/'video-slot.json').read_bytes())
        self.disk = resources.enter_context((root/'video-slot.fat').open('rb', buffering=0))
        assert self.binding['bytes'] == CHUNK and os.fstat(self.disk.fileno()).st_size == IMAGE_BYTES
        self.offset = self.binding['offset']
        assert 0 < self.offset <= IMAGE_BYTES-CHUNK
        if first_attempt:
            self.read(CHUNK, self.binding['initialSha256'])

    def read(self, length, sha256):
        assert type(length) is int and 0 < length <= CHUNK
        block = os.pread(self.disk.fileno(), length, self.offset)
        assert len(block) == length and hashlib.sha256(block).hexdigest() == sha256
        return block
