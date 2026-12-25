using System.Globalization;
using System.Security.Cryptography;
using System.Text.Json;
using ImmichFolderWatch.Core.Services;
using Microsoft.Data.Sqlite;
using Microsoft.Extensions.Logging.Abstractions;

namespace ImmichFolderWatch.StorageAssessment;

internal static class ProductInitialization
{
    internal static async Task CompareAsync(string directory, string phase)
    {
        var root = CasingCases.ArtifactDirectory(directory);
        if (phase is not ("1" or "2") ||
            await File.ReadAllTextAsync(Path.Combine(root, "qa.marker")) != "ifw-initialize-existing-v1")
            throw new ArgumentException("Expected a synthetic initialization comparison.");

        var (os, arch) = CasingCases.NativeTarget();
        var cases = new Dictionary<string, object>();
        foreach (var mode in new[] { "sensitive", "insensitive" })
        {
            var fixture = Path.Combine("rust/tests/fixtures/legacy", os, "sqlite", mode);
            using var profile = JsonDocument.Parse(await File.ReadAllBytesAsync(fixture + ".expected.json"));
            var account = profile.RootElement.GetProperty("Account").GetString()!;
            var source = profile.RootElement.GetProperty("Source").GetString()!;
            using var layouts = JsonDocument.Parse(await File.ReadAllBytesAsync(fixture + ".legacy-schema-cases.json"));
            foreach (var layout in layouts.RootElement.EnumerateArray())
            {
                var name = $"{mode}-{layout.GetProperty("Name").GetString()}";
                var expected = layout.GetProperty("ExpectedLastSuccessfulSyncUtc").GetString()!;
                foreach (var file in new[] { "reference.db", $"readback-{phase}.db" })
                {
                    var db = Path.Combine(root, name, file);
                    if (!File.Exists(db)) throw new FileNotFoundException("Missing original test copy.", db);
                    var store = new SqliteSyncStateStore(db, NullLogger<SqliteSyncStateStore>.Instance, mode == "sensitive");
                    await store.InitializeAsync();
                    var history = (await store.GetLastSuccessfulSyncAsync(account))?.ToString("O", CultureInfo.InvariantCulture);
                    var entries = await store.GetSourceEntriesAsync(account, source);
                    if (history != expected || entries.Count != 3)
                        throw new InvalidDataException($"Unexpected shipping readback for {name}/{file}.");
                    cases.Add($"{name}/{file}", new { history, entries = entries.Count });
                }
            }
        }
        SqliteConnection.ClearAllPools();
        static string Hash(string path) => Convert.ToHexStringLower(SHA256.HashData(File.ReadAllBytes(path)));
        var result = new { os, arch, phase, runtime = Environment.Version.ToString(), cases,
            assembly = Hash(typeof(ProductInitialization).Assembly.Location),
            core = Hash(typeof(SqliteSyncStateStore).Assembly.Location) };
        await using var output = new FileStream(Path.Combine(root, $"shipping-{phase}.json"), FileMode.CreateNew);
        await JsonSerializer.SerializeAsync(output, result);
    }
}
