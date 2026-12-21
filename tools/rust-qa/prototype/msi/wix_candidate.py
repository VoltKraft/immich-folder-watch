"""Rebuild private WiX inputs from one authenticated Windows candidate project and editable sources."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
BASE = Path('tools/rust-qa/prototype/msi')
if __name__ == '__main__':
    sys.path.insert(0, str(HERE))
import wix_project_texts as recipes
import wix_sdk_offline as offline
from wix_sdk_offline import digest, require

SELECTOR = 'ebb390801d4aa3e99ad1a00621b7e5709234fa03351e6d5407bffbc478ceeb64'
OFFLINE = '8f2cc9bd7c2b608690acf7d5cec4c358a57f40b6c80c9fecacc1d04a713eddde'


def verify_recipe(project):
    base = project / BASE
    files = recipes.paths((base / 'wix-edited-recipes.sha256').read_bytes())
    for name, pin in files.items():
        require(digest(project / name) == pin, 'Review changed recipe ' + name)
    require(digest(base / 'wix_sdk_selected.py') == SELECTOR
            and digest(base / 'wix_sdk_offline.py') == OFFLINE
            and digest(base / 'wix_sdk_linux.patch') == offline.PATCH, 'Different WiX comparison helpers')
    for name in ('wix_candidate.py', 'wix_candidate_sources.py'):
        require(digest(base / name) == digest(HERE / name), 'Use the matching candidate observer')
    workflow = (project / '.github/workflows/rust-candidate-windows.yaml').read_bytes()
    require(b'python -IB "$qa/wix_sdk_build.py" $tar $dotnet $env:VSROOT --bind-fixtures --save-private $sdk'
            in workflow, 'Review the current SDK build command')


def restore(early, revision, project, managed):
    """Use only the supplied commit. Apply the comparison patch inside the temporary tree."""
    require(re.fullmatch('[a-f0-9]{40}', revision), 'Use the full trusted project revision')
    sys.path.insert(0, str(HERE.parent / 'offline'))
    import candidate_project
    bare = project.parent / 'repository'
    pack = early / 'project.pack'
    require(not early.is_symlink() and not early.is_junction() and pack.is_file() and not pack.is_symlink(),
            'Expected an unpacked project with a regular project pack')
    candidate_project.check_pack(pack, revision, bare)
    candidate_project.inspect(early, revision, repository=bare)
    project.mkdir()
    git = ['git', '-c', 'core.autocrlf=false', '-c', 'core.longpaths=true',
           '--git-dir=' + str(bare), '--work-tree=' + str(project)]
    tree = subprocess.check_output([*git, 'rev-parse', 'HEAD^{tree}'], cwd=project, text=True).strip()
    subprocess.run([*git, 'checkout', '--quiet', 'HEAD', '--', '.'], cwd=project, check=True)
    verify_recipe(project)
    if managed:
        require(sys.platform == 'linux', 'Use Linux for the managed comparison')
        subprocess.run([*git, 'apply', '--index', project / BASE / 'wix_sdk_linux.patch'], cwd=project, check=True)
    return tree


def prepare_inputs(destination, support, texts, source, selector):
    """Only hand the reviewed originals to the compiler. Compare all three changes after staging."""
    names = {name + '.nupkg' for name in source.sdk.framework.PACKAGES}
    names.update(version + '.range' for version in source.sdk.SDK_TEXTS)
    names.add('stub.ico')
    require(support.is_dir() and not support.is_symlink() and {p.name for p in support.iterdir()} == names,
            'Expected six packages, two SDK ranges and the icon')
    destination.mkdir()
    for name in names:
        path = support / name
        require(path.is_file() and not path.is_symlink(), 'Expected regular support file ' + name)
        shutil.copyfile(path, destination / name)
    originals = {k: v for k, v in texts.items() if k.startswith('src/') or k in ('LICENSE.TXT', 'OSMFEULA.txt')}
    source.write(destination / 'texts-originals.zip', originals)
    (destination / 'SimpleJson.txt').write_bytes(texts['notices/SimpleJson.txt'])
    return selector.selection(source, destination)


def compare_changes(work, texts, source):
    generator = (work / source.sdk.text.GENERATOR).read_bytes()
    props = (work / 'layout/tools/wix.props').read_bytes()
    serialized = (work / 'preview.config').read_bytes().replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
    credited = source.with_notice(texts[source.CONFIG], serialized)
    for name, content in ((source.GENERATOR, generator), (source.PROPS, props), (source.CONFIG, credited)):
        require(content == texts['adapted/' + name], 'Different adapted ' + name)
    return dict(generator=source.sha(generator), props=source.sha(props), compiledConfig=source.sha(serialized),
                creditedConfig=source.sha(credited), creditInSelectionOnly=True)


def run(args):
    if args.build:
        require(sys.platform == 'win32' and not os.environ.get('CI'), 'Local Windows VM required')
    require(sys.flags.isolated and sys.dont_write_bytecode and not sys.flags.optimize, 'Use python -IB')
    with TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        project = root / 'project'
        tree = restore(args.early, args.revision, project, args.managed_linux)
        base = project / BASE
        sys.path.insert(0, str(base))
        import private_receipts as checks
        import recipient_msi as reference
        import wix_candidate_sources as editable
        import wix_sdk_selected as selector
        import wix_sources as source
        require(checks.candidate.ROOT == project and checks.sdk is source.sdk
                and all(Path(m.__file__).parent == base for m in (checks, reference, editable, selector, source, checks.sdk)),
                'Expected one restored project')
        require(checks.sdk.WIX_SOURCE.encode() in (project / '.github/workflows/rust-candidate-windows.yaml').read_bytes(),
                'Different WiX acquisition')
        texts = editable.verify(args.texts)
        inputs = root / 'selected'
        files = prepare_inputs(inputs, args.support, texts, source, selector)
        work = root / 'build'
        work.mkdir()
        # The old revision is used solely for the frozen reference preview hash.
        build = (args.build, root / 'native') if args.build else None
        options = argparse.Namespace(inputs=inputs, edited=False, dotnet=args.windows, build=build,
                                     managed=None, managed_linux=args.managed_linux)
        report = selector.replay(options, work, source, checks, reference, offline, files)
        report['comparisonRevision'] = report.pop('revision')
        report.update(revision=args.revision, tree=tree, projectPackSha256=digest(args.early / 'project.pack'),
                      recipeManifestSha256=recipes.MANIFEST, sourceManifestSha256=editable.MANIFEST,
                      adaptations=compare_changes(work, texts, source))
        if build:
            report['nativeReceipt'] = json.loads((root / 'native/sdk.json').read_bytes())
        return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision', help='Independently trusted project commit')
    for key in ('early', 'texts', 'support', 'windows'):
        parser.add_argument(key, type=Path)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--managed-linux', type=Path, help='Linux .NET SDK root')
    modes.add_argument('--build', type=Path, metavar='VS', help='Disconnected local x64 VM only, synthetic bindings')
    for name in list(os.environ):
        if name.upper().startswith('GIT_'):
            del os.environ[name]
    os.environ.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM='1', GIT_NO_REPLACE_OBJECTS='1',
                      GIT_NO_LAZY_FETCH='1', GIT_ALLOW_PROTOCOL='')
    os.umask(0o077)
    sys.stdout.buffer.write((json.dumps(run(parser.parse_args()), indent=2, sort_keys=True) + '\n').encode())
