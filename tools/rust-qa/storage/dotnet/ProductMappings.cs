using System.Security.Cryptography;
using System.Text.Json;
using ImmichFolderWatch.Core.Models;
using ImmichFolderWatch.Core.Services;
using Microsoft.Data.Sqlite;
using Microsoft.Extensions.Logging.Abstractions;

namespace ImmichFolderWatch.StorageAssessment;

internal static class ProductMappings
{
    internal static async Task RunAsync(string directory, string mode, string phase, string operation)
    {
        var root = CasingCases.ArtifactDirectory(directory);
        if (mode is not ("sensitive" or "insensitive") || phase is not ("first" or "second") ||
            operation is not ("write" or "read") || !File.Exists(Path.Combine(root, "state.db")) ||
            await File.ReadAllTextAsync(Path.Combine(root, "qa.marker")) != "ifw-mapping-operations-v1")
            throw new ArgumentException("Expected a marked synthetic mapping profile and a known phase.");
        var entries = JsonSerializer.Deserialize<SyncStateEntry[]>(await File.ReadAllBytesAsync(Path.Combine(root, phase + ".json")))
            ?? throw new InvalidDataException("Missing mapping requests.");
        var store = new SqliteSyncStateStore(Path.Combine(root, "state.db"), NullLogger<SqliteSyncStateStore>.Instance,
            pathsCaseSensitive: mode == "sensitive");
        var seen = new List<SyncStateEntry>();
        foreach (var entry in entries)
        {
            if (operation == "write") await store.UpsertAsync(entry);
            var actual = await store.GetAsync(entry.AccountScope, entry.SourcePath, entry.RelativePath);
            var expected = entry with
            {
                SourcePath = Path.TrimEndingDirectorySeparator(Path.GetFullPath(entry.SourcePath)),
                RelativePath = entry.RelativePath.Replace(Path.AltDirectorySeparatorChar, Path.DirectorySeparatorChar)
            };
            if (actual != expected) throw new InvalidDataException("Shipping mapped entry readback differs from the requested record.");
            seen.Add(actual);
        }
        SqliteConnection.ClearAllPools();
        var (os, arch) = CasingCases.NativeTarget();
        static string Hash(string path) => Convert.ToHexStringLower(SHA256.HashData(File.ReadAllBytes(path)));
        Console.WriteLine(JsonSerializer.Serialize(new { os, arch, runtime = Environment.Version.ToString(),
            assembly = Hash(typeof(ProductMappings).Assembly.Location), core = Hash(typeof(SqliteSyncStateStore).Assembly.Location),
            operation, seen }));
    }
}
