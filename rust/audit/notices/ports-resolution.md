# Additional notices for four source selections

Keep the original grants, file headers and
[previous credits](ports-followup.md) with these notices.
The following two selections preserve conditions on the respective
Stack Overflow contributions. The terms for onward distribution of
the integrated desktop application remain under review.

## arboard X11 conversion

[barjak](https://stackoverflow.com/users/112053/barjak),
answer to [What are the options to convert ISO-8859-1 / Latin-1 to a String (UTF-8)?](https://stackoverflow.com/questions/28169745/what-are-the-options-to-convert-iso-8859-1-latin-1-to-a-string-utf-8),
Stack Overflow, [answer 28175593](https://stackoverflow.com/a/28175593),
[original](https://stackoverflow.com/revisions/28175593/1)
of 27 January 2015. [Timmmm](https://stackoverflow.com/users/265521/timmmm)
[edited the borrowed pattern](https://stackoverflow.com/revisions/28175593/2)
on 27 November 2016. Original and edit are licensed under
[Creative Commons Attribution-ShareAlike 3.0 Unported](https://creativecommons.org/licenses/by-sa/3.0/).
The Rust crate converts owned clipboard bytes using a consuming iterator
and wraps the result. Retain the same terms for the adapted expression
to the extent covered. Keep the arboard and rust-clipboard MIT notices
in the [earlier credits](ports-followup.md#additional-credits-while-other-archive-decisions-remain-open).

## eframe macOS menu title

[fsinisi90](https://stackoverflow.com/users/4644486/fsinisi90),
answer to [Changing Cocoa app icon, title and menu labels at runtime](https://stackoverflow.com/questions/28808226/changing-cocoa-app-icon-title-and-menu-labels-at-runtime),
Stack Overflow, [answer 70014427](https://stackoverflow.com/a/70014427),
[revision 1](https://stackoverflow.com/revisions/70014427/1)
of 18 November 2021, licensed under
[Creative Commons Attribution-ShareAlike 4.0 International](https://creativecommons.org/licenses/by-sa/4.0/).
The menu lookup and title change use Rust bindings, optional lookups
and a Rust string conversion in place of Objective-C. Retain the same
terms for the adapted sequence to the extent covered. Keep the separate
[Qt discussion](https://stackoverflow.com/questions/69831167/qt-change-application-title-dynamically-on-macos)
citation concerning the Dock.

Preserve eframe's MIT file and the Rust notices for the Cargo home
directory adaptation. Cargo's original MIT text also appears below.

## serde-saphyr test adaptations

Retain the [YAML suite notice](portable-source-credits.md#yaml-test-suite)
for Ingy döt Net. The serde_yaml_bw tests were adapted for serde-saphyr.
Keep the credits to [cho-minsung](https://github.com/cho-minsung) for
[nested enums](https://github.com/yaml/yaml-serde/pull/9) and
[bradleyd](https://github.com/bradleyd) for
[termination after an error](https://github.com/yaml/yaml-serde/pull/10).
The following MIT text appears identically in Cargo, serde_yaml_bw,
serde-saphyr and both yaml-serde submissions.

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

## rustls tests

LicenseRef-picoquic-test denotes the [full file header](portable-source-credits.md#picoquic-test)
of Christian Huitema's test, copyright 2020 Private Octopus, Inc.
Include that header verbatim with both the adapted test and its
expected output. Preserve the separate rustls MIT file.

The short title “Ode on a Grecian Urn” is credited to John Keats.
The embedded title also occurs in the example data of
[IRTF RFC 9180](https://www.rfc-editor.org/rfc/rfc9180), copyright
2022 IETF Trust and the persons identified as the document authors.
The remainder of that document and the external JSON test file
are outside this attribution.
