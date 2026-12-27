# Window lifetime during Windows residency measurements

The `warm` desktop assessment samples resident private, image and mapped pages from the GUI process while the editor is visible, hidden and reopened. The native baseline executable and compiler receipt select the applicable window-lifetime observation. The result in `observed/result.json` records the original baseline and comparison image hashes, compiler receipts and baseline profile. [Native observer](observe.py) · [Compiler receipt selection](inputs.py)

| Baseline build | Residency case | Required native observation |
| --- | --- | --- |
| Ordinary ARM64 DX12 build with verified retained application sources | `ordinary-arm64-retained-residency` | The owned root hides, stays alive and shows again. The same preferred DX12 device serves all three samples and drains at Quit. |
| Explicit stock wgpu comparison build or a verified historical teardown build | `cold-residency` | The closed editor releases its renderer. Open creates a new DX12 generation. |

For the ordinary ARM64 case the observer reads the original `arm64-source.zip` and compiler stream, records the native residency samples and checks the original adapter, surface capability and presentation markers. The comparison's wait and allocator controls are disabled for that executable. The diagnostic `performance-residency` and `warm-residency` cases still use their separately compiled retained comparison image and query its device allocator. [Ordinary compiler profile](../gui/windows-arm64/README.md) · [Portable regression tests](test_residency.py)
