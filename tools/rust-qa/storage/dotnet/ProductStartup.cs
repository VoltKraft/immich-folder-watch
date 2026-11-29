using System.Globalization;
using System.Security.Cryptography;
using System.Text.Json;
using ImmichFolderWatch.Core.Configuration;
using ImmichFolderWatch.Core.Models;
using ImmichFolderWatch.Core.Services;
using Microsoft.Data.Sqlite;

namespace ImmichFolderWatch.StorageAssessment;

internal static class ProductStartup
{
    internal static async Task RunAsync(string directory, string phase, string operation)
    {
        var root = CasingCases.ArtifactDirectory(directory);
        if (phase is not ("1" or "2") || operation is not ("reference" or "read") ||
            await File.ReadAllTextAsync(Path.Combine(root, "qa.marker")) != "ifw-recovery-profile-v1")
            throw new ArgumentException("Expected a marked synthetic startup profile.");
        var (os, arch) = CasingCases.NativeTarget();
        var mode = OperatingSystem.IsWindows() ? "insensitive" : "sensitive";
        using var fixture = JsonDocument.Parse(await File.ReadAllBytesAsync(
            Path.Combine("rust/tests/fixtures/legacy", os, "sqlite", mode + ".expected.json")));
        var profile = CasingCases.ArtifactDirectory(Path.Combine(root, "profile"));
        var config = new AppConfigLoader().Load(Path.Combine(profile, "config.yaml"));
        var account = SyncAccountScope.Create(config.Immich.ServerApiUrl, config.Immich.ApiKey);
        var other = fixture.RootElement.GetProperty("OtherAccount").GetString()!;
        var source = fixture.RootElement.GetProperty("Source").GetString()!;
        if (account != fixture.RootElement.GetProperty("Account").GetString())
            throw new InvalidDataException("Approved configuration and storage fixture refer to different accounts.");
        var db = Path.Combine(root, operation == "reference" ? "reference.db" : $"readback-{phase}.db");
        if (!File.Exists(db)) throw new FileNotFoundException("Expected an existing startup database.");
        var store = new SqliteSyncStateStore(db);
        await store.InitializeAsync();
        long? restored = null;
        int? expired = null;
        if (operation == "reference")
        {
            await store.RevokeAlbumOwnershipAsync(account, default);
            restored = (await store.GetLastSuccessfulSyncAsync(account))?.UtcTicks;
            var cutoff = DateTimeOffset.Parse("2024-02-29T03:06:05.1234567+00:00", CultureInfo.InvariantCulture);
            expired = await store.DeleteExpiredTombstonesAsync(phase == "1" ? cutoff : cutoff.AddTicks(1));
            if (phase == "1")
                await store.RecordSuccessfulSyncAsync(account, DateTimeOffset.Parse("2029-01-02T03:04:05.9999999+00:00", CultureInfo.InvariantCulture));
        }
        var activeClock = (await store.GetLastSuccessfulSyncAsync(account))?.UtcTicks;
        var otherClock = (await store.GetLastSuccessfulSyncAsync(other))?.UtcTicks;
        var activeAlbum = await store.GetOwnedAlbumAsync(account, source, "Straße", default);
        var otherAlbum = await store.GetOwnedAlbumAsync(other, source, "Other", default);
        var entries = await store.GetSourceEntriesAsync(account, source);
        var otherEntries = await store.GetSourceEntriesAsync(other, source);
        SqliteConnection.ClearAllPools();
        static string Hash(string file) => Convert.ToHexStringLower(SHA256.HashData(File.ReadAllBytes(file)));
        Console.WriteLine(JsonSerializer.Serialize(new { os, arch, runtime = Environment.Version.ToString(),
            assembly = Hash(typeof(ProductStartup).Assembly.Location), core = Hash(typeof(SqliteSyncStateStore).Assembly.Location),
            account, restored, expired, activeClock, otherClock, activeAlbum, otherAlbum, entries, otherEntries }));
    }
}
