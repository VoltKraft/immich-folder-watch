# Namespace refusal on the stock Socket.IO server

From the repository root on Fedora x64, run the root and `/collection` comparison
against the retained Immich 3.4.2 server dependencies. It uses the original
`stock-socketio-01` package inventory and 3.0.4 assemblies, the matching
`direct-refusal-reference-02` manifest and the local SDK host. The before/after
native executables, compiler output and JSON receipts occupy the build directory.
The default build directory is
`artifacts/rust/realtime-assessment/namespace-refusal-57cd937`. Use a fresh
output directory.

```sh
python3 -B tools/rust-qa/realtime/stock-socketio/compare.py run \
  --output artifacts/rust/realtime-assessment/namespace-refusal-57cd937/stock-wire-polling-stop
python3 -B tools/rust-qa/realtime/stock-socketio/compare.py replay \
  artifacts/rust/realtime-assessment/namespace-refusal-57cd937/stock-wire-polling-stop
```

Each case creates its own Bubblewrap network namespace containing only loopback.
The server's ordinary namespace middleware rejects the first authenticated
connection. It admits any subsequent attempt and emits an album event. A TCP
relay saves the client's and server's original bytes. The default upgrade and
polling-only modes exercise the error through a real WebSocket frame and an
HTTP response, respectively. The earlier Rust executable provides the positive
control for a second admission on that same server.

A third scenario admits the original namespace and emits one album event. After
the completed upgrade, the server drops that WebSocket and refuses the next
direct join. Replay decodes the client’s masked WebSocket frames through Stop
and compares the exact namespace disconnect, close code and reason. In the
polling-only rejoin scenario the stock server sends a heartbeat every 650 ms.
Replay follows its second SID through PONGs, REST, the still-active polling
GET at Stop, the separate namespace disconnect POST and that POST’s exact
HTTP response on the original TCP connection.

The signed client and corrected executable each get a nine-second observation
window. Replay checks the received namespace name, the stock server's generated
error and corresponding wire bytes, later REST inventory, observed admissions,
event counts and exits. Each original receipt also retains transport and TCP
close events. For an initial polling refusal, replay checks the time the
original Engine.IO session closed. It also checks the Rust client’s explicit
Engine.IO close in a SID-bound polling POST. HTTP connections can still be
reused for REST. This fixture runs the stock Socket.IO stack with a synthetic application
middleware and REST route.
