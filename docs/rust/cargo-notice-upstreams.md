# Three upstream source credits

The [e9d077f7 source kit](candidate-e9d077f7.sha256) identifies the three
Cargo archives below. Each referring file matches its upstream Git
revision. The comparison covers attribution only. It leaves the terms
applicable to adaptations and generated bindings open.

## fastrand 2.5.0

The [new credit](../../rust/audit/notices/fastrand-2.5.0-StackOverflow-credit)
identifies [craigster0's answer](https://stackoverflow.com/a/28904636) and
its [6 March 2015 revision](https://stackoverflow.com/revisions/28904636/1).
The [revision history](https://api.stackexchange.com/2.3/posts/28904636/revisions?site=stackoverflow)
and [Stack Overflow guidance](https://stackoverflow.com/help/licensing)
identify [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/)
for that revision. The second revision dates to June 2021. The
[June 2020 Rust change](https://github.com/smol-rs/fastrand/commit/18761a2d57410937df6e8d4c10dd7969ba03cf65)
already contained the same [454-byte function](cargo-notice-review-shared.md#the-multiplication-helper-in-fastrand)
as [the crate](https://github.com/smol-rs/fastrand/blob/7a1cc2c69ebde6cb3442809213db3fe19a2cb0ba/src/lib.rs#L236-L245).
The credit is newly written and contains no answer code.

## wl-clipboard-rs 0.9.5

The [Rust classification helper](https://github.com/YaLTeR/wl-clipboard-rs/blob/16b63adcbd2191a8c29c2a467342fc24b4ea82dc/src/utils.rs#L33-L52)
pins the [C source](https://github.com/bugaevc/wl-clipboard/blob/e8082035dafe0241739d7f7d16f7ecfd2ce06172/src/util/string.c#L1-L17).
Its first 732 bytes, through line 17 including LF, form the
[supplement](../../rust/audit/notices/wl-clipboard-rs-0.9.5-wl-clipboard-header).
The header credits Sergey Bugaev and identifies GPL version 3 or later
for the C program. The [comparison of the two functions](cargo-notice-review-shared-02.md#linux-clipboard-sources)
records their similarities and differences. The header alone does not
establish which terms apply to the Rust implementation.

## renderdoc-sys 1.1.0

The [bindings documentation](https://github.com/ebkalderon/renderdoc-rs/blob/0276afc3686dd3ee9475798ed8ab89026d74143d/renderdoc-sys/src/lib.rs#L13-L20)
and [generator](https://github.com/ebkalderon/renderdoc-rs/blob/0276afc3686dd3ee9475798ed8ab89026d74143d/renderdoc-sys/generate_bindings.sh#L11-L26)
refer to the moving `v1.x` branch. The [supplement](../../rust/audit/notices/renderdoc-sys-1.1.0-RenderDoc-header)
is a **comparison header only**. It preserves the first 1,307 bytes of
[the upstream header](https://github.com/baldurk/renderdoc/blob/9f4f0e6aa16e78e1a541afabbcf05fc271524d3a/renderdoc/api/app/renderdoc_app.h#L1-L23)
through line 23 including LF. The [identifier and value comparison](cargo-notice-review-shared-02.md#generated-renderdoc-bindings-on-all-four-targets)
cannot establish a unique generator input.

After removing C comment delimiters and folding whitespace, the text
from the permission paragraph through the warranty disclaimer matches
the [crate's MIT file](https://github.com/ebkalderon/renderdoc-rs/blob/0276afc3686dd3ee9475798ed8ab89026d74143d/renderdoc-sys/LICENSE-MIT).
The upstream header credits Baldur Karlsson for 2019–2024. The crate
credits Eyal Kalderon for 2022. Both original notices retain their own
wording and line endings.

| Supplemental file | Bytes | SHA-256 |
| --- | ---: | --- |
| `fastrand-2.5.0-StackOverflow-credit` | 763 | `f14768feb6f9718bc996b64cf74d4616bc5ef2bb9c3181f46b22f26e71a464a0` |
| `wl-clipboard-rs-0.9.5-wl-clipboard-header` | 732 | `05be744c90dabf2c29564f71d17c98cc9c30f9910d60b6ff199ee547666c6c6d` |
| `renderdoc-sys-1.1.0-RenderDoc-header` | 1,307 | `1410e9b8095eb672d8999a5bd8cc8f60512d90ce7d325c289d4629ac38ee00f8` |
