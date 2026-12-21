"""Stage the historical WiX 6.0.2 Util action sources privately, without restoring or executing WiX."""
import argparse
import hashlib
from io import BytesIO
import os
from pathlib import Path
import re
import sys
import tarfile
import tempfile
import xml.etree.ElementTree as ET
from zipfile import ZipFile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import linked_inputs
from inventory import ACTION_STREAMS, WIX_REVISION, WIX_SOURCE, require, sha, write
from license_review import encode
from wix_license import MS_RL, original

ARCHIVE = '704a449165ff8dafa8c7347f894d6f6ff86ce261154d9ad7f3ce31a5ec7b4540'
TERMS = 'a992056365937ddea181a39c8204dfdc0ae664be356a00a0746df79d7b64283e'
CA = 'src/ext/Util/ca/'
LIB = 'src/ext/Util/wixlib/'
PROJECTS = {'utilca': CA, 'dutil': 'src/libs/dutil/WixToolset.DUtil/', 'wcautil': 'src/libs/wcautil/WixToolset.WcaUtil/'}
EXTRA_HEADERS = {'utilca.h', 'iis7util.h', 'rmutil.h', 'sczutil.h', 'uncutil.h'}
SUPPORT = set("""
LICENSE.TXT OSMFEULA.txt README.md nuget.config .gitattributes
src/Directory.Build.props src/Directory.Build.targets src/Directory.Build.rsp
src/Directory.vcxproj.props src/Directory.vcxproj.targets src/Directory.wixproj.targets
src/NativeMultiTargeting.Build.props src/CustomizedNativeRecommendedRules.ruleset
src/ver.rc src/vs_config.cmd src/build_init.cmd src/xsd/thmutil.xsd
src/libs/Directory.Build.props src/libs/libs.cmd src/libs/libs_t.proj
src/libs/dutil/README.md src/libs/dutil/dutil_t.proj src/libs/wcautil/README.md src/libs/wcautil/wcautil_t.proj
src/internal/Directory.Build.props
src/ext/caDecor.h src/ext/caDecor.wxi src/ext/caerr.wxi src/ext/ext.cmd src/ext/ext_t.proj src/ext/WixExt.props
src/ext/Util/Directory.Build.props src/ext/Util/README.md src/ext/Util/util_t.proj
src/ext/Util/wixlib/util.wixproj src/ext/Util/wixlib/UtilExtension.wxs src/ext/Util/wixlib/en-us.wxl
src/ext/Util/wixlib/UtilExtension_Platform.wxi src/ext/Util/wixlib/UtilExtension_x64.wxs
src/ext/Util/wixlib/UtilExtension_arm64.wxs src/ext/Util/wixext/WixToolset.Util.wixext.csproj
""".split())
SUPPORT.update('src/internal/SetBuildNumber/' + name for name in (
    'Directory.Packages.props.pp', 'SomeVerInfo.cs.pp', 'SomeVerInfo.props.pp', 'SomeVerInfo.rc.pp',
    'SomeVerInfo.targets', 'SomeVerInit.props', 'SomeVerInit.verproj', 'global.json.pp'))


def selected(name):
    if name in SUPPORT:
        return True
    return any(name.startswith(prefix) and re.fullmatch(
        r'(?:inc/|build/)?[A-Za-z0-9_][A-Za-z0-9_.-]*\.(?:cpp|h|def|vcxproj|props|nuspec)', name[len(prefix):])
        for prefix in PROJECTS.values())


def text(raw):
    require(not raw.startswith((b'MZ', b'PK\x03\x04', b'!<arch>')) and b'\x00' not in raw, 'Unexpected binary')
    return raw.decode('utf-8-sig')


def sources(path):
    files = {}
    seen = set()
    with tarfile.open(fileobj=original(path, WIX_SOURCE), mode='r:gz') as tree:
        for member in tree:
            prefix, _, name = member.name.partition('/')
            if not selected(name):
                continue
            require(prefix == 'wix-' + WIX_REVISION and member.isfile() and name.lower() not in seen,
                    'Unexpected source path, link or duplicate')
            seen.add(name.lower())
            raw = tree.extractfile(member).read()
            text(raw)
            files[name] = raw
    require(SUPPORT <= set(files) and sha(files['LICENSE.TXT']) == MS_RL and sha(files['OSMFEULA.txt']) == TERMS,
            'Missing build metadata or original terms')
    return files


def project(files, key):
    """Check all declared units and retain headers even if the VC project omits them."""
    prefix = PROJECTS[key]
    inputs = {n[len(prefix):].lower(): b for n, b in files.items() if n.startswith(prefix)}
    xml = ET.fromstring(inputs[key + '.vcxproj'])
    entries = xml.findall('{*}ItemGroup/{*}ClCompile')
    units = [e.attrib['Include'].lower() for e in entries]
    conditional = [e.attrib['Include'] for e in entries if e.get('Condition')]
    require(conditional == (['sceutil.cpp'] if key == 'dutil' else []) and
            len(units) == len(set(units)) == {'utilca': 30, 'dutil': 69, 'wcautil': 8}[key] and
            set(units) == {n for n in inputs if n.endswith('.cpp')}, 'Unexpected compilation units')
    headers = {n for n in inputs if n.endswith('.h')}
    declared = {e.attrib['Include'].replace('\\', '/').lower() for e in xml.findall('{*}ItemGroup/{*}ClInclude')}
    require(declared <= headers, 'Missing declared header')
    for name, raw in inputs.items():
        if not name.endswith('.nuspec'):
            require(b'Copyright (c) .NET Foundation and contributors.' in raw
                    and b'Microsoft Reciprocal License' in raw, 'Missing original notice')
    return dict(compileUnits=len(units), conditional=conditional, headers=len(headers),
                additionalHeaders=sorted(headers - declared))


