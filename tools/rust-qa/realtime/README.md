# Native realtime assessment

This standalone RW-02 workspace exercises a Rust Engine.IO v4 and Socket.IO v5 client
over real loopback connections. It uses the application's bounded framing and
`ifw-http` crates with the optional `realtime` feature. Cargo runs the unit
tests of the shared library and the standalone executable separately. The x64
Windows compiler archives both test executables for the local guest. Python supplies synthetic peers and receives the observations. The assessment
build has no profile loader, file operations or production Immich endpoint.

The runner copies the project `LICENSE` before acquisition and records
its hash among both inputs and outputs. Keep the output private. Check
third-party notices, compiler rights and source access separately. See
[earlier Windows copies](../../../docs/rust/delayed-assessments.md#windows-transport-programs).

## Standalone transport notices

Keep `transport-notices.zip` with the private compiler result and
all copies of the probe, including those in desktop assessment archives.
The runner creates it after verifying the standalone graph and before
copying any Windows program. It contains the project license, the two
additional decoder grants, original crate notices including hyper-util,
`graph.json` and build source directions. The source link identifies
the recorded Git revision. Check every `sourceFiles` entry against
the exact checkout and keep any local changes separately. Include
the Rust sources of all local Cargo packages. Earlier receipts
omitted the six `ifw-legacy/src` files even though the HTTP
adapter uses the timestamp module. Check the [19 historical
records](../../../docs/rust/operator-inventory.md#missing-local-source-hashes)
separately. Preserve the
original hyper-util archive and patch with the result.

Run `python3 -B tools/rust-qa/realtime/test_project_license.py` from the
repository root. Expect four tests. After a private native build set
`output` to the runner's output directory. With Python 3.12 or 3.13 run

```bash
python3 -IB - "$output" <<'PYTHON'
import hashlib, json, pathlib, sys, zipfile
root = pathlib.Path(sys.argv[1])
record = json.loads((root / "result.json").read_bytes())
path = root / "transport-notices.zip"
assert record["passed"] and hashlib.sha256(path.read_bytes()).hexdigest() == record["outputs"][path.name]
for source in pathlib.Path("rust/crates/ifw-legacy/src").rglob("*.rs"):
    assert hashlib.sha256(source.read_bytes()).hexdigest() == record["sourceFiles"][source.as_posix()]
with zipfile.ZipFile(path) as z:
    assert z.testzip() is None and z.read("LICENSE") == (root / "LICENSE").read_bytes()
    graph = json.loads(z.read("graph.json"))
    assert graph == json.loads((root / "graph.json").read_bytes()) and graph["target"] == record["target"]
    for package in graph["packages"]:
        for name, pin in package.get("notices", {}).items():
            member = "crates/{name}-{version}/".format(**package) + name
            assert hashlib.sha256(z.read(member)).hexdigest() == pin
    for name, pin in record["decoderUpstreamNotices"].items():
        assert hashlib.sha256(z.read("upstream-notices/" + name)).hexdigest() == pin
    print(graph["target"], record["inputs"]["verifiedNotices"])
PYTHON
```

Expect 206 crate notices on Windows x64, 212 on Windows ARM64 and
210 on each Linux target. Check the two decoder grants separately.
The archive covers the standalone dependency graph. It includes build
dependencies and cannot establish the exact linked set, the HTTP
workspace test dependencies, compiler rights, the completeness of
native credits or actual recipient access. Earlier uploads keep their
own evidence. Check each [source route](../../../docs/rust/source-duties-e2845a6c.md#check-the-route-available-to-the-recipient)
before any delivery.

## Settings connection check

The native runner also calls `access_check.py` with the release executable.
It starts private HTTP and TLS peers, sends 17 scenarios through the Rust
connection checker and writes `access-check.json`. The receipt records
the actual request paths, matches on the synthetic key and product user
agent, TLS handshakes and whether the redirect target received a connection.
For an inconclusive album query it records the authenticated POST to
`assets`, checks its two multipart delimiters against the quoted boundary
and verifies that the request contains no form fields or file data.
One case verifies that the client refuses a non-ASCII API key before opening
a connection.
The x64 Windows compiler archives the inputs for the same check in the local
guest. [Draft-bound connection decisions](../../../docs/rust/acceptance.md#reachability-and-first-key-check-on-the-apply-draft).

The shared test server requires TLS 1.2 or later on every listener, including
the tunneled TLS listener and the separate peers for normalized drafts.

## Running the native assessment

Run on each native host from the repository root with the pinned Rust 1.100.0
compiler, Cargo, rustfmt and Clippy on PATH. Use Python 3.11 or newer and a
native C compiler/linker. Windows uses a Visual Studio development environment.
The ring build also requires Clang on Windows ARM64. The OpenSSL CLI generates
the temporary synthetic CA and server certificate. On Windows, the driver also
recognizes the standard Git for Windows installation of OpenSSL.

```text
python tools/rust-qa/realtime/run.py x86_64-unknown-linux-gnu --output artifacts/rust/realtime-native/x86_64-unknown-linux-gnu
```

Replace the target with `aarch64-unknown-linux-gnu`, `x86_64-pc-windows-msvc` or
`aarch64-pc-windows-msvc` on its native machine. Use an empty output directory.
The runner uses `artifacts/rust/realtime-cargo` by default. Supply `--cargo-home DIR`
to select another isolated cache and `--offline` after fetching the locked archives.
The native runner verifies the active compiler/host, locked target graph, archive
and unpacked source bytes, notice evidence, formatting, unit tests, Clippy, release
build and 39 shared wire scenarios. Four cases exercise namespace refusal
on the first join or after losing an established transport, with polling
and WebSocket peers. [Shipping comparison](../../../docs/rust/rw02-realtime-transport.md#server-rejects-a-namespace-join).
Each platform also runs five HTTPS
and five explicitly enabled HTTP proxy cases. Windows adds two HTTP routing
cases and two system-provider selection controls. Linux adds four platform
trust cases and five named HTTP Basic proxy cases for explicitly enabled plaintext.
The latter compare the initial anonymous request, the challenge and its single
retry for REST, polling and WebSocket CONNECT. The controls exercise an incorrect
password for all requests or just the tunnel, a different authentication scheme
and an exact-host bypass. The Linux HTTP Digest cases verify the absolute
GET/POST target, the CONNECT authority, shared nonce counts and the original
entity bytes for `auth-int`. [Signed comparison and native evidence](../../../docs/rust/rw02-linux-basic-proxy.md#digest-for-explicitly-enabled-http-origins).
Eight Linux HTTPS cases additionally require the actual Basic challenge from
the anonymous CONNECT before an authenticated tunnel, and exercise refusal,
later changed challenges, wrong server identity, origin-issued 407, a redirect
and a direct bypass. The separate paired references use the signed Linux assemblies. [Linux Basic proxy comparison](../../../docs/rust/rw02-linux-basic-proxy.md). Two strict polling peers accept only the
Socket.IO namespace derived by the shipping client from an escaped API URL.
They check CONNECT, the authenticated album request and DISCONNECT for the
root and a named namespace. [Signed reference and expected packets](../../../docs/rust/rw02-realtime-transport.md#escaped-api-paths-and-socketio-namespaces).

The runner reconstructs hyper-util 0.1.21 from its pinned registry archive
before Cargo resolves the workspace. Two source files expose the selected
proxy's original CONNECT challenge on the connection error. The ordinary TLS
stack still validates the origin. In offline mode the archive must exist in
the isolated Cargo cache or `artifacts/rust/realtime-sources`. The runner
verifies all 62 compiler files and the original MIT notice before building.
[HTTPS reference, source and native evidence](../../../docs/rust/rw02-linux-tls-basic-proxy.md).

The standalone probe builds the ordinary HTTP adapter with its gzip, deflate
and Brotli metadata readers. The [decoder source review](../workspace-http/content-decoders.json)
pins the eight additional archives. The runner compares their native Cargo
source files with those archives and retains the two separately supplied
upstream grants in `upstream-notices/`. The standalone normal/build graph
contains 122 packages on Windows x64, 125 on Windows ARM64 and 123 on each
Linux architecture.

The combined benchmark implements its own HTTP client. Its graph comparison
checks the complete standalone graph first, then asks Cargo to prune the
two decoder roots from the standalone comparison. Each
`<target>.realtime.json` in the combined run records both counts and the
eight packages removed from that comparison. Shared packages still enter
the benchmark through dependencies that actually use them, including the GUI.

After abrupt loss of an upgraded connection the peer expects the next
request to open a WebSocket without the old SID. It sends a fresh
Engine.IO OPEN and verifies the masked namespace join and second event.
The named case checks a WebSocket ping before the OPEN. On a refused or
redirected direct reconnect, the peer checks the transport of the next
request. A polling-only control retires the first SID and observes a
second polling session. The HTTPS redirect case uses the isolated test CA.
Another named reconnect keeps both original OPEN packets and omits
`maxPayload` in each, matching the shipping client's accepted input.

After the namespace join on the opening polling transport, an upgrading client
pauses polling. The peer queues the namespace acknowledgement and events until
the client completes the WebSocket probe and sends the upgrade packet. The
refusal cases return an HTTP redirect, HTTP 503 or a WebSocket close before
admission. They check that the client starts no SID-bound poll or new session,
delivers no event and continues authenticated REST inventory requests. A stalled
probe checks inventory progress and timely cancellation, and a polling-only
control exercises cancellation of an outstanding GET.
The peer records the namespace disconnect
for an established polling or WebSocket session. On WebSocket it also checks
the normal close code, the reason and completion of the reply. Two stop controls
withhold the namespace acknowledgement or the WebSocket close reply.
Two further peers send close code 1001 once the root or named namespace
has delivered an event. They check the masked close reply, end of the TCP
stream and subsequent authenticated inventory requests.
The TLS controls use a fresh private CA,
one server certificate for the loopback endpoint and one for a different
loopback address. The latter must complete no HTTP requests. The peer records
the incoming TLS ClientHello separately from HTTP requests. The test uses
only synthetic credentials and its own temporary trust files.

The four Linux repeats exercise the default platform verifier used by
the adapter when no application root is supplied. Each child has its own
temporary home, `SSL_CERT_FILE` and `SSL_CERT_DIR`. Two positive controls
trust the issuer only in the bundle or only in the hashed directory.
Both must complete an authenticated REST read and a WebSocket subscription.
An unrelated issuer and a wrong endpoint
name must stop at the TLS handshake. The private bundle and directory
are removed with the rest of the fixture.

The HTTPS proxy cases run the ordinary REST, polling and WebSocket
requests against a fixed loopback origin. A second listener accepts CONNECT
only for that authority and serves the test TLS endpoint on the accepted
socket. It rejects credential headers on CONNECT and records whether the
inner client completed the TLS handshake. Both paths check the synthetic
API header at the origin.
The child receives case-specific proxy settings and the fixture's expected
numeric proxy address. The suite exercises proxy use, the `NO_PROXY`
exception, precedence of `https_proxy`, and rejection of a foreign CA and
an incorrect endpoint identity.
[Shipping client and Rust observations](../../../docs/rust/rw02-realtime-transport.md#linux-proxy-selection-for-rest-and-realtime).

When plaintext HTTP is explicitly enabled, the fixture sends REST and
polling requests to the selected HTTP proxy in absolute form. To open a
WebSocket it first sends CONNECT for the configured origin, then sends the
authenticated upgrade in origin form through that tunnel. The adapter resolves the
proxy hostname when it opens the socket. A native unit test connects to a
loopback listener by name and verifies its CONNECT request. The observer checks
the request lines, synthetic API header placement, bypass, rejection of
redirects at either handshake, and a second WebSocket connection after a
dropped session. On the reconnect the peer sends the first WebSocket frame
with the upgrade response and observes its pong.

On Windows the probe reads the process environment through Win32's
case-insensitive names. A protocol-specific variable takes precedence over
`ALL_PROXY`. In a CGI environment the HTTP group uses `ALL_PROXY` when
available. `NO_PROXY` applies to both groups. A usable proxy for just one
group selects the environment provider for both, giving the other group a
direct route. The native HTTP cases exercise that direct route and the CGI
fallback. The native HTTPS priority case supplies mixed-case names and a
competing listener. If every proxy value is absent or unusable, .NET selects
the Windows system provider. The environment-only fixture reports this
boundary and avoids consulting the desktop's proxy or PAC settings.
[.NET 10 Windows environment selection](https://github.com/dotnet/runtime/blob/v10.0.12/src/libraries/System.Net.Http/src/System/Net/Http/SocketsHttpHandler/HttpEnvironmentProxy.Windows.cs)
and [system provider selection](https://github.com/dotnet/runtime/blob/v10.0.12/src/libraries/System.Net.Http/src/System/Net/Http/SocketsHttpHandler/SystemProxyInfo.Windows.cs).

`result.json` records each step, source and artifact hashes. `graph.json` contains
the full selected feature graph, original inputs and notices. `sessions.json`
records per-scenario HTTP and Socket.IO observations and elapsed process lifetimes.
The Windows result directory includes the exact executable run against the peers.
The runner fails on a changed reviewed graph or unexpected source files. The
compact, sorted-key JSON encoding of each target inventory is pinned in
`inputs.json`. A dependency change requires a fresh source and license review.

### Windows x64 on the local test guest

On a Windows x64 compiler host, append `--build-only` to the `run.py` command.
Cargo compiles the release probe and the Rust unit executable. The result
directory contains both binaries, their SHA256 values, the compiler checks
and the hashes of the source inputs. Preserve this directory as the build artifact.

On the local Windows x64 guest, use a native x64 Python 3.11 or later,
OpenSSL on PATH, the complete Actions artifact ZIP and a source export from
the recorded commit on the guest's NTFS volume. Supply the full commit and the independently retrieved
Actions artifact digest. Run the guest command from the checkout.

```powershell
python tools/rust-qa/realtime/guest.py --archive $BuildZip --archive-sha256 $ActionsDigest --head $Commit --source-root $Source --output $Result
```

The guest verifies the archive, source and binary hashes before starting the
unit executable and the loopback suite. Its separate receipt records the
OS, Python, compiler artifact, unit output and wire observations. An older
full-run archive that retained only the release probe permits a guest wire
replay. The receipt identifies that archive's missing unit executable.

Add `--system-proxy` on the provisioned local hypervisor guest `IFW-QA25` to test the current user's
Windows connection settings. This fixture saves the active WinINet options,
sets the proxy flags through WinINet, and verifies their restoration. It runs
HTTP and HTTPS sessions directly, through a named proxy, with literal,
wildcard and `<local>` bypasses, with protocol-specific endpoints, and with
a competing environment proxy. With auto-detection enabled on the offline
guest, WinHTTP reports that it could not discover a script. Both HTTP and HTTPS
then use the direct route. An explicit PAC URL returns `AutomaticProxy` before
the first origin request. An unhandled manual proxy chain
returns `SystemProxy`. The reference covers a single named relay, lowercase
`http=` and `https=`, exact and wildcard host entries and `<local>`. Other protocol
groups, mixed-case scheme labels and multi-server failover are unqualified. The probe reads the active connection when creating
the transport. Live refresh and failover between multiple proxies remain open.

The binary forbids unsafe Rust. Its separate Windows-only library wraps
`WinHttpGetIEProxyConfigForCurrentUser`, `WinHttpDetectAutoProxyConfigUrl`
and the IP Helper unicast table for
`<local>`. The caller owns each returned UTF-16 string and releases it
with `GlobalFree`. IP Helper allocates its table for release with `FreeMibTable`.
The bindings use the previously reviewed `windows-sys` 0.61.2 archive and its
MIT license branch. The Windows target graph adds the WinHTTP, IpHelper and
Ndis modules and their NetworkManagement parent. The system libraries are
`winhttp.dll`, `kernel32.dll` and `iphlpapi.dll`. The four resolved inventories,
archive checksums and original notice hashes are in `inputs.json`.
[Microsoft's WinHTTP allocation contract](https://learn.microsoft.com/en-us/windows/win32/api/winhttp/nf-winhttp-winhttpgetieproxyconfigforcurrentuser)
and [unicast table contract](https://learn.microsoft.com/en-us/windows/win32/api/netioapi/nf-netioapi-getunicastipaddresstable).

## Windows x64 crypto object reconstruction

The ring package includes NASM input, generator scripts and the preassembled COFF
objects used on this target. For independent offline verification, use Perl,
GNU objcopy with PE support, Python 3.12 or newer and NASM 2.13.03. Its published
source archive SHA-256 is `812ecfb0dcbc5bd409aaa8f61c7de94c5b8752a7b00c632883d15b2ed6452573`.
The build-only tool uses BSD-2-Clause. The exact archive and license checksums
are available in [Buildroot's distribution record](https://github.com/buildroot/buildroot/blob/2018.05/package/nasm/nasm.hash).

The verified Linux reconstruction built NASM from an extracted source directory
using the following commands in an isolated environment with GCC and GNU make.

```sh
./configure CFLAGS="-O2 -std=gnu11"
make -j4 nasm CFLAGS="-O2 -std=gnu11 -fwrapv -fno-common"
```

Run the comparison with the NASM executable, original locked crate and evidence
directory of this assessment.

```sh
python tools/rust-qa/realtime/rebuild-ring.py \
  --archive /path/to/ring-0.17.14.crate --nasm /path/to/nasm \
  --output artifacts/rust/realtime-native/ring-x64.json
```

The script compares the generated assembly and all link-relevant bytes, including
executable and unwind sections, relocations and linker symbols. It strips debug
sections containing build paths and normalizes the COFF header timestamp. The
result records separate original-object, assembly and normalized-object hashes.

See the [transport assessment](../../../docs/rust/rw02-realtime-transport.md)
for the native observations, dependency disposition and remaining scope.
