"""Replay the two sample replacements on a frozen Cloud Linux desktop build."""
import argparse
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from kit_sources import PINS, _read, files, require, sha
from kit_samples import FONT, SHADER, SHADER_FILE, reduce_optional


FIXTURES = {
    'src/bebuffer.rs': '8faae37f3095c0f0238136f000806b494abfbf49e794b45fbf30c39feed2156a',
    'test_data/type1/notoserif-regular.subset.pfa': 'f958d1dd15eef71fd12f25207c9792606201def563c8b6b90ce7531f372d01a0',
    'test_data/type1/notoserif-regular.subset.pfb': '0fb2221267a3e3e5397f331a42aad5ae7e09799ef2b59c3909e40b0a03c4ee19',
}
MODULES = {
    'src/ps/type1.rs', 'src/tables/aat.rs', 'src/tables/feat.rs', 'src/tables/kern.rs',
    'src/tables/ltag.rs', 'src/tables/glyf/bytecode/decode.rs',
}
FONT_TEST_DATA = """
#[path="src/bebuffer.rs"]
pub mod bebuffer;
pub mod type1 {
    pub static NOTO_SERIF_REGULAR_SUBSET_PFA: &[u8] = include_bytes!("test_data/type1/notoserif-regular.subset.pfa");
    pub static NOTO_SERIF_REGULAR_SUBSET_PFB: &[u8] = include_bytes!("test_data/type1/notoserif-regular.subset.pfb");
}
"""
NAGA = """
use naga::{back::spv, valid::{ValidationFlags, Capabilities, Validator}};
fn main() {
    let source = std::fs::read_to_string("egui.wgsl").unwrap();
    let module = naga::front::wgsl::parse_str(&source).unwrap();
    let info = Validator::new(ValidationFlags::all(), Capabilities::all()).validate(&module).unwrap();
    let mut opts = spv::Options::default();
    opts.flags.remove(spv::WriterFlags::DEBUG);
    let code = spv::write_vec(&module, &info, &opts, None).unwrap();
    std::fs::write("raw.spv", code.into_iter().flat_map(u32::to_le_bytes).collect::<Vec<_>>()).unwrap();
}
"""


def compare(registry, name, exercise):
    raw = (registry / (name + '.crate')).read_bytes()
    require(sha(raw) == PINS[name], 'Expected reviewed upstream archive')
    before = _read(name, raw)
    after = files(name, raw)
    require(before.keys() == after.keys(), 'Unexpected member change')
    if name == SHADER:
        require([p for p in before if before[p] != after[p]] == [SHADER_FILE], 'Unexpected shader paths')
        text = after[SHADER_FILE]
        require(text.count(b'quantization_offset(in.position.xy, 256.0)') == 2, 'Expected both fragment paths')
        require(b'dither_interleaved' not in text and b'shadertoy' not in text.lower(), 'Retained WGSL sample')
        key = SHADER_FILE
    else:
        for path in MODULES:
            require(before[path].count(b'#[test]') == after[path].count(b'#[test]'), 'Changed test count')
            require(before[path] != after[path], 'Unchanged font test ' + path)
        for marker in (b'Chap6morx.html', b'e39391c77a6321c2', b'Rturnedsmall, gid 1272', b'743F8413'):
            require(not any(marker in after[path] for path in MODULES), 'Retained sample')
        key = 'src/tables/feat.rs'
    bad = dict(before)
    bad[key] += b' '
    try:
        reduce_optional(name, bad)
    except ValueError:
        pass
    else:
        raise ValueError('Accepted changed source')
    original = exercise(before)
    projected = exercise(after)
    require(original == projected, 'Different results for ' + name)
    print(name, 'passed')


def run(args, work):
    def command(*cmd):
        return subprocess.check_output(cmd, cwd=work)

    def rustc(*arguments, deps):
        libs = ['-Ldependency=' + str(path) for path in sorted(args.build.glob('*/*/out'))]
        for crate in deps:
            lib, = args.build.glob(crate + '/*/out/lib' + crate.replace('-', '_') + '-*.rlib')
            libs.extend(['--extern', crate.replace('-', '_') + '=' + str(lib)])
        command('rustc', '--edition=2021', '-C', 'strip=symbols', *libs, *arguments)

    def wgsl(tree):
        (work / 'egui.wgsl').write_bytes(tree[SHADER_FILE])
        command('./validate')
        command('spirv-val', '--target-env', 'vulkan1.0', 'raw.spv')
        command('spirv-opt', '-O', '--compact-ids', 'raw.spv', '-o', 'opt.spv')
        command('spirv-val', '--target-env', 'vulkan1.0', 'opt.spv')
        result = (work / 'opt.spv').read_bytes()
        print('WGSL', sha(tree[SHADER_FILE]), 'optimized SPIR-V', sha(result))
        return result

    def font(tree):
        for path, data in tree.items():
            dest = work / 'library' / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            if path not in MODULES and path.endswith('.rs'):
                # Keep the command capture helper used by the Type 1 tests.
                data = data.replace(b'#[cfg(test)]\npub(crate) mod test_helpers', b'pub(crate) mod test_helpers')
                data = data.replace(b'#[cfg(test)]', b'#[cfg(any())]')
                data = data.replace(b'#[cfg(any(test, feature = "codegen_test"))]', b'#[cfg(any())]')
            dest.write_bytes(data)
        rustc('--extern', 'font_test_data=libfont_test_data.rlib', '--test', '--cfg', 'feature="std"',
              '--cfg', 'feature="agl"', '--crate-name', 'read_fonts', 'library/src/lib.rs', '-o', 'font_tests',
              deps=['font-types', 'bytemuck', 'once_cell'])
        result = command('./font_tests', '--test-threads=1').decode().splitlines()
        passed = [line for line in result if line.startswith('test ') and line.endswith(' ... ok')]
        require(len(passed) == 60, 'Expected all 60 font tests')
        print('read-fonts', len(passed), 'passed')
        return passed

    (work / 'validate.rs').write_text(NAGA, encoding='utf-8')
    rustc('validate.rs', deps=['naga'])
    compare(args.registry, SHADER, wgsl)
    for path, digest in FIXTURES.items():
        data = (args.fixtures / path).read_bytes()
        require(sha(data) == digest, 'Different upstream test fixture ' + path)
        dest = work / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    (work / 'fixture.rs').write_text(FONT_TEST_DATA, encoding='utf-8')
    rustc('--crate-name', 'font_test_data', '--crate-type=lib', 'fixture.rs', deps=['font-types'])
    compare(args.registry, FONT, font)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('registry', 'build', 'fixtures'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    args.build = args.build.resolve()
    with TemporaryDirectory() as temp:
        run(args, Path(temp))
