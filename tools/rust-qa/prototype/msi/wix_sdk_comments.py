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
import wix_sdk_bindings as bindings
import wix_sdk_notices as notices
import wix_sdk_paths as path_trial
import wix_sdk_selection_trial as selection_trial
from inventory import require, sha

sdk = notices.sdk
mask = selection_trial.producer.mask
ASSEMBLY = 'standard/WixToolset.Core.Native.dll'
CS = Path(headers.PATCH.removeprefix('src/'))
# dpiutil.h affects both dpiutil.cpp and thmutil.cpp. Burn is checked via its pinned final image.
OBJECTS = ('locutil.obj', 'dpiutil.obj', 'path2utl.obj', 'thmutil.obj')


def native_inputs():
    return {key: (bindings.ORIGINAL[key], bindings.EDITED[key])
            for key in (headers.LOCALE, bindings.DPI, bindings.PATH, bindings.THEME)}


def managed_inputs():
    inputs = {ASSEMBLY: {CS: bindings.EDITED[headers.PATCH]}}
    for target in ('standard', 'net6.0', 'net472'):
        inputs[target + '/WixToolset.Data.dll'] = {
            Path(mask.MASK.removeprefix('src/')): mask.EDITED,
            Path(bindings.SYMBOL.removeprefix('src/')): bindings.EDITED[bindings.SYMBOL],
        }
    return inputs


def evidence(assemblies, objects, reduced, digest):
    changes = {key: dict(originalSha256=spec[4], editedSha256=spec[5], commentsRemoved=spec[3])
               for key, spec in headers.RANGES.items()}
    changes[mask.MASK] = dict(originalSha256=mask.ORIGINAL, editedSha256=mask.EDITED,
                              diagramLinesRemoved=11, tableLinesRemoved=len(mask.ROWS))
    for key, pin in bindings.EDITED.items():
        changes.setdefault(key, dict(originalSha256=bindings.ORIGINAL[key]))['editedSha256'] = pin
    changes[bindings.SYMBOL]['summaryLinesRemoved'] = len(bindings.SUMMARIES)
    locale_objects = {arch: entries['locutil.obj'] for arch, entries in objects.items()}
    native = {arch: {name: entries[name] for name in OBJECTS[1:]} for arch, entries in objects.items()}
    return dict(changes=changes, assemblies=assemblies, localeObjects=locale_objects, nativeObjects=native,
                windowsSys=dict(crateSha256=bindings.CRATE, mitSha256=bindings.MIT, constants=sum(map(len, bindings.SITES.values())),
                                editedSha256=bindings.EDITED.copy()),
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
    locale_objects, native = edits['localeObjects'], edits.get('nativeObjects', {})
    require(set(locale_objects) == set(native) == set(sdk.ARCHES), 'Expected all DUtil targets')
    objects = {}
    seen = set()
    for arch in sdk.ARCHES:
        require(set(native[arch]) == set(OBJECTS[1:]), 'Expected all DUtil object names')
        objects[arch] = {'locutil.obj': locale_objects[arch], **native[arch]}
        for pair in objects[arch].values():
            require(set(pair) == {'original', 'edited'} and notices.is_digest(pair['original'])
                    and pair['original'] == pair['edited'], 'Different DUtil objects')
            require(pair['edited'] not in seen, 'Repeated target object')
            seen.add(pair['edited'])
    path_trial.verify(edits.get('pathControl'), objects)
    outputs = {name: report['managed']['assemblies'][name]['sha256'] for name in managed_inputs()}
    expected = evidence(outputs, objects, reduced, digest)
    expected['pathControl'] = edits['pathControl']
    require(notices.canonical(edits) == notices.canonical(expected), 'Different source edit trial')
    return files


class Compilers:
    """Observe the affected compiler calls in the pinned builder, without changing subprocess globally."""
    def __init__(self, baseline):
        pins = native_inputs()
        require(isinstance(baseline, dict) and baseline.keys() == pins.keys()
                and all(sha(baseline[k]) == original for k, (original, _) in pins.items()),
                'Different DUtil baseline')
        self.baseline = baseline.copy()
        self.assemblies = {}
        self.objects = {}
        self.control = {}

    def __getattr__(self, name):
        return getattr(subprocess, name)

    def run(self, args, **options):
        cwd = Path(options['cwd']) if 'cwd' in options else None
        if cwd and args[-1] == '@build.rsp':
            rsp = (cwd / 'build.rsp').read_text(encoding='utf-8').splitlines()
            for name, sources in managed_inputs().items():
                output = cwd / name
                if f'"-out:{output}"' in rsp:
                    require(name not in self.assemblies and not output.exists()
                            and all(rsp.count(f'"{p}"') == 1 for p in sources),
                            'Unexpected managed input or previous assembly')
                    for source, pin in sources.items():
                        headers.checked(cwd / source, pin)
                    result = subprocess.run(args, **options)
                    self.assemblies[name] = sha(output.read_bytes())
                    return result
        if cwd and cwd.name == 'dutil' and Path(args[0]).name.lower() == 'cl.exe':
            return self.dutil(cwd, args, options)
        return subprocess.run(args, **options)

    def dutil(self, cwd, args, options):
        arch = cwd.parent.name.removeprefix('native-')
        require(arch in sdk.ARCHES and arch not in self.objects
                and all(args.count(name.replace('.obj', '.cpp')) == 1 for name in OBJECTS)
                and '/Iinc' in args and '/D_WIN32_WINNT=0x0600' in args and '/c' in args
                and '/Brepro' in args and options['check'], 'Unexpected DUtil invocation')
        objects = {name: cwd / name for name in OBJECTS}
        require(all(not p.exists() and not p.is_symlink() for p in objects.values()), 'Previous DUtil object')
        pins = native_inputs()
        paths = {k: cwd / k.removeprefix(mask.DUTIL) for k in pins}
        edited = {k: headers.checked(path, pins[k][1]) for k, path in paths.items()}
        # Run the identical DUtil command twice at the same path. Only the second set goes to lib.exe.
        try:
            for key, path in paths.items():
                path.write_bytes(self.baseline[key])
                headers.checked(path, pins[key][0])
            subprocess.run(args, **options)
        finally:
            for key, path in paths.items():
                path.write_bytes(edited[key])
        original = {name: locale.object_digest(obj.read_bytes(), arch) for name, obj in objects.items()}
        for obj in objects.values():
            obj.unlink()
        for key, path in paths.items():
            headers.checked(path, pins[key][1])
        result = subprocess.run(args, **options)
        pairs = {}
        for name, obj in objects.items():
            digest = locale.object_digest(obj.read_bytes(), arch)
            require(original[name] == digest, 'Different ' + name + ' for ' + arch)
            pairs[name] = dict(original=original[name], edited=digest)
        self.control[arch] = path_trial.observe(cwd, args, options, arch, pairs)
        self.objects[arch] = pairs
        return result


def build_prepared(source, digest, baseline, dotnet, vs, reduced):
    compiler = Compilers(baseline)
    headers.checked(source, digest)
    with (selection_trial.selected.subset_identity(sdk, digest), patch.object(sdk, 'subprocess', compiler),
          patch.object(sdk.native, 'subprocess', compiler)):
        report = notices.build(source, dotnet, vs, reduced)
    report['commentTrial'] = evidence(compiler.assemblies, compiler.objects, reduced, digest)
    report['commentTrial']['pathControl'] = compiler.control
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
