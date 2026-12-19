# Numerical reference files for pxfm 0.1.30

These are comparison inputs for the [offline verifier](pxfm-review.md#offline-replay).
Keep each group in its own directory named by the first column. Copy
the files listed below from the corresponding linked root, preserving
relative paths and original bytes. Use raw files with no checkout
line-ending conversion. Paths in each block are whitespace-separated.
The same list applies to both CORE-MATH snapshots. Keep the references
outside the product source kits.

| Directory | Source root | Files |
| --- | --- | ---: |
| `2025-09-30` | [b77e02787894a8bbbbb096031805f5ac3f0a6da7](https://gitlab.inria.fr/core-math/core-math/-/tree/b77e02787894a8bbbbb096031805f5ac3f0a6da7) | 90 |
| `2026-07-02` | [72edf106fe45c6a99818a0507c1a65507430f116](https://gitlab.inria.fr/core-math/core-math/-/tree/72edf106fe45c6a99818a0507c1a65507430f116) | 90 |
| `erydanos` | [004790af2f8774e5b46e6c72aaad42c646823fcc](https://github.com/awxkee/erydanos/tree/004790af2f8774e5b46e6c72aaad42c646823fcc) | 5 |
| `glibc` | [a8ad2e9e431bac3ea207be07c64cddb72c290cde/sysdeps/ieee754](https://github.com/bminor/glibc/tree/a8ad2e9e431bac3ea207be07c64cddb72c290cde/sysdeps/ieee754) | 196 |
| `incbeta` | [ecf343a5574568f437f042ab4c323d003f28c8d5](https://github.com/codeplea/incbeta/tree/ecf343a5574568f437f042ab4c323d003f28c8d5) | 1 |
| `libm` | [dfd2203a4d6110820ad7bb65cafe1bf331a03a3d/libm](https://github.com/rust-lang/compiler-builtins/tree/dfd2203a4d6110820ad7bb65cafe1bf331a03a3d/libm) | 4 |
| `llvm` | [f7a21a837c57ef182bee364923e92308d36c2d0d](https://github.com/llvm/llvm-project/tree/f7a21a837c57ef182bee364923e92308d36c2d0d) | 257 |
| `openlibm` | [319b5f241ce2c634e851908a1ab633e853091874](https://github.com/JuliaMath/openlibm/tree/319b5f241ce2c634e851908a1ab633e853091874) | 1 |
| `sleef` | [3993f713f29f5759ca237cf952e440664376cd0c](https://github.com/shibatch/sleef/tree/3993f713f29f5759ca237cf952e440664376cd0c) | 2 |

The [verifier](../../tools/rust-qa/prototype/offline/pxfm_review.py)
binds the count and aggregate SHA-256 for each group. Its input is
a JSON object mapping slash-separated relative paths to lowercase
hexadecimal SHA-256 digests, sorted by key and encoded as UTF-8
without whitespace or a final newline. Additional files change the
digest. Comparison against a file does not establish that it was
copied or that its terms govern the crate.

## Both CORE-MATH snapshots

```text
src/binary32/acos/acosf.c src/binary32/acosh/acoshf.c src/binary32/acospi/acospif.c
src/binary32/asin/asinf.c src/binary32/asinh/asinhf.c src/binary32/asinpi/asinpif.c
src/binary32/atan/atanf.c src/binary32/atan2/atan2f.c src/binary32/atan2pi/atan2pif.c
src/binary32/atanh/atanhf.c src/binary32/atanpi/atanpif.c src/binary32/cbrt/cbrtf.c
src/binary32/compound/compoundf.c src/binary32/cos/cosf.c src/binary32/cosh/coshf.c
src/binary32/cospi/cospif.c src/binary32/erf/erff.c src/binary32/erfc/erfcf.c
src/binary32/exp/expf.c src/binary32/exp10/exp10f.c src/binary32/exp10m1/exp10m1f.c
src/binary32/exp2/exp2f.c src/binary32/exp2m1/exp2m1f.c src/binary32/expm1/expm1f.c
src/binary32/hypot/hypotf.c src/binary32/lgamma/lgammaf.c src/binary32/log/logf.c
src/binary32/log10/log10f.c src/binary32/log10p1/log10p1f.c src/binary32/log1p/log1pf.c
src/binary32/log2/log2f.c src/binary32/log2p1/log2p1f.c src/binary32/pow/powf.c
src/binary32/rsqrt/rsqrtf.c src/binary32/sin/sinf.c src/binary32/sincos/sincosf.c
src/binary32/sinh/sinhf.c src/binary32/sinpi/sinpif.c src/binary32/tan/tanf.c
src/binary32/tanh/tanhf.c src/binary32/tanpi/tanpif.c src/binary32/tgamma/tgammaf.c
src/binary64/acos/acos.c src/binary64/acosh/acosh.c src/binary64/acospi/acospi.c
src/binary64/asin/asin.c src/binary64/asinh/asinh.c src/binary64/asinpi/asinpi.c
src/binary64/atan/atan.c src/binary64/atan2/atan2.c src/binary64/atan2/tint.h
src/binary64/atan2pi/atan2pi.c src/binary64/atan2pi/tint.h src/binary64/atanh/atanh.c
src/binary64/atanpi/atanpi.c src/binary64/cbrt/cbrt.c src/binary64/cos/cos.c
src/binary64/cosh/cosh.c src/binary64/cospi/cospi.c src/binary64/erf/erf.c
src/binary64/erfc/erfc.c src/binary64/exp/exp.c src/binary64/exp10/exp10.c
src/binary64/exp10m1/exp10m1.c src/binary64/exp2/exp2.c src/binary64/exp2m1/exp2m1.c
src/binary64/expm1/expm1.c src/binary64/hypot/hypot.c src/binary64/lgamma/lgamma.c
src/binary64/log/dint.h src/binary64/log/log.c src/binary64/log10/dint.h
src/binary64/log10/log10.c src/binary64/log10p1/dint.h src/binary64/log10p1/log10p1.c
src/binary64/log1p/log1p.c src/binary64/log2/log2.c src/binary64/log2p1/dint_log2p1.h
src/binary64/log2p1/log2p1.c src/binary64/pow/pow.c src/binary64/pow/pow.h
src/binary64/rsqrt/rsqrt.c src/binary64/sin/sin.c src/binary64/sincos/sincos.c
src/binary64/sinh/sinh.c src/binary64/sinpi/sinpi.c src/binary64/tan/tan.c
src/binary64/tanh/tanh.c src/binary64/tanpi/tanpi.c src/binary64/tgamma/tgamma.c
```

## erydanos

```text
LICENSE-BSD.md src/exp.rs src/expf.rs src/generalf.rs src/sqrtf.rs
```

## glibc

```text
dbl-64/e_acos.c dbl-64/e_acosh.c dbl-64/e_asin.c dbl-64/e_atan2.c dbl-64/e_atanh.c
dbl-64/e_cosh.c dbl-64/e_exp.c dbl-64/e_exp10.c dbl-64/e_exp2.c dbl-64/e_exp_data.c
dbl-64/e_fmod.c dbl-64/e_gamma_r.c dbl-64/e_hypot.c dbl-64/e_ilogb.c dbl-64/e_j0.c
dbl-64/e_j1.c dbl-64/e_jn.c dbl-64/e_lgamma_r.c dbl-64/e_log.c dbl-64/e_log10.c
dbl-64/e_log2.c dbl-64/e_log2_data.c dbl-64/e_log_data.c dbl-64/e_pow.c
dbl-64/e_pow_log_data.c dbl-64/e_remainder.c dbl-64/e_sinh.c dbl-64/e_sqrt.c
dbl-64/k_rem_pio2.c dbl-64/k_tan.c dbl-64/s_asinh.c dbl-64/s_atan.c dbl-64/s_cbrt.c
dbl-64/s_ceil.c dbl-64/s_copysign.c dbl-64/s_cos.c dbl-64/s_erf.c dbl-64/s_erfc.c
dbl-64/s_expm1.c dbl-64/s_f32xaddf64.c dbl-64/s_f32xdivf64.c dbl-64/s_f32xfmaf64.c
dbl-64/s_f32xmulf64.c dbl-64/s_f32xsqrtf64.c dbl-64/s_f32xsubf64.c dbl-64/s_fabs.c
dbl-64/s_fadd.c dbl-64/s_fdiv.c dbl-64/s_ffma.c dbl-64/s_finite.c dbl-64/s_floor.c
dbl-64/s_fma.c dbl-64/s_fmaf.c dbl-64/s_fmul.c dbl-64/s_fpclassify.c dbl-64/s_frexp.c
dbl-64/s_fromfp.c dbl-64/s_fromfp_main.c dbl-64/s_fromfpx.c dbl-64/s_fsqrt.c dbl-64/s_fsub.c
dbl-64/s_getpayload.c dbl-64/s_isinf.c dbl-64/s_isnan.c dbl-64/s_issignaling.c
dbl-64/s_llrint.c dbl-64/s_llround.c dbl-64/s_log1p.c dbl-64/s_logb.c dbl-64/s_lrint.c
dbl-64/s_lround.c dbl-64/s_modf.c dbl-64/s_nearbyint.c dbl-64/s_nexttoward.c dbl-64/s_nextup.c
dbl-64/s_remquo.c dbl-64/s_rint.c dbl-64/s_round.c dbl-64/s_roundeven.c dbl-64/s_scalbln.c
dbl-64/s_scalbn.c dbl-64/s_setpayload.c dbl-64/s_setpayload_main.c dbl-64/s_setpayloadsig.c
dbl-64/s_signbit.c dbl-64/s_sin.c dbl-64/s_sincos.c dbl-64/s_tan.c dbl-64/s_tanh.c
dbl-64/s_totalorder.c dbl-64/s_totalordermag.c dbl-64/s_trunc.c dbl-64/s_ufromfp.c
dbl-64/s_ufromfpx.c flt-32/e_acosf.c flt-32/e_acoshf.c flt-32/e_asinf.c flt-32/e_atan2f.c
flt-32/e_atanhf.c flt-32/e_coshf.c flt-32/e_exp10f.c flt-32/e_exp2f.c flt-32/e_exp2f_data.c
flt-32/e_expf.c flt-32/e_fmodf.c flt-32/e_gammaf_r.c flt-32/e_hypotf.c flt-32/e_ilogbf.c
flt-32/e_j0f.c flt-32/e_j1f.c flt-32/e_jnf.c flt-32/e_lgammaf_r.c flt-32/e_log10f.c
flt-32/e_log2f.c flt-32/e_log2f_data.c flt-32/e_logf.c flt-32/e_logf_data.c flt-32/e_powf.c
flt-32/e_powf_log2_data.c flt-32/e_remainderf.c flt-32/e_sincoshf_data.c
flt-32/e_sincoshf_data.h flt-32/e_sinhf.c flt-32/e_sqrtf.c flt-32/k_tanf.c flt-32/s_acospif.c
flt-32/s_asincosf_data.c flt-32/s_asincosf_data.h flt-32/s_asincoshf_data.c
flt-32/s_asincoshf_data.h flt-32/s_asincospif_data.c flt-32/s_asincospif_data.h
flt-32/s_asinhf.c flt-32/s_asinpif.c flt-32/s_atan2pif.c flt-32/s_atanf.c flt-32/s_atanpif.c
flt-32/s_cbrtf.c flt-32/s_ceilf.c flt-32/s_copysignf.c flt-32/s_cosf.c flt-32/s_cospif.c
flt-32/s_erfcf.c flt-32/s_erff.c flt-32/s_exp10m1f.c flt-32/s_exp2m1f.c flt-32/s_expm1f.c
flt-32/s_fabsf.c flt-32/s_finitef.c flt-32/s_floorf.c flt-32/s_fpclassifyf.c flt-32/s_frexpf.c
flt-32/s_fromfpf.c flt-32/s_fromfpf_main.c flt-32/s_fromfpxf.c flt-32/s_getpayloadf.c
flt-32/s_isinff.c flt-32/s_isnanf.c flt-32/s_issignalingf.c flt-32/s_llrintf.c
flt-32/s_llroundf.c flt-32/s_log10p1f.c flt-32/s_log1pf.c flt-32/s_log2p1f.c flt-32/s_logbf.c
flt-32/s_lrintf.c flt-32/s_lroundf.c flt-32/s_modff.c flt-32/s_nearbyintf.c
flt-32/s_nextafterf.c flt-32/s_nextupf.c flt-32/s_remquof.c flt-32/s_rintf.c
flt-32/s_roundevenf.c flt-32/s_roundf.c flt-32/s_scalblnf.c flt-32/s_scalbnf.c
flt-32/s_setpayloadf.c flt-32/s_setpayloadf_main.c flt-32/s_setpayloadsigf.c
flt-32/s_signbitf.c flt-32/s_sincosf.c flt-32/s_sincosf.h flt-32/s_sincosf_data.c
flt-32/s_sincospif_data.c flt-32/s_sincospif_data.h flt-32/s_sinf.c flt-32/s_sinpif.c
flt-32/s_tanf.c flt-32/s_tanhf.c flt-32/s_tanpif.c flt-32/s_totalorderf.c
flt-32/s_totalordermagf.c flt-32/s_truncf.c flt-32/s_ufromfpf.c flt-32/s_ufromfpxf.c
```

## incbeta

```text
incbeta.c
```

## libm

```text
LICENSE.txt src/math/exp2f.rs src/math/generic/scalbn.rs src/math/lgamma_r.rs
```

## llvm

```text
libc/LICENSE.TXT libc/src/__support/FPUtil/BasicOperations.h
libc/src/__support/FPUtil/DivisionAndRemainderOperations.h
libc/src/__support/FPUtil/FEnvImpl.h libc/src/__support/FPUtil/FMA.h
libc/src/__support/FPUtil/FPBits.h libc/src/__support/FPUtil/Hypot.h
libc/src/__support/FPUtil/ManipulationFunctions.h
libc/src/__support/FPUtil/NearestIntegerOperations.h libc/src/__support/FPUtil/NormalFloat.h
libc/src/__support/FPUtil/PolyEval.h libc/src/__support/FPUtil/bfloat16.h
libc/src/__support/FPUtil/cast.h libc/src/__support/FPUtil/comparison_operations.h
libc/src/__support/FPUtil/double_double.h libc/src/__support/FPUtil/dyadic_float.h
libc/src/__support/FPUtil/except_value_utils.h libc/src/__support/FPUtil/fpbits_str.h
libc/src/__support/FPUtil/multiply_add.h libc/src/__support/FPUtil/nearest_integer.h
libc/src/__support/FPUtil/rounding_mode.h libc/src/__support/FPUtil/sqrt.h
libc/src/__support/FPUtil/triple_double.h libc/src/__support/math/acos.h
libc/src/__support/math/acosf.h libc/src/__support/math/acosf16.h
libc/src/__support/math/acosh_float_constants.h libc/src/__support/math/acoshf.h
libc/src/__support/math/acoshf16.h libc/src/__support/math/acoshf_utils.h
libc/src/__support/math/acospif16.h libc/src/__support/math/asin.h
libc/src/__support/math/asin_utils.h libc/src/__support/math/asinf.h
libc/src/__support/math/asinf16.h libc/src/__support/math/asinhf.h
libc/src/__support/math/asinhf16.h libc/src/__support/math/atan.h
libc/src/__support/math/atan2.h libc/src/__support/math/atan2f.h
libc/src/__support/math/atan2f128.h libc/src/__support/math/atan2f_float.h
libc/src/__support/math/atan_utils.h libc/src/__support/math/atanf.h
libc/src/__support/math/atanf16.h libc/src/__support/math/atanhf.h
libc/src/__support/math/atanhf16.h libc/src/__support/math/cbrt.h
libc/src/__support/math/cbrtf.h libc/src/__support/math/common_constants.h
libc/src/__support/math/cos.h libc/src/__support/math/cosf.h libc/src/__support/math/cosf16.h
libc/src/__support/math/coshf.h libc/src/__support/math/coshf16.h
libc/src/__support/math/cospif.h libc/src/__support/math/cospif16.h
libc/src/__support/math/dsqrtl.h libc/src/__support/math/erff.h libc/src/__support/math/exp.h
libc/src/__support/math/exp10.h libc/src/__support/math/exp10_float16_constants.h
libc/src/__support/math/exp10f.h libc/src/__support/math/exp10f16.h
libc/src/__support/math/exp10f16_utils.h libc/src/__support/math/exp10f_utils.h
libc/src/__support/math/exp10m1f.h libc/src/__support/math/exp10m1f16.h
libc/src/__support/math/exp2.h libc/src/__support/math/exp2f.h
libc/src/__support/math/exp2f16.h libc/src/__support/math/exp2m1f.h
libc/src/__support/math/exp_constants.h libc/src/__support/math/exp_float_constants.h
libc/src/__support/math/exp_utils.h libc/src/__support/math/expf.h
libc/src/__support/math/expf16.h libc/src/__support/math/expf16_utils.h
libc/src/__support/math/expxf16_utils.h libc/src/__support/math/frexpf.h
libc/src/__support/math/frexpf128.h libc/src/__support/math/frexpf16.h
libc/src/__support/math/inv_trigf_utils.h libc/src/__support/math/ldexpf.h
libc/src/__support/math/ldexpf128.h libc/src/__support/math/ldexpf16.h
libc/src/__support/math/range_reduction.h
libc/src/__support/math/range_reduction_double_common.h
libc/src/__support/math/range_reduction_double_fma.h
libc/src/__support/math/range_reduction_double_nofma.h
libc/src/__support/math/range_reduction_fma.h libc/src/__support/math/rsqrtf.h
libc/src/__support/math/rsqrtf16.h libc/src/__support/math/sincos_eval.h
libc/src/__support/math/sincosf16_utils.h libc/src/__support/math/sincosf_float_eval.h
libc/src/__support/math/sincosf_utils.h libc/src/__support/math/sinhfcoshf_utils.h
libc/src/math/generic/acos.cpp libc/src/math/generic/acosf.cpp
libc/src/math/generic/acosf16.cpp libc/src/math/generic/acoshf.cpp
libc/src/math/generic/acoshf16.cpp libc/src/math/generic/acospif16.cpp
libc/src/math/generic/asin.cpp libc/src/math/generic/asinf.cpp
libc/src/math/generic/asinf16.cpp libc/src/math/generic/asinhf.cpp
libc/src/math/generic/asinhf16.cpp libc/src/math/generic/asinpif16.cpp
libc/src/math/generic/atan.cpp libc/src/math/generic/atan2.cpp
libc/src/math/generic/atan2f.cpp libc/src/math/generic/atan2f128.cpp
libc/src/math/generic/atan2l.cpp libc/src/math/generic/atanf.cpp
libc/src/math/generic/atanf16.cpp libc/src/math/generic/atanhf.cpp
libc/src/math/generic/atanhf16.cpp libc/src/math/generic/atanpif16.cpp
libc/src/math/generic/cbrt.cpp libc/src/math/generic/cbrtf.cpp libc/src/math/generic/ceil.cpp
libc/src/math/generic/ceilf.cpp libc/src/math/generic/ceilf128.cpp
libc/src/math/generic/ceill.cpp libc/src/math/generic/copysign.cpp
libc/src/math/generic/copysignf.cpp libc/src/math/generic/copysignf128.cpp
libc/src/math/generic/copysignl.cpp libc/src/math/generic/cos.cpp
libc/src/math/generic/cosf.cpp libc/src/math/generic/cosf16.cpp
libc/src/math/generic/coshf.cpp libc/src/math/generic/coshf16.cpp
libc/src/math/generic/cospif.cpp libc/src/math/generic/cospif16.cpp
libc/src/math/generic/erff.cpp libc/src/math/generic/exp.cpp libc/src/math/generic/exp10.cpp
libc/src/math/generic/exp10f.cpp libc/src/math/generic/exp10f16.cpp
libc/src/math/generic/exp10m1f.cpp libc/src/math/generic/exp10m1f16.cpp
libc/src/math/generic/exp2.cpp libc/src/math/generic/exp2f.cpp
libc/src/math/generic/exp2f16.cpp libc/src/math/generic/exp2m1f.cpp
libc/src/math/generic/exp2m1f16.cpp libc/src/math/generic/expf.cpp
libc/src/math/generic/expf16.cpp libc/src/math/generic/expm1.cpp
libc/src/math/generic/expm1f.cpp libc/src/math/generic/expm1f16.cpp
libc/src/math/generic/floor.cpp libc/src/math/generic/floorf.cpp
libc/src/math/generic/floorf128.cpp libc/src/math/generic/floorl.cpp
libc/src/math/generic/fma.cpp libc/src/math/generic/fmaf.cpp libc/src/math/generic/fmax.cpp
libc/src/math/generic/fmaxf.cpp libc/src/math/generic/fmaxf128.cpp
libc/src/math/generic/fmaximum.cpp libc/src/math/generic/fmaximum_mag.cpp
libc/src/math/generic/fmaximum_mag_num.cpp libc/src/math/generic/fmaximum_mag_numf.cpp
libc/src/math/generic/fmaximum_mag_numf128.cpp libc/src/math/generic/fmaximum_mag_numl.cpp
libc/src/math/generic/fmaximum_magf.cpp libc/src/math/generic/fmaximum_magf128.cpp
libc/src/math/generic/fmaximum_magl.cpp libc/src/math/generic/fmaximum_num.cpp
libc/src/math/generic/fmaximum_numf.cpp libc/src/math/generic/fmaximum_numf128.cpp
libc/src/math/generic/fmaximum_numl.cpp libc/src/math/generic/fmaximumf.cpp
libc/src/math/generic/fmaximumf128.cpp libc/src/math/generic/fmaximuml.cpp
libc/src/math/generic/fmaxl.cpp libc/src/math/generic/frexp.cpp
libc/src/math/generic/frexpf.cpp libc/src/math/generic/frexpf128.cpp
libc/src/math/generic/frexpl.cpp libc/src/math/generic/hypot.cpp
libc/src/math/generic/hypotf.cpp libc/src/math/generic/hypotf16.cpp
libc/src/math/generic/ldexp.cpp libc/src/math/generic/ldexpf.cpp
libc/src/math/generic/ldexpf128.cpp libc/src/math/generic/ldexpl.cpp
libc/src/math/generic/log.cpp libc/src/math/generic/log10.cpp libc/src/math/generic/log10f.cpp
libc/src/math/generic/log10f16.cpp libc/src/math/generic/log1p.cpp
libc/src/math/generic/log1pf.cpp libc/src/math/generic/log2.cpp
libc/src/math/generic/log2f.cpp libc/src/math/generic/log2f16.cpp
libc/src/math/generic/log_bf16.cpp libc/src/math/generic/log_range_reduction.h
libc/src/math/generic/logb.cpp libc/src/math/generic/logbbf16.cpp
libc/src/math/generic/logbf.cpp libc/src/math/generic/logbf128.cpp
libc/src/math/generic/logbf16.cpp libc/src/math/generic/logbl.cpp
libc/src/math/generic/logf.cpp libc/src/math/generic/logf16.cpp libc/src/math/generic/modf.cpp
libc/src/math/generic/modff.cpp libc/src/math/generic/modff128.cpp
libc/src/math/generic/modfl.cpp libc/src/math/generic/pow.cpp libc/src/math/generic/powf.cpp
libc/src/math/generic/remainder.cpp libc/src/math/generic/remainderf.cpp
libc/src/math/generic/remainderf128.cpp libc/src/math/generic/remainderl.cpp
libc/src/math/generic/rint.cpp libc/src/math/generic/rintf.cpp
libc/src/math/generic/rintf128.cpp libc/src/math/generic/rintl.cpp
libc/src/math/generic/round.cpp libc/src/math/generic/roundeven.cpp
libc/src/math/generic/roundevenf.cpp libc/src/math/generic/roundevenf128.cpp
libc/src/math/generic/roundevenl.cpp libc/src/math/generic/roundf.cpp
libc/src/math/generic/roundf128.cpp libc/src/math/generic/roundl.cpp
libc/src/math/generic/rsqrtf.cpp libc/src/math/generic/sin.cpp
libc/src/math/generic/sincos.cpp libc/src/math/generic/sincosf.cpp
libc/src/math/generic/sinf.cpp libc/src/math/generic/sinf16.cpp
libc/src/math/generic/sinhf.cpp libc/src/math/generic/sinhf16.cpp
libc/src/math/generic/sinpif.cpp libc/src/math/generic/sinpif16.cpp
libc/src/math/generic/sqrt.cpp libc/src/math/generic/sqrtf.cpp
libc/src/math/generic/sqrtf128.cpp libc/src/math/generic/sqrtl.cpp
libc/src/math/generic/tan.cpp libc/src/math/generic/tanf.cpp libc/src/math/generic/tanf16.cpp
libc/src/math/generic/tanhf.cpp libc/src/math/generic/tanhf16.cpp
libc/src/math/generic/tanpif.cpp libc/src/math/generic/tanpif16.cpp
libc/src/math/generic/trunc.cpp libc/src/math/generic/truncf.cpp
libc/src/math/generic/truncf128.cpp libc/src/math/generic/truncl.cpp
```

## openlibm

```text
src/e_lgamma_r.c
```

## sleef

```text
LICENSE.txt src/libm/sleefsimdsp.c
```
