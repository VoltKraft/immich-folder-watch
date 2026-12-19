// Read CLI metadata without loading any library from the inspected folder.
using System;
using System.Collections.Generic;
using System.IO;
using System.Reflection.Metadata;
using System.Reflection.PortableExecutable;
using System.Text.Json;

if (args.Length != 1)
{
    throw new ArgumentException("Expected a single directory of assemblies.");
}

var assemblies = new SortedDictionary<string, object>(StringComparer.Ordinal);
foreach (var path in Directory.EnumerateFiles(args[0]))
{
    var extension = Path.GetExtension(path);
    if (!extension.Equals(".dll", StringComparison.OrdinalIgnoreCase) &&
        !extension.Equals(".exe", StringComparison.OrdinalIgnoreCase))
    {
        continue;
    }

    using var stream = File.OpenRead(path);
    using var reader = new PEReader(stream);
    if (!reader.HasMetadata)
    {
        continue;
    }

    var metadata = reader.GetMetadataReader();
    var assembly = metadata.GetAssemblyDefinition();
    var references = new SortedDictionary<string, string>(StringComparer.Ordinal);
    var refTokens = new SortedDictionary<string, string>(StringComparer.Ordinal);
    foreach (var handle in metadata.AssemblyReferences)
    {
        var reference = metadata.GetAssemblyReference(handle);
        references.Add(metadata.GetString(reference.Name), reference.Version.ToString());
        var refToken = reference.GetAssemblyName().GetPublicKeyToken() ?? Array.Empty<byte>();
        refTokens.Add(metadata.GetString(reference.Name), Convert.ToHexStringLower(refToken));
    }

    var token = assembly.GetAssemblyName().GetPublicKeyToken() ?? Array.Empty<byte>();
    assemblies.Add(metadata.GetString(assembly.Name), new
    {
        version = assembly.Version.ToString(),
        token = Convert.ToHexStringLower(token),
        refs = references,
        refTokens
    });
}

Console.WriteLine(JsonSerializer.Serialize(assemblies));
