# Modified Cargo sources in the Immich Folder Watch development kit

On 2026-12-19 Immich Folder Watch changed the following upstream sources.
Cargo.lock identifies each original crates.io download. The kit supplies
modified archives under the same filenames for offline reconstruction of
directory sources. See tools/rust-qa/kit-sources.json for both sets of
SHA-256 values and the affected paths. Do not install these archives in a
public Cargo registry cache.

* libc 0.2.191 omits the QNX Neutrino modules and replaces the Linux ioctl
  layout and request builders with a separate implementation restricted
  to little-endian 64-bit GNU/Linux on x86_64 and AArch64.
* libm 0.2.16 omits five comment lines quoting an Intel manual in the x86
  feature detector. The detector code is unchanged.
* quick-xml 0.41.0 omits the HTML entity resolver and rejects the
  escape-html feature at compile time. XML entity handling remains available.

* memchr 2.8.3 omits the adapted AI policy.
* zerocopy 0.8.63 replaces a discussion quotation in the UI test
  with comment padding. All test and snapshot positions are retained.
* x11rb 0.13.2 omits the tutorial and record examples and their
  manifest entries. The record extension remains available.
* xkeysym 0.2.1 replaces Keysym::from_char with a separately authored
  mapping. The table, forward lookup and tests retain their notices.
* egui-wgpu 0.37.0 uses a new WGSL port of the MIT-licensed noise
  function in Alan Wolfe's IGNLDS. See samples-8.md.
* read-fonts 0.41.0 replaces embedded test samples with synthetic inputs,
  external fixture lookups and length-checked fingerprints. It paraphrases
  selected specification quotations in comments.
* pxfm 0.1.30 replaces seven rounding functions with Rust operations
  and explicit NaN handling. See pxfm-credits.txt for the retained
  mathematical adaptations and their licenses.
* vello_common 0.2.0 replaces parts of the SIMD curve subdivision and
  parameter mapping, rewords specification comments and records the
  retained adaptations in vello-credits.txt.

The original licenses and credits apply to the retained upstream material.
The project additions are covered by the project's AGPL-3.0-only terms
(see LICENSE in the source kit). The archive list is shared across targets.
For the crates actually used, see the target-specific manifest.
