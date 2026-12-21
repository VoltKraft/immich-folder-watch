// Read the managed resource without loading or running the Windows assembly.
using System;
using System.IO;
using System.Linq;
using System.Reflection.Metadata;
using System.Reflection.PortableExecutable;
using System.Resources;

using var image = File.OpenRead(args[0]);
using var pe = new PEReader(image);
var metadata = pe.GetMetadataReader();
var item = metadata.GetManifestResource(metadata.ManifestResources.Single());
if (!item.Implementation.IsNil ||
    metadata.GetString(item.Name) != "WixToolset.Dtf.WindowsInstaller.Errors.resources")
    throw new InvalidDataException("Unexpected manifest entry");

var section = pe.PEHeaders.CorHeader.ResourcesDirectory;
var reader = pe.GetSectionData(section.RelativeVirtualAddress).GetReader(0, section.Size);
reader.Offset = checked((int)item.Offset);
var bytes = reader.ReadBytes(reader.ReadInt32());
if (!bytes.SequenceEqual(File.ReadAllBytes(args[1])))
    throw new InvalidDataException("Embedded resource differs");

using var entries = new ResourceSet(new MemoryStream(bytes));
if (entries.GetEnumerator().MoveNext() || entries.GetString("2864") != null || entries.GetString("0000") != null)
    throw new InvalidDataException("Unexpected message");
