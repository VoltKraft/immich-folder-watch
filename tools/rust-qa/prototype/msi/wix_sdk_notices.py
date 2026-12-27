"""Qualify both private SDK layouts with the original WiX configuration credit. No SDK export."""
import argparse
from contextlib import contextmanager
import json
import re
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import wix_recipient as cli
import wix_sdk_offline as offline
from inventory import require, sha

sdk = cli.sdk
binding = sdk.binding
canonical = binding.canonical
NATIVE = 'acbaf0b4952b74fb5eecab08d04259e636387f373cfad9f15417429971ec895f'
UPSTREAM = '851e0b7edae777b708c2feef47470190bdd8d067ba3154ff70be2a5f22bda0db'
OLD = '2d7ceacc4d53f492ae6b052f041682dfb042bb3b3b739dbe1cebd6043b4717cf'
COMPILER = '044eba89baab93f5dd26ba00ab903aa34f8baee601c6a482bde09c09fbc7382f'
CONFIGS = tuple(f'tools/net472/{arch}/wix.exe.config' for arch in sdk.ARCHES)
LAYOUT = {
    False: '45e5254805a2f44087bee2a4b35b138bb90e226cc21872130c9051185d21f60f',
    True: 'b9794ef0e7810cee21e8a9e8bc5b8b9b79cd3c4e2f636698ffc09285e8df3628',
}
# First corrected Windows builds at db6a23e2. Raw NuGet timestamps may vary.
PACKAGES = {
    False: '0cb053574f88569b28f9b4816c2a1a94ccc9d059885e20826ad351a5d6594d86',
    True: '3bd54f93524eca9a48793e134915d63092b9dcf343b82d5cb11cdd07096a85dc',
}
BINDING = '4b8b1abd93cc08efeee34374f79d079488d1df65571f38c8a16145103490af34'
# The compiler digest determines the synthetic PackageCode. Keep all other
# facts including the cabinet, guard and database readback pinned to the original.
FIXTURES = '078fc70efbce8475a6a4f99502fb3047e3fb4755c5b7eccfbe7384c92d98d519'


def restore(layout, source):
    """Only accept the original prolog and the exact seven-redirect serialization."""
    require(sha(source) == UPSTREAM, 'Unexpected upstream configuration')
    configs = [layout / key for key in CONFIGS]
    require(all(not p.is_symlink() and sha(p.read_bytes()) == OLD for p in configs),
            'Unexpected generated configuration')
    corrected = cli.source.with_notice(source, configs[0].read_bytes())
    require(sha(corrected) == cli.CONFIG, 'Unexpected configuration credit or settings')
    for path in configs:
        path.write_bytes(corrected)


def check_files(files, reduced):
    require(all(files.get(k) == cli.CONFIG for k in CONFIGS), 'Missing configuration credit')
    require(canonical(files) == LAYOUT[reduced], 'Different corrected file set')
    historical = dict(files, **{k: OLD for k in CONFIGS})
    require((len(historical), canonical(historical)) == sdk.LAYOUTS[reduced], 'Unexpected historical layout')
    require(canonical(sdk.audit.host_files(files, 'x64')) == COMPILER, 'Different corrected CLI')
    require(sdk.audit.notices(files)['matchedVersions'] == sorted(sdk.audit.NOTICES), 'Missing SDK notices')


def is_digest(value):
    return isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value) is not None


def check_package(package, reduced):
    require(package['id'] == sdk.ID and package['version'] == sdk.VERSION
            and package['nugetSha256'] == offline.PACKER, 'Different package identity or packer')
    raw = package.get('rawPackSha256')
    require(isinstance(raw, list) and len(raw) == 2 and all(is_digest(item) for item in raw)
            and is_digest(package['sha256']) and package['sha256'] == package['repeatedSha256'],
            'Inconsistent normalized SDK')
    require(package['sha256'] == PACKAGES[reduced], 'Unexpected normalized SDK')
    check_files(package['files'], reduced)


def check_targets(targets):
    require(set(targets) == {'x64', 'arm64'}, 'Both inert targets required')
    retained = {}
    for arch, info in targets.items():
        facts = dict(info)
        digest = facts.pop('sha256')
        require(is_digest(digest) and digest == facts.pop('repeatedSha256'),
                'Inconsistent fixture hashes')
        package = binding.build.guid(canonical([facts['product'], binding.VERSION, facts['template'],
                                                COMPILER, facts['inputs']]))
        require(facts.pop('package') == package, 'Unexpected synthetic package code')
        retained[arch] = facts
    require(canonical(retained) == FIXTURES, 'Different fixture inputs or readback')


