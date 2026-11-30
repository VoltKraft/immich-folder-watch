"""Compile the product desktop for the local Windows x64 guest using the acquired GUI sources."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'tools/rust-qa'))
from gui import source_profile, windows_build
from gui.startup import vendor


def main():
    if os.name != 'nt':
        raise SystemExit('Run with the native Windows x64 compiler')
    package = ROOT / 'rust/desktop'
    gui = ROOT / 'tools/rust-qa/gui'
    cargo_home = ROOT / 'artifacts/rust/assessment-cache'
    output = ROOT / 'artifacts/rust/local-vm-inputs/prototype-desktop'
    target = 'x86_64-pc-windows-msvc'
    subprocess.run([sys.executable, str(gui.parent / 'check-toolchain.py'), target], check=True)
    if not vendor.locked(package).items() <= vendor.locked(gui).items():
        raise ValueError('Desktop dependencies do not match the reviewed GUI source inventory')
    source_profile.prepare(fetch=True, registry=cargo_home / 'registry')
    source_profile.validate()
    acquire = {**os.environ, 'CARGO_HOME': str(cargo_home)}
    source_profile.fetch_replay_registry(acquire)
    subprocess.run(['cargo', 'fetch', '--locked', '--manifest-path', str(gui / 'Cargo.toml')],
                   cwd=ROOT, env=acquire, check=True)
    with tempfile.TemporaryDirectory(prefix='ifwp-') as tmp:
        _, env = windows_build.prepare(Path(tmp), acquire, gui / 'Cargo.toml')
        # Launch from repository root to select only the verified directory source in the private Cargo home.
        subprocess.run(['cargo', 'build', '--frozen', '--release', '--target', target, '--manifest-path',
                        str(package / 'Cargo.toml')], cwd=ROOT, env=env, check=True)
        image = Path(env['CARGO_TARGET_DIR']) / target / 'release/immich-folder-watch.exe'
        output.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(image, output / image.name)
        evidence = {'revision': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
                    'target': target, 'lockSha256': source_profile.sha(package / 'Cargo.lock'),
                    'sourceSha256': {p.relative_to(package).as_posix(): source_profile.sha(p) for p in sorted((package / 'src').rglob('*.rs'))},
                    'registryReceiptSha256': source_profile.sha(Path(tmp) / 'r/registry-sources.json'),
                    'executableSha256': source_profile.sha(image)}
        (output / 'compiler.json').write_text(json.dumps(evidence, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
