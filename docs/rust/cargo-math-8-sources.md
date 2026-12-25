# Numerical library comparison inputs

This supplement to the [source review](cargo-math-8.md) records
comparison results and preserves upstream text for review. It does
not constitute a package decision or an installed notice.

## Pairs for manual review

Rust paths start at `pxfm-0.1.30/src/`. Upstream paths start at
[CORE-MATH](https://gitlab.inria.fr/core-math/core-math/-/tree/df4d068f2408344133a0963b08b80ef6b0752fd2/src)
for `src/` and [LLVM](https://github.com/llvm/llvm-project/tree/f7a21a837c57ef182bee364923e92308d36c2d0d/libc)
for `libc/`. See the [method](cargo-math-8.md#comparison-method)
for the filters. An upstream file can share material with several
other upstream files. The unique column counts words confined to one
upstream file in the comparison set.

| Rust file | Upstream file | Lines | Shared words | Unique |
| --- | --- | ---: | ---: | ---: |
| `acos.rs` | `libc/src/__support/math/acos.h` | 27 | 4 | 1 |
| `acos.rs` | `libc/src/__support/math/asin.h` | 19 | 3 | 0 |
| `acos.rs` | `libc/src/math/generic/asin.cpp` | 19 | 3 | 0 |
| `acosf.rs` | `src/binary32/acos/acosf.c` | 0 | 52 | 20 |
| `acospi.rs` | `libc/src/__support/math/acos.h` | 27 | 3 | 0 |
| `acospi.rs` | `libc/src/__support/math/asin.h` | 19 | 3 | 0 |
| `acospi.rs` | `libc/src/math/generic/asin.cpp` | 19 | 3 | 0 |
| `asin.rs` | `libc/src/__support/math/acos.h` | 15 | 3 | 0 |
| `asin.rs` | `libc/src/__support/math/asin.h` | 20 | 5 | 0 |
| `asin.rs` | `libc/src/__support/math/asin_utils.h` | 1 | 112 | 80 |
| `asin.rs` | `libc/src/math/generic/asin.cpp` | 20 | 5 | 0 |
| `asin_eval_dyadic.rs` | `libc/src/__support/math/asin_utils.h` | 16 | 0 | 0 |
| `asinf.rs` | `src/binary32/asin/asinf.c` | 0 | 49 | 19 |
| `asinpi.rs` | `libc/src/__support/math/acos.h` | 15 | 3 | 0 |
| `asinpi.rs` | `libc/src/__support/math/asin.h` | 20 | 3 | 0 |
| `asinpi.rs` | `libc/src/math/generic/asin.cpp` | 20 | 3 | 0 |
| `compound/compound_d.rs` | `libc/src/math/generic/pow.cpp` | 6 | 5 | 1 |
| `compound/compound_d.rs` | `libc/src/math/generic/powf.cpp` | 3 | 1 | 0 |
| `compound/compound_d.rs` | `src/binary32/compound/compoundf.c` | 8 | 8 | 0 |
| `compound/compound_d.rs` | `src/binary64/pow/pow.c` | 3 | 3 | 0 |
| `compound/compound_m1.rs` | `libc/src/math/generic/pow.cpp` | 5 | 5 | 1 |
| `compound/compound_m1.rs` | `libc/src/math/generic/powf.cpp` | 3 | 1 | 0 |
| `compound/compound_m1.rs` | `src/binary32/compound/compoundf.c` | 8 | 7 | 0 |
| `compound/compound_m1f.rs` | `src/binary32/compound/compoundf.c` | 49 | 23 | 18 |
| `compound/compoundf.rs` | `src/binary32/compound/compoundf.c` | 130 | 448 | 216 |
| `compound/powm1f.rs` | `src/binary32/compound/compoundf.c` | 14 | 3 | 1 |
| `cosm1.rs` | `libc/src/math/generic/sin.cpp` | 3 | 0 | 0 |
| `csc.rs` | `libc/src/math/generic/sin.cpp` | 4 | 0 | 0 |
| `csc.rs` | `libc/src/math/generic/sincos.cpp` | 3 | 0 | 0 |
| `dyadic_float.rs` | `libc/src/__support/FPUtil/dyadic_float.h` | 21 | 1 | 0 |
| `err/erf.rs` | `src/binary64/erf/erf.c` | 29 | 32 | 0 |
| `err/erf.rs` | `src/binary64/erfc/erfc.c` | 7 | 30 | 0 |
| `err/erfc.rs` | `src/binary64/erfc/erfc.c` | 99 | 409 | 378 |
| `err/erfc.rs` | `src/binary64/exp10m1/exp10m1.c` | 3 | 13 | 0 |
| `err/erfc.rs` | `src/binary64/exp2m1/exp2m1.c` | 3 | 15 | 0 |
| `err/erff.rs` | `libc/src/__support/math/erff.h` | 1 | 260 | 254 |
| `err/erffc.rs` | `src/binary32/erfc/erfcf.c` | 6 | 190 | 114 |
| `err/rerf.rs` | `src/binary64/erf/erf.c` | 3 | 5 | 0 |
| `exponents/exp.rs` | `src/binary64/exp/exp.c` | 3 | 237 | 1 |
| `exponents/exp10.rs` | `src/binary64/exp10/exp10.c` | 1 | 27 | 17 |
| `exponents/exp10f.rs` | `libc/src/__support/math/exp10f.h` | 5 | 6 | 2 |
| `exponents/exp10f.rs` | `libc/src/__support/math/exp10f_utils.h` | 3 | 40 | 6 |
| `exponents/exp10f.rs` | `libc/src/__support/math/exp10m1f.h` | 3 | 3 | 0 |
| `exponents/exp10m1.rs` | `src/binary64/erfc/erfc.c` | 3 | 14 | 0 |
| `exponents/exp10m1.rs` | `src/binary64/exp10m1/exp10m1.c` | 49 | 88 | 44 |
| `exponents/exp10m1.rs` | `src/binary64/exp2m1/exp2m1.c` | 58 | 29 | 7 |
| `exponents/exp10m1f.rs` | `libc/src/__support/math/exp10f.h` | 5 | 14 | 0 |
| `exponents/exp10m1f.rs` | `libc/src/__support/math/exp10m1f.h` | 11 | 18 | 0 |
| `exponents/exp2.rs` | `src/binary64/exp2/exp2.c` | 4 | 25 | 15 |
| `exponents/exp2m1.rs` | `src/binary64/erfc/erfc.c` | 7 | 267 | 0 |
| `exponents/exp2m1.rs` | `src/binary64/exp10m1/exp10m1.c` | 37 | 273 | 0 |
| `exponents/exp2m1.rs` | `src/binary64/exp2m1/exp2m1.c` | 76 | 320 | 36 |
| `exponents/exp2m1f.rs` | `libc/src/__support/math/exp2f.h` | 7 | 14 | 0 |
| `exponents/exp2m1f.rs` | `libc/src/__support/math/exp2m1f.h` | 12 | 14 | 0 |
| `exponents/exp2m1f.rs` | `libc/src/__support/math/sinhfcoshf_utils.h` | 3 | 0 | 0 |
| `exponents/exp_f128.rs` | `libc/src/__support/math/exp_constants.h` | 3 | 379 | 126 |
| `exponents/expf.rs` | `libc/src/__support/math/exp_float_constants.h` | 3 | 322 | 321 |
| `exponents/expf.rs` | `libc/src/__support/math/expf.h` | 9 | 10 | 1 |
| `exponents/expf.rs` | `libc/src/math/generic/expm1f.cpp` | 6 | 8 | 0 |
| `exponents/expm1.rs` | `src/binary64/expm1/expm1.c` | 0 | 447 | 154 |
| `exponents/expm1f.rs` | `libc/src/__support/math/expf.h` | 7 | 7 | 0 |
| `exponents/expm1f.rs` | `libc/src/math/generic/expm1f.cpp` | 15 | 18 | 7 |
| `hyperbolic/acosh.rs` | `src/binary64/acosh/acosh.c` | 0 | 503 | 48 |
| `hyperbolic/asinh.rs` | `src/binary64/asinh/asinh.c` | 2 | 77 | 40 |
| `hyperbolic/asinhf.rs` | `libc/src/__support/math/acosh_float_constants.h` | 2 | 256 | 235 |
| `hyperbolic/asinhf.rs` | `libc/src/__support/math/acoshf_utils.h` | 5 | 7 | 6 |
| `hyperbolic/asinhf.rs` | `libc/src/__support/math/atanhf16.h` | 3 | 1 | 0 |
| `hyperbolic/atanh.rs` | `src/binary64/atanh/atanh.c` | 3 | 194 | 163 |
| `hyperbolic/cosh.rs` | `src/binary64/cosh/cosh.c` | 6 | 29 | 7 |
| `hyperbolic/sinh.rs` | `src/binary64/sinh/sinh.c` | 8 | 39 | 9 |
| `hyperbolic/tanh.rs` | `src/binary64/tanh/tanh.c` | 7 | 23 | 12 |
| `logs/fast_log.rs` | `libc/src/math/generic/log.cpp` | 4 | 3 | 0 |
| `logs/fast_log.rs` | `libc/src/math/generic/log10.cpp` | 4 | 3 | 0 |
| `logs/fast_log_dd.rs` | `libc/src/math/generic/log2.cpp` | 0 | 68 | 68 |
| `logs/fast_log_dd.rs` | `src/binary64/pow/pow.c` | 11 | 3 | 0 |
| `logs/log.rs` | `libc/src/math/generic/log.cpp` | 13 | 9 | 0 |
| `logs/log.rs` | `libc/src/math/generic/log10.cpp` | 11 | 8 | 0 |
| `logs/log.rs` | `libc/src/math/generic/log2.cpp` | 5 | 7 | 0 |
| `logs/log10.rs` | `libc/src/math/generic/log.cpp` | 11 | 5 | 0 |
| `logs/log10.rs` | `libc/src/math/generic/log10.cpp` | 12 | 8 | 0 |
| `logs/log10.rs` | `libc/src/math/generic/log1p.cpp` | 2 | 188 | 154 |
| `logs/log10.rs` | `libc/src/math/generic/log2.cpp` | 6 | 4 | 0 |
| `logs/log10dd_coeffs.rs` | `libc/src/math/generic/log10f.cpp` | 0 | 35 | 34 |
| `logs/log10f.rs` | `libc/src/math/generic/log10f.cpp` | 2 | 113 | 110 |
| `logs/log10p1.rs` | `src/binary64/log10p1/log10p1.c` | 16 | 36 | 26 |
| `logs/log10p1.rs` | `src/binary64/log2p1/log2p1.c` | 10 | 6 | 0 |
| `logs/log10p1f.rs` | `libc/src/math/generic/log10f.cpp` | 0 | 107 | 105 |
| `logs/log10td_coeffs.rs` | `libc/src/math/generic/log10f.cpp` | 0 | 35 | 34 |
| `logs/log1p.rs` | `libc/src/math/generic/log1p.cpp` | 24 | 390 | 228 |
| `logs/log1p.rs` | `src/binary64/log1p/log1p.c` | 3 | 11 | 1 |
| `logs/log1p_dyadic.rs` | `libc/src/math/generic/log.cpp` | 3 | 0 | 0 |
| `logs/log1p_dyadic.rs` | `libc/src/math/generic/log1p.cpp` | 15 | 13 | 3 |
| `logs/log1p_dyadic_tables.rs` | `libc/src/math/generic/log.cpp` | 5 | 0 | 0 |
| `logs/log1p_dyadic_tables.rs` | `libc/src/math/generic/log1p.cpp` | 13 | 330 | 305 |
| `logs/log1pmx.rs` | `libc/src/math/generic/log1p.cpp` | 18 | 13 | 8 |
| `logs/log2.rs` | `libc/src/math/generic/log.cpp` | 3 | 4 | 0 |
| `logs/log2.rs` | `libc/src/math/generic/log10.cpp` | 3 | 4 | 0 |
| `logs/log2.rs` | `libc/src/math/generic/log1p.cpp` | 0 | 150 | 45 |
| `logs/log2.rs` | `libc/src/math/generic/log2.cpp` | 3 | 5 | 0 |
| `logs/log2.rs` | `src/binary32/compound/compoundf.c` | 0 | 92 | 56 |
| `logs/log2dd_coeffs.rs` | `src/binary32/compound/compoundf.c` | 0 | 57 | 56 |
| `logs/log2f.rs` | `src/binary32/compound/compoundf.c` | 0 | 28 | 24 |
| `logs/log2p1.rs` | `src/binary64/log/log.c` | 5 | 6 | 0 |
| `logs/log2p1.rs` | `src/binary64/log10/log10.c` | 3 | 4 | 0 |
| `logs/log2p1.rs` | `src/binary64/log10p1/log10p1.c` | 32 | 26 | 0 |
| `logs/log2p1.rs` | `src/binary64/log2p1/log2p1.c` | 46 | 61 | 24 |
| `logs/log2p1_tables.rs` | `src/binary64/log/log.c` | 4 | 1085 | 0 |
| `logs/log2p1_tables.rs` | `src/binary64/log10/log10.c` | 4 | 1090 | 0 |
| `logs/log2p1_tables.rs` | `src/binary64/log10p1/log10p1.c` | 4 | 1093 | 0 |
| `logs/log2p1_tables.rs` | `src/binary64/log2p1/log2p1.c` | 4 | 1142 | 49 |
| `logs/log2p1f.rs` | `src/binary32/compound/compoundf.c` | 0 | 29 | 24 |
| `logs/log2td_coeffs.rs` | `src/binary32/compound/compoundf.c` | 0 | 57 | 56 |
| `logs/log_dd_coeffs.rs` | `libc/src/math/generic/log2.cpp` | 0 | 68 | 68 |
| `logs/log_dyadic.rs` | `libc/src/math/generic/log.cpp` | 9 | 0 | 0 |
| `logs/log_dyadic.rs` | `libc/src/math/generic/log10.cpp` | 4 | 0 | 0 |
| `logs/log_dyadic.rs` | `libc/src/math/generic/log1p.cpp` | 4 | 0 | 0 |
| `logs/log_dyadic.rs` | `libc/src/math/generic/log2.cpp` | 4 | 0 | 0 |
| `logs/log_range_reduction.rs` | `libc/src/math/generic/log_range_reduction.h` | 17 | 13 | 1 |
| `logs/log_td_table.rs` | `libc/src/math/generic/log2.cpp` | 0 | 68 | 68 |
| `logs/logf.rs` | `libc/src/math/generic/log2.cpp` | 0 | 105 | 105 |
| `logs/logf.rs` | `libc/src/math/generic/logf.cpp` | 4 | 29 | 9 |
| `pow.rs` | `libc/src/math/generic/pow.cpp` | 8 | 7 | 2 |
| `pow.rs` | `libc/src/math/generic/powf.cpp` | 4 | 1 | 0 |
| `pow.rs` | `src/binary64/pow/pow.c` | 6 | 5 | 2 |
| `pow_exec.rs` | `src/binary64/pow/pow.c` | 43 | 15 | 5 |
| `powf.rs` | `libc/src/math/generic/pow.cpp` | 25 | 13 | 0 |
| `powf.rs` | `libc/src/math/generic/powf.cpp` | 51 | 62 | 35 |
| `powf_tables.rs` | `libc/src/math/generic/powf.cpp` | 2 | 700 | 699 |
| `sec.rs` | `libc/src/__support/math/cos.h` | 4 | 0 | 0 |
| `sec.rs` | `libc/src/math/generic/sincos.cpp` | 3 | 0 | 0 |
| `sin.rs` | `libc/src/__support/math/cos.h` | 4 | 0 | 0 |
| `sin.rs` | `libc/src/__support/math/sincos_eval.h` | 19 | 10 | 2 |
| `sin.rs` | `libc/src/math/generic/sin.cpp` | 5 | 1 | 0 |
| `sin.rs` | `libc/src/math/generic/sincos.cpp` | 5 | 1 | 0 |
| `sin.rs` | `libc/src/math/generic/tan.cpp` | 4 | 1 | 0 |
| `sin_cosf/cosf.rs` | `libc/src/__support/math/cosf.h` | 6 | 4 | 0 |
| `sin_cosf/cosf.rs` | `libc/src/__support/math/cospif.h` | 5 | 3 | 0 |
| `sin_cosf/cosf.rs` | `libc/src/math/generic/sincosf.cpp` | 5 | 5 | 0 |
| `sin_cosf/cosf.rs` | `libc/src/math/generic/sinf.cpp` | 3 | 5 | 1 |
| `sin_cosf/cosf.rs` | `libc/src/math/generic/sinpif.cpp` | 3 | 2 | 0 |
| `sin_cosf/cosm1f.rs` | `libc/src/math/generic/sincosf.cpp` | 3 | 3 | 0 |
| `sin_cosf/cosm1f.rs` | `libc/src/math/generic/sinf.cpp` | 4 | 3 | 1 |
| `sin_cosf/cosm1f.rs` | `libc/src/math/generic/sinpif.cpp` | 4 | 2 | 0 |
| `sin_cosf/cscf.rs` | `libc/src/math/generic/sincosf.cpp` | 3 | 2 | 0 |
| `sin_cosf/cscf.rs` | `libc/src/math/generic/sinf.cpp` | 4 | 4 | 2 |
| `sin_cosf/cscf.rs` | `libc/src/math/generic/sinpif.cpp` | 4 | 2 | 0 |
| `sin_cosf/secf.rs` | `libc/src/__support/math/cosf.h` | 6 | 2 | 0 |
| `sin_cosf/secf.rs` | `libc/src/__support/math/cospif.h` | 5 | 1 | 0 |
| `sin_cosf/secf.rs` | `libc/src/math/generic/sincosf.cpp` | 5 | 3 | 0 |
| `sin_cosf/secf.rs` | `libc/src/math/generic/sinf.cpp` | 3 | 3 | 1 |
| `sin_cosf/secf.rs` | `libc/src/math/generic/sinpif.cpp` | 3 | 2 | 0 |
| `sin_cosf/sincf.rs` | `libc/src/math/generic/sincosf.cpp` | 3 | 2 | 0 |
| `sin_cosf/sincf.rs` | `libc/src/math/generic/sinf.cpp` | 4 | 8 | 6 |
| `sin_cosf/sincf.rs` | `libc/src/math/generic/sinpif.cpp` | 4 | 2 | 0 |
| `sin_cosf/sincosf.rs` | `libc/src/math/generic/sincosf.cpp` | 3 | 5 | 0 |
| `sin_cosf/sincosf.rs` | `libc/src/math/generic/sinf.cpp` | 4 | 9 | 5 |
| `sin_cosf/sincosf.rs` | `libc/src/math/generic/sinpif.cpp` | 4 | 2 | 0 |
| `sin_cosf/sincosf_eval.rs` | `libc/src/__support/math/sincosf_utils.h` | 9 | 40 | 7 |
| `sin_cosf/sincospif.rs` | `libc/src/__support/math/cosf.h` | 6 | 3 | 0 |
| `sin_cosf/sincospif.rs` | `libc/src/__support/math/cospif.h` | 6 | 6 | 1 |
| `sin_cosf/sincospif.rs` | `libc/src/math/generic/sincosf.cpp` | 6 | 4 | 0 |
| `sin_cosf/sincospif.rs` | `libc/src/math/generic/sinf.cpp` | 4 | 4 | 0 |
| `sin_cosf/sincospif.rs` | `libc/src/math/generic/sinpif.cpp` | 5 | 9 | 4 |
| `sin_cosf/sinf.rs` | `libc/src/math/generic/sincosf.cpp` | 3 | 4 | 0 |
| `sin_cosf/sinf.rs` | `libc/src/math/generic/sinf.cpp` | 4 | 10 | 6 |
| `sin_cosf/sinf.rs` | `libc/src/math/generic/sinpif.cpp` | 4 | 2 | 0 |
| `sin_cosf/sinmxf.rs` | `libc/src/math/generic/sincosf.cpp` | 3 | 1 | 0 |
| `sin_cosf/sinmxf.rs` | `libc/src/math/generic/sinf.cpp` | 4 | 3 | 2 |
| `sin_cosf/sinmxf.rs` | `libc/src/math/generic/sinpif.cpp` | 4 | 1 | 0 |
| `sin_helper.rs` | `libc/src/__support/math/cos.h` | 4 | 0 | 0 |
| `sin_helper.rs` | `libc/src/math/generic/sin.cpp` | 4 | 0 | 0 |
| `sin_helper.rs` | `libc/src/math/generic/sincos.cpp` | 4 | 0 | 0 |
| `sinc.rs` | `libc/src/math/generic/sin.cpp` | 4 | 0 | 0 |
| `sinc.rs` | `libc/src/math/generic/sincos.cpp` | 3 | 0 | 0 |
| `sincos.rs` | `libc/src/__support/math/cos.h` | 6 | 0 | 0 |
| `sincos.rs` | `libc/src/math/generic/sin.cpp` | 6 | 1 | 0 |
| `sincos.rs` | `libc/src/math/generic/sincos.cpp` | 10 | 1 | 0 |
| `sincos.rs` | `libc/src/math/generic/tan.cpp` | 4 | 0 | 0 |
| `sincos_reduce.rs` | `src/binary64/tan/tan.c` | 27 | 23 | 3 |
| `sincospi.rs` | `src/binary64/cospi/cospi.c` | 3 | 10 | 6 |
| `sinmx.rs` | `libc/src/math/generic/sin.cpp` | 3 | 0 | 0 |
| `tangent/atan2.rs` | `libc/src/__support/math/atan2.h` | 8 | 15 | 1 |
| `tangent/atan2.rs` | `libc/src/__support/math/atan2f128.h` | 5 | 0 | 0 |
| `tangent/atan2.rs` | `libc/src/__support/math/atan2f_float.h` | 9 | 0 | 0 |
| `tangent/atan2.rs` | `libc/src/__support/math/atan_utils.h` | 14 | 132 | 80 |
| `tangent/atan2f.rs` | `src/binary32/atan2/atan2f.c` | 7 | 26 | 6 |
| `tangent/atan2pi.rs` | `libc/src/__support/math/atan2.h` | 8 | 15 | 1 |
| `tangent/atan2pi.rs` | `libc/src/__support/math/atan2f128.h` | 5 | 0 | 0 |
| `tangent/atan2pi.rs` | `libc/src/__support/math/atan2f_float.h` | 6 | 0 | 0 |
| `tangent/atanf.rs` | `src/binary32/atan/atanf.c` | 9 | 24 | 18 |
| `tangent/atanpi.rs` | `src/binary64/atanpi/atanpi.c` | 20 | 57 | 14 |
| `tangent/atanpif.rs` | `src/binary32/atanpi/atanpif.c` | 1 | 28 | 17 |
| `tangent/cot.rs` | `libc/src/math/generic/tan.cpp` | 3 | 0 | 0 |
| `tangent/tan.rs` | `libc/src/math/generic/tan.cpp` | 16 | 8 | 1 |
| `tangent/tanf.rs` | `libc/src/math/generic/tanf.cpp` | 3 | 8 | 4 |
| `tangent/tanpi_table.rs` | `src/binary64/tanpi/tanpi.c` | 0 | 62 | 30 |
| `triangle/hypot.rs` | `src/binary64/hypot/hypot.c` | 13 | 6 | 1 |

97 Rust files, 76 upstream files, 197 pairs.

## Comparison set

The SHA-256 digest of each set below covers the concatenation of
each listed path, a single space, the lowercase hexadecimal SHA-256
of that file and LF. Paths use ascending byte order.

42 files in `src/binary32/` have set digest
`0de073fbc36c2b0217567ed088bca55000932e023860f403cf1e2df12b7a2f83`.

```text
src/binary32/acos/acosf.c
src/binary32/acosh/acoshf.c
src/binary32/acospi/acospif.c
src/binary32/asin/asinf.c
src/binary32/asinh/asinhf.c
src/binary32/asinpi/asinpif.c
src/binary32/atan/atanf.c
src/binary32/atan2/atan2f.c
src/binary32/atan2pi/atan2pif.c
src/binary32/atanh/atanhf.c
src/binary32/atanpi/atanpif.c
src/binary32/cbrt/cbrtf.c
src/binary32/compound/compoundf.c
src/binary32/cos/cosf.c
src/binary32/cosh/coshf.c
src/binary32/cospi/cospif.c
src/binary32/erf/erff.c
src/binary32/erfc/erfcf.c
src/binary32/exp/expf.c
src/binary32/exp10/exp10f.c
src/binary32/exp10m1/exp10m1f.c
src/binary32/exp2/exp2f.c
src/binary32/exp2m1/exp2m1f.c
src/binary32/expm1/expm1f.c
src/binary32/hypot/hypotf.c
src/binary32/lgamma/lgammaf.c
src/binary32/log/logf.c
src/binary32/log10/log10f.c
src/binary32/log10p1/log10p1f.c
src/binary32/log1p/log1pf.c
src/binary32/log2/log2f.c
src/binary32/log2p1/log2p1f.c
src/binary32/pow/powf.c
src/binary32/rsqrt/rsqrtf.c
src/binary32/sin/sinf.c
src/binary32/sincos/sincosf.c
src/binary32/sinh/sinhf.c
src/binary32/sinpi/sinpif.c
src/binary32/tan/tanf.c
src/binary32/tanh/tanhf.c
src/binary32/tanpi/tanpif.c
src/binary32/tgamma/tgammaf.c
```

41 files in `src/binary64/` have set digest
`13212dba2b25349fddbaac9fc0765b57342b38b84b8ca03733d76e53ffc85300`.

```text
src/binary64/acos/acos.c
src/binary64/acosh/acosh.c
src/binary64/acospi/acospi.c
src/binary64/asin/asin.c
src/binary64/asinh/asinh.c
src/binary64/asinpi/asinpi.c
src/binary64/atan/atan.c
src/binary64/atan2/atan2.c
src/binary64/atan2pi/atan2pi.c
src/binary64/atanh/atanh.c
src/binary64/atanpi/atanpi.c
src/binary64/cbrt/cbrt.c
src/binary64/cos/cos.c
src/binary64/cosh/cosh.c
src/binary64/cospi/cospi.c
src/binary64/erf/erf.c
src/binary64/erfc/erfc.c
src/binary64/exp/exp.c
src/binary64/exp10/exp10.c
src/binary64/exp10m1/exp10m1.c
src/binary64/exp2/exp2.c
src/binary64/exp2m1/exp2m1.c
src/binary64/expm1/expm1.c
src/binary64/hypot/hypot.c
src/binary64/lgamma/lgamma.c
src/binary64/log/log.c
src/binary64/log10/log10.c
src/binary64/log10p1/log10p1.c
src/binary64/log1p/log1p.c
src/binary64/log2/log2.c
src/binary64/log2p1/log2p1.c
src/binary64/pow/pow.c
src/binary64/rsqrt/rsqrt.c
src/binary64/sin/sin.c
src/binary64/sincos/sincos.c
src/binary64/sinh/sinh.c
src/binary64/sinpi/sinpi.c
src/binary64/tan/tan.c
src/binary64/tanh/tanh.c
src/binary64/tanpi/tanpi.c
src/binary64/tgamma/tgamma.c
```

148 files in `libc/` have set digest
`42fa5a6641eb5285d8ba7abb184d86af61d3bf5425a632411771d522a09c96a9`.

```text
libc/src/__support/FPUtil/dyadic_float.h
libc/src/__support/math/acos.h
libc/src/__support/math/acosf.h
libc/src/__support/math/acosf16.h
libc/src/__support/math/acosh_float_constants.h
libc/src/__support/math/acoshf.h
libc/src/__support/math/acoshf16.h
libc/src/__support/math/acoshf_utils.h
libc/src/__support/math/acospif16.h
libc/src/__support/math/asin.h
libc/src/__support/math/asin_utils.h
libc/src/__support/math/asinf.h
libc/src/__support/math/asinf16.h
libc/src/__support/math/asinhf.h
libc/src/__support/math/asinhf16.h
libc/src/__support/math/atan.h
libc/src/__support/math/atan2.h
libc/src/__support/math/atan2f.h
libc/src/__support/math/atan2f128.h
libc/src/__support/math/atan2f_float.h
libc/src/__support/math/atan_utils.h
libc/src/__support/math/atanf.h
libc/src/__support/math/atanf16.h
libc/src/__support/math/atanhf.h
libc/src/__support/math/atanhf16.h
libc/src/__support/math/cbrt.h
libc/src/__support/math/cbrtf.h
libc/src/__support/math/cos.h
libc/src/__support/math/cosf.h
libc/src/__support/math/cosf16.h
libc/src/__support/math/coshf.h
libc/src/__support/math/coshf16.h
libc/src/__support/math/cospif.h
libc/src/__support/math/cospif16.h
libc/src/__support/math/erff.h
libc/src/__support/math/exp.h
libc/src/__support/math/exp10.h
libc/src/__support/math/exp10_float16_constants.h
libc/src/__support/math/exp10f.h
libc/src/__support/math/exp10f16.h
libc/src/__support/math/exp10f16_utils.h
libc/src/__support/math/exp10f_utils.h
libc/src/__support/math/exp10m1f.h
libc/src/__support/math/exp10m1f16.h
libc/src/__support/math/exp2.h
libc/src/__support/math/exp2f.h
libc/src/__support/math/exp2f16.h
libc/src/__support/math/exp2m1f.h
libc/src/__support/math/exp_constants.h
libc/src/__support/math/exp_float_constants.h
libc/src/__support/math/exp_utils.h
libc/src/__support/math/expf.h
libc/src/__support/math/expf16.h
libc/src/__support/math/expf16_utils.h
libc/src/__support/math/expxf16_utils.h
libc/src/__support/math/sincos_eval.h
libc/src/__support/math/sincosf16_utils.h
libc/src/__support/math/sincosf_float_eval.h
libc/src/__support/math/sincosf_utils.h
libc/src/__support/math/sinhfcoshf_utils.h
libc/src/math/generic/acos.cpp
libc/src/math/generic/acosf.cpp
libc/src/math/generic/acosf16.cpp
libc/src/math/generic/acoshf.cpp
libc/src/math/generic/acoshf16.cpp
libc/src/math/generic/acospif16.cpp
libc/src/math/generic/asin.cpp
libc/src/math/generic/asinf.cpp
libc/src/math/generic/asinf16.cpp
libc/src/math/generic/asinhf.cpp
libc/src/math/generic/asinhf16.cpp
libc/src/math/generic/asinpif16.cpp
libc/src/math/generic/atan.cpp
libc/src/math/generic/atan2.cpp
libc/src/math/generic/atan2f.cpp
libc/src/math/generic/atan2f128.cpp
libc/src/math/generic/atan2l.cpp
libc/src/math/generic/atanf.cpp
libc/src/math/generic/atanf16.cpp
libc/src/math/generic/atanhf.cpp
libc/src/math/generic/atanhf16.cpp
libc/src/math/generic/atanpif16.cpp
libc/src/math/generic/cbrt.cpp
libc/src/math/generic/cbrtf.cpp
libc/src/math/generic/cos.cpp
libc/src/math/generic/cosf.cpp
libc/src/math/generic/cosf16.cpp
libc/src/math/generic/coshf.cpp
libc/src/math/generic/coshf16.cpp
libc/src/math/generic/cospif.cpp
libc/src/math/generic/cospif16.cpp
libc/src/math/generic/erff.cpp
libc/src/math/generic/exp.cpp
libc/src/math/generic/exp10.cpp
libc/src/math/generic/exp10f.cpp
libc/src/math/generic/exp10f16.cpp
libc/src/math/generic/exp10m1f.cpp
libc/src/math/generic/exp10m1f16.cpp
libc/src/math/generic/exp2.cpp
libc/src/math/generic/exp2f.cpp
libc/src/math/generic/exp2f16.cpp
libc/src/math/generic/exp2m1f.cpp
libc/src/math/generic/exp2m1f16.cpp
libc/src/math/generic/expf.cpp
libc/src/math/generic/expf16.cpp
libc/src/math/generic/expm1.cpp
libc/src/math/generic/expm1f.cpp
libc/src/math/generic/expm1f16.cpp
libc/src/math/generic/hypot.cpp
libc/src/math/generic/hypotf.cpp
libc/src/math/generic/hypotf16.cpp
libc/src/math/generic/log.cpp
libc/src/math/generic/log10.cpp
libc/src/math/generic/log10f.cpp
libc/src/math/generic/log10f16.cpp
libc/src/math/generic/log1p.cpp
libc/src/math/generic/log1pf.cpp
libc/src/math/generic/log2.cpp
libc/src/math/generic/log2f.cpp
libc/src/math/generic/log2f16.cpp
libc/src/math/generic/log_bf16.cpp
libc/src/math/generic/log_range_reduction.h
libc/src/math/generic/logb.cpp
libc/src/math/generic/logbbf16.cpp
libc/src/math/generic/logbf.cpp
libc/src/math/generic/logbf128.cpp
libc/src/math/generic/logbf16.cpp
libc/src/math/generic/logbl.cpp
libc/src/math/generic/logf.cpp
libc/src/math/generic/logf16.cpp
libc/src/math/generic/pow.cpp
libc/src/math/generic/powf.cpp
libc/src/math/generic/sin.cpp
libc/src/math/generic/sincos.cpp
libc/src/math/generic/sincosf.cpp
libc/src/math/generic/sinf.cpp
libc/src/math/generic/sinf16.cpp
libc/src/math/generic/sinhf.cpp
libc/src/math/generic/sinhf16.cpp
libc/src/math/generic/sinpif.cpp
libc/src/math/generic/sinpif16.cpp
libc/src/math/generic/tan.cpp
libc/src/math/generic/tanf.cpp
libc/src/math/generic/tanf16.cpp
libc/src/math/generic/tanhf.cpp
libc/src/math/generic/tanhf16.cpp
libc/src/math/generic/tanpif.cpp
libc/src/math/generic/tanpif16.cpp
```

## CORE-MATH credits and MIT grant

Retain the following original credit blocks with their common
permission text. Grouping by matching credit preserves the author
lines and distinguishes the dates of the comparison snapshots.
The blocks cover all 83 files checked, including the comparison
files for which no match is claimed.

```text
acosf.c, acoshf.c, asinf.c, asinhf.c, cbrtf.c, acosh.c
Copyright (c) 2023 Alexei Sibidanov.

acospif.c, asinpif.c, atanpif.c, cospif.c
Copyright (c) 2022 Alexei Sibidanov.

atanf.c, atan2pif.c, erff.c, exp2m1f.c, expm1f.c, hypotf.c, sinf.c, sinhf.c, sinpif.c, tanf.c, tanhf.c, tanpif.c
Copyright (c) 2022-2025 Alexei Sibidanov.

atan2f.c
Copyright (c) 2022-2026 Alexei Sibidanov <sibid@uvic.ca> and Paul Zimmermann.

atanhf.c, erfcf.c, expf.c, exp10f.c, exp2f.c, lgammaf.c, tgammaf.c, tanpi.c
Copyright (c) 2023-2025 Alexei Sibidanov.

compoundf.c, powf.c, asinpi.c
Copyright (c) 2022-2025 Alexei Sibidanov and Paul Zimmermann

cosf.c, coshf.c
Copyright (c) 2022-2023 Alexei Sibidanov.

exp10m1f.c
Copyright (c) 2022-2025 Alexei Sibidanov, Paul Zimmermann.

logf.c, sinh.c
Copyright (c) 2023-2026 Alexei Sibidanov and Paul Zimmermann.

log10f.c, log10p1f.c, asin.c, exp.c, hypot.c, rsqrt.c
Copyright (c) 2022-2026 Alexei Sibidanov <sibid@uvic.ca>.

log1pf.c, atan.c, cospi.c, exp10.c, exp2.c, log2.c, sinpi.c
Copyright (c) 2023-2026 Alexei Sibidanov <sibid@uvic.ca>.

log2f.c, log2p1f.c
Copyright (c) 2022-2026 Alexei Sibidanov <sibid@uvic.ca>

rsqrtf.c
Copyright (c) 2022-2026 Alexei Sibidanov and Paul Zimmermann

sincosf.c
Copyright (c) 2024-2025 Alexei Sibidanov

acos.c
Copyright (c) 2024-2025 Alexei Sibidanov.

acospi.c
Copyright (c) 2021-2023 Paul Zimmermann and Tom Hubrecht

asinh.c, atanh.c
Copyright (c) 2023-2025 Alexei Sibidanov <sibid@uvic.ca>.

atan2.c
Copyright (c) 2024-2026 Paul Zimmermann and Alexei Sibidanov
Copyright (c) 2026 eth100tx

atan2pi.c, erf.c
Copyright (c) 2023-2025 Paul Zimmermann

atanpi.c
Copyright (c) 2023-2025 Alexei Sibidanov and Paul Zimmermann

cbrt.c
Copyright (c) 2021-2022 Alexei Sibidanov.

cos.c
Copyright (c) 2026 Paul Zimmermann

cosh.c
Copyright (c) 2023-2025 Alexei Sibidanov <sibid@uvic.ca>

erfc.c
Copyright (c) 2022-2026 Alexei Sibidanov, Paul Zimmermann, Tom Hubrecht and
Claude-Pierre Jeannerod.

exp10m1.c, exp2m1.c
Copyright (c) 2022-2025 Paul Zimmermann, Tom Hubrecht and Claude-Pierre Jeannerod

expm1.c
Copyright (c) 2024 Alexei Sibidanov.

lgamma.c
Copyright (c) 2025 Alexei Sibidanov <sibid@uvic.ca>

log.c
Copyright (c) 2022-2026 INRIA and CERN.
Authors: Paul Zimmermann and Tom Hubrecht.

log10.c, log10p1.c, log2p1.c
Copyright (c) 2022-2025 INRIA and CERN.
Authors: Paul Zimmermann and Tom Hubrecht.

log1p.c
Copyright (c) 2024-2026 Alexei Sibidanov <sibid@uvic.ca>.

pow.c
Copyright (c) 2022-2025 CERN and Inria
Authors: Tom Hubrecht and Paul Zimmermann

sin.c
Copyright (c) 2026 Paul Zimmermann and Alexei Sibidanov

sincos.c
Copyright (c) 2026 Alexei Sibidanov <sibid@uvic.ca> and Paul Zimmermann

tan.c
Copyright (c) 2022-2025 Paul Zimmermann and Tom Hubrecht

tanh.c
Copyright (c) 2023-2026 Alexei Sibidanov, Cyprien Peignier, Paul Zimmermann

Alexei Sibidanov designed the original algorithm, while Cyprien Peignier and
Paul Zimmermann extended the fma formula for |x0| <= 0x1.d12ed0af1a27fp-27,
and improved the minimax polynomial for x0 <= |x| < 0.25.

tgamma.c
Copyright (c) 2024 Alexei Sibidanov <sibid@uvic.ca>.

This file is part of the CORE-MATH project
(https://core-math.gitlabpages.inria.fr/).

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## LLVM libc terms

All 148 comparison files carry Apache-2.0 WITH LLVM-exception.
The following [libc license file](https://github.com/llvm/llvm-project/blob/f7a21a837c57ef182bee364923e92308d36c2d0d/libc/LICENSE.TXT)
has SHA-256 `ebcd9bbf783a73d05c53ba4d586b8d5813dcdf3bbec50265860ccc885e606f47`.
The historical license section remains part of the unmodified file.
Use the applicable headers on the individual sources.

```text
==============================================================================
The LLVM Project is under the Apache License v2.0 with LLVM Exceptions:
==============================================================================

                                 Apache License
                           Version 2.0, January 2004
                        http://www.apache.org/licenses/

    TERMS AND CONDITIONS FOR USE, REPRODUCTION, AND DISTRIBUTION

    1. Definitions.

      "License" shall mean the terms and conditions for use, reproduction,
      and distribution as defined by Sections 1 through 9 of this document.

      "Licensor" shall mean the copyright owner or entity authorized by
      the copyright owner that is granting the License.

      "Legal Entity" shall mean the union of the acting entity and all
      other entities that control, are controlled by, or are under common
      control with that entity. For the purposes of this definition,
      "control" means (i) the power, direct or indirect, to cause the
      direction or management of such entity, whether by contract or
      otherwise, or (ii) ownership of fifty percent (50%) or more of the
      outstanding shares, or (iii) beneficial ownership of such entity.

      "You" (or "Your") shall mean an individual or Legal Entity
      exercising permissions granted by this License.

      "Source" form shall mean the preferred form for making modifications,
      including but not limited to software source code, documentation
      source, and configuration files.

      "Object" form shall mean any form resulting from mechanical
      transformation or translation of a Source form, including but
      not limited to compiled object code, generated documentation,
      and conversions to other media types.

      "Work" shall mean the work of authorship, whether in Source or
      Object form, made available under the License, as indicated by a
      copyright notice that is included in or attached to the work
      (an example is provided in the Appendix below).

      "Derivative Works" shall mean any work, whether in Source or Object
      form, that is based on (or derived from) the Work and for which the
      editorial revisions, annotations, elaborations, or other modifications
      represent, as a whole, an original work of authorship. For the purposes
      of this License, Derivative Works shall not include works that remain
      separable from, or merely link (or bind by name) to the interfaces of,
      the Work and Derivative Works thereof.

      "Contribution" shall mean any work of authorship, including
      the original version of the Work and any modifications or additions
      to that Work or Derivative Works thereof, that is intentionally
      submitted to Licensor for inclusion in the Work by the copyright owner
      or by an individual or Legal Entity authorized to submit on behalf of
      the copyright owner. For the purposes of this definition, "submitted"
      means any form of electronic, verbal, or written communication sent
      to the Licensor or its representatives, including but not limited to
      communication on electronic mailing lists, source code control systems,
      and issue tracking systems that are managed by, or on behalf of, the
      Licensor for the purpose of discussing and improving the Work, but
      excluding communication that is conspicuously marked or otherwise
      designated in writing by the copyright owner as "Not a Contribution."

      "Contributor" shall mean Licensor and any individual or Legal Entity
      on behalf of whom a Contribution has been received by Licensor and
      subsequently incorporated within the Work.

    2. Grant of Copyright License. Subject to the terms and conditions of
      this License, each Contributor hereby grants to You a perpetual,
      worldwide, non-exclusive, no-charge, royalty-free, irrevocable
      copyright license to reproduce, prepare Derivative Works of,
      publicly display, publicly perform, sublicense, and distribute the
      Work and such Derivative Works in Source or Object form.

    3. Grant of Patent License. Subject to the terms and conditions of
      this License, each Contributor hereby grants to You a perpetual,
      worldwide, non-exclusive, no-charge, royalty-free, irrevocable
      (except as stated in this section) patent license to make, have made,
      use, offer to sell, sell, import, and otherwise transfer the Work,
      where such license applies only to those patent claims licensable
      by such Contributor that are necessarily infringed by their
      Contribution(s) alone or by combination of their Contribution(s)
      with the Work to which such Contribution(s) was submitted. If You
      institute patent litigation against any entity (including a
      cross-claim or counterclaim in a lawsuit) alleging that the Work
      or a Contribution incorporated within the Work constitutes direct
      or contributory patent infringement, then any patent licenses
      granted to You under this License for that Work shall terminate
      as of the date such litigation is filed.

    4. Redistribution. You may reproduce and distribute copies of the
      Work or Derivative Works thereof in any medium, with or without
      modifications, and in Source or Object form, provided that You
      meet the following conditions:

      (a) You must give any other recipients of the Work or
          Derivative Works a copy of this License; and

      (b) You must cause any modified files to carry prominent notices
          stating that You changed the files; and

      (c) You must retain, in the Source form of any Derivative Works
          that You distribute, all copyright, patent, trademark, and
          attribution notices from the Source form of the Work,
          excluding those notices that do not pertain to any part of
          the Derivative Works; and

      (d) If the Work includes a "NOTICE" text file as part of its
          distribution, then any Derivative Works that You distribute must
          include a readable copy of the attribution notices contained
          within such NOTICE file, excluding those notices that do not
          pertain to any part of the Derivative Works, in at least one
          of the following places: within a NOTICE text file distributed
          as part of the Derivative Works; within the Source form or
          documentation, if provided along with the Derivative Works; or,
          within a display generated by the Derivative Works, if and
          wherever such third-party notices normally appear. The contents
          of the NOTICE file are for informational purposes only and
          do not modify the License. You may add Your own attribution
          notices within Derivative Works that You distribute, alongside
          or as an addendum to the NOTICE text from the Work, provided
          that such additional attribution notices cannot be construed
          as modifying the License.

      You may add Your own copyright statement to Your modifications and
      may provide additional or different license terms and conditions
      for use, reproduction, or distribution of Your modifications, or
      for any such Derivative Works as a whole, provided Your use,
      reproduction, and distribution of the Work otherwise complies with
      the conditions stated in this License.

    5. Submission of Contributions. Unless You explicitly state otherwise,
      any Contribution intentionally submitted for inclusion in the Work
      by You to the Licensor shall be under the terms and conditions of
      this License, without any additional terms or conditions.
      Notwithstanding the above, nothing herein shall supersede or modify
      the terms of any separate license agreement you may have executed
      with Licensor regarding such Contributions.

    6. Trademarks. This License does not grant permission to use the trade
      names, trademarks, service marks, or product names of the Licensor,
      except as required for reasonable and customary use in describing the
      origin of the Work and reproducing the content of the NOTICE file.

    7. Disclaimer of Warranty. Unless required by applicable law or
      agreed to in writing, Licensor provides the Work (and each
      Contributor provides its Contributions) on an "AS IS" BASIS,
      WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or
      implied, including, without limitation, any warranties or conditions
      of TITLE, NON-INFRINGEMENT, MERCHANTABILITY, or FITNESS FOR A
      PARTICULAR PURPOSE. You are solely responsible for determining the
      appropriateness of using or redistributing the Work and assume any
      risks associated with Your exercise of permissions under this License.

    8. Limitation of Liability. In no event and under no legal theory,
      whether in tort (including negligence), contract, or otherwise,
      unless required by applicable law (such as deliberate and grossly
      negligent acts) or agreed to in writing, shall any Contributor be
      liable to You for damages, including any direct, indirect, special,
      incidental, or consequential damages of any character arising as a
      result of this License or out of the use or inability to use the
      Work (including but not limited to damages for loss of goodwill,
      work stoppage, computer failure or malfunction, or any and all
      other commercial damages or losses), even if such Contributor
      has been advised of the possibility of such damages.

    9. Accepting Warranty or Additional Liability. While redistributing
      the Work or Derivative Works thereof, You may choose to offer,
      and charge a fee for, acceptance of support, warranty, indemnity,
      or other liability obligations and/or rights consistent with this
      License. However, in accepting such obligations, You may act only
      on Your own behalf and on Your sole responsibility, not on behalf
      of any other Contributor, and only if You agree to indemnify,
      defend, and hold each Contributor harmless for any liability
      incurred by, or claims asserted against, such Contributor by reason
      of your accepting any such warranty or additional liability.

    END OF TERMS AND CONDITIONS

    APPENDIX: How to apply the Apache License to your work.

      To apply the Apache License to your work, attach the following
      boilerplate notice, with the fields enclosed by brackets "[]"
      replaced with your own identifying information. (Don't include
      the brackets!)  The text should be enclosed in the appropriate
      comment syntax for the file format. We also recommend that a
      file or class name and description of purpose be included on the
      same "printed page" as the copyright notice for easier
      identification within third-party archives.

    Copyright [yyyy] [name of copyright owner]

    Licensed under the Apache License, Version 2.0 (the "License");
    you may not use this file except in compliance with the License.
    You may obtain a copy of the License at

       http://www.apache.org/licenses/LICENSE-2.0

    Unless required by applicable law or agreed to in writing, software
    distributed under the License is distributed on an "AS IS" BASIS,
    WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
    See the License for the specific language governing permissions and
    limitations under the License.


---- LLVM Exceptions to the Apache 2.0 License ----

As an exception, if, as a result of your compiling your source code, portions
of this Software are embedded into an Object form of such source code, you
may redistribute such embedded portions in such Object form without complying
with the conditions of Sections 4(a), 4(b) and 4(d) of the License.

In addition, if you combine or link compiled forms of this Software with
software that is licensed under the GPLv2 ("Combined Software") and if a
court of competent jurisdiction determines that the patent provision (Section
3), the indemnity provision (Section 9) or other Section of the License
conflicts with the conditions of the GPLv2, you may retroactively and
prospectively choose to deem waived or otherwise exclude such Section(s) of
the License, but only in their entirety and only with respect to the Combined
Software.

==============================================================================
Software from third parties included in the LLVM Project:
==============================================================================
The LLVM Project contains third party software which is under different license
terms. All such code will be identified clearly using at least one of two
mechanisms:
1) It will be in a separate directory tree with its own `LICENSE.txt` or
   `LICENSE` file at the top containing the specific license and restrictions
   which apply to that software, or
2) It will contain specific license and restriction terms at the top of every
   file.

==============================================================================
Legacy LLVM License (https://llvm.org/docs/DeveloperPolicy.html#legacy):
==============================================================================
University of Illinois/NCSA
Open Source License

Copyright (c) 2007-2019 University of Illinois at Urbana-Champaign.
All rights reserved.

Developed by:

    LLVM Team

    University of Illinois at Urbana-Champaign

    http://llvm.org

Permission is hereby granted, free of charge, to any person obtaining a copy of
this software and associated documentation files (the "Software"), to deal with
the Software without restriction, including without limitation the rights to
use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies
of the Software, and to permit persons to whom the Software is furnished to do
so, subject to the following conditions:

    * Redistributions of source code must retain the above copyright notice,
      this list of conditions and the following disclaimers.

    * Redistributions in binary form must reproduce the above copyright notice,
      this list of conditions and the following disclaimers in the
      documentation and/or other materials provided with the distribution.

    * Neither the names of the LLVM Team, University of Illinois at
      Urbana-Champaign, nor the names of its contributors may be used to
      endorse or promote products derived from this Software without specific
      prior written permission.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS
FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT.  IN NO EVENT SHALL THE
CONTRIBUTORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS WITH THE
SOFTWARE.
```
