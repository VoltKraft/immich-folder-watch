# Orca in the packaged GNOME editor

Use the extracted Linux x64 portable package, including its worker,
`REVISION.txt` and `SHA256SUMS`. Choose a fresh output directory per run.
The [observer](gnome_reader.py) reuses the [private desktop](../performance/linux.py)
and [speech fixture](../gui/screen_reader.py). It requires Bubblewrap,
GNOME Shell, Mutter, AT-SPI, Python GObject bindings, Xvnc or Xvfb for
the private session helper, Mesa lavapipe, Orca and Speech Dispatcher
with its eSpeak NG module and ALSA output.

```sh
python3 -B -m unittest discover -s tools/rust-qa/prototype -p 'gnome_reader_tests.py'
for language in en de; do
  python3 -B tools/rust-qa/prototype/gnome_reader.py \
    --exe "$package/immich-folder-watch" --language "$language" \
    --output "$checks/orca-$language" || exit 1
done
```

Each run uses its own home, network namespace, session bus, Wayland
compositor, AT-SPI registry and audio file. The editor follows the
requested locale. Orca retains `C.UTF-8`, so it speaks English roles with
the application's localized field names. The observer opens Connection
through AT-SPI and focuses the URL field. Two native Tab presses move to
the protected API key and then its reveal checkbox. Three synthetic
keystrokes must produce three masked echoes and one, two and three
bullets in the accessible text. The checkbox must remain off.

The observer checks the ordered Orca speech requests and non-silent PCM
from the traversal, discards the draft, waits for a clean exit and
compares the saved settings byte for byte. Only `result.json` persists.
This covers the unpacked editor's Connection controls. It leaves the
installed Flatpak and other pages for separate checks.
