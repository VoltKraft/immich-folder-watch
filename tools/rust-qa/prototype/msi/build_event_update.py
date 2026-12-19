"""Build the private standalone Windows x64 event-log update from the exact 170eb55a archive."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
VERSION = '0.1.4'
ARCHIVE = 'b8fa6dcfc16b6400d06d31f4da1ab8de7a82872d492c2953077ff629b9643db8'
RESOURCE = {
    'revision': '170eb55a178f121aa570d42730b572cfc4bf9093',
    'dllSha256': '1570b4fb61b2e627c206789240e999ca5ec71793af364b0447265e36aae0eb54',
    'compilerSha256': '5b2bb2d2dbbce92777d6c6a8e06f43b3cf1d2aa0e931f0ebcfece363fd64ca7e',
}
BASE_FILES = {
    'build.py': '828db2ed75ff5488b37a4963532649b1e724fd0a0c702aff86d0bffd04910120',
    'Prototype.wxs': 'f0f8c0742f5bfa41c5f0ed593a5006e945f7bdfa6bc4b3ff67d8bc0e897ed229',
    'NativeEventLog.wxs': 'f85f13fd4c46430cb9adcb869a561bc79c077737827ba3fc0704f03adb5f683f',
}


def _base_recipe():
    for name, expected in BASE_FILES.items():
        if hashlib.sha256((HERE/name).read_bytes()).hexdigest() != expected:
            raise ValueError(f'Different private MSI build input: {name}')
    # This invocation has a separate version table. The original recipes use
    # their own builder's file hash in their PackageCodes and remain replayable.
    spec = importlib.util.spec_from_file_location('standalone_msi_base', HERE/'build.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.VERSIONS = {ARCHIVE: (VERSION, RESOURCE['revision'])}
    return module


def prepare(archive, directory, resource):
    base = _base_recipe()
    event = base.check_event_resource(resource, RESOURCE)
    facts = base.prepare(archive, directory)
    facts.update(eventMessages=event, upgradeCode=str(base.FAMILY), builderSha256=base.digest(Path(__file__)),
                 baseBuilderSha256=BASE_FILES['build.py'], fileManifestSha256=BASE_FILES['Prototype.wxs'])
    return facts


def build(archive, sdk, extension, output, resource):
    if sys.platform != 'win32' or struct.calcsize('P') != 8:
        raise ValueError('Build with native x64 Python and Windows Installer on the private Windows guest.')
    base = _base_recipe()
    output.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(dir=output) as temp:
        area = Path(temp)
        wix, util = base.extract_tools(sdk, extension, area)
        binaries = []
        for iteration in (1, 2):
            work = area/str(iteration)
            work.mkdir()
            payload = work/'files'
            facts = prepare(archive, payload, resource)
            messages = work/base.EVENT_DLL
            shutil.copyfile(resource[0], messages)
            if base.digest(messages) != facts['eventMessages']['sha256']:
                raise ValueError('Native message resource changed while staging it.')
            stamp = (payload/'REVISION.txt').stat().st_mtime
            os.utime(messages, (stamp, stamp))
            source = base.package_source(work, base.WXS, event_resource=True)
            facts.update(templateSha256=base.digest(source), sdkSha256=base.WIX, utilSha256=base.UTIL)
            parts = (facts['archiveSha256'], facts['templateSha256'], facts['baseBuilderSha256'],
                     facts['builderSha256'], base.WIX, base.UTIL, RESOURCE['dllSha256'], RESOURCE['compilerSha256'])
            facts['packageCode'] = base.guid(' '.join(parts))
            msi = work/'prototype.msi'
            args = [wix, 'build', '-arch', 'x64', '-pdbtype', 'none', '-ext', util,
                    '-d', 'EventMessages='+str(messages), '-d', 'Payload='+str(payload),
                    '-d', 'Version='+VERSION, '-d', 'ProductCode='+facts['productCode'],
                    '-intermediateFolder', work/'obj', '-o', msi, source]
            logfile = output/f'wix-{iteration}.log'
            with logfile.open('wb') as log:
                subprocess.run(args, cwd=work, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=300)
            base.normalize_summary(msi, facts['packageCode'])
            base.normalize_root_time(msi)
            binaries.append(msi)
        first, second = map(base.digest, binaries)
        if first != second:
            for index, file in enumerate(binaries, 1):
                shutil.copyfile(file, output/f'differing-build-{index}.msi')
            raise ValueError(f'The independent MSI builds differ: {first}, {second}')
        facts.update(sha256=first, repeatedSha256=second)
        shutil.copyfile(binaries[0], output/'prototype.msi')
        (output/'build.json').write_text(json.dumps(facts, indent=2, sort_keys=True)+'\n', encoding='utf-8')
        print(first, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('sdk', type=Path, nargs='?')
    parser.add_argument('extension', type=Path, nargs='?')
    parser.add_argument('output', type=Path, nargs='?')
    parser.add_argument('--check-input', action='store_true')
    parser.add_argument('--event-resource', nargs=2, type=Path, required=True, metavar=('DLL', 'COMPILER_JSON'))
    args = parser.parse_args()
    if args.check_input and not any((args.sdk, args.extension, args.output)):
        with tempfile.TemporaryDirectory() as work:
            print(json.dumps(prepare(args.archive, Path(work)/'files', args.event_resource), indent=2))
    elif not args.check_input and all((args.sdk, args.extension, args.output)):
        build(args.archive.resolve(), args.sdk.resolve(), args.extension.resolve(), args.output.resolve(), args.event_resource)
    else:
        parser.error('Supply only the portable archive for --check-input, or all four positional build arguments.')
