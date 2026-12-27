"""Compile the archived Windows package and fingerprint the COFF inputs of its final link."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tempfile
import tomllib

CONTROL = '589014bd62d2fed1c67958b826e7429aeced0bf1'
DISCONNECT = 'd0e8d92e854256ad7416fcade700aa41049c9293'
PREVIOUS = 'bcb582c189ec9a4f81e98ce75241614e716cdd5d'
DIRECTORY_RECHECK = '6db1b8ece884a478711654c55f791936b1730699'
EXCLUDED_SHUTDOWN = '56a250079d0ebbe4f2751c9714648ad801ea706e'
SOURCE_BUILT = '0caf81653c615fa148419f7e68d19b46aa8a39ba'
CANDIDATE = '07e3a7efc245916cccf2236985b6cb91d56fd93c'
TARGET = 'x86_64-pc-windows-msvc'
LINKER = '9f3aa9de13df67e33628e552f0560d72923b45d7c9f81f9f3cd2b8191f3c8e62'
BINARIES = {'worker': 'immich-folder-watch-worker.exe', 'desktop': 'immich-folder-watch.exe'}
IMAGES = {
    SOURCE_BUILT: {
        'worker': 'ca9d1eacad337726b5243a07c24b0c4e1f1d0346df868b20873471e11505573d',
        'desktop': 'b967de412aea1b4e87f00f6360903e79b88ce797dc7e7a5614092b9d8a9e7859',
    },
    CONTROL: {
        'worker': '9aa45e395d6d6195ca79dd4a98bf2add2f6ad0a1208cc12ff8a48be8d6223caa',
        'desktop': '9c31f2f63b5fc31d95afa62ac4980f6e78d397708130a1bbbfcbb7014183fff9',
    },
    CANDIDATE: {
        'worker': 'bde4a2757a3d10119f9241c9fe38fca0ac475712a20dc05be27e95b72d42c5c3',
        'desktop': 'b07cea3074b0fab14cc95c02c14f0fb63d4d0756b1a2a166655fda0856e78fb7',
    },
    EXCLUDED_SHUTDOWN: {
        'worker': '9968a6bf89d1e1f1a1b638b643bfac52c52ab389c3c60d5d4e1413851bd524b5',
        'desktop': '8a02933b2546016046c84fba47f67fd2fc70b62309cf430f055b0ac0fc7a8187',
    },
    DIRECTORY_RECHECK: {
        'worker': '0fe65de4ab8369c105112d2722c47b6386e1bc6b355e018cf8ea9e4f60e4b342',
        'desktop': '062f36e94e5b705c6afd0fb4da079d0ea857d9494562cc090256be74e813c372',
    },
    PREVIOUS: {
        'worker': '0fe65de4ab8369c105112d2722c47b6386e1bc6b355e018cf8ea9e4f60e4b342',
        'desktop': '84d86a7336612bc10271ea706df5b6d8132988cb2d9893e7d87c6fac24cefdca',
    },
    DISCONNECT: {
        'worker': '0fe65de4ab8369c105112d2722c47b6386e1bc6b355e018cf8ea9e4f60e4b342',
        'desktop': '9ca34d410d71216da2b5d1726f4ce621577dfbef13825fc96757af8f5befaf83',
    },
}
RECEIPTS = {
    SOURCE_BUILT: {
        'worker': 'df2043b0ea61a0afe50d2192ee732cc972381b2c61fbc4d2bd265a3eb82e390c',
        'desktop': '43b94eed9434c367c6e6371864065634afed95bc35f2844501f8017f70e70421',
    },
    CANDIDATE: {
        'worker': '191b51544bb41aff19dc51850d29ab0d7a39df3f66f23e4ba1fd39afff6354b5',
        'desktop': '5fb6bd0745f3ef98473b6a4119fe9aecb2d5678e782cf68eadeb9c1bc2eea0ec',
    },
    EXCLUDED_SHUTDOWN: {
        'worker': '103f7ae09e00ce92879fb8fc1857fd2ea608a327ba78f70caeb96091d2f07724',
        'desktop': 'd78f40c89cc089421017a5b48ab2df104d0d5290d0bddcae0a92cf605110f012',
    },
    DIRECTORY_RECHECK: {
        'worker': '46f3ca514ac2071f93538c03c8c0081c3ebb666732f97df61419582806295b42',
        'desktop': '0d32b93187731cb1d6a49598411f6caced72012074ac25f2752fa865f8bee86b',
    },
    PREVIOUS: {
        'worker': '36a960b2a200f9acd15721cbe52c7e5f7b8f9af83215bffc20d91eccaf9ca399',
        'desktop': 'd483d769d2a86a6dd01b4f44603a1da1ff93e65c9ae054a64a9a64a7bfd747c3',
    },
    DISCONNECT: {
        'worker': '876d902a4dc8981b3925682c94f2b47dd7f114872ca006ad621e75f7788fbc3b',
        'desktop': '10d2176c1a2aebfbe056b768b35a16432c6ffedd353446299764c366d2340fb4',
    },
}
RECEIPT_CONTENTS = {
    SOURCE_BUILT: {
        'worker': '5eaa465d29549f771dfeeb39cf687fd3343b7264678fc812b3ef5b394eca3129',
        'desktop': 'cb7513aff2716eb8a628517b8daabd137896417e00da90728e0e762ec7df3a9a',
    },
    CANDIDATE: {
        'worker': '09d8d9048553ee5f2dcf66daf7ed23329abe372b0e9acadc15b9f1cefa2eea09',
        'desktop': 'e1da69fbc8a717cdfc38b10ad9ff61493fb30d06ed07333c906afbd17083ecb8',
    },
    EXCLUDED_SHUTDOWN: {
        'worker': '4a17ce05f748d83e4eda04df6190090a7d700c4f792369715505473f716cedf5',
        'desktop': 'c7af43bb424f4d82a899cc7cb7626ac9cf15966d572d9de87941210fd58fc632',
    },
    DIRECTORY_RECHECK: {
        'worker': 'eb278cf7b1d2a04a8443801e695614ba970ef41dc1997c53b4d861a55a71ddc8',
        'desktop': '2779a1dca5ae06bc1533dc013dc4072cc3a22bf07a40ded74777c6ba142c2c8c',
    },
    PREVIOUS: {
        'worker': '57a5cc58f4a7428a547211cfefd5b9ebf9cc3d1830548ddf8909708d624b9537',
        'desktop': 'd803e7a7ffc083f4b5d65950da4b8e0d35534a91f4870a6e60ee39844ed0df06',
    },
    DISCONNECT: {
        'worker': '9086cb26b3382ff032c9e9e4d2e4eb45717bdd10502fed9779317f7e46d93ee4',
        'desktop': 'a2c9fc4066b3078a9b177e42538d527c3f3a3983910c3653081702383eddfe05',
    },
}
SOURCE = {
    SOURCE_BUILT: {
        'run': 50535361290,
        'compilerArtifactId': 17329800359,
        'compilerArchiveSha256': '7fd1a7cf3fa78fb726fa4a42527ff5bf62f87e9923b284aff954b212a1d438e5',
        'payloadArtifactId': 17328983460,
        'payloadArchiveSha256': '1404bdeb8a18fb6f635ae5edcec5f099413b28d25f5bfab504a2575e5e4e16fb',
        'packageSha256': '018fc3ae3b3668e01b55553a065157d7dc416f565f2c3716f7a932fe328a1348',
    },
    CANDIDATE: {
        'run': 50489928554,
        'compilerArtifactId': 17310798243,
        'compilerArchiveSha256': '46ecb0062cf4c0385d50bee3376d42ef50a53b4681167ea01a93e352c706e960',
        'payloadArtifactId': 17311207766,
        'payloadArchiveSha256': '6ea24aaa9b09eebe05bbb82a6e593a7f6fe8cf8332a5540d3b1657faaa2381e4',
        'packageSha256': 'b18bc0836512834a78d5a35eb29cf0c9218e8fcb8c8ff4de5e815f67096d609f',
    },
    EXCLUDED_SHUTDOWN: {
        'run': 50349548914,
        'compilerArtifactId': 17250857423,
        'compilerArchiveSha256': 'e2382d0cfaa17589025533ef0d99b6f1e5200c79cfe75e037d30a11cafae4a8a',
        'payloadArtifactId': 17251527343,
        'payloadArchiveSha256': 'b8989d898b1a75e0a8167c0921d9acd428cc012ce35cf13d6e78770e0715cd23',
        'packageSha256': '0bd25c8d00eb58db765de5901c22c75f07f0e577ca781bdd97d5d9b2dd1ff0ee',
    },
    DIRECTORY_RECHECK: {
        'run': 50237958281,
        'compilerArtifactId': 17201216125,
        'compilerArchiveSha256': '38023af0b56842b7417ed52455910b9a948fe1538077e5e574d4c14946547c27',
        'payloadArtifactId': 17200902161,
        'payloadArchiveSha256': '33a922a7c9175df11c4265d138cd4b760a26fe3dd899aea911689d0703b0195a',
        'packageSha256': '08a3b72167a356a07083cd7f862f8a119dfdd76bd64f27dab86ec1a6b209076d',
    },
    PREVIOUS: {
        'run': 50179344517,
        'compilerArtifactId': 17175985070,
        'compilerArchiveSha256': '6df39ece327246504a0c5ea975df4a8021693b0bf00351a2c8b3586f92c6f82b',
        'payloadArtifactId': 17173899397,
        'payloadArchiveSha256': '0fe0eaf9e469312123798a37215f7d19dd704a39b5ee93c15c629f6da9a522f9',
        'packageSha256': 'f59827ff29f951bce0e74f66c2f27be5fd320954bd9a6b9d9e77127c84b2260f',
    },
    DISCONNECT: {
        'run': 50066321065,
        'compilerArtifactId': 17123908561,
        'compilerArchiveSha256': 'fbba3fff4398c39ff9838b2b59cbd529462f5f2dc6b917f327c8949f46e2d9ce',
        'payloadArtifactId': 17123088392,
        'payloadArchiveSha256': 'b3094ee36bc4b0d3293f0b456b534ae0c95e70392bff45a29cbcbe0fe49a3c25',
        'packageSha256': '46cf2230a718d278574aa541a8336fa477cf81d9b77522676f19ccd8e99fcd8b',
    },
}


def repeated_targets(units):
    libraries = [u for u in units['units'] if u['compiledFor'] == [TARGET] and u['kinds'] == ['lib']]
    counts = Counter(u['targetName'] for u in libraries)
    return {(u['targetName'], u['package']): u['features'] for u in libraries if counts[u['targetName']] > 1}


def cargo_archives(messages, directory, units):
    """Match the cached Cargo reports by full registry ID, target, features and actual Rlib bytes."""
    wanted = repeated_targets(units)
    expected = {(name, 'registry+https://github.com/rust-lang/crates.io-index#' + key.replace(' v', '@')): key
                for name, key in wanted}
    if not messages or messages[-1] != {'reason': 'build-finished', 'success': True}:
        raise ValueError('Missing successful Cargo result')
    directory = directory.resolve()
    result = {}
    for message in messages:
        if message['reason'] != 'compiler-artifact' or message['target']['kind'] != ['lib']:
            continue
        name, identity = message['target']['name'], message['package_id']
        key = expected.get((name, identity))
        if not key:
            continue
        paths = [Path(p) for p in message['filenames'] if p.endswith('.rlib')]
        paths = [p for p in paths if p.parent.resolve().is_relative_to(directory)]
        if not paths:  # Cargo can also supply a host unit for this package.
            continue
        if (len(paths) != 1 or key in result or message['fresh'] is not True or message['profile']['test']
                or sorted(message['features']) != wanted[name, key]):
            raise ValueError('Wrong, stale or repeated target library for ' + key)
        path, = paths
        # Cargo 1.100 places each dependency under build/<package>/<hash>/out.
        package, _ = key.rsplit(' v', 1)
        match = re.fullmatch('lib' + re.escape(name) + r'-([0-9a-f]{16})\.rlib', path.name)
        if (not match or path.parent.resolve() != directory/package/match[1]/'out'
                or path.is_symlink() or not path.is_file()):
            raise ValueError('Unexpected Cargo output for ' + key)
        with path.open('rb') as stream:
            result[key] = dict(targetName=name, packageId=identity, library=path.name,
                               sha256=hashlib.file_digest(stream, 'sha256').hexdigest())
    if not wanted or result.keys() != set(expected.values()):
        raise ValueError('Incomplete repeated Cargo targets')
    return result


def read_artifacts(root, role, env, receipt, revision):
    # The archived compiler consumes Cargo's filenames without saving them. Query its
    # warm target directory before any consumer build or cleanup. Never replace link.tar.
    from prototype import windows_codegen
    recorded = json.loads(receipt.read_bytes())
    if revision not in SOURCE or recorded['revision'] != revision:
        raise ValueError('Wrong compiler receipt for cached Cargo query')
    target = Path(env['CARGO_TARGET_DIR'])
    worker = role == 'worker'
    cwd = root/'rust' if worker else root
    command = ['cargo', 'build', '--frozen', '--release']
    vendor = None
    if worker:
        command += ['-p', 'immich-folder-watch', '--bin', 'immich-folder-watch-worker', '--target', TARGET]
    else:
        config = tomllib.loads((Path(env['CARGO_HOME'])/'config.toml').read_text(encoding='utf-8'))
        vendor = Path(config['source']['combined-review']['directory'])
        command += ['--target', TARGET, '--manifest-path', str(root/'rust/desktop/Cargo.toml')]
    prepared, _, _, _ = windows_codegen.release(env, target=TARGET, target_dir=target, gui_vendor=vendor)
    prepared.pop('LLD_REPRODUCE', None)
    if not worker:
        prepared['IFW_BUILD_REVISION'] = revision
    output = subprocess.check_output([*command, '--message-format=json-render-diagnostics'], cwd=cwd, env=prepared)
    messages = [json.loads(line) for line in output.splitlines() if line.strip()]
    return cargo_archives(messages, target/TARGET/'release/build', recorded['compilerUnits'])


def link_archives(artifacts, index, units):
    """Leave a compiled archive explicitly unlinked if its exact identity is absent from COFF."""
    expected = repeated_targets(units)
    if {(row['targetName'], key) for key, row in artifacts.items()} != expected.keys():
        raise ValueError('Different compiler targets at the final link')
    names = {name for name, _ in expected}
    files = {}
    for path, obj in index['files'].items():
        name = PurePosixPath(path)
        match = re.fullmatch(r'lib(.+)-[0-9a-f]{16}\.rlib', name.name)
        if name.parent.name == 'out' and match and match[1] in names:
            if name.name in files:
                raise ValueError('Duplicate COFF input')
            files[name.name] = obj['sha256']
    result = {}
    for key, row in sorted(artifacts.items()):
        if row['library'] in result:
            raise ValueError('Two packages claim the same library')
        captured = files.pop(row['library'], None)
        if captured is not None and captured != row['sha256']:
            raise ValueError('COFF input differs from Cargo output')
        result[row['library']] = dict(package=key, linkerInput=captured is not None, **row)
    if files:
        raise ValueError('Unmatched COFF archive')
    return list(result.values())


def compile_worker(root, capture, revision, artifacts=None):
    qa = root/'tools/rust-qa'
    output = root/'artifacts/rust/local-vm-inputs/prototype-worker'
    output.mkdir(parents=True)
    env = {**os.environ, 'CARGO_HOME': str(root/'artifacts/rust/cargo-home'),
           'CARGO_TARGET_DIR': str(root/'artifacts/rust/prototype-worker-build')}
    python = [sys.executable, '-B']
    subprocess.run([*python, qa/'workspace_sources.py', TARGET, '--fetch', '--output', output/'sources.json'],
                   cwd=root, env=env, check=True, stdout=subprocess.DEVNULL)
    options = [] if revision == CONTROL else ['--target', TARGET]
    subprocess.run([*python, qa/'prototype/build_windows_launcher.py', output, *options], cwd=root, env=env, check=True)
    subprocess.run([*python, qa/'prototype/portable_units.py', '--windows-worker', output, '--revision', revision, *options],
                   cwd=root/'rust', env={**env, 'LLD_REPRODUCE': str(capture)}, check=True)
    if artifacts is not None:
        artifacts.update(read_artifacts(root, 'worker', env, output/'build.json', revision))
    return output, 'build.json'


def compile_desktop(root, capture, revision, artifacts=None):
    from gui import prototype_build

    original = prototype_build.compile_desktop

    def observe(package, binary, target, env, output, registry_digest, revision):
        # Both packages use the same prepared registry. Capture only the product's link.
        if binary == BINARIES['desktop']:
            env = {**env, 'LLD_REPRODUCE': str(capture)}
        result = original(package, binary, target, env, output, registry_digest, revision)
        if artifacts is not None and binary == BINARIES['desktop']:
            artifacts.update(read_artifacts(root, 'desktop', env, output/'compiler.json', revision))
        return result

    # The candidate compiler parses sys.argv. Give it only the original x64 job's options.
    original_args = sys.argv
    sys.argv = [str(root/'tools/rust-qa/gui/prototype_build.py')]
    if revision != CONTROL:
        sys.argv.extend(['--target', TARGET])
    prototype_build.compile_desktop = observe
    try:
        prototype_build.main()
    finally:
        prototype_build.compile_desktop = original
        sys.argv = original_args
    return root/'artifacts/rust/local-vm-inputs/prototype-desktop', 'compiler.json'


def check_receipt(revision, role, compiler, recorded):
    units = recorded['compilerUnits']
    if (revision not in IMAGES or recorded['revision'] != revision or recorded['target'] != TARGET
            or units['binary'] != BINARIES[role] or units['target'] != TARGET
            or compiler['linkerSha256'] != LINKER or recorded['codegen']['linkerSha256'] != LINKER):
        raise ValueError('Native compiler receipt selected different sources, program, target or linker')


def receipt_contents(recorded):
    # Cargo reports nativeBuildDirectives in build-script completion order. Preserve all
    # values and list order while comparing the JSON object independently of key order.
    encoded = json.dumps(recorded, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
    return hashlib.sha256(encoded).hexdigest()


def native_contributions(link_map, facts):
    """Match LLD's nonempty native input sections to unique captured member names."""
    if hashlib.sha256(link_map).hexdigest() != facts['mapSha256']:
        raise ValueError('Different COFF replay map')
    candidates = {}
    for path, record in facts['files'].items():
        for member in record.get('members', [dict(name=path)]):
            name = member['name'].replace('\\', '/').rsplit('/', 1)[-1].lower()
            if name.endswith(('.obj', '.o')) and not name.endswith('.rcgu.o'):
                candidates.setdefault(name, []).append((path, member))
    result = {}
    for line in link_map.decode('utf-8', errors='strict').splitlines():
        fields = line.split(None, 3)
        if len(fields) != 4:
            continue
        label, _, section = fields[3].rpartition(':(')
        name = label.replace('\\', '/').rsplit('/', 1)[-1].lower()
        if not name.endswith(('.obj', '.o')) or name.endswith('.rcgu.o') or not section.endswith(')'):
            continue
        size = int(fields[1], 16)
        if size:
            row = result.setdefault(name, dict(sections=Counter()))
            row['sections'][section[:-1]] += size
    for name, row in result.items():
        matches = candidates.get(name, [])
        row['candidates'] = len(matches)
        if len(matches) == 1:
            path, member = matches[0]
            if 'members' in facts['files'][path]:
                row.update(archive=path, memberSha256=member['sha256'])
    if not result:
        raise ValueError('No native object sections in the COFF replay map')
    return result


