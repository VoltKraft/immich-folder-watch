using System.Globalization;
using System.Security.Cryptography;
using System.Text.Json;
using System.Text.Json.Nodes;
using ImmichFolderWatch.Core.Models;
using ImmichFolderWatch.Core.Services;
using ImmichFolderWatch.LegacyScalarOracle;
using Microsoft.Data.Sqlite;
using Microsoft.Extensions.Logging.Abstractions;

namespace ImmichFolderWatch.StorageAssessment;

internal static class ProductSourceReads
{
    private static JsonNode Fields(SyncStateEntry row) => JsonSerializer.SerializeToNode(new
    {
        row.AccountScope, row.SourcePath, row.RelativePath, row.AssetId, row.AlbumName, row.FileSize,
        LastWriteTimeUtc = row.LastWriteTimeUtc.ToString("O", CultureInfo.InvariantCulture),
        Direction = (int)row.Direction, Status = (int)row.Status,
        LastSynchronizedAtUtc = row.LastSynchronizedAtUtc.ToString("O", CultureInfo.InvariantCulture),
        TombstoneExpiresAtUtc = row.TombstoneExpiresAtUtc?.ToString("O", CultureInfo.InvariantCulture)
    })!;

    internal static async Task RunAsync(string directory, string mode)
    {
        var root = CasingCases.ArtifactDirectory(directory);
        if (await File.ReadAllTextAsync(Path.Combine(root, "qa.marker")) != "ifw-source-reads-v1")
            throw new ArgumentException("Expected a marked synthetic source read fixture.");
        var (os, arch) = CasingCases.NativeTarget();
        static string Hash(string file) => Convert.ToHexStringLower(SHA256.HashData(File.ReadAllBytes(file)));
        var identity = new { os, arch, runtime = Environment.Version.ToString(),
            assembly = Hash(typeof(ProductSourceReads).Assembly.Location), core = Hash(typeof(SqliteSyncStateStore).Assembly.Location) };
        if (mode == "profile")
        {
            var profile = InvariantUppercaseProfile.Capture();
            Console.WriteLine(JsonSerializer.Serialize(new { identity, table = profile.TableSha256 }));
            return;
        }
        var database = Path.Combine(root, "csharp.db");
        if (!File.Exists(database)) throw new InvalidDataException("Missing synthetic source database.");
        var store = mode switch
        {
            "native" => new SqliteSyncStateStore(database),
            "sensitive" or "insensitive" => new SqliteSyncStateStore(database, NullLogger<SqliteSyncStateStore>.Instance, mode == "sensitive"),
            _ => throw new ArgumentException("Unknown fixture path mode.")
        };
        using var plan = JsonDocument.Parse(await File.ReadAllBytesAsync(Path.Combine(root, "cases.json")));
        var checkedCases = new List<string>();
        foreach (var q in plan.RootElement.EnumerateArray())
        {
            var scope = q.GetProperty("account").GetString()!;
            var source = q.GetProperty("source").GetString()!;
            JsonNode? value = null;
            string outcome;
            try
            {
                if (q.TryGetProperty("operation", out var operation) && operation.GetString() == "repairs")
                {
                    value = JsonSerializer.SerializeToNode(await store.GetTimestampRepairsAsync(scope, source));
                    outcome = "repairs";
                }
                else if (q.TryGetProperty("relative", out var relative))
                {
                    var entry = await store.GetAsync(scope, source, relative.GetString()!);
                    value = entry is null ? null : Fields(entry);
                    outcome = entry is null ? "missing" : "point";
                }
                else
                {
                    var entries = await store.GetSourceEntriesAsync(scope, source);
                    value = new JsonArray(entries.Select(Fields).ToArray());
                    outcome = "list";
                }
            }
            catch (FormatException) { outcome = "format"; }
            catch (JsonException) { outcome = "json"; }
            catch (ArgumentException) { outcome = "argument"; }
            var expected = q.GetProperty("shipping");
            if (expected.GetProperty("outcome").GetString() != outcome ||
                !JsonNode.DeepEquals(value, JsonNode.Parse(expected.GetProperty("value").GetRawText())))
                throw new InvalidDataException($"Shipping source read differs at fixture ordinal {checkedCases.Count}.");
            checkedCases.Add(outcome);
        }
        SqliteConnection.ClearAllPools();
        Console.WriteLine(JsonSerializer.Serialize(new { identity, outcomes = checkedCases }));
    }
}
