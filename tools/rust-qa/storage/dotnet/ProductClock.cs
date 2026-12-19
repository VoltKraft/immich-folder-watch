using System.Security.Cryptography;
using System.Text.Json;
using ImmichFolderWatch.Core.Services;
using Microsoft.Data.Sqlite;

namespace ImmichFolderWatch.StorageAssessment;

internal static class ProductClock
{
    internal static async Task RunAsync(string directory, string phase)
    {
        var root = CasingCases.ArtifactDirectory(directory);
        if (phase is not ("first" or "second" or "read" or "race-csharp") ||
            await File.ReadAllTextAsync(Path.Combine(root, "qa.marker")) != "ifw-account-clock-v1" ||
            !File.Exists(Path.Combine(root, "state.db")))
            throw new ArgumentException("Expected the existing synthetic account clock database.");
        var (os, arch) = CasingCases.NativeTarget();
        var store = new SqliteSyncStateStore(Path.Combine(root, "state.db"));
        await store.InitializeAsync();
        using var ops = JsonDocument.Parse(await File.ReadAllBytesAsync(Path.Combine(root, phase + ".json")));
        var values = new List<long?>();
        foreach (var op in ops.RootElement.EnumerateArray())
        {
            var scope = op.GetProperty("scope").GetString()!;
            if (op.TryGetProperty("ticks", out var ticks))
            {
                var time = new DateTimeOffset(ticks.GetInt64(), TimeSpan.Zero);
                if (op.TryGetProperty("offset", out var offset))
                    time = time.ToOffset(TimeSpan.FromMinutes(offset.GetInt32()));
                if (phase == "race-csharp")
                {
                    File.Open(Path.Combine(root, "race-csharp.ready"), FileMode.CreateNew).Dispose();
                    await WaitForAsync(Path.Combine(root, "start"));
                    File.Open(Path.Combine(root, "race-csharp.attempt"), FileMode.CreateNew).Dispose();
                    try
                    {
                        await store.RecordSuccessfulSyncAsync(scope, time);
                        throw new InvalidDataException("Shipping clock operation bypassed the held reservation.");
                    }
                    catch (SqliteException ex) when (ex.SqliteErrorCode is 5 or 6)
                    {
                        var pending = Path.Combine(root, "race-csharp.pending");
                        await File.WriteAllTextAsync(pending,
                            ex.SqliteErrorCode.ToString(System.Globalization.CultureInfo.InvariantCulture));
                        File.Move(pending, Path.Combine(root, "race-csharp.busy"));
                    }
                    await WaitForAsync(Path.Combine(root, "retry"));
                }
                await store.RecordSuccessfulSyncAsync(scope, time);
            }
            values.Add((await store.GetLastSuccessfulSyncAsync(scope))?.UtcTicks);
        }
        SqliteConnection.ClearAllPools();
        static string Digest(string path) => Convert.ToHexStringLower(SHA256.HashData(File.ReadAllBytes(path)));
        Console.WriteLine(JsonSerializer.Serialize(new { os, arch, runtime = Environment.Version.ToString(),
            assembly = Digest(typeof(ProductClock).Assembly.Location), core = Digest(typeof(SqliteSyncStateStore).Assembly.Location), values }));
    }

    private static async Task WaitForAsync(string signal)
    {
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(120));
        while (!File.Exists(signal))
            await Task.Delay(10, deadline.Token);
    }
}
