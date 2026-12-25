"""Project the reviewed Vello archive using the licensed four-curve sketch."""

from hashlib import sha256
import json
from pathlib import Path

NAME = 'vello_common-0.2.0'
UPSTREAM = 'bbb2141a2bca6e6d598e471fd4d1d7eed8e020aad6a28187edda07f091a325dd'
DERIVED = '52c5e02b448d37d29f22f6c13b4e3e88c5d144bf6ab433ba04be6b8175b2f549'
ORIGINAL_TREE = '1d4802eb2ae15aee8aab87b58f11ba255affc8f99569355a0c2d99f5235a7cc8'
PROJECTED_TREE = '8ab473da91a8aff7678245634ce93740adbbbae4d4dfa76080a1810af78ad2ff'
NOTICE = Path(__file__).resolve().parents[4] / 'rust/audit/notices/vello-credits.txt'
CREDITS = 'ef11e0e5e9647ebbb86aa4ab0780621750965ecdf7f8c3e23ff9d385f633b574'
APPENDIX = b'\n\n## Attribution added by Immich Folder Watch on 2026-12-19\n\n```text\n'
MODULE = 'src/flatten_simd.rs'

ORIGIN = b"""// Adapted from Raph Levien's MIT-licensed January 2025 Fearless SIMD sketch.
// https://gist.github.com/raphlinus/5f4e9feb85fd79bafc72da744571ec0e/eacf15532a9e985a741c16f9888b09712e6b7381
// Immich Folder Watch replaced the parameter mapping and subdivision code.
"""
INTEGRALS = b"""/// Vector form of Kurbo's approximate parabola integral.
#[inline(always)]
fn parameter_area<S: Simd, V: SimdFloat<S, Element = f32>>(input: V) -> V {
    let broadcast = |n| V::splat(input.witness(), n);
    let scaled = broadcast(0.25).mul_add(input * input, broadcast(0.201_511_2));
    input / (scaled.sqrt().sqrt() + (1.0 - 0.67))
}

#[inline(always)]
fn approx_parabola_inv_integral_simd<S: Simd>(area: f32x8<S>) -> f32x8<S> {
    let quarter = f32x8::splat(area.simd, 0.25);
    let radius = quarter.mul_add(area * area, 0.39_f32 * 0.39).sqrt();
    area * (f32x8::splat(area.simd, 1.0 - 0.39) + radius)
}

"""
SUBDIVIDE = b"""/// Fit four quadratics at once, then store the inverse mappings for output_lines_simd.
#[inline(always)]
fn estimate_subdiv_simd<S: Simd>(s: S, sqrt_tol: f32, ctx: &mut FlattenCtx) {
    let ends: &[f32] = bytemuck::cast_slice(&ctx.even_pts);
    let controls: &mut [f32] = bytemuck::cast_slice_mut(&mut ctx.odd_pts);
    let duplicate = |v| s.combine_f32x4(v, v);
    for base in (0..ctx.n_quads).step_by(4) {
        let coords = 2 * base;
        let points = &ends[coords..coords + 10];
        let middle = &mut controls[coords..coords + 8];
        let left = f32x8::from_slice(s, &points[..8]);
        let right = f32x8::from_slice(s, &points[2..]);
        let doubled = f32x8::from_slice(s, middle).mul_add(2.0, left * -0.5);
        let control = right.mul_add(-0.5, doubled);
        control.store_slice(middle);

        // A lane describes one edge of a quadratic. The second edge goes
        // in the lower half to match the orientation used by Vello's sampler.
        let outgoing = right - control;
        let incoming = control - left;
        let horizontal = s.unzip_low_f32x8(outgoing, incoming);
        let vertical = s.unzip_high_f32x8(outgoing, incoming);
        let (rx, lx) = s.split_f32x8(horizontal);
        let (ry, ly) = s.split_f32x8(vertical);
        let bend_x = lx - rx;
        let bend_y = ly - ry;
        let determinant = bend_x.mul_add(-(ly + ry), (lx + rx) * bend_y);
        let numerator = vertical.mul_add(duplicate(bend_y), horizontal * duplicate(bend_x));
        let endpoints = numerator / duplicate(determinant);
        let (start, end) = s.split_f32x8(endpoints);
        let norm = bend_y.mul_add(bend_y, bend_x * bend_x).sqrt();
        let root = (determinant / (norm * (end - start))).abs().sqrt();

        let area = parameter_area(endpoints);
        let (first, last) = s.split_f32x8(area);
        let width = last - first;
        let (lo, hi) = s.split_f32x8(approx_parabola_inv_integral_simd(area));
        let inv_span = 1.0 / (hi - lo);

        // Vello 0.2.0 treats either sign bit (including negative zero) as
        // selecting the near-vertex formula, even when both bits are set.
        let signs = s.or_i32x4(start.bitcast(), end.bitcast());
        let near_vertex = s.simd_lt_i32x4(signs, i32x4::splat(s, 0));
        let length = width.abs();
        let correction = (sqrt_tol * length) / parameter_area(sqrt_tol / root);
        let weight = s.select_f32x4(near_vertex, correction, length * root);
        let magnitude: u32x4<S> = weight.abs().bitcast();
        let valid = s.simd_lt_u32x4(magnitude, u32x4::splat(s, f32::INFINITY.to_bits()));
        let finite = s.select_f32x4(valid, weight, f32x4::splat(s, 0.0));

        let lanes = base..base + 4;
        first.store_slice(&mut ctx.a0[lanes.clone()]);
        width.store_slice(&mut ctx.da[lanes.clone()]);
        lo.store_slice(&mut ctx.u0[lanes.clone()]);
        inv_span.store_slice(&mut ctx.uscale[lanes.clone()]);
        finite.store_slice(&mut ctx.val[lanes]);
    }
}

"""


