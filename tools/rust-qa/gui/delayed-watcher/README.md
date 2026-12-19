# Registering after the watcher exports its object

Run the ordinary native GUI and its paired inventory worker on a private X11
display and session bus. The fixture hides the first window, then gives a
separate peer the StatusNotifierWatcher name. The peer exports a test control
at `/Observer` immediately. It exports the actual SNI object at
`/StatusNotifierWatcher` only when the observer has seen an initial unknown
object, interface or method reply on the wire and held the object back for at least two
seconds. The current GUI must make multiple attempts during that interval.

The private watcher acknowledges registration from the elected application.
It reads the registered item's menu, finds the ordinary English Open GUI and
Quit entries and clicks both through D-Bus. Open must remap the same X11
window with its original GUI and inventory child alive. While hidden, the
child must inventory a second synthetic file. Quit must release the
application bus name, exit the original child, and leave the display empty.

Build native inputs with the [GUI compiler](../../build-gui-probe.py) and the
[worker builder](../../performance/build_worker.py). From the repository root
run the following on Fedora or the native Ubuntu test host. Each invocation
needs a fresh output directory.

```sh
python3 -B tools/rust-qa/gui/delayed-watcher/run.py \
  --subject artifacts/rust/performance/subjects/plasma-native \
  --output artifacts/rust/gui-run/delayed-watcher
```

For the retained Fedora control, select the previously built pair containing
ELF `8701338776267200c277de2dc7a7f73969716509e0dcc6f9524770531524aeaa`.
The observer waits for the same controlled export after the first wire error,
then checks for five seconds that the old GUI never registers. It closes the
control through the ordinary application Quit action.

```sh
python3 -B tools/rust-qa/gui/delayed-watcher/run.py --historical-control \
  --subject artifacts/rust/performance/subjects/ordinary-accesskit-fedora-worker-01 \
  --output artifacts/rust/gui-run/delayed-watcher-control
```

`inputs.json` identifies the native binaries, compiler inputs and observers.
`bus.log` records the unique peer addresses, requests and corresponding replies.
`result.json` records the export delay, registration and menu serials, GUI
and worker identities, window observations and final drain.
