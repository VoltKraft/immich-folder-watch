"""Rebuild private WiX inputs from one authenticated Windows candidate project and editable sources."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
BASE = Path('tools/rust-qa/prototype/msi')
if __name__ == '__main__':
    sys.path.insert(0, str(HERE))
import wix_project_texts as recipes
import wix_sdk_offline as offline
from wix_sdk_offline import digest, require

SELECTOR = 'ebb390801d4aa3e99ad1a00621b7e5709234fa03351e6d5407bffbc478ceeb64'
OFFLINE = '8f2cc9bd7c2b608690acf7d5cec4c358a57f40b6c80c9fecacc1d04a713eddde'

WORKFLOW = '29ec34a73556622973df32715e9619210da6cb097eab889b423809ccdae848c5'
NOTICES = 'affc45265840c2975f51cfb3cd9326b6cebf44aeb2bab2fbb0b746ab59d5aba8'
TERMS = 'f383dd3f02e6c98b08ebc36bae950ebcdf19eff387316cafb286eb85cd8a1c91'
EDITED_MANIFEST = 'd73641d882afc0d50c48ce9150268f5f8d531e43ee2ce3daf12b7e5eca90f208'
CREDITED_LAYOUT = '4a80c574abbb5ce9ae8accaf53ce87d1d50b654a801abebaea424e1553791f24'


def verify_recipe(project):
    base = project / BASE
    files = recipes.paths((base / 'wix-edited-recipes.sha256').read_bytes())
    for name, pin in files.items():
        require(digest(project / name) == pin, 'Review changed recipe ' + name)
    require(digest(base / 'wix_sdk_selected.py') == SELECTOR
            and digest(base / 'wix_sdk_offline.py') == OFFLINE
            and digest(base / 'wix_sdk_notices.py') == NOTICES
            and digest(base / 'wix_reference_terms.py') == TERMS
            and digest(base / 'wix_sdk_linux.patch') == offline.PATCH, 'Different WiX comparison helpers')
    require(digest(Path(offline.__file__)) == OFFLINE
            and digest(Path(recipes.__file__)) == digest(base / 'wix_project_texts.py'),
            'Review loaded observer helpers')
    for name in ('wix_candidate.py', 'wix_candidate_sources.py', 'wix_candidate_trial.py', 'wix_candidate_terms.py'):
        require(digest(base / name) == digest(HERE / name), 'Use the matching candidate observer')
    require(digest(project / '.github/workflows/rust-candidate-windows.yaml') == WORKFLOW,
            'Review the candidate workflow')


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
    require(digest(Path(candidate_project.__file__)) == digest(project / BASE.parent / 'offline/candidate_project.py'),
            'Use the matching project reader')
    if managed:
        require(sys.platform == 'linux', 'Use Linux for the managed comparison')
        subprocess.run([*git, 'apply', '--index', project / BASE / 'wix_sdk_linux.patch'], cwd=project, check=True)
    return tree


def copy_support(destination, support, source):
    names = {name + '.nupkg' for name in source.sdk.framework.PACKAGES}
    names.update(version + '.range' for version in source.sdk.SDK_TEXTS)
    names.add('stub.ico')
    require(support.is_dir() and not support.is_symlink() and not support.is_junction()
            and {p.name for p in support.iterdir()} == names,
            'Expected six packages, two SDK ranges and the icon')
    destination.mkdir()
    for name in names:
        path = support / name
        require(path.is_file() and not path.is_symlink(), 'Expected regular support file ' + name)
        shutil.copyfile(path, destination / name)


def prepare_inputs(destination, support, texts, source, selector):
    copy_support(destination, support, source)
    originals = {k: v for k, v in texts.items() if k.startswith('src/') or k in ('LICENSE.TXT', 'OSMFEULA.txt')}
    source.write(destination / 'texts-originals.zip', originals)
    (destination / 'SimpleJson.txt').write_bytes(texts['notices/SimpleJson.txt'])
    return selector.selection(source, destination)


def edited_inputs(destination, support, archive, source, selector, terms, editable):
    """Authenticate the edited ZIP before reading it. Keep all four notices with the input."""
    raw = selector.checked(archive, selector.EDITED)
    with ZipFile(BytesIO(raw)) as z:
        texts = {name: z.read(name) for name in z.namelist()}
    manifest = texts.pop('SHA256SUMS')
    require(source.sha(manifest) == EDITED_MANIFEST and manifest == editable.manifest(texts),
            'Different edited source manifest')
    record = json.loads(texts['selection.json'])
    changes = record['changes']
    require(len(changes) == 7 and sum(len(v.get('generated', [])) for v in changes.values()) == 40
            and all(source.sha(texts[k]) == v['editedSha256'] for k, v in changes.items()),
            'Different WiX changes')
    copy_support(destination, support, source)
    (destination / 'texts-edited.zip').write_bytes(raw)
    (destination / 'SimpleJson.txt').write_bytes(texts['notices/SimpleJson.txt'])
    require(terms.source_terms('edited', destination.parent) == 4, 'Incomplete source notices')
    files = selector.selection(source, destination, edited=True)
    return texts, files, dict(changes=changes, bindings=record['bindings'],
                              sourceNotices=terms.SOURCE_TERMS | terms.EDITED_TERMS)


def credited_layout(work, historical, notices):
    """Check all actual files after restoring the upstream XML credit on Linux."""
    folder = work / 'layout'
    notices.restore(folder, (work / 'wix.exe.config').read_bytes())
    files = {p.relative_to(folder).as_posix(): digest(p) for p in folder.rglob('*') if p.is_file()}
    expected = historical | dict.fromkeys(notices.CONFIGS, notices.cli.CONFIG)
    require(files == expected and notices.canonical(files) == CREDITED_LAYOUT, 'Different credited layout')
    return {name: files[name] for name in notices.CONFIGS}


def native_diagnostic(work, windows, vs, subset, notices, selector, trial, notice):
    """Only the corrected reduced SDK, with synthetic fixtures and no package export."""
    from offline_msi_private import check_guest
    check_guest()
    inputs = work / 'inputs'
    sdk = notices.sdk
    with selector.subset_identity(sdk, subset):
        cache = offline.Inputs(sdk, inputs)
        with patch.object(sdk, 'urlopen', cache.open):
            with notices.qualified(inputs / 'wix.tar.gz', windows.resolve(), vs.resolve(), True) as (report, archive):
                require(cache.reads == cache.cache.keys(), 'Incomplete offline comparison')
                original = notices.verify(report, True)
                extra = None
                if notice is not None:
                    extra = trial.notice_package(archive.parent / 'layout', original, notice, windows, native=True)
                return report, extra


def compare_changes(work, texts, source):
    generator = (work / source.sdk.text.GENERATOR).read_bytes()
    props = (work / 'layout/tools/wix.props').read_bytes()
    serialized = (work / 'preview.config').read_bytes().replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
    credited = source.with_notice(texts[source.CONFIG], serialized)
    for name, content in ((source.GENERATOR, generator), (source.PROPS, props), (source.CONFIG, credited)):
        require(content == texts['adapted/' + name], 'Different adapted ' + name)
    return dict(generator=source.sha(generator), props=source.sha(props), compiledConfig=source.sha(serialized),
                creditedConfig=source.sha(credited), creditInSelectionOnly=True)


def check_modes(args):
    if getattr(args, 'save_private', None) is not None:
        require(args.build and not args.edited and not args.managed_linux,
                'Saving the private SDK requires an unedited native build')
        path = args.save_private
        require(path.parent.is_dir() and not path.exists() and not path.is_symlink(),
                'Choose a new private SDK file in an existing directory')
    require(not args.build or args.edited or args.windows_notices is not None,
            'A native recipient build requires the retained Windows notices')
    require(args.windows_notices is None or not args.edited, 'Use the selected source route for Windows notices')
    require(not args.notice_package or args.edited and (args.managed_linux or args.build),
            'Notice packaging requires an edited build')
    require(not args.edit_generator or args.edited and args.managed_linux,
            'Generator comparison requires an edited Linux build')


def save_private(native, output, report, expected):
    """Keep the verified SDK for the separate local recipient binding."""
    receipt = report['nativeReceipt']
    package = receipt['package']
    require(report['sdkBuilt'] and report['historicalPreviewMatched'] and 'editedDiagnostic' not in report
            and receipt['sourceSha256'] == report['inputs']['wix.tar.gz']
            and len(package['files']) == 179 and receipt['binding']['compilerFiles'] == 34
            and package['sha256'] == report['sdkSha256'] == expected, 'Unexpected private SDK receipt')
    archive = native / 'private.nupkg'
    require(archive.is_file() and not archive.is_symlink(), 'Expected a regular SDK archive')
    data = archive.read_bytes()
    require(sha256(data).hexdigest() == expected, 'Different private SDK archive')
    with output.open('xb') as stream:
        stream.write(data)
    require(digest(output) == expected, 'Different saved private SDK')


def run(args):
    if args.build:
        require(sys.platform == 'win32' and not os.environ.get('CI'), 'Local Windows VM required')
    check_modes(args)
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
        inputs = root / 'inputs'
        if args.build:
            from offline_msi_private import check_guest
            check_guest()
        if args.edited:
            import wix_candidate_trial as trial
            import wix_reference_terms as terms
            import wix_sdk_notices as notices
            require(trial.sdk is notices.sdk is source.sdk
                    and all(Path(m.__file__).parent == base for m in (notices, terms, trial)),
                    'Different diagnostic helpers')
            texts, files, edits = edited_inputs(inputs, args.support, args.texts, source, selector, terms, editable)
        else:
            texts = editable.verify(args.texts)
            files = prepare_inputs(inputs, args.support, texts, source, selector)
        if args.windows_notices is not None:
            import wix_candidate_terms as documents
            require(documents.sdk is checks.sdk and Path(documents.__file__).parent == base
                    and Path(documents.terms.__file__).parent == base, 'Different notice helpers')
            verified = documents.verify(args.windows_notices, inputs, texts)
        work = root / 'build'
        work.mkdir()
        # The old revision is used solely for the frozen reference preview hash.
        build = (args.build, root / 'native') if args.build and not args.edited else None
        options = argparse.Namespace(inputs=inputs, edited=args.edited, dotnet=args.windows, build=build,
                                     managed=None, managed_linux=args.managed_linux)
        report = selector.replay(options, work, source, checks, reference, offline, files)
        if args.windows_notices is not None:
            report['windowsNotices'] = verified
        report['comparisonRevision'] = report.pop('revision')
        report.update(revision=args.revision, tree=tree, projectPackSha256=digest(args.early / 'project.pack'),
                      recipeManifestSha256=recipes.MANIFEST,
                      sourceManifestSha256=EDITED_MANIFEST if args.edited else editable.MANIFEST,
                      adaptations=compare_changes(work, texts, source))
        if args.edited:
            report['editedDiagnostic'] = edits
            notice = texts[trial.MIT] if args.notice_package else None
            if args.managed_linux:
                edits['configurations'] = credited_layout(work, report['layout'], notices)
                edits['layoutSha256'] = CREDITED_LAYOUT
                if notice is not None:
                    original = report['layout'] | edits['configurations']
                    edits['noticePackage'] = trial.notice_package(work / 'layout', original, notice, args.managed_linux)
                if args.edit_generator:
                    edits['generatorTrial'] = trial.generator_trial(work, args.windows, args.managed_linux, report)
            if args.build:
                native, extra = native_diagnostic(work, args.windows, args.build, report['inputs']['wix.tar.gz'],
                                                  notices, selector, trial, notice)
                if extra is not None:
                    edits['noticePackage'] = extra
                report.update(nativeReceipt=native, sdkBuilt=True, sdkSha256=native['package']['sha256'])
                edits['configurations'] = {k: native['package']['files'][k] for k in notices.CONFIGS}
            if 'configurations' in edits:
                report['adaptations']['creditInSelectionOnly'] = False
        if build:
            report['nativeReceipt'] = json.loads((root / 'native/sdk.json').read_bytes())
            if args.save_private is not None:
                save_private(root / 'native', args.save_private, report, checks.candidate.PRIVATE_SDK)
        return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision', help='Independently trusted project commit')
    for key in ('early', 'texts', 'support', 'windows'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--edited', action='store_true',
                        help='Use texts-edited.zip and restore the configuration credit in diagnostic builds')
    parser.add_argument('--notice-package', action='store_true',
                        help='Twice pack and read back a disposable copy with the windows-sys MIT notice')
    parser.add_argument('--edit-generator', action='store_true',
                        help='Linux only, recompile a modified and a restored generator without executing either')
    parser.add_argument('--windows-notices', type=Path, metavar='DIRECTORY',
                        help='Check the nine retained files before the selected build. Required for native replay.')
    parser.add_argument('--save-private', type=Path, metavar='NEW_FILE',
                        help='Keep the verified unedited --build SDK for local offline MSI binding')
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
