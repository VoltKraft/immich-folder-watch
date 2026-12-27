# Holding the installed Linux apphost during a launch

This Linux qualification uses the signed 3.0.4 Flatpak command and a disposable
user installation. The offline desktop and release inputs follow the
[installed launch comparison](../../../../docs/rust/rw01-installed-packages.md).
The namespace mounts only the pinned public Platform and GL extension read-only.
It imports the release bundle into a fresh OSTree repository on private tmpfs.

Run on a native Linux x64 or ARM64 desktop with the matching release inputs and
reviewed runtimes. Choose a new output directory for every run.

```sh
python3 -B tools/rust-qa/instance/flatpak-apphost/check.py \
  --output artifacts/rust/flatpak-apphost/fresh-run
```

The observer verifies the release signature, ordinary command symlink, ELF
machine, signed file bytes and running editor inode. While the first editor owns
that executable, the observer requests a non-truncating write-only open. After
ordinary Quit it takes the same handle, attempts two ordinary launches using
separate runtime directories and the same settings, and checks the kernel's
`exec` error directly. Upon releasing the handle, it verifies that both launch
paths open the editor, each exits normally, the inode and bytes match, and the
private ref can be removed. The observer never writes through the executable
handle. `result.json` retains errno values, the filesystem, mode, effective
capabilities, process and window observations. `evidence.sha256` covers the
raw launch logs, release signature, observer sources and result.

Qualification applies to that executable on the observed deployment. Other
installed branches, other executable inodes, a separately hosted managed
assembly, package replacement during the guard, and an active sync worker
require separate evidence. An inaccessible or immutable deployment cannot
supply this handle. Kernel policy can also change executable-write exclusion
on pre-content-watched filesystems.
[Kernel change and rationale](https://kernel.googlesource.com/pub/scm/linux/kernel/git/jack/linux-fs/+/0357ef03c94ef835bd44a0658b8edb672a9dbf51).
