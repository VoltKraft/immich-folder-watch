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


def authenticate(report, expected, revision, receipt, payload):
    raw = report.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == expected, 'Different project report')
    data = json.loads(raw)
    row = data['installers']['x64']
    require(re.fullmatch('[a-f0-9]{40}', revision) and revision == data['revision'] == row['revision']
            and data['sources']['windows-project-sources']['id'] == row['sourceId'],
            'Different candidate or project download')
    require(digest(receipt) == row['buildSha256'] and digest(payload) == row['payloadSha256'],
            'Different build or payload')
    facts = json.loads(receipt.read_bytes())
    version = row['version']
    require(re.fullmatch(r'0\.2\.[1-9][0-9]{0,4}', version) and int(version[4:]) <= 65535
            and facts['version'] == version and facts['architecture'] == 'x64'
            and facts['revision'] == revision and facts['experimental'] is False
            and facts['sha256'] == facts['repeatedSha256'] == row['msiSha256'],
            'Different x64 installer identity')
    return data['tree'], row, facts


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


def compare(revision, report, report_sha256, payload, receipt, rebuild=None):
    tree, row, facts = authenticate(report, report_sha256, revision, receipt, payload)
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
            compared = driver.inspect(payload, receipt, revision, row['payloadSha256'], row['buildSha256'], work)
            if rebuild:
                driver.check_guest()
                rust, sdk, output = (path.resolve() for path in rebuild)
                require(not project.is_relative_to(rust) and not output.exists(), 'Use separate tools and fresh output')
                toolchain = project / 'artifacts/rust/toolchain'
                shutil.copytree(rust, toolchain)
                os.environ['GITHUB_WORKSPACE'] = str(project)
                os.environ['PATH'] = str(toolchain / 'bin') + os.pathsep + os.environ['PATH']
                with contextlib.redirect_stdout(sys.stderr):
                    driver.rebuild(work, compared, row['buildSha256'], sdk, output)
    finally:
        candidate.identity = original
    require(digest(builder) == facts['builderSha256'], 'Builder changed')
    return dict(revision=revision, tree=tree, version=row['version'], recipeMatched=True, rebuilt=bool(rebuild),
                expectedMsiSha256=row['msiSha256'], reportSha256=report_sha256, builderSha256=facts['builderSha256'],
                versionProviderSha256=digest(Path(__file__)), packageCode=compared['packageCode'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('report', type=Path)
    parser.add_argument('payload', type=Path)
    parser.add_argument('receipt', type=Path)
    parser.add_argument('--report-sha256', required=True, help='Separately authenticated projects.json SHA-256')
    parser.add_argument('--rebuild', nargs=3, type=Path, metavar=('RUST', 'SDK', 'OUTPUT'),
                        help='Also bind twice in a licensed disconnected Windows x64 VM')
    if not sys.flags.isolated or not sys.dont_write_bytecode:
        parser.error('Use python -IB')
    print(json.dumps(compare(**vars(parser.parse_args())), indent=2, sort_keys=True))
