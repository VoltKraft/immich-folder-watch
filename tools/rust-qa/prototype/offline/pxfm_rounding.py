"""Compare the original and replaced pxfm rounding functions on synthetic bit patterns."""

import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import pxfm
    from pxfm_review import read_crate
finally:
    sys.path.pop(0)


HARNESS = r"""
macro_rules! check {
    ($value:expr, $module:ident, $name:ident) => {{
        let a = original::$module::$name($value);
        let b = revised::$module::$name($value);
        if $value.is_nan() {
            assert!(a.is_nan() && b.is_nan());
            assert_eq!(a.to_bits(), b.to_bits(), "NaN bits in {}", stringify!($name));
        } else {
            assert_eq!(a.to_bits(), b.to_bits(), "{} at {:?}", stringify!($name), $value);
        }
    }};
}

fn sample32(bits: u32) {
    let x = std::hint::black_box(f32::from_bits(bits));
    check!(x, round, roundf);
    check!(x, round_ties_even, roundf_ties_even);
    check!(x, truncf, truncf);
}

fn sample64(bits: u64) {
    let x = std::hint::black_box(f64::from_bits(bits));
    check!(x, floor, floor);
    check!(x, round, round);
    check!(x, round_ties_even, round_ties_even);
    check!(x, trunc, trunc);
}

fn main() {
    // All signs and exponents, including signed zeros, infinities, and both
    // quiet and signaling NaN inputs. Span each mantissa from zero to all ones.
    for sign_exp in 0..512u32 {
        for i in 0..4096u64 {
            sample32((sign_exp << 23) | ((i * 0x7f_ffff / 4095) as u32));
        }
    }
    for sign_exp in 0..4096u64 {
        for i in 0..4096u64 {
            sample64((sign_exp << 52) | (i * 0x000f_ffff_ffff_ffff / 4095));
        }
    }
    for bits in [1, 0x7f_ffff, 0x80_0000, 0x7f80_0001, 0x7fc0_0000] {
        sample32(bits);
        sample32(bits | (1 << 31));
    }
    for bits in [1, 0x000f_ffff_ffff_ffff, 0x0010_0000_0000_0000,
                 0x7ff0_0000_0000_0001, 0x7ff8_0000_0000_0000] {
        sample64(bits);
        sample64(bits | (1 << 63));
    }
    for i in -65536..=65536 {
        let f = (i as f32 * 0.5).to_bits();
        let d = (i as f64 * 0.5).to_bits();
        for n in -2..=2 {
            sample32(f.wrapping_add_signed(n));
            sample64(d.wrapping_add_signed(i64::from(n)));
        }
    }
    println!("Passed 2752527 binary32 and 17432591 binary64 inputs");
}
"""


def modules(label, files):
    parts = ['mod ' + label + ' {']
    for module in pxfm.ROUNDING:
        parts.append('pub mod ' + module + ' {')
        parts.append(files[f'src/rounding/{module}.rs'].decode())
        parts.append('}')
    return '\n'.join(parts + ['}'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--rustc', default='rustc')
    args = parser.parse_args()
    original = read_crate(args.archive, pxfm.UPSTREAM)
    revised = pxfm.project(original.copy())
    source = modules('original', original) + '\n' + modules('revised', revised) + HARNESS
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        path = root / 'rounding.rs'
        path.write_text(source, encoding='utf-8')
        target = root / ('rounding.exe' if sys.platform == 'win32' else 'rounding')
        subprocess.run([args.rustc, '--edition=2024', '-O', '-Adead_code',
                        str(path), '-o', str(target)], check=True)
        subprocess.run([str(target)], check=True)


if __name__ == '__main__':
    main()
