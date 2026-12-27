"""Private edited SDK experiments. Never export a package or execute a modified generator."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

import wix_sdk_notices as notices
import wix_sdk_selected as selector
from wix_sdk_offline import digest, require

sdk, offline = notices.sdk, notices.offline
MIT = 'notices/windows-sys-MIT.txt'
PACKER = 'd1347085c89142139ec26c860a7635207cebd5af5a6bf1908a067b69233d73d2'
# Projections from the credited 161-path managed control and 179-path hosted fixture receipt.
WITH_NOTICE = {
    False: '146b43c42a8b412c2077ef20c003553c2cdd01c49cdab0a733f6c296903e4901',
    True: '17906eb2ec7e86c6b819f914197b8fac038bcf3e686c797e82fd9ddfad2a3f0e',
}
DLL = 'WixToolset.Core.WindowsInstaller.dll'
MARKER = 'IFW private binder trial'
ASSEMBLIES = ('net472/' + DLL, 'net6.0/' + DLL)
COPIES = {'tools/net6.0/' + DLL: ASSEMBLIES[1],
          **{'tools/net472/' + arch + '/' + DLL: ASSEMBLIES[0] for arch in sdk.ARCHES}}


def notice_map(original, text, native):
    require(len(text) == 1141 and sdk.sha(text) == selector.WINDOWS_MIT, 'Different Microsoft MIT text')
    expected = original | {MIT: selector.WINDOWS_MIT}
    require(MIT not in original and notices.canonical(expected) == WITH_NOTICE[native],
            'Different projected SDK files')
    return expected


def notice_package(layout, original, text, dotnet, *, native=False):
    """Package a new copy. The original, its normalized digest and all product pins stay unchanged."""
    if native:
        from offline_msi_private import check_guest
        check_guest()
    expected = notice_map(original, text, native)
    packer = offline.PACKER if native else PACKER
    require(digest(dotnet / 'sdk/10.0.401/NuGet.Packaging.dll') == packer, 'Different NuGet packer')
    with TemporaryDirectory() as temp:
        root = Path(temp).resolve()
        target = root / 'layout'
        for name, pin in original.items():
            raw = (layout / name).read_bytes()
            require(sdk.sha(raw) == pin, 'Different credited file ' + name)
            sdk.put(target / name, raw)
        sdk.put(target / MIT, text)
        package = sdk.package(target, dotnet.resolve())
        require(package['files'] == expected and package['nugetSha256'] == packer
                and package['sha256'] == package['repeatedSha256'], 'Different diagnostic package')
        archive = root / f'{sdk.ID}.{sdk.VERSION}.nupkg'
        with ZipFile(archive) as z:
            require(z.read(MIT) == text and z.testzip() is None, 'Microsoft MIT text did not round-trip')
            for name in original:
                require(z.read(name) == (layout / name).read_bytes(), 'Different packed file ' + name)
        result = dict(entries=len(expected), notice=MIT, noticeSha256=selector.WINDOWS_MIT,
                      layoutSha256=WITH_NOTICE[native], packageSha256=package['sha256'],
                      repeatedSha256=package['repeatedSha256'], packerSha256=packer,
                      native=native, syntheticBindings=False, exported=False)
        if native:
            # Only the original 34 verified CLI files from the new archive enter fixture binding.
            binding = notices.qualify(root, package)
            require(notices.canonical(binding) == notices.BINDING, 'Changed synthetic bindings')
            result.update(syntheticBindings=True, binding=binding)
        return result


def modified_generator(original):
    old = b'row[9] = null;'
    require(sdk.sha(original) == sdk.text.MODIFIED and original.count(old) == 1, 'Different private generator')
    return original.replace(old, b'row[9] = "' + MARKER.encode() + b'";')


def compare_edit(reference, managed, files, marked):
    """All other managed records, reference checks and layout entries must be identical."""
    assemblies = managed['assemblies']
    changed = {name: assemblies[name]['sha256'] for name in ASSEMBLIES}
    before = reference['managed']
    expected = before['assemblies'].copy()
    for name, pin in changed.items():
        require(pin != expected[name]['sha256'], 'Unchanged binder assembly')
        expected[name] = dict(expected[name], sha256=pin)
    require(managed == dict(before, assemblies=expected), 'Unexpected managed change')
    copies = {name: changed[source] for name, source in COPIES.items()}
    require(files == reference['layout'] | copies, 'Unexpected SDK change')
    require(marked == set(COPIES), 'Unexpected generator marker')
    return dict(assemblies=changed, copies=copies, layoutSha256=notices.canonical(files))


def rebuild(work, inputs, windows, linux, reference, changed):
    """Stage each comparison from the authenticated subset in a new directory."""
    cache = offline.Inputs(sdk, inputs)
    with patch.object(sdk, 'urlopen', cache.open):
        preview = offline.inspect(sdk, work, inputs, windows)
    require(preview['files'] == reference['files'], 'Different generator control inputs')
    path = work / sdk.text.GENERATOR
    original = path.read_bytes()
    variant = modified_generator(original)
    path.write_bytes(variant)
    if not changed:
        path.write_bytes(original)
    require(path.read_bytes() == (variant if changed else original), 'Generator readback failed')
    sdk.put(work / 'default.manifest', offline.default_manifest(windows))
    layout = work / 'layout'
    managed = sdk.compile_managed(work, inputs, linux.resolve(), windows.resolve(),
                                  linux.resolve() / 'sdk/10.0.401/ref', layout, binder=True)
    require(path.read_bytes() == (variant if changed else original), 'Generator changed during compilation')
    files = {}
    marked = set()
    marker = MARKER.encode('utf-16le')
    for item in layout.rglob('*'):
        if item.is_file():
            name = item.relative_to(layout).as_posix()
            raw = item.read_bytes()
            files[name] = sdk.sha(raw)
            if marker in raw:
                marked.add(name)
    for name in ASSEMBLIES:
        image = (work / name).read_bytes()
        require((marker in image) == changed and sdk.sha(image) == managed['assemblies'][name]['sha256'],
                'Binder output readback failed')
    if changed:
        return dict(compare_edit(reference, managed, files, marked), sourceSha256=sdk.sha(variant))
    require(managed == reference['managed'] and files == reference['layout'] and not marked,
            'Restored generator did not reproduce the control')
    notices.restore(layout, (work / 'wix.exe.config').read_bytes())
    credited = {p.relative_to(layout).as_posix(): digest(p) for p in layout.rglob('*') if p.is_file()}
    require(notices.canonical(credited) == reference['editedDiagnostic']['layoutSha256'],
            'Restored configuration comparison failed')
    return dict(sourceSha256=sdk.sha(original), layoutSha256=notices.canonical(credited))


def generator_trial(work, windows, linux, reference):
    require(sys.platform == 'linux', 'Use the disconnected Linux comparison')
    results = {}
    with selector.subset_identity(sdk, reference['inputs']['wix.tar.gz']):
        for name in ('modified', 'restored'):
            with TemporaryDirectory() as temp:
                results[name] = rebuild(Path(temp).resolve(), work / 'inputs', windows, linux,
                                        reference, name == 'modified')
    return dict(results, marker=MARKER, executed=False, packaged=False)
