# Additional credits for native and platform sources

Use this supplement with the original crate notices, including the
Apache License 2.0 in winit's LICENSE and hashbrown's LICENSE-APACHE.
It includes sources for optional targets, tests and documentation.
It does not identify which portions were linked.

## Rust implementations

cc's compiler handling, the Rust standard library portions of rustix,
Tokio's I/O documentation and winit's Windows helper use the MIT option
from the Rust standard library and compiler. Keep the original citations.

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

The Windows helper in winit carries this original Rust header.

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

For rustix 1.1.6's support types from rust-lang/libc at
008f905256d27eb5dd416d0976678ee6c2855554, retain this notice.

```text
Copyright (c) The Rust Project Developers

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

The vDSO parsers in rustix adapt Andrew Lutomirski's Linux reference
implementation (2011–2014) under [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/).
The pin_project_cfg macro in tower-http is adapted from
[tesaguri's example](https://gist.github.com/tesaguri/2a1c0790a48bbda3dd7f71c26d02a793)
under [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/).

The individual contributor policies in rustix and linux-raw-sys adapt the
[Contributor Covenant, version 1.4](https://github.com/ethicalsource/contributor_covenant/blob/317c909e3aad244607f1f1ebf0c4907cbdba3c01/content/version/1/4/code-of-conduct.md)
under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The
adaptations identify the Bytecode Alliance reporting contact, enforcement
procedure and organizational policy.

## Rust ports and database interfaces

The hashbrown project ports SwissTable to Rust with changes to the control
bytes, memory management and public API. Preserve the Abseil notice under
the Apache License 2.0.

```text
// Copyright 2018 The Abseil Authors.
//
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//      http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.
```

The byte test also cites Sean Eron Anderson's
[Bit Twiddling Hacks](https://graphics.stanford.edu/~seander/bithacks.html#ValueInWord).
The individual code snippets are in the public domain unless otherwise indicated.

For the historical rusqlite examples and API documentation, retain the
following credits from postgres 0.1.0 and 0.8.0 and rusqlite 0.1.0.

```text
The MIT License (MIT)

Copyright (c) 2013-2014 Steven Fackler

Permission is hereby granted, free of charge, to any person obtaining a copy of
this software and associated documentation files (the "Software"), to deal in
the Software without restriction, including without limitation the rights to
use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of
the Software, and to permit persons to whom the Software is furnished to do so,
subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS
FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR
COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER
IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN
CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
```

```text
The MIT License (MIT)

Copyright (c) 2013-2015 Steven Fackler

Permission is hereby granted, free of charge, to any person obtaining a copy of
this software and associated documentation files (the "Software"), to deal in
the Software without restriction, including without limitation the rights to
use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of
the Software, and to permit persons to whom the Software is furnished to do so,
subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS
FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR
COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER
IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN
CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
```

```text
Copyright (c) 2014 John Gallagher <johnkgallagher@gmail.com>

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

## Graphics and windowing

The vendored web-sys 0.3.92 WebGPU bindings in wgpu use this MIT notice.

```text
Copyright (c) 2014 Alex Crichton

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

The Windows key location mapping in winit adapts Druid's keyboard
implementation with changed type and constant names.

```text
// Copyright 2020 The Druid Authors.
//
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//     http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.
```

winit modifies the variant names and descriptions from W3C UI Events
[Key](https://www.w3.org/TR/2017/CR-uievents-key-20170601/) and
[Code](https://www.w3.org/TR/2017/CR-uievents-code-20170601/) values.
Copyright © 2017 W3C® (MIT, ERCIM, Keio, Beihang). Keep the original
2021 short notice in src/keyboard.rs with the following
[terms](https://www.w3.org/copyright/software-license-2015/).

```text
This work is being provided by the copyright holders under the following license.

License
By obtaining and/or copying this work, you (the licensee) agree that you have read, understood, and will comply with the following terms and conditions.

Permission to copy, modify, and distribute this work, with or without modification, for any purpose and without fee or royalty is hereby granted, provided that you include the following on ALL copies of the work or portions thereof, including modifications:

     • The full text of this NOTICE in a location viewable to users of the redistributed or derivative work.
     • Any pre-existing intellectual property disclaimers, notices, or terms and conditions. If none exist, the W3C Software and Document Short Notice should be included.
     • Notice of any changes or modifications, through a copyright statement on the new code or document such as "This software or document includes material copied from or derived from [title and URI of the W3C document]. Copyright (c) [YEAR] W3C® (MIT, ERCIM, Keio, Beihang)."

