"""Build a separate Windows x64 device-recovery fixture from the pinned product archive."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
REVISION = '07e3a7efc245916cccf2236985b6cb91d56fd93c'
TARGET = 'x86_64-pc-windows-msvc'
GUI = Path('tools/rust-qa/gui')
OUTPUT = ROOT / 'artifacts/rust/local-vm-inputs/windows-device-recovery'


def sha(path):
    with path.open('rb') as data:
        return hashlib.file_digest(data, 'sha256').hexdigest()


def fixture_hashes():
    # Hash the same UTF-8 / LF inputs on a Windows and Linux checkout.
    return {name: hashlib.sha256((HERE / name).read_bytes().replace(b'\r\n', b'\n')).hexdigest()
            for name in ('build.py', 'device_qa.rs')}


def archive(work):
    source = work / 'project'
    source.mkdir()
    path = work / 'source.tar'
    with path.open('xb') as data:
        subprocess.run(['git', 'archive', '--format=tar', REVISION, 'rust', 'tools/rust-qa',
                        'packaging/flatpak/icons'], cwd=ROOT, stdout=data, check=True)
    with tarfile.open(path) as data:
        if data.pax_headers.get('comment') != REVISION:
            raise ValueError('Missing candidate commit in the archive')
        data.extractall(source, filter='data')
    return source


def instrument(desktop):
    # Keep CpuRetry, the event loop's loss decision, and all lifecycle logic intact.
    edits = {
        'Cargo.toml': [('"Win32_Graphics_Gdi"', '"Win32_Graphics_Gdi", "Win32_Graphics_Direct3D12", '
                        '"Win32_System_WindowsProgramming"')],
        'src/main.rs': [
            ('mod app;', 'mod app;\nmod device_qa;'),
            ('    let args: Vec<_> = std::env::args_os().skip(1).collect();',
             '    let args: Vec<_> = std::env::args_os().skip(1).collect();\n    device_qa::begin(&args)?;'),
        ],
        'src/graphics.rs': [
            ('        let mut retry = crate::window::CpuRetry::prepare(&mut options);',
             '        crate::device_qa::configure(&mut options);\n'
             '        let mut retry = crate::window::CpuRetry::prepare(&mut options);'),
            ('            options = cpu;', '            crate::device_qa::log("cpu-retry");\n            options = cpu;'),
            ('            let Some(cpu) = retry.take().and_then(|r| r.after_failure(create.is_some())) else {',
             '            let Some(cpu) = retry.take().and_then(|r| r.after_failure(create.is_some())) else {\n'
             '                crate::device_qa::log("unavailable");'),
            ('        let lost = Arc::clone(&self.lost);',
             '        crate::device_qa::attach(&render.adapter, wake.clone());\n        let lost = Arc::clone(&self.lost);'),
            ('                lost.store(true, Ordering::Release);',
             '                crate::device_qa::log("callback Unknown");\n                lost.store(true, Ordering::Release);'),
            ('    fn user_event(&mut self, events: &ActiveEventLoop, event: UserEvent) {',
             '    fn user_event(&mut self, events: &ActiveEventLoop, event: UserEvent) {\n'
             '        if crate::device_qa::requested() {\n'
             '            crate::device_qa::remove(self.surface.device.borrow().as_ref().unwrap(),\n'
             '                &self.surface.window.borrow().upgrade().unwrap());\n'
             '        }'),
        ],
    }
    files = {}
    for name, changes in edits.items():
        text = (desktop / name).read_text(encoding='utf-8')
        for before, after in changes:
            if text.count(before) != 1:
                raise ValueError(f'Unexpected candidate source in {name}: {before}')
            text = text.replace(before, after)
        files[name] = text
    files['src/device_qa.rs'] = (HERE / 'device_qa.rs').read_text(encoding='utf-8')
    if (desktop / 'src/device_qa.rs').exists():
        raise ValueError('Unexpected fixture in product archive')
    for name, text in files.items():
        (desktop / name).write_text(text, encoding='utf-8', newline='\n')
    return {name: sha(desktop / name) for name in files}


def build(work, acquire):
    source = archive(work)
    desktop = source / 'rust/desktop'
    gui = source / GUI
    sys.path.insert(0, str(gui.parent))
    from gui import source_profile, windows_build
    from gui.startup import vendor
    from prototype import windows_codegen

    subprocess.run([sys.executable, '-B', gui.parent / 'check-toolchain.py', TARGET], cwd=source, check=True)
    if not vendor.locked(desktop).items() <= vendor.locked(gui).items():
        raise ValueError('Desktop dependencies outside reviewed GUI lock')
    cache = work / 'cache' if acquire else ROOT / 'artifacts/rust/assessment-cache'
    env = {**os.environ, 'CARGO_HOME': str(cache)}
    if acquire:
        source_profile.prepare(fetch=True, registry=cache / 'registry')
        subprocess.run(['cargo', 'fetch', '--locked', '--manifest-path', gui / 'Cargo.toml'],
                       cwd=source, env=env, check=True)
    else:
        shutil.copytree(ROOT / GUI / 'artifacts', gui / 'artifacts', symlinks=True)
    source_profile.validate()
    directory, env = windows_build.prepare(work, env, gui / 'Cargo.toml')
    env, codegen, roots, _ = windows_codegen.release(
        env, target=TARGET, target_dir=Path(env['CARGO_TARGET_DIR']), gui_vendor=directory)
    changed = instrument(desktop)
    subprocess.run(['cargo', 'build', '--frozen', '--release', '--target', TARGET,
                    '--manifest-path', desktop / 'Cargo.toml'], cwd=source,
                   env={**env, 'IFW_BUILD_REVISION': REVISION}, check=True)
    image = Path(env['CARGO_TARGET_DIR']) / TARGET / 'release/immich-folder-watch.exe'
    report = {
        'fixture': 'windows-device-recovery-v1', 'revision': REVISION, 'target': TARGET,
        'observerRevision': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
        'sourceSha256': changed, 'executableSha256': sha(image),
        'qaSha256': fixture_hashes(),
        'lockSha256': sha(desktop / 'Cargo.lock'), 'registryReceiptSha256': sha(work / 'r/registry-sources.json'),
        'codegen': {**codegen, **windows_codegen.verify_image(image, roots, TARGET)},
    }
    OUTPUT.mkdir(parents=True)
    shutil.copyfile(image, OUTPUT / image.name)
    (OUTPUT / 'compiler.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--acquire', action='store_true', help='Acquire pinned GUI inputs instead of reusing prototype_build inputs')
    args = parser.parse_args()
    if os.name != 'nt':
        parser.error('Use the native Windows x64 compiler')
    with tempfile.TemporaryDirectory(prefix='ifwd-') as tmp:
        build(Path(tmp), args.acquire)
