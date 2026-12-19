# Source attribution supplement for 07e3a7ef

Keep this file with the original notices for private testing of Immich Folder
Watch `07e3a7efc245916cccf2236985b6cb91d56fd93c`. It supplies additional
credits and license texts. The four portable archives, installers and SPDX
records are unchanged. This review gives no distribution approval.

## What was checked

The [candidate manifest](candidate-07e3a7ef.sha256) identifies the Actions
downloads. The table identifies the inner `third-party-notices.zip` bytes
read from each original portable package. Each digest here and below is
SHA-256 over the original file, including its line endings.

| Portable target | ZIP members | Notice ZIP SHA-256 |
| --- | ---: | --- |
| Linux x64 | 1,904 | `ad23c24a1e1b32d82366b23f655a9507e95af2d3072ee4f9bed51b49010c99dc` |
| Linux ARM64 (experimental) | 1,901 | `090b022e4d9a4fe7298c3ba59856512b4975a9704e0095d0cd1ca22cc41044c6` |
| Windows x64 | 1,598 | `4b23301b35f9eb827ee2654b65d6ae3f8cd94d375d298d2112c94188a28f073a` |
| Windows ARM64 (experimental) | 1,595 | `640fe33d75f57695dd11f1165e2bacb4dcd86bf5acc5f27a0f99d0ddaeae5c62` |

A byte search of every decompressed member found no occurrence of the
newer Rust MIT copyright line, the Rust REUSE credit below or Sean
McArthur's 2017 copyright line. All four include other Rust and
Sean McArthur credits. None contains the cited web-platform-tests,
Joshua Nelson, Mathias Bynens, Ingy döt Net or Private Octopus credits.

The [source review](cargo-license-decisions.md) identifies the original
crates and their source references. The comparisons below cover adaptations,
examples, tests and policies. A crate's inclusion in the inventory does
not establish which source lines are linked into an executable. Retain
the original terms with relevant source copies, including offline inputs.

## Rust compiler and library sources

The following sources share the complete Rust MIT text below. The same
REUSE credit occurs under the compiler or library rule in each original
`REUSE.toml`. The file for mio uses uppercase `OR`. The others use
lowercase `or`. These are upstream attributions for the referenced code.
The Windows helper in arboard and the listener references in mio are
platform-specific.

