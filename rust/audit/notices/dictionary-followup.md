# ICU4X provider 2.4.0

Keep the original Unicode license and IBM notice in the provider archive.

## Rust source in src/marker.rs

Adapted from rustc-hash by the ICU4X contributors. Changes include
constant evaluation, a fixed width and explicit byte order.
https://github.com/rust-lang/rustc-hash/tree/990acf363bc1349b5bd71fda43896f437d90b8c5

Copyright 2015 The Rust Project Developers. See the COPYRIGHT file at
the top-level directory of this distribution and at http://rust-lang.org/COPYRIGHT.

The MIT option is reproduced here.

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

## Hello World translations in src/hello_world.rs

“Hello World” by English Wiktionary contributors.
https://en.wiktionary.org/wiki/Hello_World#Translations
https://en.wiktionary.org/w/index.php?title=Hello_World&action=history
https://en.wiktionary.org/w/index.php?title=Hello_World&oldid=71677305

The reused translations and adaptations of that material are under
Creative Commons Attribution-ShareAlike 4.0 International.
https://creativecommons.org/licenses/by-sa/4.0/
https://creativecommons.org/licenses/by-sa/4.0/legalcode.en

The ICU4X test provider selects and reorders entries by locale, omits
transliterations and annotations, and includes changes in punctuation,
directional marks, case and test variants. Retain the credit and identify
further changes. The material comes without warranties. The contributors
do not endorse this software.

## quick-xml v0.41.0 — optional HTML character references

Keep `LICENSE-MIT.md` with this supplemental notice for
`src/escape.rs`. The 2020 import cites the W3C HTML author chart.
The same names and assignments are in
[WHATWG HTML 5](https://github.com/whatwg/html/blob/db4073e8c076e573c65497f3e0038158cee2139b/index#L96-L99).
The Rust code groups aliases into lookup arms and truncates some
numeric values. `LicenseRef-WHATWG-HTML-2009` records the historical text.

```text
© Copyright 2004-2009 Apple Computer, Inc.,
Mozilla Foundation, and Opera Software ASA.
You are granted a license to use, reproduce
and create derivative works of this document.
```
