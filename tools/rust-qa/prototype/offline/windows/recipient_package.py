"""Reconstruct the two private e2845a6c Windows payloads and compare the MSI recipes."""
import binascii
import hashlib
import io
import json
from pathlib import Path
import runpy
import struct
import subprocess
import sys
import uuid
from zipfile import ZipFile

REVISION = 'e2845a6cfe4b4f342c2170cfa41317ab2933a243'
ROOT = Path('/scratch/rebuild/project')
PROTO = ROOT / 'tools/rust-qa/prototype'
KIT = Path('/scratch/kit')
INPUTS = Path('/inputs')
PINS = {
    'arm64/desktop.json': '6dddfdc4280b89e5bab4552a394d884c489a04b7be71b79e4add62c00572ee3d',
    'arm64/message.json': '942057b57a41f717af96c1d3dbcf0ab9b65449a49e43233a903e640a8cf43f98',
    'arm64/msi.json': 'ff9c8960b114ddd7f6b386bac3cd01cb9fed10b67d7db2e8da8ccf462c9876ed',
    'arm64/starter.json': 'faeba456214dda31e365ec9d21aceb791f9a1ee07ce6d6c272bd3210d0604b2f',
    'arm64/worker.json': '27420f050f22d53f960806a4edca270f4365fae9bd81d0dd182a4c970345a64e',
    'x64/message.json': 'b3d0667b936be626513efad184f95e60275a821a639f6afc9ca74d80ddd2e427',
    'x64/msi.json': '052ddd22895152515ad2541beef7595b7d8b589d46747d838280600ce735c75c',
}


