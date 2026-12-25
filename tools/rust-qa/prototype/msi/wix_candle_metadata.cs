// Compare only pinned Candle metadata. Never load the programs or resolve their dependencies.
using System;
using System.IO;
using System.Linq;
using System.Reflection.Metadata;
using System.Reflection.PortableExecutable;
using System.Security.Cryptography;

static string Digest(byte[] data) => Convert.ToHexStringLower(SHA256.HashData(data));

static void Require(bool ok, string detail)
{
    if (!ok) throw new InvalidDataException(detail);
}

static void Inspect(string folder, string name, string expected, bool vendor)
{
    var bytes = File.ReadAllBytes(Path.Combine(folder, name + ".bin"));
    Require(Digest(bytes) == expected, "Different " + name);
    using var stream = new MemoryStream(bytes, writable: false);
    using var image = new PEReader(stream);
    var reader = image.GetMetadataReader();
    var version = new Version(3, 0, 0, 0);
    Require(reader.GetAssemblyDefinition().Version == version && reader.MethodDefinitions.Count == 14,
            "Unexpected Candle assembly");

    var token = vendor ? "256B3414DFA97718" : "CE35F76FCDA82BAD";
    var references = reader.AssemblyReferences.Select(reader.GetAssemblyReference)
        .ToDictionary(r => reader.GetString(r.Name));
    foreach (var key in new[] { "wix", "wconsole" })
    {
        var reference = references[key];
        Require(reference.Version == version &&
                Convert.ToHexString(reader.GetBlobBytes(reference.PublicKeyOrToken)) == token,
                "Unexpected " + key + " reference");
    }
    var fileReference = reader.TypeReferences.Select(reader.GetTypeReference)
        .Any(t => reader.GetString(t.Namespace) == "System.IO" && reader.GetString(t.Name) == "File");
    Require(fileReference == vendor, "Different File type reference");

    var type = reader.TypeDefinitions.Select(reader.GetTypeDefinition)
        .Single(t => reader.GetString(t.Name) == "WixDistribution");
    var method = type.GetMethods().Select(reader.GetMethodDefinition)
        .Single(m => reader.GetString(m.Name) == "ReplacePlaceholders");
    var size = image.GetMethodBody(method.RelativeVirtualAddress).Size;
    var body = image.GetSectionData(method.RelativeVirtualAddress).GetContent(0, size).ToArray();
    var hash = Digest(body);
    Require(size == (vendor ? 461 : 382) && hash == (vendor
        ? "7e2c5fbfceb7e38c8962432a4a7864fb6220ef89205208d0a62d360ff4e253f7"
        : "1a4fa05ac3b24ef61ea7dcb47d41e23330e547caf005ffff82c89101ed52c520"), "Unexpected method body");

    var resource = reader.GetManifestResource(reader.ManifestResources.Single());
    Require(resource.Implementation.IsNil &&
            reader.GetString(resource.Name) == "Microsoft.Tools.WindowsInstallerXml.Tools.CandleStrings.resources",
            "Unexpected resource");
    var address = checked(image.PEHeaders.CorHeader.ResourcesDirectory.RelativeVirtualAddress + (int)resource.Offset);
    var buffer = image.GetSectionData(address).GetReader();
    var strings = Digest(buffer.ReadBytes(buffer.ReadInt32()));
    Require(strings == "17abbc2ba27b8a1a7dbdc3c97f1908df689bccd988fba53ffcce86082916d79e",
            "Unexpected string resource");
    Console.WriteLine($"{name} {token} System.IO.File={fileReference} {size} {hash} {strings}");
}

Inspect(args[0], "firegiant", "37d76de9e12d1db940a40875170e6232f8665da543ba3f20790e13581c99d1db", true);
Inspect(args[0], "wix311rtm", "afd7ea9be2c44dc8c7fd9f2d3e544a122d37de23b231d57f91e3287003c6abe4", false);
Inspect(args[0], "wix3111rtm", "3418187d75e6d39aea61405ab5ee2dec1288a385473093a19521d2a5ef42f903", false);
Inspect(args[0], "wix3112rtm", "4bf18bdeb2def1bdac54ef31197103c07716c94988724a23f92180d80261c347", false);
