# Prepare WiX from a single public IFW recipe revision

**The anonymous preparation passed in this Cloud.** The
[reader](../../tools/rust-qa/prototype/msi/wix_project_texts.py)
uses Git to obtain 52 files totalling 519,302 bytes at
`195eb3f48435d1b28003a38d021a00258d9ab2ed`. It checks the entire
path listing before requesting any blobs and verifies each file
against a [separate manifest](../../tools/rust-qa/prototype/msi/wix-edited-recipes.sha256).
This includes the original 38 files, their list, 11 additional Python
modules, the standalone builder and the complete WiX MS-RL. Stage the two
bootstrap files separately with their own project license before
running the reader. Compare it with the license in the recipe set. No previous package, login, build
receipt or WiX binary is an input.

Use Linux x64, Bash, GNU coreutils, curl, Git with `--no-lazy-fetch`,
Info-ZIP and Python 3.12 or 3.13. Check the [operator's terms](wix-operator-e2845a6c.md)
before acquisition. This route obtains the original upstream texts.
Use only the authorized edited inputs if original acquisition is
unavailable. On a private preparation host choose `profile=cli` for
the 857 originals or `profile=texts` for the 1,028 originals. The
latter include the [message list](wix-dtf-history.md). Use a new
directory per run. Keep both project and upstream license files.

```bash
set -euo pipefail
umask 077
case "$profile" in cli|texts) ;; *) exit 2 ;; esac
area=$(mktemp -d)
cd "$area"
m=tools/rust-qa/prototype/msi
base="https://raw.githubusercontent.com/VoltKraft/immich-folder-watch/0d06d0ab569bd8204b79f5882df5220ebdec909b"
curl -qfsS --proto '=https' --max-time 120 "$base/LICENSE" -o LICENSE
for name in wix_project_texts.py wix-edited-recipes.sha256; do
  curl -qfsS --proto '=https' --max-time 120 "$base/$m/$name" -o "$name"
done
sha256sum --strict -c - <<'SUMS'
8486a10c4393cee1c25392769ddd3b2d6c242d6ec7928e1414efff7dfb2f07ef  LICENSE
3be993aaa34582ebe8c47f76a63ff9f589e576423f1fb665c4f083fc23ab3026  wix_project_texts.py
f66269b2b002a196f31fdf3072c215776e0bace8eac2463b85710c59befb81c6  wix-edited-recipes.sha256
SUMS
python3 -IB wix_project_texts.py wix-edited-recipes.sha256 project
cmp LICENSE project/LICENSE
(cd project && sha256sum --quiet --strict -c ../wix-edited-recipes.sha256 && sha256sum --quiet --strict -c "$m/wix-recipes.sha256")
curl -qfsSL --proto '=https' --proto-redir '=https' --max-time 120 https://raw.githubusercontent.com/dotnet/standard/18a36291e48808fa7ef2d00a764ceb1ec95645a5/LICENSE.TXT -o LICENSE.TXT
echo "18647d26bc4c4d892a5fd29de1264d10906b3124cafa98313300ff300441c7f0  LICENSE.TXT" | sha256sum --strict -c -
curl -qfsSL --proto '=https' --proto-redir '=https' --max-time 120 https://static.crates.io/crates/windows-sys/windows-sys-0.61.2.crate -o windows.crate
echo "ae137229bcbd6cdf0f7b80a31df61766145077ddf49416a728b02cb3921ff3fc  windows.crate" | sha256sum --strict -c -
python3 -IB "project/$m/wix_git_texts.py" "$profile" "$profile-originals.zip"
printf '%s\n' "$area"
```

Expect the revision above and `52 519302`. A Git partial clone
warning was observed. Both object inventories passed before and after
blob retrieval. The upstream report must list 856 distinct blobs for
`cli` or 1,025 for `texts`. Disconnect. Keep the same shell and use
the following commands inside the new directory.

```bash
set -euo pipefail
m=project/tools/rust-qa/prototype/msi
python3 -IB "$m/wix_selected_texts.py" recover "$profile" "$profile-originals.zip" LICENSE.TXT "$profile.zip"
case "$profile" in
  cli)
    python3 -IB "$m/wix_edited_cli.py" prepare cli.zip windows.crate cli-edited.zip
    python3 -IB "$m/wix_edited_rebuild.py" cli-edited.zip sources
    echo 'df97df5ad6a0990445af79ca26ca8ef07d0f9514aa4e82bef832484f6eaafbff  sources/SHA256SUMS' | sha256sum --strict -c -
    (cd sources && test "$(wc -l <SHA256SUMS)" -eq 856 && sha256sum --quiet --strict -c SHA256SUMS)
    cmp "$m/WiX-6.0.2-LICENSE.txt" sources/LICENSE.TXT
    cmp project/LICENSE sources/build.LICENSE
    cmp "$m/wix_edit_build.py" sources/build.py
    ;;
  texts)
    python3 -IB "$m/wix_edited_texts.py" texts.zip texts-edited.zip --windows-sys windows.crate > preparation.json
    sha256sum --strict -c - <<'SUMS'
a52ddefb50d6e107ccd7151f66192afe91565e6f038a0f07593af03d7ffab136  texts-edited.zip
47faea2f3ec8fcbb82a5c9f9cfef233c62eade85a71134dbc10c6efe26277c15  preparation.json
SUMS
    ;;
  *) exit 2 ;;
esac
```

The CLI tree supports the [offline edit and rebuild](wix-edited-cli.md#prepare-editable-net-10-sources).
For `texts` continue with the [separate SDK inputs](wix-edited-texts.md#before-disconnection).
The limited recipe set prepares texts only. Use the complete observer
checkout specified for the SDK and its reference checks. The guest
does not need the original text ZIPs for either route.

Retain the source availability record, effective permissions, URLs,
dates and the recipient's own log. This Cloud trial cannot establish
delivery during a past access window, recipient identity, product
reconstruction or authority to supply third-party files.
