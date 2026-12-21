"""Compile the edited WiX selection on the disposable diagnostic host. Export only JSON."""
import argparse
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import wix_header_trial as headers
import wix_locale_trial as locale
import wix_sdk_notices as notices
import wix_sdk_selection_trial as selection_trial
from inventory import require, sha

sdk = notices.sdk
mask = selection_trial.producer.mask
ASSEMBLY = 'standard/WixToolset.Core.Native.dll'
CS = Path(headers.PATCH.removeprefix('src/'))
CPP = 'locutil.cpp'


def managed_inputs():
    inputs = {ASSEMBLY: (CS, headers.RANGES[headers.PATCH][5])}
    for target in ('standard', 'net6.0', 'net472'):
        inputs[target + '/WixToolset.Data.dll'] = (Path(mask.MASK.removeprefix('src/')), mask.EDITED)
    return inputs


def evidence(assemblies, objects, reduced, digest):
    changes = {key: dict(originalSha256=spec[4], editedSha256=spec[5], commentsRemoved=spec[3])
               for key, spec in headers.RANGES.items()}
    changes[mask.MASK] = dict(originalSha256=mask.ORIGINAL, editedSha256=mask.EDITED,
                              diagramLinesRemoved=11, tableLinesRemoved=len(mask.ROWS))
    return dict(changes=changes, assemblies=assemblies, localeObjects=objects,
                upstreamSha256=selection_trial.selected.UPSTREAM, editedTextsSha256=selection_trial.selected.EDITED,
                contentsSha256=selection_trial.contents(reduced), sourceFiles=1029 if reduced else 1034,
                subsetSha256=digest, editedArchiveUsed=True, productMsiBuilt=False, independentRecipient=False,
                distributionApproved=False)


def verify(report, reduced):
    digest = report['sourceSha256']
    require(notices.is_digest(digest), 'Expected subset digest')
    with selection_trial.selected.subset_identity(sdk, digest):
        files = notices.verify(report, reduced)
    edits = report['commentTrial']
    objects = edits['localeObjects']
    require(set(objects) == set(sdk.ARCHES), 'Expected all DUtil targets')
    for pair in objects.values():
        require(set(pair) == {'original', 'edited'} and notices.is_digest(pair['original'])
                and pair['original'] == pair['edited'], 'Different DUtil objects')
    require(len({p['edited'] for p in objects.values()}) == len(objects), 'Repeated target object')
    outputs = {name: report['managed']['assemblies'][name]['sha256'] for name in managed_inputs()}
    expected = evidence(outputs, objects, reduced, digest)
    require(notices.canonical(edits) == notices.canonical(expected), 'Different comment trial')
    return files


class Compilers:
    """Observe the affected compiler calls in the pinned builder, without changing subprocess globally."""
    def __init__(self, baseline):
        require(sha(baseline) == headers.RANGES[headers.LOCALE][4], 'Different DUtil baseline')
        self.baseline = baseline
        self.assemblies = {}
        self.objects = {}

    def __getattr__(self, name):
        return getattr(subprocess, name)

    def run(self, args, **options):
        cwd = Path(options['cwd']) if 'cwd' in options else None
        if cwd and args[-1] == '@build.rsp':
            rsp = (cwd / 'build.rsp').read_text(encoding='utf-8').splitlines()
            for name, (source, pin) in managed_inputs().items():
                output = cwd / name
                if f'"-out:{output}"' in rsp:
                    require(name not in self.assemblies and not output.exists() and rsp.count(f'"{source}"') == 1,
                            'Unexpected managed input or previous assembly')
                    headers.checked(cwd / source, pin)
                    result = subprocess.run(args, **options)
                    self.assemblies[name] = sha(output.read_bytes())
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
        edited_source = headers.checked(source, headers.RANGES[headers.LOCALE][5])
        # Run the identical DUtil command twice at the same path. Only the second set goes to lib.exe.
        try:
            source.write_bytes(self.baseline)
            headers.checked(source, headers.RANGES[headers.LOCALE][4])
            subprocess.run(args, **options)
        finally:
            source.write_bytes(edited_source)
        original = locale.object_digest(obj.read_bytes(), arch)
        obj.unlink()
        headers.checked(source, headers.RANGES[headers.LOCALE][5])
        result = subprocess.run(args, **options)
        edited = locale.object_digest(obj.read_bytes(), arch)
        require(original == edited, 'Different locutil.obj for ' + arch)
        self.objects[arch] = dict(original=original, edited=edited)
        return result


def build_prepared(source, digest, baseline, dotnet, vs, reduced):
    compiler = Compilers(baseline)
    headers.checked(source, digest)
    with (selection_trial.selected.subset_identity(sdk, digest), patch.object(sdk, 'subprocess', compiler),
          patch.object(sdk.native, 'subprocess', compiler)):
        report = notices.build(source, dotnet, vs, reduced)
    report['commentTrial'] = evidence(compiler.assemblies, compiler.objects, reduced, digest)
    verify(report, reduced)
    return report


def build(source, dotnet, vs, reduced):
    require(sys.platform == 'win32', 'Requires Windows and Visual Studio')
    # Reuse the same pinned reference package for staging and compilation.
    fetch = sdk.urlopen
    url, = (link for link, name, _ in notices.offline.packages(sdk) if name == Path(selection_trial.terms.STANDARD).name)
    with fetch(url, timeout=90) as response:
        standard = response.read()

    def cached(request, **kwargs):
        return BytesIO(standard) if request == url else fetch(request, **kwargs)

    with TemporaryDirectory() as temp, patch.object(sdk, 'urlopen', cached):
        prepared = selection_trial.prepare(source, standard, Path(temp), reduced)
        return build_prepared(*prepared, dotnet, vs, reduced)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('source', 'dotnet', 'vs'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--bind-fixtures', action='store_true')
    args = parser.parse_args()
    result = build(args.source.resolve(), args.dotnet.resolve(), args.vs.resolve(), args.bind_fixtures)
    print(json.dumps(result, indent=2, sort_keys=True))
