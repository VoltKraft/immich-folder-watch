"""Compare the two private WiX 6.0.2 helpers on a disconnected local Windows x64 VM."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile

PINS = {
    'msvc': '88ea9573c965ea88c9476aea2da27fb34c7ebbf6e5e5f7852e7b7cf9c48b6db4',
    'mingw': 'c4b3fea5f2a9caf2ee094457fb67c59d214f53b9d6a5c59d874f2351228763d5',
}
PAYLOAD = b'isolated'
STAMP = 1704110400  # 2024-01-01 noon UTC. WiX converts the last-write time to local DOS time.


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def require_guest():
    native = runpy.run_path(str(Path(__file__).resolve().parents[2] / 'check-toolchain.py'))['native_architecture']
    require(sys.platform == 'win32' and not os.getenv('GITHUB_ACTIONS') and native() == 'x86_64',
            'Use the local Windows x64 VM')


def _exercise(tool, sample, thumbprint):
    """Run on disposable copies only. Keep the complete byte streams for the comparison."""
    folder = tool.parent
    source = folder / 'sample ü.txt'
    source.write_bytes(PAYLOAD)
    os.utime(source, (STAMP, STAMP))
    cab = folder / 'sample.cab'
    output = folder / 'output'
    output.mkdir()
    streams = {}

    def run(command, *args, lines=''):
        proc = subprocess.run([tool, command, *args], input=lines.encode(), cwd=folder, check=True,
                              capture_output=True, timeout=60)
        require(not proc.stderr, 'Unexpected diagnostic from ' + command)
        streams[command] = proc.stdout
        return proc.stdout

    made = run('smartcab', cab, '3', '1', lines=f':\r\n{source}\tSample\r\n\r\n')
    require(made == b'sample.cab\tsample.cab\tSample\r\n', 'Wrong cabinet name or token')
    cabinet = cab.read_bytes()
    require(cabinet.startswith(b'MSCF'), 'Wrong cabinet signature')
    listing = run('enumcab', cab)
    fields = re.fullmatch(rb'Sample\t8\t([0-9]{1,5})\t([0-9]{1,5})\r\n', listing)
    require(fields and all(int(v) <= 65535 for v in fields.groups()), 'Unexpected cabinet listing')
    extracted = run('extractcab', cab, output)
    require(extracted == b'Sample\r\n' and [p.name for p in output.iterdir()] == ['Sample']
            and (output / 'Sample').read_bytes() == PAYLOAD, 'Unexpected extraction')
    cert = run('certhashes', lines=f':\r\n{sample}\r\n\r\n')
    path, _, values = cert.partition(b'\t')
    require(path == str(sample).encode('ascii'), 'Wrong signed fixture path')
    match = re.fullmatch(rb'[0-9A-Fa-f]{40}\t([0-9A-Fa-f]{40})\t0x0\r\n', values)
    require(match and match[1].decode().upper() == thumbprint, 'Wrong certificate record')
    require(cab.read_bytes() == cabinet and source.read_bytes() == PAYLOAD, 'Changed cabinet or input')
    return cabinet, streams


def compare(original, candidate, signed, thumbprint):
    """Validate both helper digests before the first launch. Never execute the signed input."""
    require_guest()
    require(re.fullmatch('[0-9a-fA-F]{40}', thumbprint), 'Expected the test certificate thumbprint')
    images = {'msvc': original.read_bytes(), 'mingw': candidate.read_bytes()}
    require({k: sha(v) for k, v in images.items()} == PINS, 'Unexpected helper digest')
    fixture = signed.read_bytes()
    require(fixture.startswith(b'MZ'), 'Expected a synthetic signed PE fixture')
    results = []
    with tempfile.TemporaryDirectory(prefix='ifw-wix-') as tmp:
        sample = Path(tmp).resolve() / 'signed.exe'
        require(str(sample).isascii(), 'Use a short ASCII temporary root')
        sample.write_bytes(fixture)
        for name, image in images.items():
            folder = Path(tmp).resolve() / name
            folder.mkdir()
            tool = folder / 'wixnative.exe'
            tool.write_bytes(image)
            results.append(_exercise(tool, sample, thumbprint.upper()))
            require(tool.read_bytes() == image and sample.read_bytes() == fixture, 'Changed helper or fixture')
    require(results[0] == results[1], 'Different cabinet bytes or command output')
    cabinet, streams = results[0]
    # Compare raw bytes first. Exclude only the verified temporary path from the durable report.
    streams['certhashes'] = streams['certhashes'].split(b'\t', 1)[1]
    return dict(helpers=PINS, observerSha256=sha(Path(__file__).read_bytes()), fixtureSha256=sha(fixture),
                payloadSha256=sha(PAYLOAD), cabinetSha256=sha(cabinet), cabinetBytes=len(cabinet),
                observationsSha256={k: sha(v) for k, v in streams.items()}, installed=False,
                distributionApproved=False, host='local-windows-x64')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('original', 'candidate', 'signed'):
        parser.add_argument(name, type=Path)
    parser.add_argument('thumbprint')
    parser.add_argument('--private-report', type=Path, required=True)
    args = parser.parse_args()
    require(not args.private_report.exists(), 'Use a new report path')
    result = compare(args.original, args.candidate, args.signed, args.thumbprint)
    with args.private_report.open('xb') as report:
        report.write((json.dumps(result, indent=2, sort_keys=True) + '\n').encode())


if __name__ == '__main__':
    main()
