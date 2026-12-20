"""Audit the recorded 64a865c5 private SDK and the guarded MSI inputs offline without loading WiX."""
import argparse
import ast
import json
from pathlib import Path
import sys
import tempfile
import xml.etree.ElementTree as ET
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import candidate
    from wix_license import WIX_SOURCE, original, require, sha
finally:
    sys.path.pop(0)


RECEIPT = '90bde8826232d2240f7e10164ae86b43d03fad1aed74f1100ef61699109ad43a'
# The two independent receipt files have identical Windows binding evidence,
# including CRLF template hashes, target MSIs, payloads and transaction order.
BINDING = '30ebca6211046c2e8319ac251d5b6fb6057ebb92ced48bd9e2e532ad2379baf3'
TERMS = '7f6839a61ce892b79c6549e2dc5a81fdbd240a0b260f8881216b45b7fda8b45d'
NOTICES = {'10.0.401': 'deb4427a295e1ed474b0d81c5a0d972c1b550b9a715cda939cdfa9236b1b418f',
           '6.0.428': 'd5db0ed54363e40717ae09e746dec99ad5b09223cc1273bb870703176dd226b7'}
TEMPLATES = {'x64': 'b21caf436508443d7d6d2567d37206a32ebcacc61dda6242a7ff0d2fa86c1c90',
             'arm64': '4ec917e25062e2af7ff088d368fc6501c5159560092ce922d9d2c2a79505d08b'}
EXCLUDED = {'mergemod.dll', 'cubes/darice.cub', 'cubes/mergemod.cub',
            'x86/burn.exe', 'x64/burn.exe', 'arm64/burn.exe'}


def check_command(script):
    """The reviewed direct invocation has one build and no separate validation subcommand."""
    target, = (n for n in ast.parse(script).body if isinstance(n, ast.FunctionDef) and n.name == 'compile_msi')
    commands = [n for n in ast.walk(target) if isinstance(n, ast.Assign) and
                any(isinstance(t, ast.Name) and t.id == 'command' for t in n.targets)]
    calls = [n for n in ast.walk(target) if isinstance(n, ast.Call) and ast.unparse(n.func) == 'subprocess.run']
    require(len(commands) == len(calls) == 1 and ast.unparse(calls[0].args[0]) == 'command', 'Review CLI entry points')
    args = commands[0].value
    require(isinstance(args, ast.List) and len(args.elts) >= 2 and
            ast.unparse(args.elts[0]) == "area / tools / 'wix.exe'" and ast.literal_eval(args.elts[1]) == 'build'
            and ast.unparse(args.elts[-1]) == 'template', 'Review changed WiX command')


def check_template(data, arch):
    root = ET.fromstring(data)
    require(len(root.findall(candidate.NAMESPACE + 'Package')) == 1, 'Only one MSI Package supported')
    require(all(node.tag.startswith(candidate.NAMESPACE) and node.tag.split('}')[-1] not in
                {'Merge', 'MergeRef', 'MergeGroup', 'MergeGroupRef', 'Bundle'} for node in root.iter()),
            'Review extension, merge or bundle inputs')
    require(root.find(".//{*}Media[@EmbedCab='yes']") is not None, 'Expected embedded cabinet')
    digest = sha(data.replace(b'\r\n', b'\n'))
    require(digest == TEMPLATES[arch], 'Review changed installer source')
    return digest


def host_files(files, host):
    prefix = f'tools/net472/{host}/'
    original_files = {k[len(prefix):]: v for k, v in files.items() if k.startswith(prefix)}
    excluded = EXCLUDED & original_files.keys()
    require(excluded in (EXCLUDED, {k for k in EXCLUDED if k.endswith('burn.exe')}, set()),
            'Unexpected partial merge or Burn set')
    kept = {k: v for k, v in original_files.items() if k not in EXCLUDED}
    require(len(kept) == 34 and {'wix.exe', 'wixnative.exe', 'wix.exe.config', 'WixToolset.Core.Burn.dll'} <= kept.keys()
            and all('/' not in k for k in kept), 'Unexpected direct CLI layout')
    return kept


def check_entries(archive, expected):
    selected = [k for k in archive.namelist() if k in expected]
    require(sorted(selected) == sorted(expected), 'Missing or repeated SDK member')
    for name, digest in expected.items():
        require(sha(archive.read(name)) == digest, 'Different SDK member ' + name)


def support(files, version, path):
    full = version == '10.0.401'
    folder = 'tools/net472/x64/' if full else 'tools/net6.0/'
    prefix = f'sdk/{version}/' + ('Sdks/Microsoft.NET.Sdk/tools/net472/' if full else '')
    entries = {}
    for key, digest in files.items():
        name = key.removeprefix(folder)
        if not key.startswith(folder) or '/' in name or not name.endswith('.dll') or name.startswith('WixToolset.'):
            continue
        if name in {'wix.dll', 'mergemod.dll', 'System.IO.FileSystem.AccessControl.dll',
                    'System.Text.Encoding.CodePages.dll'}:
            continue
        if full:
            require(all(files[f'tools/net472/{a}/{name}'] == digest for a in ('x86', 'arm64')),
                    'Different framework support DLL for ' + name)
        entries[prefix + name] = digest
    require(len(entries) == (19 if full else 11), 'Unexpected SDK support count')
    if path:
        with ZipFile(path) as sdk:
            check_entries(sdk, {**entries, 'LICENSE.txt': TERMS, 'ThirdPartyNotices.txt': NOTICES[version]})
    return dict(compared=bool(path), dlls=entries, expectedNotices=NOTICES[version])