Disclaimers
THIS WORK IS PROVIDED "AS IS," AND COPYRIGHT HOLDERS MAKE NO REPRESENTATIONS OR WARRANTIES, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO, WARRANTIES OF MERCHANTABILITY OR FITNESS FOR ANY PARTICULAR PURPOSE OR THAT THE USE OF THE SOFTWARE OR DOCUMENT WILL NOT INFRINGE ANY THIRD PARTY PATENTS, COPYRIGHTS, TRADEMARKS OR OTHER RIGHTS.

COPYRIGHT HOLDERS WILL NOT BE LIABLE FOR ANY DIRECT, INDIRECT, SPECIAL OR CONSEQUENTIAL DAMAGES ARISING OUT OF ANY USE OF THE SOFTWARE OR DOCUMENT.

The name and trademarks of copyright holders may NOT be used in advertising or publicity pertaining to the work without specific, written prior permission. Title to copyright in this work will at all times remain with copyright holders.
```

For the four winit keyboard SVGs in docs/res, preserve ATTRIBUTION.md.
[ANSI US QWERTY (Windows)](https://commons.wikimedia.org/wiki/File:ANSI_US_QWERTY_(Windows).svg)
by [Tomiĉo](https://commons.wikimedia.org/wiki/User:Tomi%C4%89o), modified
by John Nunley, is licensed under
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
Keep adaptations of these graphics under the same license.

## HTTP request target

The http crate's src/uri/mod.rs quotes the IETF's
[RFC 7230 section 5.3](https://www.rfc-editor.org/rfc/rfc7230#section-5.3),
R. Fielding and J. Reschke, editors. Copyright (c) 2014 IETF Trust and
the persons identified as the document authors. All rights reserved.

The prose excerpt is reproduced without modification under the
[IETF Trust Legal Provisions 4.0](https://trustee.ietf.org/wp-content/uploads/IETF-TLP-4.pdf),
sections 3.c and 3.d, reproduced here in plain text. See the complete
provisions for the scope, limitations and legends.

```text
c.      Licenses For Use Outside the IETF Standards Process. In addition to the rights
granted with respect to Code Components described in Section 4 below, the IETF Trust hereby
grants to each person who wishes to exercise such rights, to the greatest extent that it is permitted
to do so, a non-exclusive, royalty-free, worldwide right and license under all copyrights and
rights of authors:

              i.     to copy, publish, display and distribute IETF Contributions and IETF
Documents in full and without modification,

               ii.    to translate IETF Contributions and IETF Documents into languages other
than English, and to copy, publish, display and distribute such translated IETF Contributions and
IETF Documents in full and without modification,

               iii.  to copy, publish, display and distribute unmodified portions of IETF
Contributions and IETF Documents and translations thereof, provided that:

                    (x)   each such portion is clearly attributed to IETF and identifies the
RFC or other IETF Document or IETF Contribution from which it is taken,

                         (y)     all IETF legends, legal notices and indications of authorship



contained in the original IETF RFC must also be included where any substantial portion of the
text of an IETF RFC, and in any event where more than one-fifth of such text, is reproduced in a
single document or series of related documents.

       d.      Licenses that are not Granted. The following licenses are not granted pursuant to
these Legal Provisions:

               i.     any license to modify IETF Contributions or IETF Documents, or portions
thereof (other than to make translations or to extract, use and modify Code Components as
permitted under the licenses granted under Section 4 of these Legal Provisions) in any context
outside the IETF Standards Process, or

              ii.   any license to publish, display or distribute IETF Contributions or IETF
Documents, or portions thereof, without the required legends and notices described in these
Legal Provisions.
```

The request-target ABNF is from the same IETF document. The following
terms apply to that code component under section 4.c.

```text
Copyright (c) 2014 IETF Trust and the persons identified as authors of the code. All rights reserved.

        Redistribution and use in source and binary forms, with or without modification, are permitted provided
        that the following conditions are met:

             • Redistributions of source code must retain the above copyright notice, this list of conditions and
             the following disclaimer.

             • Redistributions in binary form must reproduce the above copyright notice, this list of conditions
             and the following disclaimer in the documentation and/or other materials provided with the
             distribution.

             • Neither the name of Internet Society, IETF or IETF Trust, nor the names of specific contributors,
             may be used to endorse or promote products derived from this software without specific prior written
             permission.
        THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS “AS IS”
        AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
        IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE
        ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT OWNER OR CONTRIBUTORS BE
        LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR
        CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF
        SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS
        INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN
        CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE)
        ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE
        POSSIBILITY OF SUCH DAMAGE.
```
