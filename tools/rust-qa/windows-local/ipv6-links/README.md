# Two IPv6 link-local interface indices on Windows

The Windows observer checks the saved URL with a numeric zone on each of
two independent links. Both peers use `fe80::a` on TCP port 28473. The observer compares the Rust worker with
the 3.0.4 connection action twice. One reader loads the three unchanged
managed assemblies from the signed Linux Flatpak. The other loads the
corresponding files from the original Windows MSI. The managed file hashes
differ between those builds. The original Windows MSI and WPF application
were reported as `NotSigned` by Windows. Both readers use the native
Windows .NET runtime and report the hashes of the assemblies actually loaded.
[Original Windows installer evidence](../desktop-connection/README.md#migrate-the-original-windows-service-profile)

## Prepare the peer and guest inputs

Run the following command on the Windows VM host to check its network
namespaces and TAP support. It opens and closes both peers. Each namespace
has its own TAP descriptor and loopback device and has no default route.

```sh
python3 -B tools/rust-qa/windows-local/ipv6-links/links.py --check-host
```

For the media input, use the Windows x64 `shipping-worker.json`,
`msi-worker.zip` and `runtime.zip` distributed with the December 3 queue
comparison. Use the extracted signed 3.0.4 Flatpak payload, .NET SDK
10.0.401, and the current Windows x64 portable ZIP with its matching
double-build receipt. The output must be a new directory.

```sh
python3 -B tools/rust-qa/windows-local/ipv6-links/prepare.py \
  "$shipping_directory" "$signed_flatpak_payload" "$dotnet_sdk" \
  "$windows_zip" "$windows_receipt" "$new_media_directory"
```

## Observe the future guest trial

The ordinary Windows supervisor starts with `-nic none`. Complete standard
account provisioning and the verified Visual C++ runtime installation before
attaching adapters. The dedicated caller needs to reserve two PCIe root ports
on the Q35 machine and attach the two test NICs after provisioning. For this
purpose `links.isolated_links()` supplies both pre-opened Linux TAP descriptors
and the two expected MAC addresses. Use the QEMU TAP descriptor backend,
without a network setup script, bridge, host interface, NAT or forwarding.
Keep each peer alive through the guest report. Never substitute the desktop
host's ordinary network.

Mount the verified input read-only. In the disposable `ifw-ui` account,
run `guest.py --output "$env:LOCALAPPDATA\ipv6-link-result.json"` using the
guest's Python. It requires the two expected adapters, an empty default route
table and a direct connection. Each valid index must send the 12 connection
requests to its own peer. An unassigned index must fail without a request at
either peer. Each reader checks the saved YAML produced by the packaged Rust
worker. Windows uses the interface number as the zone for a link-local address.
[Microsoft Winsock documentation](https://learn.microsoft.com/en-us/windows/win32/winsock/link-local-and-site-local-addresses-2)

The Linux host peer check and preparation of the two readers have been
exercised. Windows guest execution, the QEMU hotplug driver and final
collection alongside a normal Windows shutdown remain pending.
