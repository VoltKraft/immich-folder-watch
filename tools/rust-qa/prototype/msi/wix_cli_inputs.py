"""Trace the 21 support DLLs shared by the e2845a6c CLI and the alternative helper trial offline."""
import argparse
import json
from pathlib import Path
import sys
from zipfile import ZipFile

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import wix_framework_probe as framework
import wix_microsoft as microsoft
import wix_mingw_cli as alternative
from wix_license import original, require, sha

SDK = '10.0.401'
PREFIX = f'sdk/{SDK}/Sdks/Microsoft.NET.Sdk/tools/net472/'
DIRECT = {'System.IO.FileSystem.AccessControl.dll', 'System.Text.Encoding.CodePages.dll'}
REPLACED = {'System.Collections.Immutable.dll', 'System.Reflection.Metadata.dll'}


def compare_sdk(files, windows):
    libraries = {name + '.dll' for name in framework.LOCAL} | REPLACED | {'System.IO.Pipelines.dll'}
    support = {name for name in files if name.endswith('.dll') and not name.startswith('WixToolset.')}
    require(len(libraries) == 19 and support == libraries | DIRECT, 'Unexpected support library set')
    members = {PREFIX + name: files[name] for name in libraries}
    members.update({'LICENSE.txt': microsoft.TERMS, 'ThirdPartyNotices.txt': microsoft.NOTICES[SDK]})
    with ZipFile(windows) as sdk:
        microsoft.check_entries(sdk, members)
    return members


def compare_packages(files, downloads):
    records = {}
    seen = set()
    for package, digest in framework.PACKAGES.items():
        with ZipFile(original(downloads / (package + '.nupkg'), digest)) as archive:
            spec, = (name for name in archive.namelist() if name.endswith('.nuspec'))
            evidence = {spec: sha(archive.read(spec))}
            for name in ('LICENSE.TXT', 'THIRD-PARTY-NOTICES.TXT'):
                if name in archive.namelist():
                    evidence[name] = sha(archive.read(name))
            libraries = {}
            for entry in archive.namelist():
                if not entry.startswith('lib/net461/') or not entry.endswith('.dll'):
                    continue
                name = Path(entry).name
                require(name in DIRECT | REPLACED and name not in seen, 'Unexpected net461 input')
                seen.add(name)
                value = sha(archive.read(entry))
                require((files[name] == value) == (name in DIRECT), 'Unexpected DLL origin for ' + name)
                require(len(evidence) == 3, 'Missing package terms for ' + name)
                libraries[entry] = dict(sha256=value, matchesCli=name in DIRECT)
            records[package] = dict(sha256=digest, evidence=evidence, libraries=libraries)
    require(seen == DIRECT | REPLACED and len(records) == 6, 'Incomplete support comparison')
    return records


def review(selection, combined, windows, downloads):
    with ZipFile(original(selection, alternative.cli.SELECTION)) as archive:
        host = json.loads(archive.read('direct.json'))['originalHost']
    trial = json.loads(combined.read_bytes())['cliFiles']
    changed = alternative.check(trial, host)
    return dict(originalCompiler=alternative.binding.BINDER, alternativeCompiler=alternative.BINDER,
                changed=changed, windowsMembers=compare_sdk(host, windows),
                packages=compare_packages(host, downloads), distributionApproved=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('selection', 'combined', 'windows', 'downloads'):
        parser.add_argument(name, type=Path)
    print(json.dumps(review(**vars(parser.parse_args())), indent=2, sort_keys=True))
