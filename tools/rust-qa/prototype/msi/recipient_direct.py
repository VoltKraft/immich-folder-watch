"""Private e2845a6c direct compiler replay. Bind only in the offline Windows VM. Never install."""
import argparse
from contextlib import contextmanager, redirect_stdout
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
OBSERVER = 'cf3077d8fb75f1fcadf48d96ef951825d6635007dd637da590311e3d21478fb0'
if hashlib.sha256((HERE / 'recipient_notices.py').read_bytes()).hexdigest() != OBSERVER:
    raise ValueError('Different projection reader')
if __name__ == '__main__':
    sys.path.insert(0, str(HERE))
import recipient_notices as historical
if __name__ == '__main__':
    sys.path.pop(0)

require, digest = historical.require, historical.digest
HELPERS = {
    **{k: historical.HELPERS[k] for k in ('recipient_msi', 'wix_recipient', 'wix_sources')},
    'wix_mingw': 'e3e5464ab910ba4bda1b944ddec5ff4ad6e94c56b4b387ddb0761683314d43f9',
    'wix_mingw_cli': '77c1edffd16c0617b3bbb1f66bdc331b1befea87bf02226a031677b083259908',
    'wix_cli_inputs': '73fdfe164c114634d4a0032ab38eea439399f13e0f43e528c06b3a7e88017955',
}
ARCHIVE = '4f77158ed95fc203837eda735245ed58ea2143390f3f49f28e6ad72193b60099'
CLI = 'cc284cc87d3df627faaba9fc66cf1051a191ccbe43f207a5f11d44130627089d'
FIXTURE_INPUTS = 'f97223ee0f34489c2a1fa7ea1fec36d29aadf180803420e3ccf95f1b788cdb75'
FIXTURES = '45dec72030e990849da1c0e1f6ca6dcedf09710b2f6262f6472cecc752a62e2a'
SDK_ZIP = ('24b670ad3d923bfcf47df6c3b034152398b42f6dbc388e10d783aee1cfb5e581'
           '7d399fc0ae2a12cfa822a55e61d34830ccb15c50ef6efee437ab874bb7c79430')
EXPECTED = {
    'x64': 'e70b956e9bc4f262f21458fca3e69965ec6abd5a42825e065adddcab933f0479',
    'arm64': 'e5ed1b2a5275775f7713a5a6fa40c186a010ee08ffa1f903de9bd547644de019',
}
BUILD = '1236de67e554b104acddb14060e4ed50e2b10501fede2b1ed849a565aa89a6ea'


def prediction(facts):
    # Reuse the historical identity checks, then derive the direct variant from the same recipe.
    result = historical.prediction(facts)
    recipe = result['expectedRecipe']
    recipe['sdkSha256'] = ARCHIVE
    recipe['sourceBinder']['compilerSha256'] = CLI
    result.update(expectedPackageCode=historical.code(recipe), expectedSha256=EXPECTED[recipe['architecture']])
    return result


def project(arch, archive):
    with archive.open('rb') as f:
        require(hashlib.file_digest(f, 'sha256').hexdigest() == historical.ORIGINAL[arch], 'Different original ZIP')
        f.seek(0)
        with ZipFile(f) as z:
            facts = json.loads(z.read('build.json'))
            require(facts['architecture'] == arch, 'Different architecture')
            expected = prediction(facts)
            offset = historical.compare_bytes(z.read('prototype.msi'), expected, rebuilt=False)
    return dict(projection=expected, packageCodeOffset=offset, productMsiBuilt=False)


@contextmanager
def direct_identity(candidate, binding, facts):
    previous = candidate.PRIVATE_SDK, binding.BINDER
    require(binding.candidate is candidate and previous == (facts['sdkSha256'], facts['sourceBinder']['compilerSha256']),
            'Original compiler identity required')
    try:
        candidate.PRIVATE_SDK, binding.BINDER = ARCHIVE, CLI
        yield
    finally:
        candidate.PRIVATE_SDK, binding.BINDER = previous


def check_archive(archive, members):
    with archive.open('rb') as stream:
        require(hashlib.file_digest(stream, 'sha256').hexdigest() == ARCHIVE, 'Different direct compiler ZIP')
        stream.seek(0)
        with ZipFile(stream) as z:
            require(z.namelist() == sorted(members) and all(digest(z.read(k)) == v for k, v in members.items()),
                    'Unexpected compiler ZIP entries')


def native_inputs(native, selection, folder, work):
    """Require the retained source changes and terms as well as the helper and its build report."""
    report = json.load(native.cli.sdk.original(folder / 'receipt.json', native.REPORT))
    _, changes = native.prepare(selection, work)
    require(changes == report['changes'], 'Different helper changes')
    files = {p.relative_to(work).as_posix(): p.read_bytes() for p in work.rglob('*') if p.is_file()}
    with ZipFile(native.cli.sdk.original(selection, native.cli.SELECTION)) as z:
        for name in ('LICENSE.TXT', 'OSMFEULA.txt'):
            files[name] = z.read(name)
    found = {p.relative_to(folder).as_posix() for p in folder.rglob('*') if p.is_file()}
    require(found == files.keys() | {'receipt.json', 'wixnative.exe'}, 'Unexpected helper file set')
    require(len(files) == 145 and all((folder / k).read_bytes() == v for k, v in files.items()),
            'Missing or different helper sources or terms')
    return native.cli.sdk.original(folder / 'wixnative.exe', native.IMAGE).read()


