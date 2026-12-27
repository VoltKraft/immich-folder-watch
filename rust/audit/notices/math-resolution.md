# Additional ring 0.17.14 credits

Use these credits together with the original package notices, the
[Fiat authors](ring-0.17.14-fiat-AUTHORS), generator bylines and the
[AArch64cryptolib terms](native-followup.md#arm-input-to-ring).
Preserve the covering Apache 2.0, ISC, MIT and BSD terms on the
files that incorporate or adapt these inputs.

## LicenseRef-ring-public-domain

This identifier records public-domain declarations on the particular
software listed here. It does not extend to the accompanying papers,
other implementations or later changes covered by other licenses.

- SUPERCOP neon2. Daniel J. Bernstein and Peter Schwabe. The authors
  identify the [neon2 implementations](https://cryptojedi.org/crypto/#neoncrypto)
  and state on [page 2](https://cryptojedi.org/papers/neoncrypto-20120320.pdf#page=2)
  that they are placing the software into the public domain.
  See the Google Inc. notices in `crypto/poly1305/poly1305_arm.c`
  and the source credit in `crypto/poly1305/poly1305_arm_asm.S`.
  The BoringSSL Authors' 2015 header in
  `crypto/curve25519/asm/x25519-asm-arm.S` credits SUPERCOP 20141124.
- SUPERCOP ref10. Daniel J. Bernstein, Niels Duif, Tanja Lange,
  Peter Schwabe and Bo-Yin Yang. The authors state on
  [page 2](https://cryptojedi.org/papers/ed25519-20110926.pdf#page=2)
  that they placed the software into the public domain.
  The BoringSSL Authors' 2020 header in `crypto/curve25519/curve25519.c`
  credits SUPERCOP 20141124.
- eSTREAM reference. The adaptation in
  `src/aead/chacha/fallback.rs` credits D. Bernstein and BoringSSL.
  Retain the [reference header](https://github.com/floodyberry/supercop/blob/3b8d1d3985c8b1549b86c48cfdefd75248bba933/crypto_stream/chacha20/e/ref/e/chacha.c#L1-L5).

```text
chacha-ref.c version 20080118
D. J. Bernstein
Public domain.
```

- The four vpaes scripts under `crypto/fipsmodule/aes/asm` credit
  [Mike Hamburg's implementation](https://crypto.stanford.edu/vpaes/).

```text
By Mike Hamburg (Stanford University), 2009
Public domain.
```
