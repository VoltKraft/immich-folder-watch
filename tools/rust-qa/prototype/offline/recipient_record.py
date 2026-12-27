"""Bind a private x64 recipient's file observations to the e2845a6c inventory without executing programs."""
import argparse
import codecs
import hashlib
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

OBSERVER = Path(__file__).resolve()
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
    'linux-fixtures.patch': 'b18b9a5a4c0f7c932a1668508a0afb9f92e71dccdea7ff3dc0bb3cd19193c353',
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
# Keep the public reconstruction distinct from both historical source transfers.
PUBLIC_LINUX = {'kit/' + name: value for name, value in LINUX[1].items()} | {
    'kit/LICENSE': '8486a10c4393cee1c25392769ddd3b2d6c242d6ec7928e1414efff7dfb2f07ef',
    'kit/rebuild_public.sh': 'ddd3c35b8d9722a92e9e0380204f4b4c09b46b58092374a166d62bb46610e0a9',
    'kit/SHA256SUMS': 'e6a0cca77776ff3fcb87d1687af25a3cfd4ead02773a4b6b38de9cda4137949d',
    'public_inputs.py': 'f7d20e619b17f2253c167966a847511260749de49b714c3dd9a5f26a3d336442',
    'inputs.json': '168db92d7537aa04508c75c64dfe2247619aa9a99fcf1eb822d32b41c4eef80d',
    'stage.json': 'd1dd85c15bc5c65e366c98b0ec3afbd2f2c0fa3a4ba624bfc1a4f110d7f172bc',
}
PUBLIC_WINDOWS = PUBLIC_LINUX | {
    'windows/public_pair.sh': '87a9c5e89db7381bedd179930be3b048e08a19fc6a5fb2074fee091d6eba3b2f',
    'windows/public_payload.py': '697dde2cfb9e7155db3100301aa6fcac280d07bcf3084ab60b9d5ce25222a665',
    'windows/recipient_package.py': 'f57b1213ba1e8027428eccfc8af49acdbeb32f6913552ddcbbce7eb708965c0e',
    'pair/prototype-desktop/compiler.json': '9a49c1d8571c9e84c16800aa485f36b4a977ec812635f2429419b035f64ca49d',
    'pair/prototype-desktop/immich-folder-watch.exe': '5ff9d19cdd3b6fd421b46a47b9e4fb279ecc42e04dd8a9461514fa2894566cee',
    'pair/prototype-worker/build.json': 'fec9f8db5917f8717f11c3b47450af41dddc1ace6599e7644372ad42da3cc38b',
    'pair/prototype-worker/immich-folder-watch-worker.exe':
        '9444853429e7428a52d0312e5ec0cdff3b7176eb0f0edbea686812d401008f33',
    'out/payload-x64.zip': BIND[0]['payload.zip'],
    'out/historical-build.json': BIND[0]['build.json'],
    'out/comparison.json': '41ee9a30d227be8c7c71d58d5b60b825a46a10df58db5754d3466d6b4890cb3d',
}
PUBLIC = {
    '17382912534': PUBLIC_LINUX, '17382583397': PUBLIC_LINUX, '17383615342': PUBLIC_LINUX,
    '17382778345': PUBLIC_WINDOWS,
    # MSI-only recipients compare their actual installer. Bind the source rebuild
    # and the four files supplied to the offline Windows guest to the same record.
    '17383916296': PUBLIC_WINDOWS | {'binding/' + name: value for name, value in BIND[0].items()},
}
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


def copied_evidence(raw):
    """Recognize complete private records and known JSON inputs, not excerpts in a narrative."""
    try:
        data = json.loads(raw.decode('utf-8-sig'))
    except (ValueError, RecursionError):
        return False
    if not isinstance(data, dict):
        return False
    fields = {'artifactId', 'revision', 'member', 'inputSha256', 'receivedSha256', 'rebuiltSha256', 'logSha256'}
    if fields == data.keys():
        return True
    result = {'artifactId', 'recordSha256', 'fileHashesMatched', 'independentRecipientVerified',
              'accessVerified', 'distributionApproved'}
    if result == data.keys() or (result | {'sdkReceiptMatched', 'supplementSha256'}) <= data.keys():
        return True
    if {'publicRecordSha256', 'sdkReceiptSha256', 'sdkInputMapSha256', 'rawPackSha256'} <= data.keys():
        return True
    # Whole, reduced and diagnostic SDKs differ in optional fields and pack contents.
    if {'sourceRevision', 'sourceSha256', 'generatorSha256', 'sdkExecuted', 'managed',
        'native', 'package', 'msiBuilt', 'signed'} <= data.keys():
        return True
    # Native Windows records can have CRLF. Compare both encodings after parsing.
    try:
        normalized = encode(data)
    except RecursionError:
        return False
    pins = {*PUBLIC_WINDOWS.values(), *FACTS.values()}
    return any(hashlib.sha256(value).hexdigest() in pins
               for value in (normalized, normalized.replace(b'\n', b'\r\n')))