def notices(files):
    legacy = 'notices/dotnet/'
    selected = {k: v for k, v in files.items() if k.startswith((legacy, 'notices/windows-sdk-'))}
    if legacy + 'LICENSE.txt' in selected:
        require(len(selected) == 2 and selected[legacy + 'LICENSE.txt'] == TERMS, 'Different or mixed .NET terms')
        matched = [v for v in NOTICES if NOTICES[v] == selected[legacy + 'ThirdPartyNotices.txt']]
    else:
        expected = {f'notices/windows-sdk-{v}/{name}': digest for v, notice in NOTICES.items()
                    for name, digest in [('LICENSE.txt', TERMS), ('ThirdPartyNotices.txt', notice)]}
        require(selected == expected, 'Missing or changed versioned Windows SDK notices')
        matched = sorted(NOTICES)
    return dict(files=selected, matchedVersions=matched)


def packages(folder, receipt):
    """Compare the exact net461 selections against every archived package and the private SDK receipt."""
    files = receipt['package']['files']
    result = {}
    require(len(receipt['managed']['packages']) == 6, 'Unexpected support package count')
    for name, digest in sorted(receipt['managed']['packages'].items()):
        with ZipFile(original(folder / (name + '.nupkg'), digest)) as package:
            spec, = (p for p in package.namelist() if p.endswith('.nuspec'))
            metadata = ET.fromstring(package.read(spec)).find('{*}metadata')
            license_name = metadata.findtext('{*}license') or metadata.findtext('{*}licenseUrl')
            for item in (spec, 'LICENSE.TXT', 'THIRD-PARTY-NOTICES.TXT'):
                if item in package.namelist():
                    require(sha(package.read(item)) == files[f'notices/{name}/{item}.txt'], 'Different notice ' + item)
            outputs = {}
            for entry in package.namelist():
                if entry.startswith('lib/net461/') and entry.endswith('.dll'):
                    dll = Path(entry).name
                    value = sha(package.read(entry))
                    matches = [arch for arch in ('x86', 'x64', 'arm64')
                               if files[f'tools/net472/{arch}/{dll}'] == value]
                    direct = dll in {'System.IO.FileSystem.AccessControl.dll', 'System.Text.Encoding.CodePages.dll'}
                    require(len(matches) == (3 if direct else 0), 'Unexpected NuGet DLL selection ' + dll)
                    outputs[dll] = dict(sha256=value, matchingHosts=matches)
            result[name] = dict(license=license_name, net461=outputs)
    return result


def check_binding(receipt, selected):
    binding = receipt['binding']
    digest = sha(json.dumps(selected, sort_keys=True, separators=(',', ':')).encode())
    require(binding['synthetic'] is True and binding['installed'] is False
            and binding['compilerFiles'] == len(selected) and binding['compilerSha256'] == digest,
            'Different isolated binder')
    targets = binding['targets']
    require(set(targets) == TEMPLATES.keys()
            and all(item['sha256'] == item['repeatedSha256'] for item in targets.values()),
            'Missing or inconsistent repeated builds')
    require(sha(json.dumps(binding, sort_keys=True, separators=(',', ':')).encode()) == BINDING,
            'Review changed Windows binding evidence')
    return digest


def review(path, archives, win10=None, win6=None, expected=RECEIPT):
    receipt = json.loads(original(path, expected).read())
    require(receipt['sourceSha256'] == WIX_SOURCE, 'Unexpected WiX source')
    files = receipt['package']['files']
    present = {k: v for k, v in files.items() if k.lower().endswith(('mergemod.dll', '.cub'))}
    require((not present if 'binding' in receipt else len(present) == 14 and len(set(present.values())) == 5),
            'Unexpected Microsoft merge or validation assets')
    check_command(Path(candidate.__file__).read_text(encoding='utf-8'))
    hosts = {}
    for arch in TEMPLATES:
        with tempfile.TemporaryDirectory() as work:
            data = candidate.source(Path(work), arch, guarded=True, private=True).read_bytes()
            hosts[arch] = dict(templateSha256=check_template(data, arch), proposedFiles=host_files(files, arch))
    binder = check_binding(receipt, hosts['x64']['proposedFiles']) if 'binding' in receipt else None
    return dict(binderSha256=binder, receiptSha256=expected, mergeAndValidation=present, receiptNotices=notices(files),
                hosts=hosts, exclusions=sorted(EXCLUDED), packages=packages(archives, receipt),
                windowsSdks={v: support(files, v, p) for v, p in [('10.0.401', win10), ('6.0.428', win6)]})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('receipt', type=Path, help='Original private sdk.json from 64a865c5')
    parser.add_argument('packages', type=Path, help='Folder with the six pinned NuGet support archives')
    parser.add_argument('--sha256', default=RECEIPT, help='Trusted sha256 for another receipt such as a fixture run')
    parser.add_argument('--win10', type=Path, help='Microsoft .NET SDK 10.0.401 win-x64 ZIP')
    parser.add_argument('--win6', type=Path, help='Microsoft .NET SDK 6.0.428 win-x64 ZIP')
    args = parser.parse_args()
    print(json.dumps(review(args.receipt, args.packages, args.win10, args.win6, args.sha256), sort_keys=True, indent=2))
