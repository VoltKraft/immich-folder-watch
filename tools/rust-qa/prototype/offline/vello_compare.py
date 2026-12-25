"""Offline Linux x86-64 Vello comparison against a trusted desktop debug build."""

import argparse
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import vello_projection as vello
finally:
    sys.path.pop(0)


CPU = 'vello_cpu-0.2.0'
CPU_SHA = 'ace506ca414548966fcf3c283be94eb1cad8254de488791ee698bf438b0890a9'
PROBE = r"""
use original::{
    fearless_simd::Level,
    kurbo::{Affine, BezPath, PathEl, Point, Stroke, StrokeCtx},
};

macro_rules! segments {
    ($lib:ident, $level:expr, $path:expr, $affine:expr, $stroke:expr, $ctx:expr) => {{
        use $lib::flatten::{fill, stroke as outline};
        let rect = $lib::geometry::RectU16::new(0, 0, 1024, 1024);
        let mut lines = Vec::new();
        if $stroke {
            outline(
                $level,
                $path,
                &Stroke::new(2.5),
                $affine,
                &mut lines,
                $ctx,
                &mut StrokeCtx::default(),
                rect,
            );
        } else {
            fill($level, $path, $affine, &mut lines, $ctx, rect);
        }
        lines
            .into_iter()
            .map(|l| [l.p0.x, l.p0.y, l.p1.x, l.p1.y].map(f32::to_bits))
            .collect::<Vec<_>>()
    }};
}

macro_rules! raster {
    ($cpu:ident, $level:expr, $path:expr, $quality:expr) => {{
        use $cpu::{
            Pixmap, RasterizerSettings, RenderContext, RenderMode, RenderSettings, Resources,
        };
        let mut ctx = RenderContext::new_with(
            64,
            64,
            RenderSettings {
                level: $level,
                num_threads: 0,
            },
        );
        ctx.set_transform(Affine::scale(1.0 / 16.0));
        ctx.set_paint($cpu::color::palette::css::BLUE);
        ctx.fill_path($path);
        ctx.set_stroke(Stroke::new(10.));
        ctx.set_paint($cpu::color::palette::css::RED.with_alpha(0.6));
        ctx.stroke_path($path);
        ctx.flush();
        let mut image = Pixmap::new(64, 64);
        let render_mode = if $quality {
            RenderMode::OptimizeQuality
        } else {
            RenderMode::OptimizeSpeed
        };
        ctx.render_with(
            &mut image,
            &mut Resources::new(),
            RasterizerSettings {
                render_mode,
                ..Default::default()
            },
        );
        image
    }};
}

fn check(label: &str, level: Level) {
    let (mut original_ctx, mut projected_ctx) = (Default::default(), Default::default());
    let mut random = 17u32;
    let mut coordinate = || {
        random = random.wrapping_mul(1664525).wrapping_add(1013904223);
        (random >> 8) as f64 / 8192.0 - 512.0
    };
    let mut totals = [0; 2];
    let mut count = 0;
    for i in 0..16640 {
        let start = Point::new(32., 512.);
        let end = Point::new(992., 512.);
        let pts = if i < 256 {
            [
                start,
                Point::new(352., 32. + 64. * (i / 16) as f64),
                Point::new(672., 32. + 64. * (i % 16) as f64),
                end,
            ]
        } else {
            let [a, b, c, d] = std::array::from_fn(|_| Point::new(coordinate(), coordinate()));
            match i % 16 {
                0 => [a, a, a, a],
                1 => [a, b, b, a],
                2 => [a, b, a, b],
                3 => [a, a, b, b],
                4 => [
                    start,
                    Point::new(400., 512.),
                    Point::new(700., 512.000001),
                    end,
                ],
                5 => [a, b, c, a],
                _ => [a, b, c, d],
            }
        };
        let [a, b, c, d] = pts;
        let path = [PathEl::MoveTo(a), PathEl::CurveTo(b, c, d)];
        let affine = if i < 256 {
            Affine::IDENTITY
        } else {
            match i % 5 {
                0 => Affine::rotate(0.15),
                1 => Affine::scale(64.0),
                2 => Affine::scale(0.0001),
                3 => Affine::new([-0.5, 0.2, 0.4, 1.0, 720.0, -32.0]),
                _ => Affine::IDENTITY,
            }
        };
        for stroke in [false, true] {
            let x = segments!(original, level, path, affine, stroke, &mut original_ctx);
            let y = segments!(projected, level, path, affine, stroke, &mut projected_ctx);
            assert_eq!(x.len(), y.len(), "{label} case {i} stroke {stroke}");
            assert!(x == y, "{label} case {i} stroke {stroke}");
            totals[stroke as usize] += x.len();
        }
        if i == 255 {
            assert_eq!(totals[0], 7976);
        }
        if i < 256 {
            let curve = BezPath::from_vec(path.to_vec());
            for quality in [false, true] {
                let x = raster!(cpu_original, level, &curve, quality);
                let y = raster!(cpu_projected, level, &curve, quality);
                let bytes = x.data_as_u8_slice();
                assert!(bytes.iter().any(|b| *b != 0));
                assert!(
                    bytes == y.data_as_u8_slice(),
                    "{label} raster {i} quality {quality}"
                );
                count += 1;
            }
        }
    }
    println!(
        "{label} fill={} stroke={} pixmaps={count}",
        totals[0], totals[1]
    );
}

fn main() {
    let base = Level::baseline();
    assert!(base.is_fallback());
    check("fallback", base);
    let native = Level::new();
    check("sse4.2", Level::Sse4_2(native.as_sse4_2().unwrap()));
    check("avx2", Level::Avx2(native.as_avx2().unwrap()));
}
"""