def notes_digest(path):
    """Validate the reviewed text while hashing the exact bytes, including any BOM and CRLF."""
    require(not path.is_symlink() and path.is_file(), 'Expected regular trial notes')
    digestor = hashlib.sha256()
    decoder = codecs.getincrementaldecoder('utf-8-sig')()
    content = False
    sample = bytearray()
    limit = 131072  # Includes the full compiler records, input index and native diagnostics.
    with path.open('rb') as stream:
        while chunk := stream.read(65536):
            if len(sample) <= limit:
                sample.extend(chunk)
            text = decoder.decode(chunk)
            require('\0' not in text, 'Expected UTF-8 trial notes without NUL')
            content |= bool(text.strip())
            digestor.update(chunk)
    decoder.decode(b'', final=True)
    require(content, 'Expected nonempty UTF-8 trial notes')
    value = digestor.hexdigest()
    require(value not in {digest(OBSERVER), '341f608d0c469092654e6d2193a4cd0fd4b6117cb018ae41eac185829ea98514'},
            'Keep trial notes separate from the observer')
    require(len(sample) > limit or not copied_evidence(sample), 'Keep trial notes separate from evidence')
    return value


def encode(record):
    return (json.dumps(record, sort_keys=True, indent=2) + '\n').encode()


def public_files(inputs, expected):
    """Only traverse expected directories. Reject links and leftovers from a different trial."""
    # Compare exact manifest names even on Windows, where Path equality folds case.
    directories = {parent.as_posix() for name in expected for parent in Path(name).parents}
    pending = [Path('.')]
    sources = {}
    while pending:
        relative = pending.pop()
        folder = inputs / relative
        require(not folder.is_symlink() and not folder.is_junction() and folder.is_dir(),
                'Expected a public trial directory')
        for path in folder.iterdir():
            child = relative / path.name
            name = child.as_posix()
            if name in directories:
                pending.append(child)
            else:
                require(name in expected, 'Unexpected public trial file')
                sources[name] = digest(path)
    require(sources == expected, 'Incomplete or mismatched public inputs')
    return sources


def historical_files(inputs, profiles):
    names = profiles[0].keys()
    for parent in {p for name in names for p in Path(name).parents}:
        folder = inputs / parent
        require(not folder.is_symlink() and not folder.is_junction() and folder.is_dir(),
                'Expected a direct source directory')
    if 'projected.tar' in names:
        # Keep all patch names visible, including dangling links left by a different trial.
        names = names | {path.name for path in inputs.iterdir() if path.name.casefold().endswith('.patch')}
        require(any(names == profile.keys() for profile in profiles), 'Unexpected Linux patch selection')
    sources = {name: digest(inputs / name) for name in names}
    if 'projected.tar' in names:
        require(sources in profiles, 'Mismatched Linux source inputs')
    return sources


def observe(artifact, inputs, received, rebuilt, log, output, public=False):
    """Preserve differing hashes too. Do not copy any programs or host paths into the record."""
    _, member, profiles = TRIALS[artifact]
    if public:
        require(artifact in PUBLIC, 'Unsupported public trial')
        require(not output.parent.resolve(strict=True).is_relative_to(inputs.resolve(strict=True)),
                'Keep the record outside the public input directory')
        sources = public_files(inputs, PUBLIC[artifact])
    else:
        sources = historical_files(inputs, profiles)
        require(not (output.name.casefold().endswith('.patch') and 'projected.tar' in sources
                     and output.parent.samefile(inputs)), 'Keep the record outside the Linux patch selection')
    record = dict(artifactId=artifact, revision=REVISION, member=member, inputSha256=sources,
                  receivedSha256=digest(received), rebuiltSha256=digest(rebuilt), logSha256=notes_digest(log))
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


def check(inventory, archive, record, log, public=False):
    """Compare only artifact and evidence hashes. The operator must review the trial itself."""
    raw = record.read_bytes()
    data = json.loads(raw)
    require(isinstance(data, dict), 'Expected a record')
    artifact = data.get('artifactId')
    expected = reference(inventory, archive.read_bytes(), artifact)
    if public:
        require(artifact in PUBLIC, 'Unsupported public trial')
        profiles = [PUBLIC[artifact]]
    else:
        profiles = TRIALS[artifact][2]
    require(data.get('inputSha256') in profiles, 'Unexpected source or binding inputs')
    expected.update(inputSha256=data['inputSha256'], logSha256=notes_digest(log))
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
    for command in (capture, verify):
        command.add_argument('--public', action='store_true', help='require the complete public reconstruction files')
    args = vars(parser.parse_args())
    if args.pop('mode') == 'observe':
        observe(**args)
    else:
        print(json.dumps(check(**args), sort_keys=True))
