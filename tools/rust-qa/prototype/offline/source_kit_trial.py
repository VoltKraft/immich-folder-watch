"""Private source alternatives for Linux desktop builds. Never update an existing Cargo source."""
import argparse
import json
from pathlib import Path
import sys
import textwrap

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    from cargo_license_decisions import unpack, require, sha, canonical
finally:
    sys.path.pop(0)

ARCHIVE = '65cd87c9a6d60536580b316ad985726104730a5151c99845f2490428ef91240a'
MODULE = 'src/unix/linux_like/mod.rs'
SOURCE = '39afa8f72bdb7f6afa0dc9bed7e35ae0e78015dcbe520809a6324b8e58f3ca3c'
REPLACEMENT = Path(__file__).with_name('libc_ioctl_trial.rs')
NAME = 'libc-0.2.191'
MATH = 'libm-0.2.16'
XML = 'quick-xml-0.41.0'
PINS = {
    NAME: ARCHIVE,
    MATH: 'b6d2cec3eae94f9f509c767b45932f1ada8350c4bdb85af2fcab4a3c14807981',
    XML: 'e660451e55124f798a69a5af3f49ccfbefbd41910eefd25caf2393e1f3473ec1',
}


def substitute(source):
    require(sha(source) == SOURCE, 'Unknown Linux source')
    lines = source.splitlines(keepends=True)
    require(sha(b''.join(lines[1726:1760])) ==
            '617eb6bad30f412f46504ee245000bcc07a5783517fc5b7803a4c555cca55de1',
            'Different historical kernel reference')
    rust = REPLACEMENT.read_text(encoding='utf-8').encode()
    require(sha(rust) == '33e78352f9da90b910f4fd0460dff5599ca15cdf87ca1654c7b1248849ac6be9',
            'Changed ioctl trial implementation')
    alternate = textwrap.indent(rust.decode(), ' ' * 8).encode()
    # Drop the entire architecture table as well as the adapted functions.
    return b''.join(lines[:1683] + lines[1684:1686] + [alternate, b'\n'] + lines[1761:])


def reduce_optional(name, files):
    if name == MATH:
        path = 'src/math/arch/x86/detect.rs'
        lines = files[path].splitlines(keepends=True)
        quote = lines[160:165]
        require(len(quote) == 5 and all(line.lstrip().startswith(b'//') for line in quote),
                'Unexpected Intel quotation')
        files[path] = b''.join(lines[:160] + lines[165:])
    elif name == XML:
        path = 'src/escape.rs'
        lines = files[path].splitlines(keepends=True)
        # Keep the feature declared. Accidentally enabling it must fail at compile time.
        guard = (b'#[cfg(feature = "escape-html")]\r\n'
                 b'compile_error!("HTML entities excluded from this private source trial");\r\n')
        files[path] = b''.join(lines[:830] + [guard] + lines[835:837] + [lines[839]] +
                               lines[846:879] + lines[2347:])
        require(b'resolve_html5_entity' not in files[path], 'Unexpected HTML implementation')
    else:
        raise ValueError('Unknown optional input')


def stage(raw, output, name=NAME):
    require(sha(raw) == PINS[name], 'Wrong archive for ' + name)
    package, version = name.rsplit('-', 1)
    files = unpack(package + ' v' + version, raw)
    excluded = set()
    if name == NAME:
        excluded = {p for p in files if p.startswith('src/unix/nto/')}
        require('src/unix/nto/mod.rs' in excluded, 'Expected original QNX source')
        for path in excluded:
            del files[path]
        files[MODULE] = substitute(files[MODULE])
        require(all(b'rust/kernel/ioctl.rs' not in data and b'_Maxalignt' not in data
                    for data in files.values()), 'Unexpected inherited reference')
    else:
        reduce_optional(name, files)
    return materialize(files, output / name, PINS[name], excluded)


def materialize(files, root, archive_hash, excluded=()):
    hashes = {path: sha(data) for path, data in files.items()}
    # Only the private directory source carries the archive identity for Cargo.lock.
    # The independent tree digest identifies the actual bytes used for this trial.
    root.mkdir()
    for path, data in files.items():
        dest = root / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    (root / '.cargo-checksum.json').write_bytes(canonical(dict(package=archive_hash, files=hashes)))
    return dict(archiveSha256=archive_hash,
                trialTreeSha256=sha(canonical(hashes)), omitted=sorted(excluded), files=len(files))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archives', type=Path, help='Directory with the three reviewed original crates')
    parser.add_argument('output', type=Path, help='New private directory for all three sources')
    args = parser.parse_args()
    args.output.mkdir(mode=0o700)
    result = {key: stage((args.archives / (key + '.crate')).read_bytes(), args.output, key) for key in PINS}
    print(json.dumps(result, indent=2, sort_keys=True))