def dependencies(build, name, features):
    """Match the direct dependencies of the desktop .rlib, including versions."""
    lib, = (build / name).glob('*/out/*.rlib')
    meta = lib.parents[1] / 'fingerprint' / f'lib-{name}.json'
    data = json.loads(meta.read_bytes())
    if sorted(json.loads(data['features'])) != sorted(features):
        raise ValueError(f'Unexpected {name} features')
    args = []
    for _, dep, _, fingerprint in data['deps']:
        if dep == 'vello_common':
            continue  # Supply the independently rebuilt copy in each run.
        candidates = (build / dep).glob(f'*/fingerprint/lib-{dep}')
        expected = fingerprint.to_bytes(8, 'little').hex()
        match, = (f for f in candidates if f.read_text().strip() == expected)
        path, = (match.parents[1] / 'out').glob(f'lib{dep}-*.rlib')
        args.extend(['--extern', f'{dep}={path}'])
    return args


def write_sources(directory, files):
    for path, data in files.items():
        dest = directory / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)


def compare(work, cache, build, *, accuracy=False):
    kit = runpy.run_path(str(Path(__file__).resolve().parents[2] / 'kit_sources.py'))

    def read(name, digest):
        data = (cache / (name + '.crate')).read_bytes()
        if kit['sha'](data) != digest:
            raise ValueError(f'Unexpected {name} archive')
        return kit['_read'](name, data)

    original = read(vello.NAME, vello.UPSTREAM)
    projected = vello.project(original.copy())
    if kit['sha'](kit['_pack'](vello.NAME, projected)) != vello.DERIVED:
        raise ValueError('Different projected archive')
    write_sources(work / 'cpu', read(CPU, CPU_SHA))
    rustc = ['rustc', '--edition=2024', '-C', 'strip=symbols', '-Ldependency=.']
    rustc += [f'-Ldependency={d}' for d in sorted(build.glob('*/*/out'))]
    std = ['--cfg', 'feature="std"']
    common = std + dependencies(build, 'vello_common', ['std'])
    cpu = std + ['--cfg', 'feature="u8_pipeline"', '--cfg', 'feature="f32_pipeline"']
    cpu += dependencies(build, 'vello_cpu', ['std', 'u8_pipeline', 'f32_pipeline'])

    def run(*cmd):
        subprocess.run(cmd, check=True, cwd=work)

    probe = []
    for name, files in [('original', original), ('projected', projected)]:
        print(f'Testing {name}', flush=True)
        write_sources(work / name, files)
        src = ['--crate-name', name, f'{name}/src/lib.rs']
        run(*rustc, *common, *src, '--test', '-o', 'tests')
        run('./tests', '--test-threads=1')
        if accuracy:
            run(*rustc, *common, *src, '--test', '-O', '-o', 'accuracy')
            run('./accuracy', '--ignored', '--exact', 'flatten_simd::tests::accuracy')
        run(*rustc, *common, *src, '--crate-type=rlib', '-O')
        run(*rustc, *cpu, '--extern', f'vello_common=lib{name}.rlib',
            '--crate-name', 'cpu_' + name, 'cpu/src/lib.rs', '--crate-type=rlib', '-O')
        probe.extend(['--extern', f'{name}=lib{name}.rlib',
                      '--extern', f'cpu_{name}=libcpu_{name}.rlib'])
    (work / 'compare.rs').write_text(PROBE, encoding='utf-8')
    run(*rustc, *probe, '-O', 'compare.rs')
    run('./compare')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cache', type=Path, help='directory with upstream .crate files')
    parser.add_argument('build', type=Path, help='desktop/debug/build directory')
    parser.add_argument('--accuracy', action='store_true', help='also run the slow upstream LUT test optimized')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        compare(Path(temp), args.cache.resolve(), args.build.resolve(), accuracy=args.accuracy)
