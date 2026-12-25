"""Inventory the 23 pinned package manifests offline. Never infer consent from client flags."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
from zipfile import ZipFile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import wix_nuget as support
import wix_upstream as upstream
from inventory import require, sha
from license_review import encode

framework = upstream.sdk.framework
FRAMEWORK = 'Microsoft.NETFramework.ReferenceAssemblies.net472'
STANDARD = 'NETStandard.Library'
REFERENCES = {FRAMEWORK: '1.0.3', STANDARD: '2.0.3'}
LICENSE = 'd4610d405ef708b4af60529fcbe8e61ece6f8a3b9ed1988b6cd0274abd406f97'
THIRD = 'fd880d29a522f238c178452b38cbf196bb5c0dab7ebfdc590b02b8e5019ebc71'
MEMBERS = '13a9cd310e889dc0882e33845747ca56d5dd6e0c4dff4d3be2104ed4a7b07822'
TRIALS = {'windowsSupport': '092be6f7ed767cc1edb7e604df085ea894f7a693be39dfbdebce9e9f7fdb3b53',
          'stableSupport': 'db50dbd92a9d809175b67e59402dc8644f2e44f0ba316d3b13a0fbed88d19e95'}


def manifest(package, name, version):
    spec, = (k for k in package.namelist() if k.endswith('.nuspec'))
    raw = package.read(spec)
    meta = ET.fromstring(raw).find('{*}metadata')
    require((meta.findtext('{*}id'), meta.findtext('{*}version')) == (name, version), 'Wrong package identity')
    flags = meta.findall('{*}requireLicenseAcceptance')
    value = (flags[0].text or '').lower() if flags else None
    require(len(flags) <= 1 and value in (None, 'true', 'false'), 'Ambiguous acceptance flag')
    return dict(version=version, manifestSha256=sha(raw), authors=meta.findtext('{*}authors'),
                license=meta.findtext('{*}license'), licenseUrl=meta.findtext('{*}licenseUrl'),
                requireLicenseAcceptance=value, developmentDependency=meta.findtext('{*}developmentDependency'),
                role='reference' if name in REFERENCES else 'support')


def inspect_reference(package, name, row, hosts):
    if name == FRAMEWORK:
        url = 'https://github.com/Microsoft/dotnet/blob/master/LICENSE'
        selected = ['build/.NETFramework/v4.7.2/' + dll + '.dll' for dll in framework.FRAMEWORK]
        row.update(externalLicenseSha256=LICENSE)
    else:
        url = 'https://github.com/dotnet/standard/blob/master/LICENSE.TXT'
        selected = ['build/netstandard2.0/ref/netstandard.dll']
        terms = {k: sha(package.read(k).replace(b'\r\n', b'\n')) for k in ('LICENSE.TXT', 'THIRD-PARTY-NOTICES.TXT')}
        require(terms == {'LICENSE.TXT': upstream.MIT, 'THIRD-PARTY-NOTICES.TXT': THIRD}, 'Changed reference notices')
        row.update(embeddedLfSha256=terms)
    require(row['license'] is None and row['licenseUrl'] == url, 'Changed reference license URL')
    dlls = {k: sha(package.read(k)) for k in package.namelist() if k.lower().endswith('.dll')}
    for host in hosts.values():
        require(set(dlls.values()).isdisjoint(host.values()), 'Whole reference DLL copied to CLI')
    row.update(dllsCompared=len(dlls), compileReferences={k: dlls[k] for k in selected})


def review(extra, downloads, license_file, trials=None):
    original = upstream.sdk.original
    original(license_file, LICENSE)
    hosts = {'product': json.load(original(upstream.REFERENCE, upstream.PIN))['originalHost']}
    if trials:
        for (key, digest), path in zip(TRIALS.items(), trials, strict=True):
            hosts[key] = json.load(original(path, digest))['cliFiles']
    require(all(len(files) == 34 for files in hosts.values()), 'Incomplete compiler inventory')
    packages = {}
    additional = {k: (v, framework.PACKAGES[k.lower() + '.' + v]) for k, v in {**support.DIRECT, **REFERENCES}.items()}
    for name, (version, digest) in {**support.PACKAGES, **additional}.items():
        path = (downloads if name in additional else extra) / f'{name.lower()}.{version}.nupkg'
        with ZipFile(original(path, digest)) as z:
            row = manifest(z, name, version)
            row.update(packageSha256=digest)
            if name in REFERENCES:
                inspect_reference(z, name, row, hosts)
            else:
                expected = 'Apache-2.0' if name.startswith('NuGet.') else 'MIT'
                require(row['license'] == expected, 'Unexpected support license')
            packages[name] = row
    refs = {k: v for row in packages.values() for k, v in row.get('compileReferences', {}).items()}
    lines = ''.join(f'{v}  {k}\n' for k, v in sorted(refs.items()))
    require(sha(lines.encode()) == MEMBERS and sum(row.get('dllsCompared', 0) for row in packages.values()) == 350,
            'Different compile inputs')
    flags = Counter(row['requireLicenseAcceptance'] or 'omitted' for row in packages.values())
    require(flags == {'true': 12, 'false': 3, 'omitted': 8}, 'Changed acceptance metadata')
    return dict(packages=packages, flags=flags, referencesSha256=MEMBERS, comparedWith=sorted(hosts),
                operatorVerified=False, distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('extra', 'downloads', 'license_file'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--trials', nargs=2, type=Path, metavar=('WINDOWS_SUPPORT_JSON', 'STABLE_SUPPORT_JSON'))
    sys.stdout.buffer.write(encode(review(**vars(parser.parse_args()))))
