# libc 0.2.191 source credits

Retain the Rust Project Developers' MIT text from the libc archive
and the bytemuck and Rust notices in [native-followup.md](native-followup.md#libc-and-bytemuck).

The Linux ioctl number builders in `src/unix/linux_like/mod.rs` are
adapted from [Linux rust/kernel/ioctl.rs](https://github.com/torvalds/linux/blob/8a696a29c6905594e4abf78eaafcb62165ac61f1/rust/kernel/ioctl.rs).
[Asahi Lina](https://github.com/torvalds/linux/commit/ea76e08f4d901a450619831a255e9e0a4c0ed162)
authored the original helpers. Miguel Ojeda committed the change.
[Folkert de Vries](https://github.com/rust-lang/libc/commit/a2ec6424d0d6781902b34142e7d89cea8cec202e)
adapted the functions for libc. The kernel file is marked GPL-2.0.
The [upstream discussion](https://github.com/rust-lang/libc/issues/5682)
addresses libc's specific use. The original kernel source retains its
own terms.

The [QNX max_align_t binding](https://github.com/rust-lang/libc/pull/4927)
references the SDK's C layout and substitutes a Rust type for long double.
