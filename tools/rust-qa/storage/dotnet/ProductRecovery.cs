using System.Globalization;
using System.Security.Cryptography;
using System.Text.Json;
using ImmichFolderWatch.Core.Configuration;
using ImmichFolderWatch.Core.Services;
using Microsoft.Data.Sqlite;
using Microsoft.Extensions.Logging.Abstractions;

namespace ImmichFolderWatch.StorageAssessment;

internal static class ProductRecovery
{
    // Reopen a disposable copy of the actual Rust generation through both shipping readers.
    internal static async Task ReadAsync(string directory, string mode)
    {
        var root = CasingCases.ArtifactDirectory(directory);
        if (mode is not ("sensitive" or "insensitive") ||
            await File.ReadAllTextAsync(Path.Combine(root, "qa.marker")) != "ifw-recovery-profile-v1")
            throw new ArgumentException("Expected the synthetic recovery copy.");
        var (os, arch) = CasingCases.NativeTarget();
        var fixturePath = Path.Combine("rust/tests/fixtures/legacy", os, "sqlite", mode + ".expected.json");
        using var fixture = JsonDocument.Parse(await File.ReadAllBytesAsync(fixturePath));
        var db = Path.Combine(root, "sync-state.db");
        if (!File.Exists(db)) throw new InvalidDataException("Missing restored database.");
        var config = new AppConfigLoader().LoadForEditing(Path.Combine(root, "config.yaml"));
        var store = new SqliteSyncStateStore(db, NullLogger<SqliteSyncStateStore>.Instance, mode == "sensitive");
        await store.InitializeAsync();
        var account = fixture.RootElement.GetProperty("Account").GetString()!;
        var source = fixture.RootElement.GetProperty("Source").GetString()!;
        var entries = await store.GetSourceEntriesAsync(account, source);
        var marker = entries.Single(e => e.RelativePath == "download.bin");
        var clock = await store.GetLastSuccessfulSyncAsync(account);
        SqliteConnection.ClearAllPools();
        static string Hash(string path) => Convert.ToHexStringLower(SHA256.HashData(File.ReadAllBytes(path)));
        Console.WriteLine(JsonSerializer.Serialize(new { os, arch, runtime = Environment.Version.ToString(),
            assembly = Hash(typeof(ProductRecovery).Assembly.Location), core = Hash(typeof(SqliteSyncStateStore).Assembly.Location),
            language = config.Localization.Language, sources = config.Watch.Sources.Count, entries = entries.Count,
            bytes = marker.FileSize, history = clock?.ToString("O", CultureInfo.InvariantCulture) }));
    }
}
