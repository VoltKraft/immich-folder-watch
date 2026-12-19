using System.Security.Cryptography;
using System.Text.Json;
using ImmichFolderWatch.Core.Models;
using ImmichFolderWatch.Core.Services;
using Microsoft.Data.Sqlite;
using Microsoft.Extensions.Logging.Abstractions;

namespace ImmichFolderWatch.StorageAssessment;

internal static class ProductMappings
{
    private sealed record DeleteRequest(string AccountScope, string SourcePath, string RelativePath, bool ExpectedRemoved);

    internal static async Task RunAsync(string directory, string mode, string phase, string operation)
    {
        var root = CasingCases.ArtifactDirectory(directory);
        if (mode is not ("sensitive" or "insensitive") || phase is not ("first" or "second" or "delete") ||
            operation is not ("write" or "read") || !File.Exists(Path.Combine(root, "state.db")) ||
            await File.ReadAllTextAsync(Path.Combine(root, "qa.marker")) != "ifw-mapping-operations-v1")
            throw new ArgumentException("Expected a marked synthetic mapping profile and a known phase.");
        var store = new SqliteSyncStateStore(Path.Combine(root, "state.db"), NullLogger<SqliteSyncStateStore>.Instance,
            pathsCaseSensitive: mode == "sensitive");
        var (os, arch) = CasingCases.NativeTarget();
        static string Hash(string path) => Convert.ToHexStringLower(SHA256.HashData(File.ReadAllBytes(path)));
        if (phase == "delete")
        {
            var request = JsonSerializer.Deserialize<DeleteRequest>(await File.ReadAllBytesAsync(Path.Combine(root, "delete.json")))
                ?? throw new InvalidDataException("Missing mapping deletion request.");
            if (operation == "write" && await store.DeleteAsync(request.AccountScope, request.SourcePath, request.RelativePath) != request.ExpectedRemoved)
                throw new InvalidDataException("Shipping deletion returned an unexpected result.");
            if (await store.GetAsync(request.AccountScope, request.SourcePath, request.RelativePath) is not null)
                throw new InvalidDataException("The deleted mapping is still present.");
            SqliteConnection.ClearAllPools();
            Console.WriteLine(JsonSerializer.Serialize(new { os, arch, runtime = Environment.Version.ToString(),
                assembly = Hash(typeof(ProductMappings).Assembly.Location), core = Hash(typeof(SqliteSyncStateStore).Assembly.Location),
                operation, absent = true, removed = operation == "write" ? (bool?)request.ExpectedRemoved : null }));
            return;
        }
        var entries = JsonSerializer.Deserialize<SyncStateEntry[]>(await File.ReadAllBytesAsync(Path.Combine(root, phase + ".json")))
            ?? throw new InvalidDataException("Missing mapping requests.");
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
        Console.WriteLine(JsonSerializer.Serialize(new { os, arch, runtime = Environment.Version.ToString(),
            assembly = Hash(typeof(ProductMappings).Assembly.Location), core = Hash(typeof(SqliteSyncStateStore).Assembly.Location),
            operation, seen }));
    }
}