def compiler(root, driver, support, selection, native, downloads, dotnet, windows):
    alternative = support.alternative
    cli = alternative.cli
    with ZipFile(cli.sdk.original(selection, cli.SELECTION)) as z:
        report = json.loads(z.read('direct.json'))
        files = {k: z.read(k) for k in z.namelist() if cli.include(k)}
    terms = {name: digest(files[name]) for name in ('LICENSE.TXT', 'OSMFEULA.txt', 'notices/SimpleJson.txt')}
    original = report['originalHost']
    image = native_inputs(alternative.native, selection, native, root / 'changes')
    inputs = root / 'support'
    with windows.open('rb') as stream:
        require(hashlib.file_digest(stream, 'sha512').hexdigest() == SDK_ZIP, 'Different Windows .NET SDK')
        stream.seek(0)
        members = support.compare_sdk(original, stream)
        with ZipFile(stream) as z:
            for name, expected in members.items():
                if name.startswith(support.PREFIX):
                    data = z.read(name)
                    require(digest(data) == expected, 'Different support library')
                    cli.sdk.put(inputs / Path(name).name, data)
    packages = support.compare_packages(original, downloads)
    stage = root / 'managed'
    stage.mkdir()
    folder = stage / 'cli'
    metadata = cli.managed(stage, files, downloads, dotnet, folder, inputs, original)
    framework, = [k for k in packages if k.startswith('microsoft.netframework.')]
    with ZipFile(cli.sdk.original(downloads / (framework + '.nupkg'), packages[framework]['sha256'])) as z:
        external = {Path(p).stem for p in z.namelist() if p.startswith('build/.NETFramework/v4.7.2/')
                    and p.endswith('.dll')}
    changes = cli.confirm_bindings(metadata, external, report['bindings'])
    cli.redirect_config(folder / 'wix.exe.config', files['adapted/' + cli.source.CONFIG], metadata, changes)
    cli.sdk.put(folder / 'wixnative.exe', image)
    host = alternative.inventory(folder)
    changed = alternative.check(host, original)
    require(alternative.BINDER == CLI and len(host) == 34, 'Different direct compiler')
    prefix = alternative.binding.HOST
    archive = root / 'compiler.zip'
    driver.inventory.write(archive, {prefix + k: (folder / k).read_bytes() for k in host})
    entries = {prefix + k: v for k, v in host.items()}
    check_archive(archive, entries)
    details = dict(selection=cli.SELECTION, terms=terms, nativeReceipt=alternative.native.REPORT, files=host,
                   windowsSdkSha512=SDK_ZIP, windowsMembers=members, packages=packages,
                   compilerSha256=CLI, archiveSha256=ARCHIVE, changed=changed)
    return archive, entries, original, details


def fixture_inputs(binding, root):
    """Check the templates and inert inputs even on a host that cannot run either compiler."""
    result = {}
    for arch in ('x64', 'arm64'):
        facts, template = binding.fixture(root / ('preview-' + arch), arch, CLI)
        xml = template.read_bytes().replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
        facts['template'] = digest(xml)
        facts['package'] = binding.build.guid(binding.canonical(
            [facts['product'], binding.VERSION, facts['template'], CLI, facts['inputs']]))
        result[arch] = facts
    require(binding.canonical(result) == FIXTURE_INPUTS, 'Different fixture sources or identity')
    return result


def check_targets(binding, targets):
    require(set(targets) == {'x64', 'arm64'}, 'Missing fixture target')
    records = {}
    for arch, info in targets.items():
        record = info.copy()
        current = record.pop('sha256')
        require(isinstance(current, str) and len(current) == 64 and all(c in '0123456789abcdef' for c in current)
                and current == record.pop('repeatedSha256'), 'Fixture build mismatch')
        records[arch] = record
    require(binding.canonical(records) == FIXTURES, 'Different fixture identity or database')


def readback(output, expected):
    raw = (output / 'build.json').read_bytes()
    require(digest(raw) == BUILD, 'Different direct build receipt')
    actual = json.loads(raw)
    require(actual == dict(expected['expectedRecipe'], packageCode=expected['expectedPackageCode'],
                           sha256=expected['expectedSha256'], repeatedSha256=expected['expectedSha256']),
            'Different direct build facts')
    offset = historical.compare_bytes((output / 'prototype.msi').read_bytes(), expected, rebuilt=True)
    return dict(build=actual, buildRecordSha256=BUILD, packageCodeOffset=offset,
                originalMatchedAfterCodeComparison=True)