def bindings(files):
    """Follow the three historical action names through the WiX template and native exports."""
    template = ET.fromstring(files[LIB + 'UtilExtension_Platform.wxi'])
    ref = '$(var.Prefix)UtilCA$(var.Suffix)'
    require(any(x.get('Id') == ref and x.get('SourceFile') == '!(bindpath.utilca.$(var.platform))utilca.dll'
                for x in template.findall('.//{*}Binary')), 'Missing action DLL binding')
    exports = text(files[CA + 'utilca.def']).split()
    actions = {}
    for symbol, obj in linked_inputs.ACTIONS.items():
        source = CA + obj.removesuffix('.obj') + '.cpp'
        entries = [x for x in template.findall('.//{*}CustomAction') if x.get('DllEntry') == symbol]
        require(len(entries) == 1 and entries[0].get('BinaryRef') == ref and exports.count(symbol) == 1
                and 'UINT __stdcall ' + symbol + '(' in text(files[source]), 'Unexpected action export')
        actions[symbol] = source
    decoration = text(files['src/ext/caDecor.wxi'])
    for arch, suffix in (('x64', '_X64'), ('arm64', '_A64')):
        wrapper = text(files[LIB + 'UtilExtension_' + arch + '.wxs'])
        require('define platform=' + arch in wrapper and 'include UtilExtension_Platform.wxi' in wrapper
                and 'define Prefix="Wix4"' in decoration and f'define Suffix="{suffix}"' in decoration
                and ACTION_STREAMS[arch] == 'Binary.Wix4UtilCA' + suffix, 'Different action stream')
    return actions


def crlf(raw):
    return sha(raw.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n'))


def pdb_files(records, files):
    """Reconstruct the same source keys as linked_inputs.check_sources for the selected text only."""
    found = {}
    for name, digest in records.items():
        if '/wix/wix/src/' in name:
            key = name.split('/wix/wix/')[1]
        else:
            match = re.search(r'/\.nuget/packages/wixtoolset\.(dutil|wcautil)/6\.0\.2/.*/([^/]+\.h)$', name)
            require(match, 'Unreviewed package source')
            key = PROJECTS[match[1]].lower() + 'inc/' + match[2]
        require(found.setdefault(key, digest) == digest, 'Conflicting PDB digests')
    raw = {name.lower(): data for name, data in files.items()}
    for key, digest in found.items():
        require(key in raw and crlf(raw[key]) == digest, 'Different or missing PDB source ' + key)
    return found


def retained_symbols(path, files):
    """Optional offline comparison with an operator's previously retained, authorized release archive."""
    matches = {}
    with path.open('rb') as stream:
        require(hashlib.file_digest(stream, 'sha256').hexdigest() == linked_inputs.ARTIFACTS, 'Wrong release ZIP')
        stream.seek(0)
        with ZipFile(stream) as release, ZipFile(BytesIO(release.read('wix-pdbs.1.0.0.zip'))) as symbols:
            for arch in ('x64', 'ARM64'):
                pdb = symbols.read(arch + '/utilca.pdb')
                _, records, _, _ = linked_inputs.modules_and_files(list(linked_inputs.pdb_streams(pdb)))
                found = pdb_files(records, files)
                require(len(found) == 130, 'Different PDB file count')
                matches[arch] = dict(pdbSha256=sha(pdb), matched=found)
    return matches


def selection(files):
    projects = {key: project(files, key) for key in PROJECTS}
    extras = {n.split('/')[-1] for p in projects.values() for n in p['additionalHeaders']}
    includes = {h.lower() for n, b in files.items() if n.endswith(('.cpp', '.h'))
                for h in re.findall(r'^\s*#\s*include\s+"([^"]+)"', text(b), re.M)}
    require(extras == EXTRA_HEADERS and extras <= includes, 'Different additional headers')
    report = dict(wixRevision=WIX_REVISION, sourceSha256=WIX_SOURCE, projects=projects,
                  actions=bindings(files), streams=ACTION_STREAMS, distributionApproved=False,
                  originalSha256={n: sha(b) for n, b in files.items()},
                  crlfSha256={n: crlf(b) for n, b in files.items() if n.endswith(('.cpp', '.h'))})
    return {**files, 'selection.json': encode(report)}


def verify(path, selected_files):
    with ZipFile(original(path, ARCHIVE)) as archive:
        require(sorted(archive.namelist()) == sorted(selected_files)
                and all(archive.read(k) == v for k, v in selected_files.items()), 'Unexpected Util source ZIP')


def save(path, selected_files):
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        staged = Path(tmp) / 'util.zip'
        write(staged, selected_files)
        verify(staged, selected_files)
        os.link(staged, path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--private-output', type=Path)
    mode.add_argument('--verify', type=Path)
    parser.add_argument('--retained-release', type=Path, help='Optional, read only previously authorized local symbols')
    args = parser.parse_args()
    files = sources(args.source)
    selected_files = selection(files)
    matches = retained_symbols(args.retained_release, files) if args.retained_release else None
    if args.private_output:
        save(args.private_output, selected_files)
    else:
        verify(args.verify, selected_files)
    print(encode(dict(archiveSha256=ARCHIVE, originalFiles=len(files), pdbComparison=matches,
                      distributionApproved=False)).decode(), end='')


if __name__ == '__main__':
    main()
