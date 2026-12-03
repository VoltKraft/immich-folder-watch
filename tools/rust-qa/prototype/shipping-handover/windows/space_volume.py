"""Create a bounded, marked NTFS USB image for a disposable Windows reserve trial."""
import argparse
import errno
import hashlib
import json
import os
from pathlib import Path
import secrets
import struct
import subprocess
import tempfile

LABEL = 'IFWRESERVE'
MARKER = 'ifw-space-volume.json'
DISK = 1152 << 20
START = 2048


def create(image):
    if image.exists():
        raise FileExistsError(image)
    with tempfile.TemporaryDirectory(dir=image.parent) as temp, (Path(temp) / 'disk.raw').open('xb') as disk:
        disk.truncate(DISK)
        partition = Path(temp) / 'partition'
        size = DISK - START * 512
        token = secrets.token_hex(16)
        with partition.open('xb') as volume:
            volume.truncate(size)
        subprocess.run(['mkntfs', '-Q', '-F', '-I', '-L', LABEL, '-s', '512', '-c', '4096',
                        '-p', str(START), '-H', '255', '-S', '63', partition], check=True, capture_output=True)
        marker = Path(temp) / MARKER
        marker_content = (json.dumps(dict(purpose='IFW Windows reserve trial', token=token)) + '\n').encode()
        marker.write_bytes(marker_content)
        subprocess.run(['ntfscp', partition, marker, '/' + MARKER], check=True, capture_output=True)
        assert subprocess.check_output(['ntfscat', partition, '/' + MARKER]) == marker.read_bytes()
        mbr = bytearray(512)
        mbr[440:444] = secrets.token_bytes(4)
        mbr[446:462] = struct.pack('<B3sB3sII', 0, bytes.fromhex('feffff'), 7, bytes.fromhex('feffff'),
                                   START, size // 512)
        mbr[-2:] = b'\x55\xaa'
        disk.write(mbr)
        disk.flush()
        with partition.open('rb') as src:
            boot = src.read(512)
            assert boot[3:11] == b'NTFS    ' and int.from_bytes(boot[28:32], 'little') == START
            offset = 0
            while offset < size:
                try:
                    data = os.lseek(src.fileno(), offset, os.SEEK_DATA)
                except OSError as error:
                    if error.errno != errno.ENXIO:
                        raise
                    break
                end = os.lseek(src.fileno(), data, os.SEEK_HOLE)
                while data < end:
                    written = os.copy_file_range(src.fileno(), disk.fileno(), min(end-data, 8 << 20),
                                                 offset_src=data, offset_dst=START*512+data)
                    if not written:
                        raise OSError('Incomplete NTFS image copy')
                    data += written
                offset = end
        os.fsync(disk.fileno())
        os.link(disk.name, image)
    return dict(label=LABEL, token=token, diskBytes=DISK, partitionBytes=size,
                markerSha256=hashlib.sha256(marker_content).hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image', type=Path)
    args = parser.parse_args()
    print(json.dumps(create(args.image), indent=2))
