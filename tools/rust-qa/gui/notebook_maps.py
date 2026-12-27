"""Private local map comparison for an authenticated Windows x64 Job Notebook."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path, PureWindowsPath
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from gui import windows_build
from prototype import portable_units, windows_codegen as code
sys.path.insert(0, str(HERE.parent / 'prototype/offline/windows'))
from coff_inputs import archive_members

ROOT = HERE.parents[2]
BINARY = 'job-notebook.exe'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def contributions(symbols, sections, directories):
    """Identify native candidates. Symbol maps alone cannot assign every non-public section."""
    require('Lib:Object' in symbols and 'entry point at' in symbols
            and sections and sections.splitlines()[0].split() == ['Address', 'Size', 'Align', 'Out', 'In', 'Symbol'],
            'Expected both COFF maps')
    # A COFF archive can preserve the full build path as its member name.
    # Split at the library separator after the x64 address, before any drive letter.
    origin = re.compile(r'^\s*[a-f0-9]{4}:[a-f0-9]{8}\s+.+?\s+[a-f0-9]{16}\s+'
                        r'(?:[fi]\s+)*([a-z0-9_.-]+):(.+\.obj)\s*$', re.IGNORECASE)
    origins = {}
    for line in symbols.splitlines():
        match = origin.match(line)
        if match:
            library, obj = match.groups()
            if len(library) == 1 and obj.startswith(('\\', '/')):
                continue  # A standalone drive-qualified object, with no library.
            origins.setdefault(PureWindowsPath(obj).name.lower(), set()).add(library.lower() + '.lib')
    sizes = Counter()
    for line in sections.splitlines():
        fields = line.split(None, 3)
        if len(fields) != 4:
            continue
        label, _, section = fields[3].rpartition(':(')
        name = PureWindowsPath(label).name.lower()
        if section.endswith(')') and name.endswith('.obj') and int(fields[1], 16):
            sizes[name] += int(fields[1], 16)
    require(sizes and sizes.keys() & origins.keys(), 'No mapped native library objects')
    objects = {name: dict(mappedBytes=size, symbolLibraries=sorted(origins.get(name, ())), candidates=[])
               for name, size in sorted(sizes.items())}
    libraries = sorted({lib for name in sizes for lib in origins.get(name, ())})
    for index, directory in enumerate(directories):
        for library in libraries:
            path = directory / library
            if not path.is_file():
                continue
            digest = code.sha(path)
            for ordinal, member in enumerate(archive_members(path)):
                name = PureWindowsPath(member['name']).name.lower()
                if name in sizes and library in origins.get(name, ()):
                    objects[name]['candidates'].append(dict(libIndex=index, library=library, memberIndex=ordinal,
                                                           librarySha256=digest, objectSha256=member['sha256']))
            require(code.sha(path) == digest, 'Library changed during review')
    require(any(row['candidates'] for row in objects.values()), 'No matching installed native library')
    return objects


def capture(work, output, reference):
    package = HERE.parent / 'desktop-consumer'
    registry = ROOT / 'artifacts/rust/assessment-cache'
    directory, env = windows_build.prepare(work, dict(os.environ, CARGO_HOME=str(registry)), HERE / 'Cargo.toml')
    require(code.sha(work / 'r/registry-sources.json') == reference['registryReceiptSha256'],
            'Different GUI source inventory')
    target = code.TARGET
    stage = Path(env['CARGO_TARGET_DIR'])
    env, facts, roots, _ = code.release(env, target=target, target_dir=stage, gui_vendor=directory)
    require(not env.get('LINK') and not env.get('_LINK_'), 'Unexpected linker overrides')
    symbols, sections = output / 'symbols.map', output / 'sections.map'
    command = ['cargo', 'rustc', '--frozen', '--release', '--target', target, '--bin', 'job-notebook',
               '--manifest-path', str(package / 'Cargo.toml'), '--message-format=json-render-diagnostics',
               '--', '-Clink-arg=/map:' + str(symbols), '-Clink-arg=/lldmap:' + str(sections)]
    messages = subprocess.check_output(command, env=env, cwd=ROOT)
    units = portable_units.from_messages(messages, target, BINARY)
    image = stage / target / 'release' / BINARY
    facts.update(code.verify_image(image, roots, target))
    require(facts == reference['codegen'] and units == reference['compilerUnits']
            and code.sha(image) == reference['executableSha256'], 'Mapped build differs from ordinary Notebook')
    directories = [Path(p) for p in env['LIB'].split(os.pathsep) if p]
    require(directories and all(p.is_absolute() and p.is_dir() for p in directories), 'Check LIB directories')
    objects = contributions(symbols.read_text(encoding='utf-8'), sections.read_text(encoding='utf-8'), directories)
    return dict(revision=reference['revision'], executableSha256=code.sha(image), objects=objects,
                symbolMapSha256=code.sha(symbols), sectionMapSha256=code.sha(sections),
                codegen=facts, staticStartupRights='unverified', distributionApproved=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('executable_sha256', help='Authenticated notebooks.json Windows executable hash')
    parser.add_argument('output', type=Path, help='Fresh private directory outside the checkout')
    args = parser.parse_args()
    output = args.output.resolve()
    require(os.name == 'nt' and not output.is_relative_to(ROOT), 'Use the isolated Windows guest and private output')
    original = ROOT / 'artifacts/rust/local-vm-inputs/desktop-consumer'
    compiler = original / 'compiler.json'
    record = json.loads(compiler.read_bytes())
    revision = subprocess.check_output(['git', '--no-replace-objects', 'rev-parse', 'HEAD'], cwd=ROOT, text=True)
    require(revision.strip() == record['revision'] and record['target'] == code.TARGET
            and args.executable_sha256 == code.sha(original / BINARY) == record['executableSha256'],
            'Wrong Notebook reference')
    output.mkdir()
    with TemporaryDirectory(prefix='ifwm-') as tmp:
        result = capture(Path(tmp), output, record)
    result['localCompilerSha256'] = code.sha(compiler)
    (output / 'review.json').write_text(json.dumps(result, indent=2, sort_keys=True) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
