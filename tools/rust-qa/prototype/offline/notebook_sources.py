"""Put source directions and license texts beside both private x64 Notebook executables."""
import argparse
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
from zipfile import ZipFile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import notebook_recipient as linux
from notebook_recipient import check

ROOT = Path(__file__).resolve().parents[4]
SOURCES = {'windows': 'windows-project-sources', 'linux': 'rust-linux-inputs-x86_64'}
PORTABLE = 'immich-folder-watch-linux-x64'
COMMON = {
    'LICENSE': 'LICENSE',
    'OFL-1.1.txt': 'rust/assets/fonts/OFL-1.1.txt',
    'GPL-3.0.txt': linux.GPL.removeprefix('repository/'),
    'BUILD.md': 'tools/rust-qa/desktop-consumer/README.md',
}
GUIDES = {
    'windows': '''Follow README.md in the project download to restore project.pack and
verify the input plan. Acquire and verify the referenced sources separately.
See .github/workflows/rust-candidate-windows.yaml for the x64 MSVC build
including enter-windows-build.ps1 and prototype_build.py --consumer-only.
Record the SDK and Visual C++ versions from compiler.json. The runtime
DLLs are not supplied. Use an authorized host with the required runtimes.
This build requires separately licensed Windows tools. An LLVM-MinGW
trial does not establish rights for the Microsoft components of this build.''',
    'linux': '''Verify candidate/SHA256SUMS against the accompanying files. The portable
and Flatpak checksums refer to separate downloads. Restore candidate/project.pack
and use candidate/originals.tar and candidate/native-packages.txt with
.github/workflows/rust-candidate-linux.yaml and build_linux.py --consumer.
Keep the corresponding toolchain and build inputs for modification and relinking.
See NOTEBOOK-NOTICE.txt for KWin blur and the accompanying license texts.''',
}


def blob(revision, path):
    return subprocess.check_output(['git', '--no-replace-objects', 'cat-file', 'blob', revision + ':' + path],
                                   cwd=ROOT, env=dict(os.environ, GIT_ALLOW_PROTOCOL='', GIT_NO_LAZY_FETCH='1'))


def files(revision, platform, artifact, digest, run):
    check(re.fullmatch('[a-f0-9]{40}', revision) and platform in SOURCES
          and type(artifact) is int and artifact > 0 and type(run) is int and run > 0
          and re.fullmatch('[a-f0-9]{64}', digest), 'Invalid Notebook source reference')
    text = f'''Job Notebook for {platform} x64
Revision {revision}

The project code uses GNU AGPL version 3 only. See LICENSE. No warranty.
Noto Sans, Copyright 2015-2021 Google LLC. All Rights Reserved.
Noto is a trademark of Google LLC. See OFL-1.1.txt for font terms.
See GPL-3.0.txt for terms on the indicated third-party adaptations.

Download the matching project and build instructions with the same account
https://github.com/VoltKraft/immich-folder-watch/actions/runs/{run}/artifacts/{artifact}
{SOURCES[platform]}-{revision}.zip
SHA-256 {digest}

Compare the original ZIP with the authenticated Actions listing before use.
The link expires. Keep the sources and notices together with the program.
If access fails, contact the provider of this copy for the matching materials.
Use BUILD.md and its relative links from tools/rust-qa/desktop-consumer
in the restored project. Use a fresh test directory.
{GUIDES[platform]}

This private test record does not establish delivery of every dependency,
notice or build tool, or authorization to redistribute the materials.
'''
    return {'SOURCE.txt': text.encode(), **{name: blob(revision, path) for name, path in COMMON.items()}}


def linux_notices(stream, revision, compiler):
    """Match the actual compiled units, not the larger resolved graph, to the product notices."""
    with tarfile.open(fileobj=stream, mode='r:gz') as package:
        def read(name):
            item, = (i for i in package if i.name == PORTABLE + '/' + name)
            check(item.isfile(), 'Unexpected portable entry')
            return package.extractfile(item).read()

        product = json.loads(read('compiler.json'))
        bundle = read('third-party-notices.zip')
    check(product['revision'] == compiler['revision'] == revision
          and product['target'] == compiler['target'] == linux.TARGET, 'Different portable build')
    peers = [unit for program in product['compilerUnits'].values() for unit in program['units']]
    with ZipFile(io.BytesIO(bundle)) as notices:
        manifest = json.loads(notices.read('manifest.json'))
        check(manifest['revision'] == revision and manifest['platform'] == 'linux-x64'
              and len(notices.namelist()) == len(set(notices.namelist())), 'Different portable notice archive')
        linux.compare(compiler['compilerUnits'], peers, notices)
        for name in (linux.GPL, linux.LGPL, linux.BLUR):
            check(sha256(notices.read(name)).hexdigest() == manifest['notices'][name], 'Different terms')
        check(notices.read(linux.GPL) == blob(revision, COMMON['GPL-3.0.txt']), 'Different GPL text')
        return {'NOTEBOOK-NOTICE.txt': linux.CREDIT.replace(linux.REVISION, revision).encode(),
                'third-party-notices.zip': bundle, 'LGPL-2.1-or-later.txt': notices.read(linux.LGPL),
                'blur.xml': notices.read(linux.BLUR)}


def stage(platform, source, output, windows_cache=None):
    check((platform == 'windows') == (windows_cache is not None), 'Provide --windows-cache for Windows builds only')
    revision = os.environ['GITHUB_SHA']
    digest = os.environ['SOURCE_DIGEST'].removeprefix('sha256:')
    payload = files(revision, platform, int(os.environ['SOURCE_ID']), digest, int(os.environ['GITHUB_RUN_ID']))
    binary, receipt = ('job-notebook', 'consumer-compiler.json') if platform == 'linux' else (
        'job-notebook.exe', 'compiler.json')
    compiler = json.loads((source / receipt).read_bytes())
    check(compiler['revision'] == revision and compiler['compilerUnits']['binary'] == binary
          and compiler['executableSha256'] == sha256((source / binary).read_bytes()).hexdigest(),
          'Different Notebook executable or revision')
    if platform == 'linux':
        with (source / (PORTABLE + '.tar.gz')).open('rb') as stream:
            payload.update(linux_notices(stream, revision, compiler))
    else:
        import notebook_windows
        payload.update(notebook_windows.build(compiler, windows_cache, blob))
    output.mkdir()
    for name in (binary, receipt):
        shutil.copyfile(source / name, output / name)
    if platform == 'linux':
        (output / binary).chmod(0o700)
    for name, data in payload.items():
        (output / name).write_bytes(data)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('platform', choices=SOURCES)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--windows-cache', type=Path, help='Parent of the acquired Cargo archive directories')
    args = parser.parse_args()
    stage(args.platform, args.source, args.output, args.windows_cache)
