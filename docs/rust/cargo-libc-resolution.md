# Source selection for libc 0.2.191

The [earlier comparison](cargo-native-followup.md#libc-02191) identified
kernel reuse. An [upstream review](https://github.com/rust-lang/libc/issues/5682)
addresses that precise adaptation. Use the MIT option for this version
of libc as distributed by its authors, with the limits below.

| Cargo key | Combined source decision | Primary grant | Original archive SHA-256 |
| --- | --- | --- | --- |
| `libc v0.2.191` | MIT | `LICENSE-MIT` | `65cd87c9a6d60536580b316ad985726104730a5151c99845f2490428ef91240a` |

The [README](https://github.com/rust-lang/libc/blob/ccc2ff4aaab962f7fde7b8edda7379c045b1ca12/README.md#license)
offers MIT or Apache-2.0 and states the contribution terms. The packaged
MIT text has SHA-256
`123a331b5dbf04c30097fa43b8f858bc85df671fe776de498d01f3d6b7c1f69e`.
Preserve the [provenance](../../rust/audit/notices/libc-resolution.md)
and [other MIT notices](../../rust/audit/notices/native-followup.md#libc-and-bytemuck).
This is a technical selection for the crate. Keep redistribution of the
unchanged source kit pending the scope checks below. Keep the original
SPDX conclusions.

## Linux ioctl helpers

1. The [introducing kernel commit](https://github.com/torvalds/linux/commit/ea76e08f4d901a450619831a255e9e0a4c0ed162)
   credits Asahi Lina as author and Miguel Ojeda as committer.
   Its Rust file has SHA-256
   `577431451333e0affa06bc1fef78f48123c27d6b8a910b493be5f17ddbce9d86`.
   Changing only the header hyperlink prefix from `../../../../` to
   `srctree/` reproduces the [cited kernel file](https://github.com/torvalds/linux/blob/8a696a29c6905594e4abf78eaafcb62165ac61f1/rust/kernel/ioctl.rs).
   The helpers and their comments are identical in both kernel revisions.
2. [Folkert de Vries proposed the Rust source](https://github.com/rust-lang/libc/pull/3559#discussion_r1468883646)
   and [introduced the adaptation](https://github.com/rust-lang/libc/commit/a2ec6424d0d6781902b34142e7d89cea8cec202e).
   Reuse includes the five comments and the checks. The C header's
   syscall exception does not appear on the Rust source.
3. [Issue 5682](https://github.com/rust-lang/libc/issues/5682) explicitly
   asks about the documentation, assertions and source redistribution.
   On 2026-10-30 [Trevor Gross](https://github.com/rust-lang/libc/issues/5682#issuecomment-6536082247)
   asked both kernel contributors about libc's use of the derived
   functions without the exception. [Lina](https://github.com/rust-lang/libc/issues/5682#issuecomment-6536182259)
   expressed no objection. On 2026-11-01
   [Ojeda](https://github.com/rust-lang/libc/issues/5682#issuecomment-6560022800)
   identified Lina's contribution as the only substantive one and
   confirmed that libc's use was fine on that basis. The GitHub account
   IDs on both replies matched the author and committer fields of the
   original commit. No new request was sent.
4. The three versions examined in that discussion and our pinned
   archive contain the same 1,412 bytes from the attribution through
   the final newline of `_IOWR`. This includes the wrapper bodies,
   docstrings and assertions. The digest is
   `617eb6bad30f412f46504ee245000bcc07a5783517fc5b7803a4c555cca55de1`.

| libc | Lines in src/unix/linux_like/mod.rs | Crate SHA-256 |
| --- | --- | --- |
| 0.2.177 | 1745–1778 | `2874a2af47a2325c2001a6e6fad9b16a53b802102b528163885171cf92b15976` |
| 0.2.185 | 1694–1727 | `52ff2c0fe9bc6cb6b14a0592c2ff4fa9ceb83eea9db979b0487cd054946a2b8f` |
| [0.2.189](https://github.com/rust-lang/libc/blob/ef0906e20828777175f65caa7e681a0ce33c559a/src/unix/linux_like/mod.rs#L1719-L1752) | 1719–1752 | `3eaf3ede3fee6db1a4c2ee091bf8a8b4dccdc6d17f656fb07896ee72867612f2` |
| [0.2.191](https://github.com/rust-lang/libc/blob/ccc2ff4aaab962f7fde7b8edda7379c045b1ca12/src/unix/linux_like/mod.rs#L1727-L1760) | 1727–1760 | See decision above |

Rely on the crate's own terms and the specific upstream review for
this selection. The replies do not grant an independent MIT license
to kernel source or expressly address downstream sublicensing of the
adaptation. No fair-use determination is assumed. Before sharing an
unchanged kit, confirm that downstream source redistribution and
modification are covered or replace the adaptation and recheck every
shipped copy, including originals. A constant evaluation or missing
symbol alone cannot settle this question.

## Remaining references in the original archive

- The [QNX contribution](https://github.com/rust-lang/libc/pull/4927)
  and [implementation](https://github.com/rust-lang/libc/commit/64f2ae4ff359e748d2273d91915301e204357849)
  describe a C layout mapped to Rust. The two private fields use
  `c_longlong` and `i128`. The latter substitutes for long double.
  The Rust representation omits the redundant C alignment modifiers.
  The comments explain the Rust implementation and SDK version
  differences. A [target reviewer](https://github.com/rust-lang/libc/pull/4927#issuecomment-3800242227)
  confirmed matching fields, size 32 and alignment 16 on QNX 8 for
  AArch64 and x86-64. The [public documentation](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/m/max_align_t.html)
  states the alignment contract. Treat this as a Rust binding to ABI
  facts. The SDK header was unavailable and no QNX runtime test ran.
  Check for any inherited protected wording before delivering the
  original source, or omit the unused QNX module from recipient inputs.
- All 378 decimal syscall names and values in the ARM uClibc table
  match the in-crate musl ARM table. Only the declared type of
  `SYS_statx` differs, `c_int` versus `c_long`. The historical path
  in the comment points within libc.
- Keep the [bytemuck and Rust notices](../../rust/audit/notices/native-followup.md#libc-and-bytemuck)
  for `offset_of`, the Padding formatter and the primitive aliases.
  The seven indexed ranges in the original crate, including the README
  and the 125-byte kernel citation, matched the historical worksheet.

The [regular kits](source-kit-trial.md) now omit the unused QNX module
and replace the disputed implementation. Retain the historical findings
for earlier archives.

## Offline comparison

Use Bash, Python 3.11+ and the four original crates.io archives
`libc-0.2.VERSION.crate` in a private directory. Verify their hashes
against the tables above. From that directory run the following.

```bash
set -euo pipefail
sha256sum libc-0.2.{177,185,189,191}.crate
python3 -IB - <<'PYTHON'
import hashlib, tarfile
for release, start in [(177, 1745), (185, 1694), (189, 1719), (191, 1727)]:
    name = f'libc-0.2.{release}'
    with tarfile.open(name + '.crate') as archive:
        raw = archive.extractfile(name + '/src/unix/linux_like/mod.rs').read()
    block = b''.join(raw.splitlines(keepends=True)[start - 1:start + 33])
    assert len(block) == 1412
    assert hashlib.sha256(block).hexdigest() == '617eb6bad30f412f46504ee245000bcc07a5783517fc5b7803a4c555cca55de1'
    print(name, len(block))
PYTHON
```

Expect four matching hashes and four results of 1,412 bytes. The
comparison ran on Linux x64. No target execution is needed.
