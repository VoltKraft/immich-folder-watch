"""Check a private x64 MSI from one clean commit and an authenticated projects.json."""
import argparse
import contextlib
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import uuid


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    require(path.is_file() and not path.is_symlink(), 'Expected a regular file')
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def unique(pairs):
    fields = dict(pairs)
    require(len(fields) == len(pairs), 'Repeated candidate field')
    return fields


def authenticate(report, expected, revision, receipt, payload, *, local_inputs=False):
    raw = report.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == expected, 'Different project report')
    data = json.loads(raw, object_pairs_hook=unique)
    row = data['installers']['x64']
    require(re.fullmatch('[a-f0-9]{40}', revision) and revision == data['revision'] == row['revision']
            and data['sources']['windows-project-sources']['id'] == row['sourceId'],
            'Different candidate or project download')
    require(receipt.is_file() and not receipt.is_symlink(), 'Expected a regular build receipt')
    raw = receipt.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == row['buildSha256']
            and (local_inputs or digest(payload) == row['payloadSha256']), 'Different build or payload')
    facts = json.loads(raw, object_pairs_hook=unique)
    if local_inputs:
        # The producer's outer ZIP and windows-package.json are transport records.
        # The authenticated report identifies every byte that the local builder consumes.
        require({'portableSha256', 'sdkSha256'} <= row.keys() and 'x64' in data.get('windowsBinaries', {}),
                'Repeat the private import with the current SDK and compiler checks')
        binary = data['windowsBinaries']['x64']
        require(binary['sourceId'] == row['sourceId'] and binary['files'] == facts['files']
                and row['portableSha256'] == facts['archiveSha256'] and row['sdkSha256'] == facts['sdkSha256'],
                'Different local build references')
        row = dict(row, supportFiles=binary['supportFiles'])
    version = row['version']
    require(re.fullmatch(r'0\.2\.[1-9][0-9]{0,4}', version) and int(version[4:]) <= 65535
            and facts['version'] == version and facts['architecture'] == 'x64'
            and facts['revision'] == revision and facts['experimental'] is False
            and facts['sha256'] == facts['repeatedSha256'] == row['msiSha256'],
            'Different x64 installer identity')
    pack = data['sources']['windows-project-sources']['sha256']['project.pack']
    require(re.fullmatch('[a-f0-9]{64}', pack), 'Invalid project pack digest')
    return data['tree'], pack, row, facts


def identity(candidate, row, arch, revision):
    """Supply only the verified build number. Derive the rest from the restored builder."""
    require(arch == 'x64' and revision == row['revision'], 'Different recipient build')
    family = candidate.FAMILIES[arch]
    return dict(revision=revision, architecture=arch, target=candidate.TARGETS[arch], experimental=False,
                upgradeCode=str(family), version=row['version'],
                productCode='{' + str(uuid.uuid5(family, 'product ' + revision)).upper() + '}')


def checkout(revision, tree):
    def git(*args):
        return subprocess.check_output(['git', '--no-replace-objects', *args], text=True).strip()

    require(git('rev-parse', 'HEAD') == revision and git('rev-parse', 'HEAD^{tree}') == tree
            and git('rev-list', '--count', 'HEAD') == '1'
            and git('rev-parse', '--is-shallow-repository') == 'true'
            and not git('status', '--porcelain', '--ignored'), 'Use a clean one-commit checkout')


def inspect_local(driver, folder, work, row, facts):
    """Stage only the five checked inputs. Keep the guard outside the native compiler directory."""
    offline = driver.offline
    expected = {key: row['supportFiles'][key] for key in
                (driver.GUARD, driver.GUARD_RECORD, offline.MESSAGE, offline.COMPILER)}
    expected[offline.PORTABLE] = row['portableSha256']
    folders = {'message-resource', 'process-guard'}
    require(folder.is_dir() and not folder.is_symlink() and not folder.is_junction()
            and {p.name for p in folder.iterdir()} == folders | {offline.PORTABLE}
            and all((folder / k).is_dir() and not (folder / k).is_symlink() and not (folder / k).is_junction()
                    for k in folders)
            and {p.relative_to(folder).as_posix() for k in folders for p in (folder / k).iterdir()}
            == set(expected) - {offline.PORTABLE}, 'Unexpected local MSI inputs')
    inputs = work / 'payload'
    for name, pin in expected.items():
        path = folder / name
        require(path.is_file() and not path.is_symlink(), 'Expected a regular local input')
        target = (work if name in (driver.GUARD, driver.GUARD_RECORD) else inputs) / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with path.open('rb') as src, target.open('xb') as out:
            shutil.copyfileobj(src, out)
        require(digest(target) == pin, 'Different local ' + name)
    guard = json.loads((work / driver.GUARD_RECORD).read_bytes(), object_pairs_hook=unique)
    require(guard == facts['processGuard'] and 'generatedImportSha256' in guard,
            'Different local process guard')
    driver.process_guard.verify_guard(work / driver.GUARD, 'x64', guard)
    recipe = driver.inventory.windows_recipe(inputs, 'x64', row['revision'], guard, private=True)
    require(recipe == {k: v for k, v in facts.items() if k not in ('sha256', 'repeatedSha256')},
            'Different local MSI recipe')
    return expected


