"""Compile the product desktop on native Windows using the acquired GUI sources."""
import argparse
import json
import os
import runpy
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import tomllib

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'tools/rust-qa'))
from gui import source_profile, windows_build
from gui.startup import vendor
from prototype import portable_units, windows_codegen


def compile_desktop(package, binary, target, env, output, registry_digest, revision):
    command = ['cargo', 'build', '--frozen', '--release', '--target', target, '--manifest-path', str(package / 'Cargo.toml')]
    config = tomllib.loads((Path(env['CARGO_HOME'])/'config.toml').read_text(encoding='utf-8'))
    directory = Path(config['source']['combined-review']['directory'])
    env, codegen, roots, _ = windows_codegen.release(
        env, target=target, target_dir=Path(env['CARGO_TARGET_DIR']), gui_vendor=directory)
    build_env = env if binary == 'job-notebook.exe' else {**env, 'IFW_BUILD_REVISION': revision}
    units = portable_units.build(command, target, binary, cwd=ROOT, env=build_env)
    image = Path(env['CARGO_TARGET_DIR']) / target / 'release' / binary
    evidence = {'revision': revision, 'target': target,
                'lockSha256': source_profile.sha(package / 'Cargo.lock'),
                'sourceSha256': {p.relative_to(package).as_posix(): source_profile.sha(p)
                                 for p in sorted((package/'src').rglob('*.rs'))},
                'registryReceiptSha256': registry_digest, 'executableSha256': source_profile.sha(image)}
    if binary == 'job-notebook.exe':
        evidence['dependencies'] = runpy.run_path(str(package/'graph.py'))['verify'](target, env)
    evidence['compilerUnits'] = units
    evidence['codegen'] = {**codegen, **windows_codegen.verify_image(image, roots, target)}
    if binary != 'job-notebook.exe':
        shared = ROOT/'rust/desktop-tray'
        evidence['sharedTraySha256'] = {
            p.relative_to(shared).as_posix(): source_profile.sha(p)
            for p in [shared/'Cargo.toml', *sorted((shared/'src').rglob('*.rs'))]}
    output.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(image, output / image.name)
    (output/'compiler.json').write_text(json.dumps(evidence, indent=2) + '\n', encoding='utf-8')


def main():
    if os.name != 'nt':
        raise SystemExit('Run with the native Windows compiler')
    package = ROOT / 'rust/desktop'
    gui = ROOT / 'tools/rust-qa/gui'
    cargo_home = ROOT / 'artifacts/rust/assessment-cache'
    consumer = ROOT / 'tools/rust-qa/desktop-consumer'
    output = ROOT / 'artifacts/rust/local-vm-inputs'
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--target', choices=windows_codegen.ARCHITECTURES, default=windows_codegen.TARGET)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--consumer-only', action='store_true', help='build only the independent desktop fixture')
    modes.add_argument('--product-only', action='store_true', help='omit the independent desktop fixture')
    args = parser.parse_args()
    target = args.target
    subprocess.run([sys.executable, str(gui.parent / 'check-toolchain.py'), target], check=True)
    reviewed = vendor.locked(gui).items()
    if any(not vendor.locked(p).items() <= reviewed for p in (package, consumer)):
        raise ValueError('Desktop dependencies do not match the reviewed GUI source inventory')
    source_profile.prepare(fetch=True, registry=cargo_home / 'registry')
    source_profile.validate()
    # Historical GUI comparisons use a different lock and require older Git objects.
    # Both programs here use the verified current directory source exclusively.
    vendor.acquire_gui_archives(cargo_home / 'registry')
    acquire = {**os.environ, 'CARGO_HOME': str(cargo_home)}
    with tempfile.TemporaryDirectory(prefix='ifwp-') as tmp:
        _, env = windows_build.prepare(Path(tmp), acquire, gui / 'Cargo.toml')
        # Launch from repository root to select only the verified directory source in the private Cargo home.
        registry_digest = source_profile.sha(Path(tmp) / 'r/registry-sources.json')
        revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
        if not args.consumer_only:
            compile_desktop(package, 'immich-folder-watch.exe', target, env, output/'prototype-desktop',
                            registry_digest, revision)
        if not args.product_only:
            compile_desktop(consumer, 'job-notebook.exe', target, env, output/'desktop-consumer',
                            registry_digest, revision)


if __name__ == '__main__':
    main()