def tree(files):
    hashes = {path: sha256(data).hexdigest() for path, data in files.items()}
    encoded = json.dumps(hashes, sort_keys=True, separators=(',', ':')).encode()
    return sha256(encoded).hexdigest()


def credits():
    data = NOTICE.read_text(encoding='utf-8').encode()
    if sha256(data).hexdigest() != CREDITS:
        raise ValueError('Different Vello credits')
    return data


def _comments(src, spans):
    lines = src.splitlines(keepends=True)
    for start, end, text in spans:
        if not all(line.startswith(b'    ///') for line in lines[start - 1:end]):
            raise ValueError('Expected only Vello documentation comments')
        comments = [b'    /// ' + line + b'\n' for line in text]
        if len(comments) != end - start + 1:
            raise ValueError('Different documentation line count')
        lines[start - 1:end] = comments
    return b''.join(lines)


def _replace(files):
    lines = files[MODULE].splitlines(keepends=True)
    # Original 1-based lines 313-315, 356-399 and 468-546.
    files[MODULE] = b''.join(lines[:312] + [ORIGIN] + lines[315:355] + [INTEGRALS] +
                             lines[399:467] + [SUBDIVIDE] + lines[546:])
    files['src/filter_effects.rs'] = _comments(files['src/filter_effects.rs'], [
        (237, 238, [b'The radius controls the strength of the Gaussian filter.',
                    b'Both axes use the same radius.']),
        (335, 336, [b'Sample the closest pixel inside the bounds.',
                    b'This avoids dark fringes at the boundary.']),
        (340, 341, [b'Use the image as a repeating tile.',
                    b'Sampling past one edge resumes at the opposite edge.']),
        (345, 346, [b'Reflect samples back into the image.',
                    b'This avoids an abrupt change at the boundary.']),
        (350, 351, [b'Samples beyond the image return transparent black.',
                    b'This default permits the result to fade out at the boundary.']),
    ])
    files['src/pixmap.rs'] = _comments(files['src/pixmap.rs'], [
        (395, 397, [b'Pass a [premultiplied RGBA8][PremulRgba8] pixel.',
                    b'Use column `x` from the left and row `y` from the top.',
                    b'Both indices start at zero.']),
    ])
    files['README.md'] += APPENDIX + credits() + b'```\n'


def project(files):
    """Replace subdivision and selected documentation in the pinned input."""
    if tree(files) != ORIGINAL_TREE:
        raise ValueError('Unexpected original Vello tree')
    projected = files.copy()
    _replace(projected)
    if tree(projected) != PROJECTED_TREE:
        raise ValueError('Unexpected projected Vello tree')
    files.update(projected)
    return files
