    # Read the completed target trees only. The worker's host build script
    # has its own output directory and is not a target libc library.
    function Get-TargetArchiveFiles([string]$root, [string]$name) {
        $directory = Join-Path $root "x86_64-pc-windows-msvc\release\build\$name"
        $libraries = @(
            foreach ($slot in Get-ChildItem -LiteralPath $directory -Directory) {
                if ($slot.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Unexpected Cargo directory link.' }
                $out = Join-Path $slot.FullName 'out'
                if (Test-Path -LiteralPath $out -PathType Container) {
                    if ((Get-Item -LiteralPath $out).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Unexpected Cargo output link.' }
                    Get-ChildItem -LiteralPath $out -File -Filter '*.rlib'
                }
            }
        )
        if ($libraries.Count -ne 1) { throw "Expected one target archive for $name." }
        $lib = $libraries[0]
        $unit = $lib.Directory.Parent
        $stem = "$name-$($unit.Name)"
        if ($unit.Name -cnotmatch '^[0-9a-f]{16}$' -or $lib.Name -cne "lib$stem.rlib") {
            throw "Unexpected target archive name for $name."
        }
        $deps = Get-Item -LiteralPath (Join-Path $lib.DirectoryName "$stem.d")
        $record = Get-Item -LiteralPath (Join-Path $unit.FullName "fingerprint\lib-$name.json")
        foreach ($item in $lib, $deps, $record) {
            $limit = if ($item.Extension -eq '.rlib') { 16MB } else { 2MB }
            if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint -or $item.Length -le 0 -or $item.Length -gt $limit) {
                throw "Invalid target output for $name."
            }
        }
        if (-not [IO.File]::ReadAllText($deps.FullName).Contains($lib.Name + ':')) {
            throw "Missing target archive in dependency record for $name."
        }
        $files[$lib.FullName] = "$name.rlib"
        $files[$deps.FullName] = "$name.d"
        $files[$record.FullName] = "$name.json"
    }
    try {
        Get-TargetArchiveFiles 'C:\q\n\build\gui\t' 'presser'
        Get-TargetArchiveFiles 'D:\a\immich-folder-watch\immich-folder-watch\artifacts\rust\prototype-worker-build' 'libc'
    } catch {
        # Return the original build evidence even on observer failure.
        # The host independently requires all six files for this run.
        $port.WriteLine('IFW-COLD PROGRESS Cargo output observation incomplete')
    }