def verify(report, reduced):
    """Verify a diagnostic receipt only. The historical product reader keeps its original pins."""
    require(report['sourceRevision'] == sdk.WIX_REVISION and report['sourceSha256'] == sdk.WIX_SOURCE
            and report['generatorSha256'] == sdk.text.MODIFIED and report['configSha256'] == cli.CONFIG,
            'Unexpected SDK inputs')
    require(canonical(report['managed']) == offline.MANAGED and canonical(report['native']) == NATIVE,
            'Unexpected compiler outputs or tools')
    require(report['sdkExecuted'] is reduced and report['msiBuilt'] is reduced and report['signed'] is False
            and ('binding' in report) is reduced, 'Unexpected SDK execution')
    check_package(report['package'], reduced)
    if reduced:
        result = report['binding']
        require(result['synthetic'] is True and result['installed'] is False and result['compilerFiles'] == 34
                and result['compilerSha256'] == COMPILER, 'Unexpected fixture compiler')
        check_targets(result['targets'])
        require(canonical(result) == BINDING, 'Unexpected corrected binding record')
    return report['package']['files']


def qualify(root, package):
    folder = root / 'binder'
    archive = root / f'{sdk.ID}.{sdk.VERSION}.nupkg'
    files = binding.extract(archive, package, folder)
    require(canonical(files) == COMPILER, 'Unexpected extracted compiler')

    def check():
        require({p.name: binding.build.digest(p) for p in folder.iterdir()} == files, 'Changed compiler')

    targets = {}
    for arch in ('x64', 'arm64'):
        attempts = []
        for run in ('1', '2'):
            check()
            attempts.append(binding.compile_one(root / (arch + run), arch, folder, COMPILER))
        first, second = attempts
        require(first == second, 'Different synthetic compilations for ' + arch)
        targets[arch] = dict(first, repeatedSha256=second['sha256'])
    check()
    check_targets(targets)
    return dict(synthetic=True, installed=False, compilerFiles=len(files), compilerSha256=COMPILER, targets=targets)


@contextmanager
def qualified(source, dotnet, vs, reduced):
    """Keep the checked package alive for the duration of the local comparison only."""
    require(sys.platform == 'win32', 'Requires Windows and Visual Studio')
    with TemporaryDirectory() as temp:
        root = Path(temp)
        layout = root / 'layout'
        downloads = root / 'downloads'
        sdk.stage(source, root, layout, binder=reduced)
        for url, filename, expected in offline.packages(sdk):
            with sdk.urlopen(url, timeout=90) as response:
                data = response.read()
            require(sha(data) == expected, 'Unexpected support package ' + filename)
            sdk.put(downloads / filename, data)
        sdk.notices(downloads, layout)
        managed = sdk.compile_managed(root, downloads, dotnet, dotnet, vs / 'MSBuild/Current/Bin',
                                      layout, binder=reduced)
        require(canonical(managed) == offline.MANAGED, 'Unexpected managed compilation')
        restore(layout, (root / 'wix.exe.config').read_bytes())
        native = sdk.compile_native(root, source, vs, layout)
        require(canonical(native) == NATIVE, 'Unexpected native compilation')
        package = sdk.package(layout, dotnet)
        check_package(package, reduced)
        report = dict(sourceRevision=sdk.WIX_REVISION, sourceSha256=sdk.WIX_SOURCE,
                      generatorSha256=sdk.text.MODIFIED, configSha256=cli.CONFIG,
                      managed=managed, native=native, package=package,
                      sdkExecuted=reduced, msiBuilt=reduced, signed=False)
        if reduced:
            report['binding'] = qualify(root, package)
        verify(report, reduced)
        yield report, root / f'{sdk.ID}.{sdk.VERSION}.nupkg'


def build(source, dotnet, vs, reduced):
    with qualified(source, dotnet, vs, reduced) as (report, _):
        return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ('source', 'dotnet', 'vs'):
        parser.add_argument(argument, type=Path)
    parser.add_argument('--bind-fixtures', action='store_true')
    args = parser.parse_args()
    record = build(args.source.resolve(), args.dotnet.resolve(), args.vs.resolve(), args.bind_fixtures)
    print(json.dumps(record, indent=2, sort_keys=True))
