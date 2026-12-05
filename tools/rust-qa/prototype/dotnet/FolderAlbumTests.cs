using System;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Security.Cryptography;
using System.Text.Json;
using ImmichFolderWatch.App.Shared.Models;
using ImmichFolderWatch.Core.Configuration;
using ImmichFolderWatch.Tests.Core.Models;
using Xunit;

internal static class FolderAlbumTests
{
    public static void Main()
    {
        var tests = new List<string>();
        var methods = typeof(WatchSourceItemTests).GetMethods()
            .Where(m => m.GetCustomAttribute<FactAttribute>() != null)
            .OrderBy(m => m.Name, StringComparer.Ordinal);
        foreach (var method in methods)
        {
            var examples = method.GetCustomAttributes<InlineDataAttribute>()
                .SelectMany(data => data.GetData(method)).ToArray();
            if (examples.Length == 0)
                examples = new[] { Array.Empty<object>() };
            foreach (var args in examples)
            {
                method.Invoke(new WatchSourceItemTests(), args);
                tests.Add(method.Name);
            }
        }

        var assemblies = new[] { typeof(WatchSourceItem).Assembly, typeof(WatchSourceSyncModes).Assembly }
            .ToDictionary(a => Path.GetFileName(a.Location),
                          a => Convert.ToHexStringLower(SHA256.HashData(File.ReadAllBytes(a.Location))));
        Console.WriteLine(JsonSerializer.Serialize(new { tests, assemblies }));
    }
}
