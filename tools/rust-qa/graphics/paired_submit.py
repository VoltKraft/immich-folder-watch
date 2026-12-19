"""Build the two-marker observer for gnome_graphics.py --second-loss in a fresh directory."""
import argparse
import json
import os
from pathlib import Path
import subprocess

from inputs import sha


HERE = Path(__file__).resolve().parent
ART = HERE.parents[2]/'artifacts/rust'


def build(work):
    # Keep the original one-shot observer and its pinned build recipe unchanged.
    driver = (HERE.parent/'performance/present.rs').read_text()
    site = '    let actual = unsafe { resolve(device, name) };'
    assert driver.count(site) == 1
    driver = driver.replace(site, site+'\n    if let Some(proxy) = unsafe { submit_loss::resolve(name, actual) } { return proxy; }')
    source = work/'driver-src'
    source.mkdir(mode=0o700, parents=True)
    (source/'driver.rs').write_text(driver+'\nmod submit_loss;\n')
    assert sha(source/'driver.rs') == 'f65dc70438f813a3ed975feb17938ccbc426382abe9e3de0ea270362a3dd2036'
    original = HERE/'submit_loss.rs'
    assert sha(original) == 'd6d82ec3c80cb7bcf23c4cad759e29770a2f34eb48816e6ac7f67b477a93af4d'
    # Each fault still requires a successful submit and an idle software queue.
    # Only the test can arm the second marker after a healthy replacement.
    fault = original.read_text()
    for before, after in [
            ('{AtomicBool, AtomicPtr}', '{AtomicU8, AtomicPtr}'),
            ('static USED: AtomicBool = AtomicBool::new(false);', 'static USED: AtomicU8 = AtomicU8::new(0);'),
            ('Ok("driver-loss")', 'Ok("paired-loss")'),
            ('!USED.load(Ordering::Acquire)\n        && std::fs::remove_file("/qa/fault-on-next-submit").is_ok()',
             '''match USED.load(Ordering::Acquire) {
            0 => std::fs::remove_file("/qa/fault-on-next-submit").is_ok(),
            1 => std::fs::remove_file("/qa/fault-on-second-submit").is_ok(),
            _ => false,
        }'''),
            ('USED.store(true, Ordering::Release);', 'USED.fetch_add(1, Ordering::Release);')]:
        assert fault.count(before) == 1
        fault = fault.replace(before, after)
    (source/'submit_loss.rs').write_text(fault)
    out = work/'submit-observer'
    out.mkdir(mode=0o700)
    command = ['bwrap', '--unshare-all', '--die-with-parent', '--new-session', '--clearenv',
               '--dev', '/dev', '--proc', '/proc', '--tmpfs', '/tmp', '--dir', '/qa-home',
               '--ro-bind', '/usr', '/usr', '--ro-bind', str(ART/'toolchain'), '/toolchain',
               '--ro-bind', str(source), '/source', '--bind', str(out), '/out',
               '--setenv', 'PATH', '/toolchain/bin:/usr/bin', '--setenv', 'HOME', '/qa-home']
    for name in ('/lib', '/lib64', '/bin', '/etc/ld.so.cache', '/etc/alternatives'):
        if Path(name).is_symlink():
            command.extend(('--symlink', os.readlink(name), name))
        elif Path(name).exists():
            command.extend(('--ro-bind', name, name))
    subprocess.run([*command, '--chdir', '/source', '--', '/toolchain/bin/rustc', '--edition', '2024',
                    '--crate-type', 'cdylib', '-O', '-D', 'warnings', '-Clink-arg=-Wl,-z,nodelete',
                    '-Clink-arg=-Wl,-soname,libvulkan.so.1', 'driver.rs', '-o', '/out/libvulkan.so.1'], check=True)
    report = dict(driver=sha(source/'driver.rs'), fault=sha(source/'submit_loss.rs'), builder=sha(Path(__file__)),
                  observer=sha(out/'libvulkan.so.1'))
    (work/'inputs.json').write_text(json.dumps(report, indent=2)+'\n')
    print(report['observer'])


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work', type=Path)
    build(parser.parse_args().work.resolve())
