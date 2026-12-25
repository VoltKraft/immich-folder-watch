"""Compare e2845a6c against an offline WiX build with the configuration credit. Never export binaries."""
import argparse
from contextlib import contextmanager, redirect_stdout
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import uuid
from zipfile import ZipFile

# The original pack supplies the builder. Only these five helpers come from the observer.
HELPERS = {
    'recipient_msi': '387916b2ef0f3353af63afe6c4e01b3bea7955cb122d045477e05376da5c3d40',
    'wix_recipient': 'dfdfa673953cd2cf33655c0e8ae85ab73af9521a7c943483274d6b125c0030dd',
    'wix_sources': 'c1982874f0ee19fdb19ccf48cd3d4228c163b4dade81c75642ebcf1d04862d1e',
    'wix_sdk_offline': '8f2cc9bd7c2b608690acf7d5cec4c358a57f40b6c80c9fecacc1d04a713eddde',
    'wix_sdk_notices': 'affc45265840c2975f51cfb3cd9326b6cebf44aeb2bab2fbb0b746ab59d5aba8',
}
SDK = '3bd54f93524eca9a48793e134915d63092b9dcf343b82d5cb11cdd07096a85dc'
CLI = '044eba89baab93f5dd26ba00ab903aa34f8baee601c6a482bde09c09fbc7382f'
# Original ZIP and predicted MSI. A prediction is never a build record.
ORIGINAL = {
    'x64': 'f910e27da4b062396866d17ae80fbd577bc6f3247da8d2390ba0fea285aa6318',
    'arm64': '5e151b9dfa1667173530066aacb7679cf72fc1a4f01522347adbe3729b86d2cb',
}
EXPECTED = {
    'x64': '7a00f27cb9cb6a47f41864b9070c0d06a7a44d47ae319581aa3d54b1d0c999bb',
    'arm64': '481cd15d230f435f141049de6848494a3c842689c5cbbeec003c2c9932f8e4db',
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(raw):
    return sha256(raw).hexdigest()


def code(recipe):
    value = uuid.uuid5(uuid.UUID(recipe['upgradeCode']), json.dumps(recipe, sort_keys=True))
    return '{' + str(value).upper() + '}'


def prediction(facts):
    recipe = facts.copy()
    original = recipe.pop('sha256')
    require(original == recipe.pop('repeatedSha256'), 'Original bindings differ')
    old = recipe.pop('packageCode')
    require(old == code(recipe), 'Different original PackageCode')
    recipe.update(sdkSha256=SDK, sourceBinder=dict(recipe['sourceBinder'], compilerSha256=CLI))
    new = code(recipe)
    require(old != new, 'Expected a different PackageCode')
    return dict(originalPackageCode=old, originalSha256=original, expectedPackageCode=new,
                expectedSha256=EXPECTED[recipe['architecture']], expectedRecipe=recipe)


def compare_bytes(data, expected, *, rebuilt):
    """Only the one ASCII PackageCode may differ. Never write a modified installer."""
    before, after = expected['originalPackageCode'].encode(), expected['expectedPackageCode'].encode()
    original, current = expected['originalSha256'], expected['expectedSha256']
    if rebuilt:
        before, after, original, current = after, before, current, original
    require(digest(data) == original and data.count(before) == 1 and after not in data,
            'Different MSI or ambiguous PackageCode')
    require(digest(data.replace(before, after)) == current, 'MSI differs outside the PackageCode')
    return data.index(before)


def project(arch, archive):
    with archive.open('rb') as stream:
        require(digest(stream.read()) == ORIGINAL[arch], 'Different historical ZIP')
        stream.seek(0)
        with ZipFile(stream) as z:
            facts = json.loads(z.read('build.json'))
            require(facts['architecture'] == arch, 'Different architecture')
            expected = prediction(facts)
            offset = compare_bytes(z.read('prototype.msi'), expected, rebuilt=False)
    return dict(projection=expected, packageCodeOffset=offset, productMsiBuilt=False)


@contextmanager
def use_corrected_tools(candidate, binder, trial):
    """Change only the two build inputs in this process after the unmodified recipe passed."""
    previous = candidate.PRIVATE_SDK, binder.BINDER
    require(trial.PACKAGES[True] == SDK and trial.COMPILER == CLI and trial.binding is binder
            and binder.candidate is candidate, 'Different corrected tools')
    try:
        candidate.PRIVATE_SDK, binder.BINDER = SDK, CLI
        yield
    finally:
        candidate.PRIVATE_SDK, binder.BINDER = previous


def compare_result(output, expected):
    raw = (output / 'build.json').read_bytes()
    result = json.loads(raw)
    require(digest(raw) == '748adad8ec91b539fa52b6964115dd8e6cf0dbf2740b87002826b1b54115d038',
            'Unexpected x64 build.json bytes')
    require(result == dict(expected['expectedRecipe'], packageCode=expected['expectedPackageCode'],
                           sha256=expected['expectedSha256'], repeatedSha256=expected['expectedSha256']),
            'Different corrected build record')
    offset = compare_bytes((output / 'prototype.msi').read_bytes(), expected, rebuilt=True)
    return dict(build=result, buildRecordSha256=digest(raw), packageCodeOffset=offset,
                originalMatchedAfterCodeComparison=True)


def bind(root, driver, trial, expected, tools):
    driver.check_guest()
    folder, dotnet, vs, rust = (p.resolve(strict=True) for p in tools)
    sdk = trial.sdk
    inputs = trial.offline.Inputs(sdk, folder)
    candidate = driver.candidate
    toolchain = candidate.ROOT / 'artifacts/rust/toolchain'
    require(not toolchain.is_relative_to(rust), 'Keep the toolchain separate')
    shutil.copytree(rust, toolchain)
    os.environ['GITHUB_WORKSPACE'] = str(candidate.ROOT)
    os.environ['PATH'] = str(toolchain / 'bin') + os.pathsep + os.environ['PATH']
    source = folder / 'wix.tar.gz'
    previous = sdk.urlopen
    try:
        sdk.urlopen = inputs.open
        with trial.qualified(source, dotnet, vs, True) as (report, archive):
            require(inputs.reads == inputs.cache.keys(), 'Incomplete offline SDK input replay')
            driver.check_guest()
            driver.offline.check(archive, SDK)
            payload = root / 'payload'
            driver.rebuild_messages(payload, root, expected['expectedRecipe'])
            with use_corrected_tools(candidate, trial.binding, trial):
                candidate.compile_msi(payload, archive, root / 'out', 'x64',
                                      expected['expectedRecipe']['revision'], private=True)
            driver.offline.check(archive, SDK)
            result = compare_result(root / 'out', expected)
            return dict(result, inputs=inputs.hashes, sdk=report)
    finally:
        sdk.urlopen = previous


def replay(pack, payload, receipt, tools):
    """Run once per isolated interpreter. The restored project precedes the five extra modules."""
    if tools:
        require(sys.platform == 'win32' and not os.environ.get('CI'), 'Local Windows VM required')
    with TemporaryDirectory() as temp:
        root = Path(temp).resolve()
        project = root / 'project'
        helpers = root / 'helpers'
        helpers.mkdir()
        for name, pin in HELPERS.items():
            path = Path(__file__).with_name(name + '.py')
            raw = path.read_bytes()
            require(digest(raw) == pin, 'Different helper ' + name)
            (helpers / path.name).write_bytes(raw)
        sys.path.insert(0, str(helpers))
        import recipient_msi as provider
        original = provider.compare(pack, payload, receipt, project, None)
        import offline_msi_private as driver
        import wix_sdk_notices as trial
        base = project / provider.BASE
        require(all(Path(sys.modules[n].__file__).parent == helpers for n in HELPERS)
                and Path(trial.sdk.__file__).parent == base and Path(driver.__file__).parent == base,
                'Wrong module origin')
        facts = driver.inspect(payload, receipt, provider.REVISION, provider.PAYLOAD, provider.RECEIPT, root)
        expected = prediction(facts)
        with use_corrected_tools(driver.candidate, trial.binding, trial):
            computed = driver.inventory.windows_recipe(root / 'payload', 'x64', provider.REVISION,
                                                       facts['processGuard'], private=True)
        require(computed == dict(expected['expectedRecipe'], packageCode=expected['expectedPackageCode']),
                'Different corrected recipe')
        record = dict(historical=original, projection=expected, productMsiBuilt=False, sdkBuilt=False,
                      installed=False, distributionApproved=False, helpers=HELPERS,
                      observerSha256=digest(Path(__file__).read_bytes()))
        if tools:
            with redirect_stdout(sys.stderr):
                actual = bind(root, driver, trial, expected, tools)
            record.update(actual=actual, productMsiBuilt=True, sdkBuilt=True)
        return record


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest='mode', required=True)
    observer = modes.add_parser('project')
    observer.add_argument('arch', choices=ORIGINAL)
    observer.add_argument('archive', type=Path)
    recipient = modes.add_parser('replay')
    for argument in ('pack', 'payload', 'receipt'):
        recipient.add_argument(argument, type=Path)
    recipient.add_argument('--bind', nargs=5, type=Path, metavar=('INPUTS', 'DOTNET', 'VS', 'RUST', 'NEW_JSON'))
    args = parser.parse_args()
    require(sys.flags.isolated and sys.dont_write_bytecode, 'Use python -IB')
    if args.mode == 'project':
        record = project(args.arch, args.archive)
    elif args.bind:
        *tools, destination = args.bind
        require(not destination.exists(), 'Choose a new private report path')
        record = replay(args.pack, args.payload, args.receipt, tools)
    else:
        record = replay(args.pack, args.payload, args.receipt, None)
    data = (json.dumps(record, indent=2, sort_keys=True) + '\n').encode()
    if args.mode == 'replay' and args.bind:
        # Native child processes can also write to the console.
        with destination.open('xb') as output:
            output.write(data)
    else:
        sys.stdout.buffer.write(data)
