"""Reproduce the e2845a6c x64 MSI recipe in a new single-commit checkout."""
import argparse
import contextlib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import uuid

REVISION = 'e2845a6cfe4b4f342c2170cfa41317ab2933a243'
TREE = '16f84090f50e5ab17ead4f1820e3765656994ac8'
PACK = 'c9362f7900073ea3c9831a36e040575d1704c58735600c3a1982d3ae09d594ca'
PAYLOAD = '4da7ae28120feeb39c1c636340aa8abbc323305dcc1aeb9a92f89a2454c24b80'
RECEIPT = '052ddd22895152515ad2541beef7595b7d8b589d46747d838280600ce735c75c'
MSI = 'ea46cf2f49b6ba6db53ab561aaaa81f4d3d0571d4f0177fcb2d274a463755eff'
ORIGINAL = '7fbbcdf012f7fc10fb620add31eb8b70198f92af15005c4e69acd2111c5e88bc'
BASE = Path('tools/rust-qa/prototype/msi')


def read(path, digest):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f'Expected a regular file for {path.name}')
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f'Unexpected SHA-256 for {path.name}')
    return data


def identity(arch, revision, family, target, facts):
    """Supply the original build number from the pinned receipt, recomputing the rest."""
    if (arch != 'x64' or revision != REVISION or facts['version'] != '0.2.2526'
            or facts['revision'] != revision or facts['architecture'] != arch
            or facts['sha256'] != MSI or facts['repeatedSha256'] != MSI):
        raise ValueError('Different x64 installer identity')
    return dict(revision=revision, architecture=arch, target=target, experimental=False,
                upgradeCode=str(family), version=facts['version'],
                productCode='{' + str(uuid.uuid5(family, 'product ' + revision)).upper() + '}')


def restore(pack, project):
    """Use only the authenticated object pack, without remote access or local Git overrides."""
    data = read(pack, PACK)
    project.mkdir(mode=0o700, exist_ok=False)
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith('GIT_')}
    env.update(GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull, GIT_NO_REPLACE_OBJECTS='1')

    def git(*args, raw=None):
        subprocess.run(['git', '-c', 'core.autocrlf=false', '-c', 'core.longpaths=true', *args],
                       cwd=project, env=env, input=raw, check=True, stdout=subprocess.DEVNULL)

    git('init', '--quiet', '--template=')
    (project / '.git/shallow').write_bytes((REVISION + '\n').encode())
    git('index-pack', '--stdin', raw=data)
    git('checkout', '--quiet', '--detach', REVISION)
    git('fsck', '--full', '--strict', '--no-dangling')
    git('diff', '--exit-code', 'HEAD')
    for args, expected in [(('rev-parse', 'HEAD'), REVISION), (('rev-parse', 'HEAD^{tree}'), TREE),
                           (('rev-list', '--count', 'HEAD'), '1'), (('rev-parse', '--is-shallow-repository'), 'true')]:
        if subprocess.check_output(['git', *args], cwd=project, env=env, text=True).strip() != expected:
            raise ValueError('Different recipient checkout')
    return env


def compare(pack, payload, receipt, project, rebuild):
    """Run in an isolated Python process so only the restored recipe supplies the builder."""
    read(payload, PAYLOAD)
    facts = json.loads(read(receipt, RECEIPT))
    env = restore(pack, project)
    source = project / BASE / 'candidate.py'
    read(source, ORIGINAL)
    for key in set(os.environ) - env.keys():
        del os.environ[key]
    os.environ.update(env)
    sys.path.insert(0, str(project / BASE))
    import offline_msi_private as driver
    candidate = driver.candidate
    if candidate.ROOT != project or Path(candidate.__file__) != source:
        raise ValueError('The builder must come from the restored project')
    # Keep candidate.py intact. Its hash is part of the original package UUID.
    # Record the version provider independently in the replay report.
    candidate.identity = lambda arch, revision: identity(
        arch, revision, candidate.FAMILIES[arch], candidate.TARGETS[arch], facts)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        compared = driver.inspect(payload, receipt, REVISION, PAYLOAD, RECEIPT, work)
        if rebuild:
            driver.check_guest()
            rust, sdk, output = (path.resolve(strict=False) for path in rebuild)
            if project.is_relative_to(rust) or output.exists():
                raise ValueError('Keep the toolchain separate and choose a new output directory')
            toolchain = project / 'artifacts/rust/toolchain'
            shutil.copytree(rust, toolchain)
            os.environ['GITHUB_WORKSPACE'] = str(project)
            os.environ['PATH'] = str(toolchain / 'bin') + os.pathsep + os.environ['PATH']
            with contextlib.redirect_stdout(sys.stderr):
                driver.rebuild(work, compared, RECEIPT, sdk, output)
    read(source, ORIGINAL)
    return dict(revision=REVISION, recipeMatched=True, rebuilt=bool(rebuild), expectedMsiSha256=MSI,
                receiptSha256=RECEIPT, projectPackSha256=PACK, builderSha256=ORIGINAL,
                versionProviderSha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                versionSource='authenticated build.json', version=facts['version'], payloadSha256=PAYLOAD)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pack', type=Path, help='project.pack from the candidate sources')
    parser.add_argument('payload', type=Path, help='original windows-payload-x64 ZIP')
    parser.add_argument('receipt', type=Path, help='original x64 MSI build.json')
    parser.add_argument('project', type=Path, help='new private directory to retain for the local VM')
    parser.add_argument('--rebuild', nargs=3, type=Path, metavar=('RUST', 'SDK', 'OUTPUT'),
                        help='also bind twice in a disconnected Windows x64 VM using local tools')
    args = parser.parse_args()
    if not sys.flags.isolated or not sys.dont_write_bytecode:
        parser.error('Use python -IB')
    args.project = args.project.parent.resolve(strict=True) / args.project.name
    print(json.dumps(compare(**vars(args)), indent=2, sort_keys=True))
