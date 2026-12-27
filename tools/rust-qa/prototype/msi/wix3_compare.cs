// Build string-only resources and inspect public metadata without executing the compared DLLs.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Resources;
using System.Security.Cryptography;
using System.Text;
using System.Xml.Linq;

if (args[0] == "resx")
{
    var items = XDocument.Load(args[1]).Root.Elements("data").ToList();
    using var writer = new ResourceWriter(args[2]);
    foreach (var item in items)
    {
        if (item.Attribute("type") != null || item.Attribute("mimetype") != null)
            throw new InvalidDataException("Expected plain strings");
        writer.AddResource(item.Attribute("name").Value, item.Element("value").Value.ReplaceLineEndings("\r\n"));
    }
    return;
}

static string Digest(byte[] raw) => Convert.ToHexStringLower(SHA256.HashData(raw));

static void Surface(string root, string refs)
{
    var paths = Directory.GetFiles(refs, "*.dll").Concat(Directory.GetFiles(root, "*.dll"));
    using var metadata = new MetadataLoadContext(new PathAssemblyResolver(paths), "mscorlib");
    foreach (var name in new[] {"Microsoft.Deployment.WindowsInstaller", "Microsoft.Deployment.Resources", "wix"})
    {
        var assembly = metadata.LoadFromAssemblyPath(Path.GetFullPath(Path.Combine(root, name + ".dll")));
        var api = new List<string>();
        foreach (var type in assembly.GetExportedTypes())
        {
            api.Add(type.FullName);
            var flags = BindingFlags.Public | BindingFlags.Instance | BindingFlags.Static | BindingFlags.DeclaredOnly;
            foreach (var member in type.GetMembers(flags))
                api.Add(type.FullName + " " + member.MemberType + " " + member);
        }
        api.Sort(StringComparer.Ordinal);
        var digest = Digest(Encoding.UTF8.GetBytes(string.Join("\n", api)));
        Console.WriteLine($"{name} {api.Count} {digest}");
        if (name != "wix") continue;
        foreach (var key in assembly.GetManifestResourceNames().Order(StringComparer.Ordinal))
        {
            using var stream = assembly.GetManifestResourceStream(key);
            using var data = new MemoryStream();
            stream.CopyTo(data);
            digest = Digest(data.ToArray());
            Console.WriteLine($"{key} {data.Length} {digest}");
        }
    }
}

Surface(args[0], args[1]);
