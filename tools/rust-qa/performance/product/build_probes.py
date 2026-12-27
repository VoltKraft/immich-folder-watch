"""Compile the two RW-02 paint observers for the private x64 Flatpak runtime."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from linux import REPO, namespace, sha256


SOURCES = {'StartupHook.cs': '432dea779e542c286a87aea8950327af4fe371e2029ef2b77a711be04b50f735',
           'present.rs': '5243874126ffc274aa4c9f5ee1fce6f7079e036e95f347e2bff1d9cce2b3649b'}


def build(directory):
    if any(sha256(HERE.parent/name) != digest for name, digest in SOURCES.items()):
        raise RuntimeError('Unexpected RW-02 observer source')
    os.umask(0o077)
    directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    sdk = REPO/'artifacts/flatpak-local-2.11.2/sdk'
    toolchain = REPO/'artifacts/rust/toolchain'
    cmd = namespace(directory, HERE, sdk)
    cmd[cmd.index('--chdir'):] = ['--ro-bind', str(toolchain), '/toolchain',
                                   '--setenv', 'PATH', '/toolchain/bin:/usr/bin',
                                   '--setenv', 'DOTNET_PROCESSOR_COUNT', '2',
                                   '--chdir', '/qa', '--', '/usr/bin/python3', '-B', '-c', '''
from pathlib import Path
import subprocess
Path('/tmp/home').mkdir()
references = ['-reference:'+str(path) for path in sorted(Path('/reference-assemblies').glob('*.dll'))]
subprocess.run(['/runtime/dotnet', '/compiler/csc.dll', '-nologo', '-noconfig', '-nostdlib+',
                '-target:library', '-deterministic+', '-out:/qa/AvaloniaFrameProbe.dll',
                *references, '/driver/StartupHook.cs'], check=True)
# Use the Flatpak Platform loader at its immutable in-sandbox path.
source = Path('/driver/present.rs').read_text()
assert source.count('/qa-vulkan-system.so.1') == 1
Path('/qa/present.rs').write_text(source.replace('/qa-vulkan-system.so.1', '/usr/lib/x86_64-linux-gnu/libvulkan.so.1'))
subprocess.run(['/toolchain/bin/rustc', '--edition', '2024', '--crate-type', 'cdylib', '-O', '-D', 'warnings',
                '-Clink-arg=-Wl,-z,nodelete', '-Clink-arg=-Wl,-soname,libvulkan.so.1',
                'present.rs', '-o', 'libvulkan.so.1'], check=True)
''']
    subprocess.run(cmd, check=True, timeout=60)
    outputs = {name: sha256(directory/name) for name in ('AvaloniaFrameProbe.dll', 'libvulkan.so.1', 'present.rs')}
    receipt = dict(sources=SOURCES, outputs=outputs, builder=sha256(Path(__file__)))
    (directory/'probes.json').write_text(json.dumps(receipt, indent=2)+'\n')
    print(directory/'probes.json')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    build(parser.parse_args().directory.resolve())