def native_match(wix, sdk, revision, tree, pack):
    import wix_recipient_subset as observer
    pair, subset, native = wix
    return observer.match(observer.verify(pair, subset), native.read_bytes(), 'native', revision, tree, pack, sdk)


def record_binding(output, result, row, matched):
    """Keep process output separate from the machine-readable private record."""
    installer = digest(output / 'prototype.msi')
    build = digest(output / 'build.json')
    require(installer == row['msiSha256'] and build == row['buildSha256'], 'Different linked files')
    result.update(rebuilt=True, msiSha256=installer, buildSha256=build, wixComparison=matched)
    with (output / 'recipient.json').open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write('\n')


def compare(revision, report, report_sha256, payload, receipt, rebuild=None, wix=None, local_inputs=False):
    require(bool(rebuild) == bool(wix), 'Use --rebuild and --wix together')
    tree, pack, row, facts = authenticate(report, report_sha256, revision, receipt, payload, local_inputs=local_inputs)
    for name in list(os.environ):
        if name.upper().startswith('GIT_'):
            del os.environ[name]
    os.environ.update(GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull, GIT_NO_REPLACE_OBJECTS='1',
                      GIT_NO_LAZY_FETCH='1', GIT_ALLOW_PROTOCOL='')
    checkout(revision, tree)
    project = Path.cwd()
    base = project / 'tools/rust-qa/prototype/msi'
    builder = base / 'candidate.py'
    require(digest(builder) == facts['builderSha256'], 'Different builder')
    sys.path.insert(0, str(base))
    import offline_msi_private as driver
    candidate = driver.candidate
    require(candidate.ROOT == project and Path(candidate.__file__) == builder, 'Use the restored builder')
    # The normal builder still requires full history and its bytes affect the package UUID.
    original = candidate.identity
    candidate.identity = lambda arch, revision: identity(candidate, row, arch, revision)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            if local_inputs:
                local = inspect_local(driver, payload, work, row, facts)
                compared = facts
            else:
                compared = driver.inspect(payload, receipt, revision, row['payloadSha256'], row['buildSha256'], work)
            result = dict(revision=revision, tree=tree, projectPackSha256=pack, version=row['version'],
                          recipeMatched=True, rebuilt=False, expectedMsiSha256=row['msiSha256'],
                          usedLocalInputs=local_inputs, reportSha256=report_sha256,
                          builderSha256=facts['builderSha256'], versionProviderSha256=digest(Path(__file__)),
                          packageCode=compared['packageCode'], independentRecipient=False, distributionApproved=False)
            if local_inputs:
                result['localInputs'] = local
            else:
                result['payloadSha256'] = row['payloadSha256']
            if rebuild:
                driver.check_guest()
                rust, sdk, output = (path.resolve() for path in rebuild)
                require(not project.is_relative_to(rust) and not output.exists(), 'Use separate tools and fresh output')
                matched = native_match(wix, sdk, revision, tree, pack)
                require(matched['verifiedSdkSha256'] == compared['sdkSha256'], 'Different recipe SDK')
                toolchain = project / 'artifacts/rust/toolchain'
                shutil.copytree(rust, toolchain)
                os.environ['GITHUB_WORKSPACE'] = str(project)
                os.environ['PATH'] = str(toolchain / 'bin') + os.pathsep + os.environ['PATH']
                with contextlib.redirect_stdout(sys.stderr):
                    driver.rebuild(work, compared, row['buildSha256'], sdk, output)
    finally:
        candidate.identity = original
    require(digest(builder) == facts['builderSha256'], 'Builder changed')
    if rebuild:
        record_binding(output, result, row, matched)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('report', type=Path)
    parser.add_argument('payload', type=Path, help='Original outer download, or a directory with --local-inputs')
    parser.add_argument('--local-inputs', action='store_true',
                        help='Use a separately rebuilt portable ZIP, two DLLs and their records')
    parser.add_argument('receipt', type=Path)
    parser.add_argument('--report-sha256', required=True, help='Separately authenticated projects.json SHA-256')
    parser.add_argument('--rebuild', nargs=3, type=Path, metavar=('RUST', 'SDK', 'OUTPUT'),
                        help='Also bind twice in a licensed disconnected Windows x64 VM')
    parser.add_argument('--wix', nargs=3, type=Path, metavar=('PAIR', 'SUBSET', 'NATIVE_REPORT'),
                        help='Required with --rebuild, from the unedited native WiX comparison')
    if not sys.flags.isolated or not sys.dont_write_bytecode:
        parser.error('Use python -IB')
    print(json.dumps(compare(**vars(parser.parse_args())), indent=2, sort_keys=True))
