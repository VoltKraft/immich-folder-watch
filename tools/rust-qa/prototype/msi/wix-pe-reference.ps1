# Read the five numbers absent in the four reviewed windows-sys modules from an installed Linux .NET 10 reference assembly as data.
param(
    [Parameter(Mandatory=$true)] [string] $MetadataDll,
    [Parameter(Mandatory=$true)] [string] $Report
)
$ErrorActionPreference="Stop"
if ((Get-FileHash -LiteralPath $Report).Hash -ne '22aaca40285dce6b3f6d4ae35bb6f96e695892322e7a8a9fe08423189cc7d47a') {throw 'Different PE comparison'}
$expected = (Get-Content -LiteralPath $Report -Raw | ConvertFrom-Json).unavailableInComparedModules
if ((Get-FileHash -LiteralPath $MetadataDll).Hash -ne '92ec811516b768220cc41fb6a7197f7ba735f97b694716dfd1bfdf274078a90a') {throw 'Different reference assembly'}
$stream=[IO.File]::OpenRead((Resolve-Path -LiteralPath $MetadataDll))
$pe=[System.Reflection.PortableExecutable.PEReader]::new($stream)
$found=@{}
try {
    $r=[System.Reflection.Metadata.PEReaderExtensions]::GetMetadataReader($pe)
    foreach ($h in $r.TypeDefinitions) {
        $type=$r.GetTypeDefinition($h)
        if ($r.GetString($type.Name) -cne "Machine" -or $r.GetString($type.Namespace) -cne "System.Reflection.PortableExecutable") {continue}
        foreach ($id in $type.GetFields()) {
            $field=$r.GetFieldDefinition($id)
            $name=$r.GetString($field.Name)
            $key="IMAGE_FILE_MACHINE_" + $name.ToUpperInvariant()
            if ($null -eq $expected.$key) {continue}
            $constant=$r.GetConstant($field.GetDefaultValue())
            $raw=$r.GetBlobBytes($constant.Value)
            if ($constant.TypeCode.ToString() -cne 'UInt16' -or $raw.Length -ne 2) {throw 'Different type'}
            $value=[int]$raw[0] + 256 * [int]$raw[1]
            if ($expected.$key.value -ne $value -or $found.ContainsKey($key)) {throw 'Unexpected value or duplicate'}
            $found[$key]=[ordered]@{field=$name; value=$value; wixLine=$expected.$key.wixLine}
        }
    }
} finally {
    $pe.Dispose()
    $stream.Dispose()
}
if ($found.Count -ne 5) {throw 'Incomplete reference'}
$found.Keys | Sort-Object | ForEach-Object {$found[$_]} | ConvertTo-Json -Compress
