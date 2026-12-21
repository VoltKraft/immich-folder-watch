# Reconstruct WiX from selected original files

**Internal rehearsal passed for both profiles.** A recipient can
regenerate the two existing WiX source selections without receiving
the unfiltered WiX TAR, its [debug runtime fixture](wix-burn-fixtures.md),
a prior selection, a compiler or any product archive. This requires
authorized access to the selected original texts, the MIT text and the
pinned project recipes. No external recipient, transfer permission,
native compilation or MSI binding was tested by this comparison.

| Profile | Original WiX texts | Recreated ZIP | Outstanding scope |
| --- | ---: | --- | --- |
| `cli` | 857 | 860 texts and two records, including 142 native source files among the texts | Rehearse the direct binder. No DTF error corpus or full SDK projects. |
| `texts` | 1,028 | 1,032 texts and two records | Review rights to the [396 DTF messages](wix-dtf-history.md) and the [additional SDK inputs](wix-sdk-offline-e2845a6c.md) before any transfer. |

The [separate managed build](wix-dtf-trial.md#acquire-only-the-managed-originals)
can now fetch 787 original texts without the DTF message list. It changes one library. The direct
857-text trial produced the same 33 x64 CLI files in common.

The [reader](../../tools/rust-qa/prototype/msi/wix_selected_texts.py)
can recover either set from the [direct Git input](#acquire-selected-originals-directly-from-git).
The older operator preparation uses the authenticated selections to
choose paths and reads file contents from the pinned upstream TAR. Each
ZIP contains the unmodified originals including `LICENSE.TXT` and
`OSMFEULA.txt`. Neither contains an icon, compiled resource, test
executable, modified generator, generated configuration or prior receipt.
Each profile has its own whole-archive digest. The recipient recreates
the generator edit, notice-preserving redirects and SimpleJson notice.
The larger profile also expands the SDK properties and reproduces the
message table for comparison. The historical SDK and excluded icon
digests are reference values. They cannot demonstrate possession.

## Acquire selected originals directly from Git

A recipient can now obtain either original ZIP from the public WiX
repository without a producer ZIP, a source TAR or an artifact account.
The [Git reader](../../tools/rust-qa/prototype/msi/wix_git_texts.py)
requests one commit and its trees from GitHub. It checks that no file
objects arrived, verifies the complete tree listing and pins the exact
paths **before** requesting file contents. It then checks all stored
blob IDs, reads the original bytes without a checkout, validates the
text profile and compares the finished ZIP with the original SHA-256.
Shared contents explain the difference between paths and Git objects.

| Profile | Paths | Distinct blobs | Upstream paths omitted out of 4,620 |
| --- | ---: | ---: | ---: |
| `cli` | 857 | 856 | 3,763 |
| `texts` | 1,028 | 1,025 | 3,592 |

Use Linux x64, Python 3.12 or 3.13, Git 2.56.1 with partial fetch
support, Bash, tar, curl, Info-ZIP and GNU coreutils. Use a verified
LF checkout of `324dd26d4fe8dc1b1bd752b756627876f421bd07` for this
two-profile recipe, HTTPS access to GitHub and a private
filesystem supporting hard links. Set `profile` to `cli` or `texts`.
Prepare a new directory for each. Only the project recipes and license
are needed from this checkout. The 38-file recipe list is unchanged.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
area=$(mktemp -d)
mkdir "$area/project"
echo "f76ab187df5b9ed2880fd47c99e4c63f20590db4d92390be501bb1d02d380b73  $m/wix-recipes.sha256" | sha256sum --strict -c -
sha256sum --strict --quiet -c "$m/wix-recipes.sha256"
echo "bc48158619d7d2672d77b1c92024bd596c6c8cae22ad654fc584e701d701a947  $m/wix_selected_texts.py" | sha256sum --strict -c -
echo "1ff3a2ab08fea27d48fe5cb4c5a9b5c4428321fa4cb16ce66210aa68faa1d0cc  $m/wix_git_texts.py" | sha256sum --strict -c -
python3 -IB -m unittest discover -s "$m" -p test_wix_git_texts.py
(cut -c67- "$m/wix-recipes.sha256"; echo "$m/wix_selected_texts.py"; echo "$m/wix_git_texts.py") | tar -cf - -T - | tar -C "$area/project" -xf -
cd "$area"
curl -fsSL --proto '=https' --proto-redir '=https' https://raw.githubusercontent.com/dotnet/standard/18a36291e48808fa7ef2d00a764ceb1ec95645a5/LICENSE.TXT -o LICENSE.TXT
echo "18647d26bc4c4d892a5fd29de1264d10906b3124cafa98313300ff300441c7f0  LICENSE.TXT" | sha256sum --strict -c -
python3 -IB "project/$m/wix_git_texts.py" "$profile" "$profile-originals.zip"
```

Git warns twice that a partial repository may lack some objects.
The two inventory checks disable automatic fetching. Stop on any error,
unsupported filtering or unexpected object. The checks measure what
Git stored in these trials. They cannot prevent a server ignoring a
filter from sending additional data. Keep the acquisition private.

Disconnect before recovery. From the same directory regenerate the
adapted sources, including the separate SimpleJson attribution.

```bash
set -euo pipefail
umask 077
m=project/tools/rust-qa/prototype/msi
python3 -IB "$m/wix_selected_texts.py" recover "$profile" "$profile-originals.zip" LICENSE.TXT "$profile.zip"
unzip -p "$profile.zip" notices/SimpleJson.txt > SimpleJson.txt
echo "1e3f04dc8eeee0f139a152dfe12d2c06d4596121859a214a6ce023913b4961e3  SimpleJson.txt" | sha256sum --strict -c -
sha256sum "$profile-originals.zip" "$profile.zip"
```

Compare both hashes with the [disconnected checks](#disconnected-recipient-check).
For the [selected SDK](wix-sdk-selected.md#prepare-separate-inputs)
use the `texts` directory as `stage`. Acquire the icon separately.
The regenerated ZIP is for comparison. Keep `SimpleJson.txt`, the
originals, their licenses and evidence of any changes together.

On December 21 both interpreters acquired both profiles using public
HTTPS, no Git credentials and separate temporary repositories. Both
offline recovery runs reproduced the original and adapted ZIP hashes.
The Git route avoids asking an operator to supply WiX texts. It cannot
prove historical delivery, permission to redistribute any file or
continued access. Record the actual source directions, availability
and [recipient trial](recipient-sdk-e2845a6c.md) separately.

## Operator preparation

Use Linux x64, Bash, Python 3.12 or 3.13, GNU coreutils, unzip and tar, a
private local filesystem with hard links and 300 MiB free. Start from
the LF observer checkout at `81caf17b` or a verified successor. Use
the original WiX 6.0.2 TAR as `wix` and the [verified pair](wix-upstream-e2845a6c.md#run-disconnected)
as directory `both`. Use the [pinned MIT license text](wix-upstream-e2845a6c.md#prepare-on-linux-x64)
as `mit`. Keep both selections separate. Prepare only the needed
profile for an individual rehearsal.

```bash
set -euo pipefail
umask 077
m=tools/rust-qa/prototype/msi
stage=$(mktemp -d)
mkdir "$stage/project"
echo "f76ab187df5b9ed2880fd47c99e4c63f20590db4d92390be501bb1d02d380b73  $m/wix-recipes.sha256" | sha256sum --strict -c -
echo "bc48158619d7d2672d77b1c92024bd596c6c8cae22ad654fc584e701d701a947  $m/wix_selected_texts.py" | sha256sum --strict -c -
sha256sum --strict -c "$m/wix-recipes.sha256"
(cut -c67- "$m/wix-recipes.sha256"; echo "$m/wix_selected_texts.py") | tar -cf - -T - | tar -C "$stage/project" -xf -
python3 -IB -m unittest discover -s "$m" -p test_wix_selected_texts.py
for profile in cli texts
do
  python3 -IB "$m/wix_selected_texts.py" prepare "$profile" "$wix" "$both/$profile.zip" "$stage/$profile-originals.zip"
done
unzip -p "$both/cli.zip" notices/SimpleJson.txt > "$stage/SimpleJson.txt"
echo "1e3f04dc8eeee0f139a152dfe12d2c06d4596121859a214a6ce023913b4961e3  $stage/SimpleJson.txt" | sha256sum --strict -c -
unzip -p "$both/texts.zip" notices/SimpleJson.txt | cmp - "$stage/SimpleJson.txt"
echo "18647d26bc4c4d892a5fd29de1264d10906b3124cafa98313300ff300441c7f0  $mit" | sha256sum --strict -c -
```

Expect four tests and the input counts above. Preserve the license
text unchanged. Keep `SimpleJson.txt` beside either set of originals
before any authorized transfer. The original header names The Outercurve
Foundation and points to MIT. The separate file adds the full permission
and warranty text. A later reconstruction cannot establish delivery of
that notice. Both operator selections yielded identical bytes. The
project files include their own license. Check the
[operator decision](wix-operator-e2845a6c.md#two-different-source-obligations)
before any disclosure. This staging operation grants no permission.
The original archive and both operator references stay private.

## Disconnected recipient check

Repeat separately on fresh systems with ordinary permissions. Provide
only `project/`, the chosen `cli-originals.zip` or `texts-originals.zip`
together with `SimpleJson.txt` and the MIT text as `LICENSE.TXT`.
Verify the recipe files against the
independently obtained list and reader pins above. Set `profile` to
`cli` or `texts` and start in that directory. The output must be new.

```bash
set -euo pipefail
umask 077
export HOME=$(mktemp -d)
export PATH=/usr/bin:/bin LANG=C.UTF-8
case "$profile" in
  cli) input=0c4e37054eccc5e752fe4e984018d60950c9ad0dff1ff8c0e4c3d3a90321af30
       result=e52099d7133a925ddc0265bb5a6331b2c5f8a57d08f1f7ae63d5373fb36fa4da ;;
  texts) input=4177110fafde8b6c805b6243bb638d585350322a43b0a62e25642768fedaa162
         result=1c4cdea2f957c260a0224ca4969cc0220332911d886b13bec1be1380670cf00e ;;
  *) exit 2 ;;