PAYLOADS = {
    'x64': '4da7ae28120feeb39c1c636340aa8abbc323305dcc1aeb9a92f89a2454c24b80',
    'arm64': '7f112f918f25f0c2a1ad2877329d426a13b6844d723c327ca901c59b86b53c4d',
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def records(folder):
    result = {}
    for name, pin in PINS.items():
        path = folder / name
        require(path.is_file() and not path.is_symlink(), 'Missing regular record ' + name)
        data = path.read_bytes()
        require(sha(data) == pin, 'Wrong record ' + name)
        result[name] = data
    return result


def identity(arch, revision, family, target, facts):
    # Reconstruct the packaging identity. Only the version comes from the authenticated receipt.
    require(arch in ('x64', 'arm64') and revision == REVISION == facts['revision']
            and facts['architecture'] == arch and facts['version'] == '0.2.2526'
            and facts['sha256'] == facts['repeatedSha256'], 'Different double-build receipt')
    return dict(revision=revision, architecture=arch, target=target, experimental=arch == 'arm64',
                upgradeCode=str(family), version=facts['version'],
                productCode='{' + str(uuid.uuid5(family, 'product ' + revision)).upper() + '}')


ORIGINAL_VENDOR = '5beb13199662f9f654c636124bbb149feac3a723ef7c0e2d035f479f2e55de02'
REDUCED_VENDOR = 'adbbb53211d380ec9862c22434c06ee02b643b6d570b44ae47f0f453bdd9c1f7'


def compare_program(image, fresh, original, normalize, key, *, reduced=False):
    # Allow the exact replacement registry only on the two recipient editor builds.
    expected = original
    if reduced and key == 'executableSha256':
        require(original['registryReceiptSha256'] == ORIGINAL_VENDOR, 'Different historical registry')
        expected = dict(original, registryReceiptSha256=REDUCED_VENDOR)
    digest = sha(image)
    require(fresh['revision'] == original['revision'] == REVISION
            and digest == original[key] == fresh[key] == fresh['gnullvm']['replaySha256']
            and normalize(fresh) == normalize(expected), 'Different program, replay or link inputs')
    return dict(sha256=digest, identicalReceipt=fresh == original)


def support(folder, arch, event, guard):
    import candidate
    import named_imports as named
    import process_guard
    import rebuild_imports as rust
    import test_named_imports as spec
    import windows_codegen

    host = ROOT / 'artifacts/rust/toolchain'
    for name, pin in rust.HOST.items():
        rust.checked(host / name, pin)
    target = rust.TARGETS[arch]
    pin = json.loads((ROOT / 'rust/toolchain-inputs.json').read_bytes())['targets'][target]['rust-std']['sha256']
    rust.metadata(rust.checked(INPUTS / (target + '.tar.xz'), pin), target, folder)
    for name, crate, kind, source, table in [
            (named.STARTER, 'ifw_windows_portable_start', 'bin', ROOT / 'rust/apps/windows-portable-start/main.rs',
             spec.STARTER),
            (named.GUARD, 'ifw_process_guard', 'lib', PROTO / 'msi/process_guard.rs', spec.GUARD)]:
        obj = folder / (crate + '.obj')
        env = {'TMPDIR': str(folder)}
        subprocess.run([host / 'bin/rustc', '--sysroot', folder, '--edition=2024', '--crate-name', crate,
                        '--crate-type', kind, '--target', target, '--emit=obj', '-Cpanic=abort', '-Copt-level=2',
                        *windows_codegen.arguments(ROOT)[0], '-o', obj, source], env=env, check=True)
        named.link(host / rust.LLD, arch, obj, folder / name, source, table, env)
    process_guard.verify_guard(folder / named.GUARD, arch, guard)
    message = candidate.MESSAGE
    resources = folder / 'message-resource'
    resources.mkdir()
    (resources / 'compiler.json').write_bytes(event)
    (resources / 'Messages.res').write_bytes(message['resource']((ROOT / message['SOURCE']).read_bytes()))
    subprocess.run([host / rust.LLD, *message['command'](target)[1:]], cwd=resources, check=True)
    require(sha((resources / message['DLL']).read_bytes()) == message['IMAGES'][arch], 'Different message DLL')


def deflate(data):
    # The archived Actions uploads used Node's zlib, which differs from the host Python's.
    return subprocess.check_output(['/node', '-e',
        'process.stdout.write(require("node:zlib").deflateRawSync(require("node:fs").readFileSync(0)))'],
        input=data, timeout=60)


def stream_zip(entries):
    """Reproduce the original streaming ZIP headers, member order and DOS timestamps."""
    body, directory = bytearray(), bytearray()
    for name, minute, second, data in entries:
        encoded = name.encode('ascii')
        compressed = deflate(data)
        # 2026-12-20 at 19:mm:ss UTC, deflate with a trailing size descriptor.
        date = ((2026 - 1980) << 9) | (12 << 5) | 20
        time = (19 << 11) | (minute << 5) | (second // 2)
        header = struct.pack('<5H', 20, 8, 8, time, date)
        sizes = struct.pack('<III', binascii.crc32(data), len(compressed), len(data))
        lengths = struct.pack('<HH', len(encoded), 0)
        directory += struct.pack('<IH', 0x02014b50, 0x032d) + header + sizes + lengths
        directory += struct.pack('<HHHII', 0, 0, 0, 0x81a40020, len(body)) + encoded
        body += struct.pack('<I', 0x04034b50) + header + bytes(12) + lengths + encoded
        body += compressed + struct.pack('<I', 0x08074b50) + sizes
    end = struct.pack('<IHHHHIIH', 0x06054b50, 0, 0, len(entries), len(entries), len(directory), len(body), 0)
    return bytes(body + directory + end)


def payload(arch, folder, archive, guard):
    second = 52 if arch == 'x64' else 50
    entries = [(name, 19, second, (folder / name).read_bytes())
               for name in ('message-resource/ImmichFolderWatchMessages.dll', 'message-resource/compiler.json')]
    entries.insert(0 if arch == 'x64' else 2, (archive.name, 19, second - 4, archive.read_bytes()))
    entries.append(('process-guard/compiler.json', 19, second, (json.dumps(guard, indent=2, sort_keys=True) + '\n').encode()))
    entries.append(('process-guard/process-guard.dll', 19, second, (folder / 'process-guard.dll').read_bytes()))
    if arch == 'x64':
        entries.append(('windows-package.json', 20, 2, (KIT / 'reference/portable-package.json').read_bytes()))
    result = stream_zip(entries)
    require(sha(result) == PAYLOADS[arch], 'Different Actions payload')
    with ZipFile(io.BytesIO(result)) as check:
        require(check.testzip() is None, 'Unreadable payload')
    with (Path('/out') / f'payload-{arch}.zip').open('xb') as out:
        out.write(result)
    return sha(result)


def reconstruct(arch, data):
    import candidate
    import inventory
    import named_imports as named

    folder = Path('/scratch') / arch
    folder.mkdir()
    facts = json.loads(data[f'{arch}/msi.json'])
    support(folder, arch, data[f'{arch}/message.json'], facts['processGuard'])
    normalize = runpy.run_path(str(KIT / 'replay.py'))['comparable_receipt']

    def original(role):
        if arch == 'x64':
            return (KIT / 'reference' / (role + '.json')).read_bytes()
        return data[f'{arch}/{role}.json']

    reduced = (KIT / 'recipient-vendor.json').is_file()
    if reduced:
        require(sha((KIT / 'recipient-vendor.json').read_bytes()) == REDUCED_VENDOR, 'Different recipient registry')
    programs = {}
    for role, name, receipt, key in [
            ('desktop', 'immich-folder-watch.exe', 'compiler.json', 'executableSha256'),
            ('worker', 'immich-folder-watch-worker.exe', 'build.json', 'sha256')]:
        fresh = INPUTS / arch / ('prototype-' + role)
        image = (fresh / name).read_bytes()
        reference = original(role)
        programs[role] = compare_program(image, json.loads((fresh / receipt).read_bytes()),
                                         json.loads(reference), normalize, key, reduced=reduced)
        with ZipFile(folder / (role + '.zip'), 'x') as out:
            out.writestr(name, image)
            out.writestr(receipt, reference)
            if role == 'worker':
                out.write(folder / named.STARTER, named.STARTER)
                out.writestr('launcher-compiler.json', original('starter'))
    review = ROOT / 'artifacts/rust/combined-profile/runs/candidate/inventory.json'
    subprocess.run([sys.executable, '-B', PROTO / 'package.py', 'windows-' + arch,
                    '--desktop', folder / 'desktop.zip', '--worker', folder / 'worker.zip',
                    '--notices', review, '--output', folder], check=True)
    prefix = 'immich-folder-watch-windows-' + arch
    archive = folder / (prefix + '.zip')
    require(sha(archive.read_bytes()) == facts['archiveSha256'], 'Different portable ZIP')
    with ZipFile(archive) as package:
        notices = sha(package.read(prefix + '/third-party-notices.zip'))
    require(notices == facts['files']['third-party-notices.zip'], 'Different notices')
    # Preserve the builder bytes, which contribute to the package code.
    candidate.identity = lambda a, r: identity(a, r, candidate.FAMILIES[a], candidate.TARGETS[a], facts)
    recipe = inventory.windows_recipe(folder, arch, REVISION, facts['processGuard'], private=True)
    require(recipe == {k: v for k, v in facts.items() if k not in ('sha256', 'repeatedSha256')},
            'Different private MSI recipe')
    return dict(payloadSha256=payload(arch, folder, archive, facts['processGuard']),
                recipientVendorSha256=REDUCED_VENDOR if reduced else ORIGINAL_VENDOR,
                archiveSha256=recipe['archiveSha256'], noticesSha256=notices, programs=programs,
                version=recipe['version'], packageCode=recipe['packageCode'], msiRecipeMatched=True,
                msiRebuilt=False, distributionApproved=False)


def main():
    require(Path.cwd() == ROOT and sys.flags.isolated and sys.dont_write_bytecode, 'Use recipient_build.sh')
    data = records(INPUTS / 'facts')
    sys.path.insert(0, str(PROTO / 'msi'))
    result = {arch: reconstruct(arch, data) for arch in ('x64', 'arm64')}
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