def report(revision, role, output, compiler, recorded, receipt_sha, index, artifacts=None, link_map=None):
    facts = json.loads(index)
    image_field = 'sha256' if role == 'worker' else 'executableSha256'
    if facts['linkerSha256'] != LINKER or facts['imageSha256'] != recorded[image_field]:
        raise ValueError('The link inputs and compiler receipt describe different executables or linkers')
    expected = IMAGES[revision][role]
    result = dict(revision=revision, role=role, expectedImage=expected, observedImage=facts['imageSha256'],
                  matchesOriginal=facts['imageSha256'] == expected, compiler=compiler,
                  indexSha256=hashlib.sha256(index).hexdigest())
    if revision != CONTROL:
        # package.windows_image retains the original compiler receipt byte-for-byte.
        contents = receipt_contents(recorded)
        raw = RECEIPTS[revision][role]
        expected_contents = RECEIPT_CONTENTS[revision][role]
        result.update(source=SOURCE[revision], expectedReceipt=raw, observedReceipt=receipt_sha,
                      matchesReceiptBytes=receipt_sha == raw, matchesImage=result['matchesOriginal'],
                      expectedReceiptContents=expected_contents, observedReceiptContents=contents,
                      matchesReceipt=contents == expected_contents)
        result['matchesOriginal'] = result['matchesImage'] and result['matchesReceipt']
        if artifacts is not None and result['matchesOriginal']:
            result['repeatedTargetArchives'] = link_archives(artifacts, facts, recorded['compilerUnits'])
    if link_map is not None:
        result['nativeContributions'] = native_contributions(link_map, facts)
    output.mkdir(parents=True, exist_ok=False)
    (output/'index.json').write_bytes(index)
    (output/'comparison.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(result, indent=2))
    # Keep diagnostic evidence for a new compiler sample, but never qualify it as the candidate.
    if revision != CONTROL and not result['matchesOriginal']:
        raise ValueError('The reproduced image or receipt does not match the pinned candidate package')


def main(role, output, index_python, revision):
    root = Path.cwd()
    if (os.name != 'nt' or revision not in IMAGES
            or subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip() != revision):
        raise ValueError('Expected the archived Windows x64 compiler checkout')
    sys.path.insert(0, str(root/'tools/rust-qa'))
    from prototype import windows_codegen

    _, compiler, _, linker = windows_codegen.release(os.environ)
    name = BINARIES[role]
    with tempfile.TemporaryDirectory(prefix='ifw-link-') as tmp:
        work = Path(tmp)
        capture = work/'link.tar'
        artifacts = {} if revision != CONTROL else None
        directory, receipt = (compile_worker if role == 'worker' else compile_desktop)(root, capture, revision, artifacts)
        raw = (directory/receipt).read_bytes()
        recorded = json.loads(raw)
        check_receipt(revision, role, compiler, recorded)
        # Replay the linker response before recording hashes. No product executable runs here.
        indexed = work/'indexed'
        # Use the same Python minor as the offline guest for Windows path validation.
        # The archived Cargo/compiler drivers above retain the runner's default Python.
        subprocess.run([index_python, '-B', Path(__file__).with_name('coff_inputs.py'), 'index',
                        capture, directory/name, linker, indexed, '--linker-sha256', compiler['linkerSha256']], check=True)
        report(revision, role, output, compiler, recorded, hashlib.sha256(raw).hexdigest(),
               (indexed/'index.json').read_bytes(), artifacts,
               (indexed/'replayed.map').read_bytes() if revision == SOURCE_BUILT else None)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('role', choices=BINARIES)
    parser.add_argument('--revision', choices=IMAGES, default=CONTROL)
    parser.add_argument('output', type=Path)
    parser.add_argument('--index-python', type=Path, required=True)
    args = parser.parse_args()
    main(args.role, args.output.resolve(), args.index_python, args.revision)