| Archive and reference | Rust source | Attribution file and SHA-256 |
| --- | --- | --- |
| annotate-snippets 0.12.18 | [diagnostics emitter](https://github.com/rust-lang/rust/blob/160905b6253f42967ed4aef4b98002944c7df24c/compiler/rustc_errors/src/emitter.rs) | [REUSE.toml](https://github.com/rust-lang/rust/blob/160905b6253f42967ed4aef4b98002944c7df24c/REUSE.toml) · `2de54c55ad5071c9277f269b26f7d4b84f3d74966496825ae71356e04fc1a59b` |
| itoa 1.0.19 | [integer formatting](https://github.com/rust-lang/rust/blob/ded5c06cf21d2b93bffd5d884aa6e96934ee4234/library/core/src/fmt/num.rs) | [REUSE.toml](https://github.com/rust-lang/rust/blob/ded5c06cf21d2b93bffd5d884aa6e96934ee4234/REUSE.toml) · `854a41f615ff32a7402ad4b27326a5ed5896df2c7f048d87865068d2f69ccea1` |
| zeroize 1.9.2 | [slice chunks](https://github.com/rust-lang/rust/blob/6b00bc3880198600130e1cf62b8f8a93494488cc/library/core/src/slice/mod.rs) | [REUSE.toml](https://github.com/rust-lang/rust/blob/6b00bc3880198600130e1cf62b8f8a93494488cc/REUSE.toml) · `6f5693d31a9c6f004b6defac2a8482c46ae3abe16fcce230bd8071e3327c1b45` |
| mio 1.2.5 | [socket backlog](https://github.com/rust-lang/rust/blob/0028f344ce9f64766259577c998a1959ca1f6a0b/library/std/src/sys/net/connection/socket/mod.rs) | [REUSE.toml](https://github.com/rust-lang/rust/blob/0028f344ce9f64766259577c998a1959ca1f6a0b/REUSE.toml) · `6d9f80349a29388841413ecb3d20473b6440768c2fdfa06d0456eb56d516daf3` |
| arboard 3.7.0 | [Windows buffer helper](https://github.com/rust-lang/rust/blob/f34ba774c78ea32b7c40598b8ad23e75cdac42a6/library/std/src/sys/pal/windows/mod.rs) | [REUSE.toml](https://github.com/rust-lang/rust/blob/f34ba774c78ea32b7c40598b8ad23e75cdac42a6/REUSE.toml) · `854a41f615ff32a7402ad4b27326a5ed5896df2c7f048d87865068d2f69ccea1` |

```text
SPDX-FileCopyrightText = "The Rust Project Developers (see https://thanks.rust-lang.org)"
SPDX-License-Identifier = "MIT or Apache-2.0"
```

The mio reference uses this spelling.

```text
SPDX-FileCopyrightText = "The Rust Project Developers (see https://thanks.rust-lang.org)"
SPDX-License-Identifier = "MIT OR Apache-2.0"
```

[LICENSE-MIT](https://github.com/rust-lang/rust/blob/160905b6253f42967ed4aef4b98002944c7df24c/LICENSE-MIT) · `b71bd43a069ca0641a9ecfe585ca7b3c53b5cc1608f8b68321168698e28b5ea1`

```text
Copyright (c) The Rust Project Contributors

Permission is hereby granted, free of charge, to any
person obtaining a copy of this software and associated
documentation files (the "Software"), to deal in the
Software without restriction, including without
limitation the rights to use, copy, modify, merge,
publish, distribute, sublicense, and/or sell copies of
the Software, and to permit persons to whom the Software
is furnished to do so, subject to the following
conditions:

The above copyright notice and this permission notice
shall be included in all copies or substantial portions
of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF
ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED
TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A
PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT
SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY
CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION
OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR
IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER
DEALINGS IN THE SOFTWARE.
```

### Earlier Rust grant

The older MIT text already occurs in all four notice ZIPs. Retain it with
the [styled buffer](https://github.com/rust-lang/rust/blob/894f7a4ba6554d3797404bbf550d9919df060b97/compiler/rustc_errors/src/styled_buffer.rs) in
annotate-snippets and the [Windows timeout conversion](https://github.com/rust-lang/rust/blob/db5476571d9b27c862b95c1e64764b0ac8980e23/src/libstd/sys/windows/mod.rs)
cited by polling 3.11.0. Only the Linux inventories contain polling.

The same MIT text also applies to the [serialization examples](https://github.com/zbraniecki/tinystr/blob/4e4eab55dd6bded7f29a18b41452c506c461716c/tests/serde.rs)
in tinystr 0.8.5 and its benchmarks under the [upstream MIT option](https://github.com/zbraniecki/tinystr/blob/4e4eab55dd6bded7f29a18b41452c506c461716c/LICENSE-MIT).

The following header is from lines 1–9 of the Windows source, file digest
`e260279ab28e5a3a29b9a8dea0aef0b56e6ad3e10b9d14dcf0620e319e4729bd`.

```text
// Copyright 2014 The Rust Project Developers. See the COPYRIGHT
// file at the top-level directory of this distribution and at
// http://rust-lang.org/COPYRIGHT.
//
// Licensed under the Apache License, Version 2.0 <LICENSE-APACHE or
// http://www.apache.org/licenses/LICENSE-2.0> or the MIT license
// <LICENSE-MIT or http://opensource.org/licenses/MIT>, at your
// option. This file may not be copied, modified, or distributed
// except according to those terms.
```

[LICENSE-MIT](https://github.com/rust-lang/rust/blob/db5476571d9b27c862b95c1e64764b0ac8980e23/LICENSE-MIT) · `23f18e03dc49df91622fe2a76176497404e46ced8a715d9d2b67a7446571cca3`

```text
Permission is hereby granted, free of charge, to any
person obtaining a copy of this software and associated
documentation files (the "Software"), to deal in the
Software without restriction, including without
limitation the rights to use, copy, modify, merge,
publish, distribute, sublicense, and/or sell copies of
the Software, and to permit persons to whom the Software
is furnished to do so, subject to the following
conditions:

The above copyright notice and this permission notice
shall be included in all copies or substantial portions
of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF
ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED
TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A
PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT
SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY
CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION
OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR
IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER
DEALINGS IN THE SOFTWARE.
```

## hyper-tls stream wrapper

Line 1 of `hyper-rustls 0.27.10/src/stream.rs` identifies the copied
[hyper-tls stream source](https://github.com/hyperium/hyper-tls/blob/62e3376736a9d3693c916641e80fdd7e164d97e8/src/stream.rs), digest
`e06a1cf708c985ed086413cb6e80825ea3883fdeec562f91ac31ae1b4c0e444c`.
Keep the following grant alongside Joseph Birr-Pixton's 2016 notice
in `crates/hyper-rustls-0.27.10/LICENSE-MIT`.

[LICENSE-MIT](https://github.com/hyperium/hyper-tls/blob/62e3376736a9d3693c916641e80fdd7e164d97e8/LICENSE-MIT) · `7b033f57f23fffca5bee9406cf453ce31e919c1b867df54bfa7487e73d8c9c1f`

```text
Copyright (c) 2017 Sean McArthur

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in
all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
THE SOFTWARE.

```

## URL and error formatting test sources

### web-platform-tests

Both `url 2.5.8` JSON fixtures in `tests/` cite this upstream revision.

- [url/resources/setters_tests.json](https://github.com/web-platform-tests/wpt/blob/befe66343e5f21dc464c8c772c6d20695936714f/url/resources/setters_tests.json) · `07a3aa855b83cb3c06268a2e5c2e771f8c6df3d6297df8a28b3901ab5b349ef3`
- [url/resources/urltestdata.json](https://github.com/web-platform-tests/wpt/blob/befe66343e5f21dc464c8c772c6d20695936714f/url/resources/urltestdata.json) · `3f71e188f21f6cc0bbc25c7f6cc997fe2847de6893262c8bee539778e46117d2`

[LICENSE.md](https://github.com/web-platform-tests/wpt/blob/befe66343e5f21dc464c8c772c6d20695936714f/LICENSE.md) · `5fac07febb0e2a97fb0d7b0def149ec08b642e1ba4b9c345283ab1cbd2af6570`

```text
# The 3-Clause BSD License

Copyright © web-platform-tests contributors

Redistribution and use in source and binary forms, with or without modification, are permitted provided that the following conditions are met:

1. Redistributions of source code must retain the above copyright notice, this list of conditions and the following disclaimer.
2. Redistributions in binary form must reproduce the above copyright notice, this list of conditions and the following disclaimer in the documentation and/or other materials provided with the distribution.
3. Neither the name of the copyright holder nor the names of its contributors may be used to endorse or promote products derived from this software without specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
```

### rcc

Both `thiserror 1.0.69` and `thiserror 2.0.21` identify examples
from rcc 0.8.0 in `tests/test_expr.rs`. The rcc repository now resolves
to `jyn514/saltwater`. The shift and overflow examples correspond to
[the original error definitions](https://github.com/jyn514/saltwater/blob/5305b385af5f33023331c5b0822dcc9dead0346a/src/data/error.rs), digest
`f4521efb973e5cef7fade8523aac61be0cbf07f01769b7372fb35660ef8e574e`. Version 1.0.69 occurs only in
the two Linux inventories. Version 2.0.21 occurs in all four.

[LICENSE.txt](https://github.com/jyn514/saltwater/blob/5305b385af5f33023331c5b0822dcc9dead0346a/LICENSE.txt) · `74c49b7755ba028cdf248ab6915fc10bfa49497fe22b53ad28a692f961621706`

```text
Copyright (c) 2019-2020 Joshua Nelson. All rights reserved.

Redistribution and use in source and binary forms, with or without modification, are permitted provided that the following conditions are met:

    1. Redistributions of source code must retain the above copyright notice, this list of conditions and the following disclaimer.
    2. Redistributions in binary form must reproduce the above copyright notice, this list of conditions and the following disclaimer in the documentation and/or other materials provided with the distribution.
    3. Neither the name of the copyright holder nor the names of its contributors may be used to endorse or promote products derived from this software without specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
```

### Rustup

The same two tests credit Rustup for the `UnknownComponent` example.
The [Rustup 1.26.0 comparison](https://github.com/rust-lang/rustup/blob/5af9b9484c1bb7a747700af5940ff9c479801dc8/src/errors.rs) has digest
`1851a573eb6420805af4a45a00b1da2068d9fdbd7bd85f3a654c2c4cd9914bc8`. The references do not date the
original transfer. The following text is present in all four ZIPs under
other crate names, including `lock_api`.

[LICENSE-MIT](https://github.com/rust-lang/rustup/blob/5af9b9484c1bb7a747700af5940ff9c479801dc8/LICENSE-MIT) · `c9a75f18b9ab2927829a208fc6aa2cf4e63b8420887ba29cdb265d6619ae82d5`

```text
Copyright (c) 2016 The Rust Project Developers

Permission is hereby granted, free of charge, to any
person obtaining a copy of this software and associated
documentation files (the "Software"), to deal in the
Software without restriction, including without
limitation the rights to use, copy, modify, merge,
publish, distribute, sublicense, and/or sell copies of
the Software, and to permit persons to whom the Software
is furnished to do so, subject to the following
conditions:

The above copyright notice and this permission notice
shall be included in all copies or substantial portions
of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF
ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED
TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A
PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT
SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY
CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION
OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR
IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER
DEALINGS IN THE SOFTWARE.
```

## Internationalized domain name tests

`idna 1.1.0/tests/punycode_tests.json` credits punycode.js. Its examples
match the nonempty pairs in [version 2.3.1](https://github.com/mathiasbynens/punycode.js/blob/9e1b2cda98d215d3a73fcbfe93c62e021f4ba768/tests/tests.js),
digest `d32357beb6a05b2ae63b93943683b571881397ad619cf0a3a67e61242d3fcee6`. The crate cites a moving
branch. The comparison identifies a matching version.

[LICENSE-MIT.txt](https://github.com/mathiasbynens/punycode.js/blob/9e1b2cda98d215d3a73fcbfe93c62e021f4ba768/LICENSE-MIT.txt) · `483acb265f182907d1caf6cff9c16c96f31325ed23792832cc5d8b12d5f88c8a`

```text
Copyright Mathias Bynens <https://mathiasbynens.be/>

Permission is hereby granted, free of charge, to any person obtaining
a copy of this software and associated documentation files (the
"Software"), to deal in the Software without restriction, including
without limitation the rights to use, copy, modify, merge, publish,
distribute, sublicense, and/or sell copies of the Software, and to
permit persons to whom the Software is furnished to do so, subject to
the following conditions:

The above copyright notice and this permission notice shall be
included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND,
EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF
MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND
NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE
LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION
OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION
WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
```

The separate [Unicode 16.0.0 IDNA test file](https://www.unicode.org/Public/idna/16.0.0/IdnaTestV2.txt)
has digest `ffcf59f6e97d765caa5ac8315e9511ba3b42955a554cbc431e4c016f20d25ca9`. Preserve its opening notice with the
[Unicode License v3](https://github.com/VoltKraft/immich-folder-watch/blob/07e3a7efc245916cccf2236985b6cb91d56fd93c/tools/rust-qa/legacy/licenses/Unicode-LICENSE.txt)
already in every ZIP under `repository/tools/rust-qa/legacy/licenses/Unicode-LICENSE.txt`,
digest `e7a93b009565cfce55919a381437ac4db883e9da2126fa28b91d12732bc53d96`.

```text
# IdnaTestV2.txt
# Date: 2024-07-03, 22:06:44 GMT
# © 2024 Unicode®, Inc.
# Unicode and the Unicode Logo are registered trademarks of Unicode, Inc. in the U.S. and other countries.
# For terms of use and license, see https://www.unicode.org/terms_of_use.html
```

## Other source references under review

### YAML test suite

`granit-parser 2.2.0` cites the following test cases in `tests/ZVU8.rs`
and `src/parser.rs` respectively. Each revision has the same MIT license.
The other YAML inputs and specification examples still need review.

- [src/ZYU8.yaml](https://github.com/yaml/yaml-test-suite/blob/45db50aecf9b1520f8258938c88f396e96f30831/src/ZYU8.yaml) · `f9249d2dc382b8cac90a34daf9bc583818e1da7ba2e226c943e98e38fdfd296d`
- [src/QLJ7.yaml](https://github.com/yaml/yaml-test-suite/blob/ccfa74e56afb53da960847ff6e6976c0a0825709/src/QLJ7.yaml) · `9b02ebef893b8a4af493e1b9dcb4f714dc3d65853a0b796edd0af00e2ecd6a06`

[License](https://github.com/yaml/yaml-test-suite/blob/45db50aecf9b1520f8258938c88f396e96f30831/License) · `c9562189164244554a69ab3f29d2d93ed9492c165723aaaa5fffc932cdbbfc85`

```text
MIT License

Copyright (c) 2016-2020 Ingy döt Net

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

### picoquic test

`rustls 0.23.46/src/crypto/ring/quic.rs` cites this test and its output.
Keep the complete file header below. The file-specific 2020 terms differ
from the repository's 2017 MIT text. Their application to the adapted
test and its output remains open.

[picoquictest/multipath_test.c](https://github.com/private-octopus/picoquic/blob/be0d99e6d4f8759cb7920425351c06a1c6f4a958/picoquictest/multipath_test.c) · `50a70ff3d55e9e7c4a85fac538ffbba25dab74ef79963c105c084893f4d90c8e`

```text
/*
* Author: Christian Huitema
* Copyright (c) 2020, Private Octopus, Inc.
* All rights reserved.
*
* Permission to use, copy, modify, and distribute this software for any
* purpose with or without fee is hereby granted, provided that the above
* copyright notice and this permission notice appear in all copies.
*
* THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND
* ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED
* WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
* DISCLAIMED. IN NO EVENT SHALL Private Octopus, Inc. BE LIABLE FOR ANY
* DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES
* (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES;
* LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND
* ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT
* (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS
* SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
*/
```

### Contributor Covenant

The policies in async-broadcast 0.7.2, bitflags 2.13.2 and presser 0.3.1
adapt the [Contributor Covenant](https://www.contributor-covenant.org/),
version 1.4, under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Presser replaces the contact placeholder. The other two policies also
omit pledge wording and the FAQ reference. Preserve the supplied credits,
indicate the changes and keep the license link with the adapted material.

- [Original policy](https://github.com/ethicalsource/contributor_covenant/blob/317c909e3aad244607f1f1ebf0c4907cbdba3c01/content/version/1/4/code-of-conduct.md) · `cb78a0a725d1e90ed91d33563f93ebee9c63c8aac9b5dec6479fc5f6a7cfcf2d`
- [Original grant](https://github.com/ethicalsource/contributor_covenant/blob/317c909e3aad244607f1f1ebf0c4907cbdba3c01/LICENSE.md) · `030cdb4fdfb7a9dfdbb87112fee428c835ae9f0757347ea8b5619434b8c2d331`

## Remaining checks

Compare these attributions with the source kits and installed payloads.
Before distributing a later build, review which additional terms apply to
each artifact and include the required texts in its notice generation.
Check each newly generated document and its SPDX associations against
the corresponding original. The [remaining source decisions](cargo-license-decisions.md)
and separate installer review still apply. No installer or native
runtime check is claimed here.