esac
echo "$input  $profile-originals.zip" | sha256sum --strict -c -
echo '1e3f04dc8eeee0f139a152dfe12d2c06d4596121859a214a6ce023913b4961e3  SimpleJson.txt' | sha256sum --strict -c -
m=project/tools/rust-qa/prototype/msi
python3 -IB "$m/wix_selected_texts.py" recover "$profile" "$profile-originals.zip" LICENSE.TXT "$profile.zip"
echo "$result  $profile.zip" | sha256sum --strict -c -
unzip -p "$profile.zip" notices/SimpleJson.txt | cmp - SimpleJson.txt
```

Both Python versions produced the same pinned ZIPs in separate Linux
profile namespaces with networking disabled. Expect 862 or 1,034
members and false values for approval, independent receipt and SDK build.
The CLI output can feed the [helper comparison](wix-upstream-e2845a6c.md#run-disconnected).
For the full historical file selection, use the [additional icon and
regenerated DTF resource](wix-sdk-selected.md) in a separate trial.
The 1,028 texts plus the icon reproduced 161 SDK paths in Linux.
For the original tool follow the [Windows VM procedure](wix-sdk-offline-e2845a6c.md#build-in-the-windows-vm)
with its additional authorized inputs. Record the fresh 179-file SDK,
the [native MSI trials](windows-recipient-e2845a6c.md#repeat-native-binding-without-earlier-commits)
and the actual source access separately from the [26-file comparison](recipient-record-e2845a6c.md#public-reconstruction-records).
Neither selection alone establishes complete Corresponding Source for
the product. Confirm the exact historical modifications and build
scripts, accessible host prerequisites, compatible grants and delivery
to each actual recipient under the [source duties](source-duties-e2845a6c.md).