def bind(root, driver, alternative, rust, archive, entries, original, facts, expected):
    driver.check_guest()
    candidate = driver.candidate
    # The fixture reader verifies the historical reference before comparing the two changed files.
    targets = alternative.fixtures(root, root / 'extracted', original)
    check_targets(alternative.binding, targets)
    driver.check_guest()
    toolchain = candidate.ROOT / 'artifacts/rust/toolchain'
    require(not toolchain.is_relative_to(rust), 'Keep the Rust tools separate')
    shutil.copytree(rust, toolchain)
    os.environ['GITHUB_WORKSPACE'] = str(candidate.ROOT)
    os.environ['PATH'] = str(toolchain / 'bin') + os.pathsep + os.environ['PATH']
    driver.rebuild_messages(root / 'payload', root, expected['expectedRecipe'])
    check_archive(archive, entries)
    with direct_identity(candidate, alternative.binding, facts):
        candidate.compile_msi(root / 'payload', archive, root / 'out', 'x64', facts['revision'], private=True)
    check_archive(archive, entries)
    return dict(readback(root / 'out', expected), fixtures=targets)


def replay(pack, payload, receipt, tools=None, rust=None):
    """Run once per isolated interpreter. Only the authenticated product checkout supplies the builder."""
    if rust:
        require(tools and sys.platform == 'win32' and not os.environ.get('CI'), 'Local Windows VM required')
    with TemporaryDirectory() as temp:
        root = Path(temp).resolve()
        project = root / 'project'
        helpers = root / 'helpers'
        helpers.mkdir()
        for name, pin in HELPERS.items():
            path = HERE / (name + '.py')
            raw = path.read_bytes()
            require(digest(raw) == pin, 'Different observer ' + name)
            (helpers / path.name).write_bytes(raw)
        sys.path.insert(0, str(helpers))
        import recipient_msi as provider
        original = provider.compare(pack, payload, receipt, project, None)
        import offline_msi_private as driver
        base = project / provider.BASE
        # Keep the native source reader next to the original offline/windows tree and metadata reader.
        for name in HELPERS.keys() - {'recipient_msi'}:
            path = name + '.py'
            with (base / path).open('xb') as f:
                f.write((helpers / path).read_bytes())
        import wix_cli_inputs as support
        binding = support.alternative.binding
        require(Path(provider.__file__).parent == helpers and Path(driver.__file__).parent == base
                and all(Path(sys.modules[n].__file__).parent == base for n in HELPERS if n != 'recipient_msi'),
                'Different builder or helper origin')
        facts = driver.inspect(payload, receipt, provider.REVISION, provider.PAYLOAD, provider.RECEIPT, root)
        expected = prediction(facts)
        with direct_identity(driver.candidate, binding, facts):
            computed = driver.inventory.windows_recipe(root / 'payload', 'x64', provider.REVISION,
                                                       facts['processGuard'], private=True)
        require(computed == dict(expected['expectedRecipe'], packageCode=expected['expectedPackageCode']),
                'Different direct compiler recipe')
        record = dict(historical=original, projection=expected, fixtureInputs=fixture_inputs(binding, root),
                      helpers=HELPERS, observerSha256=digest(Path(__file__).read_bytes()),
                      compiled=False, productMsiBuilt=False, sdkBuilt=False, installed=False, distributionApproved=False)
        if tools:
            if sys.platform == 'win32':
                driver.check_guest()
            with redirect_stdout(sys.stderr):
                archive, entries, host, details = compiler(root, driver, support, *(p.resolve(strict=True) for p in tools))
                with direct_identity(driver.candidate, binding, facts):
                    selected = driver.candidate.private_tools(archive, root / 'extracted')
                require(selected == details['files'], 'Different compiler after extraction')
                record.update(compiled=True, compiler=details)
                if rust:
                    result = bind(root, driver, support.alternative, rust.resolve(strict=True),
                                  archive, entries, host, facts, expected)
                    record.update(productMsiBuilt=True, actual=result)
        provider.read(base / 'candidate.py', provider.ORIGINAL)
        return record


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest='mode', required=True)
    observer = modes.add_parser('project')
    observer.add_argument('arch', choices=EXPECTED)
    observer.add_argument('archive', type=Path)
    recipient = modes.add_parser('replay')
    for field in ('pack', 'payload', 'receipt'):
        recipient.add_argument(field, type=Path)
    recipient.add_argument('--compile', nargs=5, type=Path, metavar=('CLI_ZIP', 'NATIVE_DIR', 'PACKAGES', 'DOTNET', 'SDK_ZIP'))
    recipient.add_argument('--bind', nargs=2, type=Path, metavar=('RUST', 'NEW_JSON'))
    args = parser.parse_args()
    require(sys.flags.isolated and sys.dont_write_bytecode, 'Use python -IB')
    if args.mode == 'project':
        record = project(args.arch, args.archive)
    elif args.bind:
        rust, output = args.bind
        require(not output.exists(), 'Choose a new private report path')
        record = replay(args.pack, args.payload, args.receipt, args.compile, rust)
    else:
        record = replay(args.pack, args.payload, args.receipt, args.compile)
    raw = (json.dumps(record, indent=2, sort_keys=True) + '\n').encode()
    if args.mode == 'replay' and args.bind:
        with output.open('xb') as stream:
            stream.write(raw)
    else:
        sys.stdout.buffer.write(raw)
