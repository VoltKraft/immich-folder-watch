# Linux x64 package sources and notices at 0ef64328

**RI-AC09 remains open.** This December 13 check covers the original
Linux x64 portable archive and Flatpak built at
`0ef64328fecf7b298327c65b54f515d32b588436`. It includes a comparison of
the source notices and isolated regeneration of assembly source. The
corresponding hosted linker capture was unavailable during this check.
The Windows artifacts require their own comparison.

## Inputs and package identity

Each original Actions ZIP matched the independent SHA-256 from
[run 49101182041](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49101182041).
The source kit supplied the expected hashes for the portable tarball,
Flatpak build receipt and bundle through `candidate/SHA256SUMS`.

| Actions artifact | ZIP SHA-256 |
| --- | --- |
| [Linux inputs](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49101182041/artifacts/16671575694) | `c25ede0426a9bc96929cf85f55aeabfd2863f69fb4e25fee13bde389c6e61b83` |
| [Portable](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49101182041/artifacts/16671216826) | `39f85aeffec4d5afc6db4b21b3381770c6a249d13d1c75dc084b906846227f1c` |
| [Flatpak](https://github.com/VoltKraft/immich-folder-watch/actions/runs/49101182041/artifacts/16671147041) | `5692c06d6de54c49409ec465f9ea3b5edcfeb8837b6fb8c950cc8feb6c6c5338` |

The [Flatpak inventory check](../../tools/rust-qa/prototype/flatpak/inventory.md)
imported the bundle into a fresh private OSTree repository. The commit
`834f70908736c8eea91fa73490408293a8d2fa647782cf219102a60483de3d98`
passed fsck. Files, permissions, package policy and dynamic imports matched.
The portable manifest and SPDX 2.3 document agreed on 346 Cargo packages.
The inventory checked all 1,809 notice hashes. Of 460 SPDX packages, 266
Cargo packages, four runtime entries, two programs and the portable package
still have `NOASSERTION` as their license conclusion.

The [Linux font checks](../../tools/rust-qa/prototype/offline/package-fonts.md)
located each of the five original Noto files exactly once in read-only
ELF load segment 2 of the editor. The worker contained no complete copy.
Both OFL files, font metadata, compiler receipts and SPDX ownership edges
matched the selected revision. No product executable was launched.

## Source evidence and limits

Both crate archives in `originals.tar` matched the Git lockfile,
manifest and SPDX hashes. The [source checks](../../tools/rust-qa/prototype/offline/native-provenance.md)
used the expected translation units from the reviewed build recipes.
The counts include the ring test source. They describe the inputs only.

| Crate | Expected native inputs | Source ranges | Distinct packaged excerpts |
| --- | ---: | ---: | ---: |
| libsqlite3-sys 0.40.0 | 1 | 169 | 161 |
| ring 0.17.14 | 29 core and 1 test | 32 | 24 |

The SQLite header and license matched byte for byte. The ring build
script, three top-level license files and Fiat license matched as well.
The two Fiat assembly files refer to the full license. It mentions an
AUTHORS file that the original ring crate does not include. The
[previous attribution question](notices-review-8eb2be54.md#fiat-and-the-next-decisions)
remains unresolved.

Eleven Perl generators and their shared translator reproduced all twelve
x86-64 ELF assembly files byte for byte, totaling 593,773 bytes. Each ran
in the [isolated generator environment](../../tools/rust-qa/prototype/offline/assembly-regeneration.md)
after checking the original crate digest and reviewed build script.
The source comparison ran separately from the object verifier. No
archive extraction counts, retained code sizes or object identities
were inferred from the source files. Repeat the full native provenance
and assembly checks with this revision's own hosted link capture before
drawing conclusions about the linked worker.

## Local evidence

On Fedora 45 the nine font, ten native provenance and seven assembly
controls passed, including both live isolation checks. Two executions of
each comparison produced byte-identical JSON. The local driver loaded
the three independent Actions hashes and the source kit's output hashes
in memory. The evidence directory is
`artifacts/rust/prototype/0ef64328fecf7b298327c65b54f515d32b588436/local-1213/checks/notice-independent-01/`.

| File | SHA-256 |
| --- | --- |
| `review.py` | `2a40572441160ca281d44bb9cdd517d949a953778d6a2db409c47cfa12c41bca` |
| `fonts-01.json` and `fonts-02.json` | `a836fc59e60a48979d04249dcd77fcdd06e4d79c42d2f201145473c1bdd88b97` |
| `sources-01.json` and `sources-02.json` | `32805ae340c8d538e7200e25759d71a0114fc49474d0ddd77ec7d67866b7bacc` |
