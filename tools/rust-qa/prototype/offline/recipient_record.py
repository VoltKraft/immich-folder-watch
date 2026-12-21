"""Bind a private x64 recipient's file observations to the e2845a6c inventory without executing programs."""
import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

REVISION = 'e2845a6cfe4b4f342c2170cfa41317ab2933a243'
SNAPSHOT = '421a22c0b2f191851dc931967d01101b86851ba5c223b00ff1e1a5f5368eceb2'
PACK = 'c9362f7900073ea3c9831a36e040575d1704c58735600c3a1982d3ae09d594ca'
PROJECTED = {
    'project.pack': PACK,
    'projected.tar': 'ea33fe3cb60640bcd7306bb6c80e68868c318432c08007b9696402f51d90513e',
    'base64-recipient.patch': 'f94e459327b1ad9375db34792a3a1cdeb6578f651a668cd2db325d1f9aab142b',
}
LINUX = [PROJECTED, PROJECTED | {
    'projected.tar': 'bd05c9b9f8aaf95576fc3deca72cd9af89f0216c3c742c225a97bfa39d92de4a',
    'fixture-recipient.patch': '02104fd6c7c377111972a0f5d6a73b2e492a83b0e8f622b3ec26953b13765e40',
    'recipient_inventory.patch': 'dd82a11e80a49694b783d100849b6a2c8bb6478f3bd230d970b04de3e9871ac2',
    'linux-fixtures.patch': '903d8901be08ea0215db4eec7cd68e1e0c4093f00c752fad49518a9a5e432e25',
}]
FACTS = {
    'facts/arm64/desktop.json': '6dddfdc4280b89e5bab4552a394d884c489a04b7be71b79e4add62c00572ee3d',
    'facts/arm64/message.json': '942057b57a41f717af96c1d3dbcf0ab9b65449a49e43233a903e640a8cf43f98',
    'facts/arm64/msi.json': 'ff9c8960b114ddd7f6b386bac3cd01cb9fed10b67d7db2e8da8ccf462c9876ed',
    'facts/arm64/starter.json': 'faeba456214dda31e365ec9d21aceb791f9a1ee07ce6d6c272bd3210d0604b2f',
    'facts/arm64/worker.json': '27420f050f22d53f960806a4edca270f4365fae9bd81d0dd182a4c970345a64e',
    'facts/x64/message.json': 'b3d0667b936be626513efad184f95e60275a821a639f6afc9ca74d80ddd2e427',
    'facts/x64/msi.json': '052ddd22895152515ad2541beef7595b7d8b589d46747d838280600ce735c75c',
}
WINDOWS = [FACTS | {'filtered.tar': 'da03ac19aaedfb1b821fef970c82ca291cce92cf0ee58268be81ef6ff894573a'},
           FACTS | {'filtered.tar': 'd4cd07858d5a425c27dfa4950544e6f4ab282f308b7cf476e2e8ca8be721a4b9'}]
BIND = [{'project.pack': PACK,
         'payload.zip': '4da7ae28120feeb39c1c636340aa8abbc323305dcc1aeb9a92f89a2454c24b80',
         'build.json': FACTS['facts/x64/msi.json'],
         'recipient_msi.py': '387916b2ef0f3353af63afe6c4e01b3bea7955cb122d045477e05376da5c3d40'}]
