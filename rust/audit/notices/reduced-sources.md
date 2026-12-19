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

The original licenses and credits apply to the retained upstream material.
The project additions are covered by the project's AGPL-3.0-only terms
(see LICENSE in the source kit). The archive list is shared across targets.
For the crates actually used, see the target-specific manifest.
