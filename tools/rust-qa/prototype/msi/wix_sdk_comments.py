"""Compile the two reviewed WiX edits on the disposable diagnostic host. Export only JSON."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import wix_header_trial as headers
import wix_locale_trial as locale
import wix_sdk_notices as notices
from inventory import require, sha

sdk = notices.sdk
ASSEMBLY = 'standard/WixToolset.Core.Native.dll'
CS = Path(headers.PATCH.removeprefix('src/'))
CPP = 'locutil.cpp'


def change(path, key):
    require(path.is_file() and not path.is_symlink(), 'Expected regular WiX source')
    edited, _ = headers.edit(path.read_bytes(), headers.RANGES[key])
    path.write_bytes(edited)
    require(path.read_bytes() == edited, 'Different staged source')


def evidence(assembly, objects):
    changes = {key: dict(originalSha256=spec[4], editedSha256=spec[5], commentsRemoved=spec[3])
               for key, spec in headers.RANGES.items()}
    return dict(changes=changes, assemblySha256=assembly, localeObjects=objects,
                editedArchiveUsed=False, productMsiBuilt=False, independentRecipient=False,
                distributionApproved=False)


def verify(report, reduced):
    files = notices.verify(report, reduced)
    edits = report['commentTrial']
    objects = edits['localeObjects']
    require(set(objects) == set(sdk.ARCHES), 'Expected all DUtil targets')
    for pair in objects.values():
        require(set(pair) == {'original', 'edited'} and notices.is_digest(pair['original'])
                and pair['original'] == pair['edited'], 'Different DUtil objects')
    require(len({p['edited'] for p in objects.values()}) == len(objects), 'Repeated target object')
    expected = evidence(report['managed']['assemblies'][ASSEMBLY]['sha256'], objects)
    require(notices.canonical(edits) == notices.canonical(expected), 'Different comment trial')
    return files


class Compilers:
    """Observe only the two compiler calls in the pinned builder, without changing subprocess globally."""
    def __init__(self):
        self.assembly = None
        self.objects = {}

    def __getattr__(self, name):
        return getattr(subprocess, name)

    def run(self, args, **options):
        cwd = Path(options['cwd']) if 'cwd' in options else None
        if cwd and args[-1] == '@build.rsp':
            rsp = (cwd / 'build.rsp').read_text(encoding='utf-8').splitlines()
            output = cwd / ASSEMBLY
            if f'"-out:{output}"' in rsp:
                require(self.assembly is None and not output.exists() and rsp.count(f'"{CS}"') == 1,
                        'Unexpected managed input or previous assembly')
                change(cwd / CS, headers.PATCH)
                result = subprocess.run(args, **options)
                self.assembly = sha(output.read_bytes())
                return result
        if cwd and cwd.name == 'dutil' and Path(args[0]).name.lower() == 'cl.exe':
            return self.dutil(cwd, args, options)
        return subprocess.run(args, **options)

    def dutil(self, cwd, args, options):
        arch = cwd.parent.name.removeprefix('native-')
        require(arch in sdk.ARCHES and arch not in self.objects and args.count(CPP) == 1
                and '/c' in args and '/Brepro' in args and options['check'], 'Unexpected DUtil invocation')
        source = cwd / CPP
        obj = cwd / 'locutil.obj'
        require(not obj.exists() and not obj.is_symlink(), 'Previous DUtil object')
        headers.checked(source, headers.RANGES[headers.LOCALE][4])
        # Run the identical DUtil command twice at the same path. Only the second set goes to lib.exe.
        subprocess.run(args, **options)
        original = locale.object_digest(obj.read_bytes(), arch)
        obj.unlink()
        change(source, headers.LOCALE)
        result = subprocess.run(args, **options)
        edited = locale.object_digest(obj.read_bytes(), arch)
        require(original == edited, 'Different locutil.obj for ' + arch)
        self.objects[arch] = dict(original=original, edited=edited)
        return result


def build(source, dotnet, vs, reduced):
    compiler = Compilers()
    with patch.object(sdk, 'subprocess', compiler), patch.object(sdk.native, 'subprocess', compiler):
        report = notices.build(source, dotnet, vs, reduced)
    report['commentTrial'] = evidence(compiler.assembly, compiler.objects)
    verify(report, reduced)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('source', 'dotnet', 'vs'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--bind-fixtures', action='store_true')
    args = parser.parse_args()
    result = build(args.source.resolve(), args.dotnet.resolve(), args.vs.resolve(), args.bind_fixtures)
    print(json.dumps(result, indent=2, sort_keys=True))