# The archive ID identifies the enclosing Actions ZIP. Only the named member is compared.
TRIALS = {
    '17382912534': ('rust-portable-x86_64', 'immich-folder-watch-linux-x64.tar.gz', LINUX),
    '17382583397': ('rust-flatpak-x86_64', 'immich-folder-watch.flatpak', LINUX),
    '17383615342': ('desktop-consumer-linux-x64', 'job-notebook', LINUX),
    '17382778345': ('windows-payload-x64', 'immich-folder-watch-windows-x64.zip', WINDOWS),
    '17383916296': ('private-rust-msi-x64', 'prototype.msi', BIND),
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    require(not path.is_symlink() and path.is_file() and path.stat().st_size, 'Expected a nonempty regular file')
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def encode(record):
    return (json.dumps(record, sort_keys=True, indent=2) + '\n').encode()


def observe(artifact, inputs, received, rebuilt, log, output):
    """Preserve differing hashes too. Do not copy any programs or host paths into the record."""
    _, member, profiles = TRIALS[artifact]
    names = profiles[0].keys()
    if 'projected.tar' in names:
        # Keep all patch names visible, including dangling links left by a different trial.
        names = names | {path.name for path in inputs.iterdir() if path.name.endswith('.patch')}
        require(any(names == profile.keys() for profile in profiles), 'Unexpected Linux patch selection')
    sources = {name: digest(inputs / name) for name in names}
    if 'projected.tar' in names:
        require(sources in profiles, 'Mismatched Linux source inputs')
    record = dict(artifactId=artifact, revision=REVISION, member=member, inputSha256=sources,
                  receivedSha256=digest(received), rebuiltSha256=digest(rebuilt), logSha256=digest(log))
    require(not received.samefile(rebuilt), 'Use distinct received and rebuilt files')
    require(record['logSha256'] not in {record['receivedSha256'], record['rebuiltSha256'], *sources.values()},
            'Keep trial notes separate from programs and inputs')
    with output.open('xb') as stream:
        stream.write(encode(record))


def reference(inventory, archive, artifact):
    raw = inventory.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == SNAPSHOT, 'Unexpected inventory')
    require(isinstance(artifact, str) and artifact in TRIALS, 'Unsupported candidate ID')
    name, member, _ = TRIALS[artifact]
    (run, item), = [(r, i) for r in json.loads(raw)['runs'] for i in r['artifacts'] if i['id'] == artifact]
    require(run['revision'] == REVISION and item['name'] == name, 'Unexpected inventory row')
    require(len(archive) == item['bytes'] and 'sha256:' + hashlib.sha256(archive).hexdigest() == item['digest'],
            'Wrong original program archive')
    with ZipFile(BytesIO(archive)) as original:
        require(original.namelist().count(member) == 1, 'Expected one original program member')
        with original.open(member) as program:
            expected = hashlib.file_digest(program, 'sha256').hexdigest()
    return dict(artifactId=artifact, revision=REVISION, member=member, receivedSha256=expected, rebuiltSha256=expected)


def check(inventory, archive, record, log):
    """Compare only artifact and evidence hashes. The operator must review the trial itself."""
    raw = record.read_bytes()
    data = json.loads(raw)
    require(isinstance(data, dict), 'Expected a record')
    artifact = data.get('artifactId')
    expected = reference(inventory, archive.read_bytes(), artifact)
    profiles = TRIALS[artifact][2]
    require(data.get('inputSha256') in profiles, 'Unexpected source or binding inputs')
    expected.update(inputSha256=data['inputSha256'], logSha256=digest(log))
    require(expected['logSha256'] not in {expected['receivedSha256'], *expected['inputSha256'].values()},
            'Keep trial notes separate from programs and inputs')
    require(raw == encode(expected), 'Unexpected record format or mismatched file digests')
    return dict(artifactId=artifact, recordSha256=hashlib.sha256(raw).hexdigest(), fileHashesMatched=True,
                independentRecipientVerified=False, accessVerified=False, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest='mode', required=True)
    capture = modes.add_parser('observe', help='recipient host, use a new private output file')
    capture.add_argument('artifact', choices=TRIALS)
    for name in ('inputs', 'received', 'rebuilt', 'log', 'output'):
        capture.add_argument(name, type=Path)
    verify = modes.add_parser('check', help='operator host, original Actions ZIP and private record')
    for name in ('inventory', 'archive', 'record', 'log'):
        verify.add_argument(name, type=Path)
    args = vars(parser.parse_args())
    if args.pop('mode') == 'observe':
        observe(**args)
    else:
        print(json.dumps(check(**args), sort_keys=True))
