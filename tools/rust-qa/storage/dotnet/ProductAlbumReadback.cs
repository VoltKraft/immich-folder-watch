using System.Diagnostics;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using ImmichFolderWatch.Core.Models;
using ImmichFolderWatch.Core.Services;
using Microsoft.Data.Sqlite;
using Microsoft.Extensions.Logging.Abstractions;

namespace ImmichFolderWatch.StorageAssessment;

internal static class ProductAlbumReadback
{
    internal static async Task RunAsync(string writer, string reader, string destination)
    {
        var (os, arch) = CasingCases.NativeTarget();
        await CasingCases.WithFreshDirectoryAsync(destination, async staging =>
        {
            var results = new List<object>();
            foreach (var mode in new[] { "sensitive", "insensitive" })
                results.Add(await CompareAsync(staging, os, mode, writer, reader));
            var result = new { os, arch, writerSha256 = Hash(writer), readerSha256 = Hash(reader), cases = results };
            await File.WriteAllTextAsync(Path.Combine(staging, "result.json"), JsonSerializer.Serialize(result));
        });
    }

    private static async Task<object> CompareAsync(string staging, string os, string mode, string writer, string reader)
    {
        var database = Path.Combine(staging, mode + ".db");
        await RunRustAsync(writer, database, os, mode);
        var original = Hash(database);
        var workingCopy = Path.Combine(staging, mode + "-csharp.db");
        File.Copy(database, workingCopy);
        using var fixture = JsonDocument.Parse(await File.ReadAllBytesAsync(
            Path.Combine("rust/tests/fixtures/legacy", os, "sqlite", mode + ".expected.json")));
        var expected = fixture.RootElement;
        var account = expected.GetProperty("Account").GetString()!;
        var other = expected.GetProperty("OtherAccount").GetString()!;
        var source = expected.GetProperty("Source").GetString()!;
        var store = new SqliteSyncStateStore(workingCopy, NullLogger<SqliteSyncStateStore>.Instance, mode == "sensitive");
        Task<string?> Lookup(string scope, string name) => store.GetOwnedAlbumAsync(scope, source, name, default);
        if (await Lookup(account, "MOVED") != "album-exact-id" || await Lookup(account, "SAVED") != "album-new-id" ||
            await Lookup(account, "Straße") != null || await Lookup(account, "REMOVED") != null ||
            await Lookup(other, "Other") != "album-other")
            throw new InvalidDataException("The shipping store did not recognize the Rust ownership changes.");
        if (!(await store.GetSourceEntriesAsync(account, source)).SequenceEqual(
                expected.GetProperty("Entries").Deserialize<List<SyncStateEntry>>()!) ||
            !(await store.GetTimestampRepairsAsync(account, source)).SequenceEqual(
                expected.GetProperty("Repairs").Deserialize<List<SyncTimestampRepair>>()!) ||
            await store.GetLastSuccessfulSyncAsync(account) != expected.GetProperty("LastSuccessfulSyncUtc").GetDateTimeOffset())
            throw new InvalidDataException("An album operation changed transfer history or pending repairs.");

        // Exact-ID removal must preserve the binding until the same account explicitly revokes it.
        await store.RemoveOwnedAlbumAsync(account, source, "MOVED", "different-id", default);
        if (await Lookup(account, "MOVED") != "album-exact-id")
            throw new InvalidDataException("A mismatched album ID removed the Rust binding.");
        await store.RevokeAlbumOwnershipAsync(account, default);
        await store.SaveOwnedAlbumAsync(other, source, "RETURNED", "returned-by-csharp", default);
        var returned = Path.Combine(staging, mode + "-returned.db");
        using (var from = new SqliteConnection(new SqliteConnectionStringBuilder { DataSource = workingCopy, Mode = SqliteOpenMode.ReadOnly, Pooling = false }.ToString()))
        using (var to = new SqliteConnection(new SqliteConnectionStringBuilder { DataSource = returned, Pooling = false }.ToString()))
        {
            from.Open();
            to.Open();
            from.BackupDatabase(to);
            using var command = to.CreateCommand();
            command.CommandText = "PRAGMA journal_mode=DELETE";
            if (!string.Equals(command.ExecuteScalar() as string, "delete", StringComparison.OrdinalIgnoreCase))
                throw new InvalidDataException("Failed to detach the returned SQLite backup.");
        }
        SqliteConnection.ClearAllPools();
        var readback = await RunRustAsync(reader, "--all-tables", returned);
        var before = await RunRustAsync(reader, "--all-tables", database);
        var beforeRows = before.Split('\n', StringSplitOptions.RemoveEmptyEntries);
        var afterRows = readback.Split('\n', StringSplitOptions.RemoveEmptyEntries);
        bool Album(string row) => row.StartsWith("album\t", StringComparison.Ordinal);
        if (!beforeRows.Where(row => !Album(row)).SequenceEqual(afterRows.Where(row => !Album(row))))
            throw new InvalidDataException("The returned snapshot changed rows outside album ownership.");
        string Hex(string value) => Convert.ToHexStringLower(Encoding.UTF8.GetBytes(value));
        var bindings = afterRows.Where(Album).Select(row => row.Split('\t')).ToArray();
        var control = beforeRows.Where(Album).Single(row => row.EndsWith("\t" + Hex("album-other"), StringComparison.Ordinal));
        var fixtureAlbums = expected.GetProperty("Snapshot").GetProperty("Tables").EnumerateArray()
            .Single(t => t.GetProperty("Name").GetString() == "owned_albums");
        var controlKey = fixtureAlbums.GetProperty("Rows").EnumerateArray()
            .Single(row => row[0].GetString() == other && row[3].GetString() == "album-other")[1].GetString()!;
        if (beforeRows.Count(Album) != 3 || bindings.Length != 2 || !afterRows.Contains(control) ||
            !bindings.Any(row => row.Length == 6 && row[2] == Hex(other) && row[3] == Hex(controlKey)
                && row[4] == Hex("RETURNED") && row[5] == Hex("returned-by-csharp")) ||
            Hash(database) != original)
            throw new InvalidDataException("The Rust reader did not recover the exact C# album bindings.");
        await File.WriteAllTextAsync(Path.Combine(staging, mode + "-returned.tsv"), readback);
        return new { mode, original, returnedSha256 = Hash(returned), rustBindings = beforeRows.Count(Album), returnedBindings = bindings.Length };
    }

    private static async Task<string> RunRustAsync(string executable, params string[] arguments)
    {
        var start = new ProcessStartInfo(Path.GetFullPath(executable)) { RedirectStandardOutput = true };
        foreach (var argument in arguments) start.ArgumentList.Add(argument);
        using var process = Process.Start(start) ?? throw new InvalidOperationException("Could not run Rust executable.");
        var output = await process.StandardOutput.ReadToEndAsync();
        await process.WaitForExitAsync();
        if (process.ExitCode != 0) throw new InvalidDataException($"Rust executable returned {process.ExitCode}.");
        return output;
    }

    private static string Hash(string path)
    {
        using var file = File.OpenRead(path);
        return Convert.ToHexStringLower(SHA256.HashData(file));
    }
}
