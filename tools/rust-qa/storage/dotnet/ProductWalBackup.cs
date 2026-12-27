using System.Diagnostics;
using System.Security.Cryptography;
using System.Text.Json;
using ImmichFolderWatch.Core.Models;
using ImmichFolderWatch.Core.Services;
using Microsoft.Data.Sqlite;
using Microsoft.Extensions.Logging.Abstractions;

namespace ImmichFolderWatch.StorageAssessment;

internal static class ProductWalBackup
{
    internal static async Task RunAsync(string writer, string destination)
    {
        var (os, arch) = CasingCases.NativeTarget();
        await CasingCases.WithFreshDirectoryAsync(destination, async staging =>
        {
            var cases = new List<object>();
            foreach (var mode in new[] { "sensitive", "insensitive" })
                cases.Add(await CompareAsync(writer, os, mode, Path.Combine(staging, mode)));
            await File.WriteAllTextAsync(Path.Combine(staging, "result.json"), JsonSerializer.Serialize(
                new { os, arch, writerSha256 = Hash(writer),
                    oracleSha256 = Hash(typeof(ProductWalBackup).Assembly.Location),
                    coreSha256 = Hash(typeof(SqliteSyncStateStore).Assembly.Location), cases }));
        });
    }

    private static async Task<object> CompareAsync(string writer, string os, string mode, string root)
    {
        Directory.CreateDirectory(root);
        var copies = Path.Combine(root, "copies");
        if (OperatingSystem.IsWindows()) Directory.CreateDirectory(copies);
        else Directory.CreateDirectory(copies, UnixFileMode.UserRead | UnixFileMode.UserWrite | UnixFileMode.UserExecute);
        await File.WriteAllTextAsync(Path.Combine(root, "qa.marker"), "ifw-product-wal-qa-v1");
        var fixture = Path.Combine("rust/tests/fixtures/legacy", os, "sqlite", mode);
        using var reference = JsonDocument.Parse(await File.ReadAllBytesAsync(fixture + ".expected.json"));
        var fields = reference.RootElement;
        string Value(string key) => fields.GetProperty(key).GetString()!;
        var account = Value("Account");
        var source = Value("Source");
        var expected = fields.GetProperty("Entries").Deserialize<List<SyncStateEntry>>()!;
        var repair = fields.GetProperty("Repairs")[0].Deserialize<SyncTimestampRepair>()!;
        var updated = repair.OriginalEntry with { AssetId = "ifw-post-pin", LastWriteTimeUtc = repair.LastWriteTimeUtc };
        var oldTime = fields.GetProperty("LastSuccessfulSyncUtc").GetDateTimeOffset().AddDays(1);
        var newTime = oldTime.AddTicks(1);
        var database = Path.Combine(root, "state.db");
        using var keeper = new SqliteConnection(new SqliteConnectionStringBuilder { DataSource = database, Pooling = false }.ToString());
        keeper.Open();
        using (var init = keeper.CreateCommand())
        {
            init.CommandText = await File.ReadAllTextAsync(fixture + ".sql");
            init.ExecuteNonQuery();
            init.CommandText = "PRAGMA journal_mode=WAL";
            if ((string?)init.ExecuteScalar() != "wal") throw new InvalidDataException("Expected a WAL writer.");
            init.CommandText = "PRAGMA wal_autocheckpoint=0; PRAGMA wal_checkpoint(TRUNCATE)";
            init.ExecuteNonQuery();
        }
        var baseline = await CaptureAsync(root, "baseline");
        var mainSha = baseline.MainSha;
        SqliteSyncStateStore Store(string file) => new(file, NullLogger<SqliteSyncStateStore>.Instance, mode == "sensitive");
        var shipping = Store(database);
        await shipping.RecordSuccessfulSyncAsync(account, oldTime);
        await shipping.SaveOwnedAlbumAsync(account, source, "Backup", "before-pin", default);
        var before = await CaptureAsync(root, "before");
        var beforeWal = before.WalSha;
        var beforeSize = before.WalLength;
        if (beforeSize <= 32 || before.MainSha != mainSha) throw new InvalidDataException("Expected committed changes only in WAL.");
        var first = await SnapshotAsync(writer, root, 1, async () =>
        {
            await shipping.CompleteTimestampRepairAsync(repair, updated);
            await shipping.RecordSuccessfulSyncAsync(account, newTime);
            await shipping.RemoveOwnedAlbumAsync(account, source, "Backup", "before-pin", default);
            await shipping.SaveOwnedAlbumAsync(account, source, "Backup", "after-pin", default);
        });
        var after = await CaptureAsync(root, "after");
        var afterWal = after.WalSha;
        var afterSize = after.WalLength;
        if (afterWal == beforeWal || afterSize <= beforeSize || after.MainSha != mainSha)
            throw new InvalidDataException("Expected the concurrent shipping commits in later WAL frames.");
        var second = await SnapshotAsync(writer, root, 2, () => Task.CompletedTask);
        async Task<string> Check(string snapshot, bool completed)
        {
            var digest = Hash(snapshot);
            var copy = Path.Combine(root, completed ? "shipping-after.db" : "shipping-before.db");
            File.Copy(snapshot, copy);
            if (Hash(copy) != digest) throw new InvalidDataException("The shipping copy differs from the snapshot.");
            var store = Store(copy);
            var entries = await store.GetSourceEntriesAsync(account, source);
            var repairs = await store.GetTimestampRepairsAsync(account, source);
            if (!entries.SequenceEqual(expected.Select(e => completed && e == repair.OriginalEntry ? updated : e)) ||
                !(completed ? repairs.Count == 0 : repairs.SequenceEqual(new[] { repair })) ||
                await store.GetLastSuccessfulSyncAsync(account) != (completed ? newTime : oldTime) ||
                await store.GetOwnedAlbumAsync(account, source, "Backup", default) != (completed ? "after-pin" : "before-pin") ||
                await store.GetOwnedAlbumAsync(Value("OtherAccount"), source, "Other", default) != "album-other" ||
                Hash(snapshot) != digest)
                throw new InvalidDataException("Shipping store read back an incorrect pinned snapshot.");
            return digest;
        }
        var pinnedSha = await Check(first, false);
        var laterSha = await Check(second, true);
        SqliteConnection.ClearAllPools();
        keeper.Close();
        if (pinnedSha == laterSha) throw new InvalidDataException("Two distinct commits produced the same backup.");
        return new { mode, fixtureSha256 = Hash(fixture + ".sql"), mainSha, beforeWal, beforeSize, afterWal, afterSize, pinnedSha, laterSha };
    }

    private sealed record Captured(string MainSha, string? WalSha, long WalLength);

    // SQLite owns the writer process's POSIX record locks. Use a separate
    // process for every raw read or copy of the live database and its WAL.
    private static async Task<Captured> CaptureAsync(string root, string phase)
    {
        var start = new ProcessStartInfo(Environment.ProcessPath!) { RedirectStandardOutput = true };
        foreach (var arg in new[] { typeof(ProductWalBackup).Assembly.Location, "--capture-product-wal", root, phase })
            start.ArgumentList.Add(arg);
        using var process = Process.Start(start) ?? throw new InvalidOperationException("Could not start the generation observer.");
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(30));
        try
        {
            var json = await process.StandardOutput.ReadToEndAsync(deadline.Token);
            await process.WaitForExitAsync(deadline.Token);
            if (process.ExitCode != 0) throw new InvalidDataException("The generation observer failed.");
            return JsonSerializer.Deserialize<Captured>(json) ?? throw new InvalidDataException("Missing WAL generation receipt.");
        }
        finally
        {
            if (!process.HasExited) { process.Kill(entireProcessTree: true); await process.WaitForExitAsync(); }
        }
    }

    internal static void Capture(string root, string phase)
    {
        if (phase is not ("baseline" or "before" or "after") ||
            !Path.GetFullPath(root).StartsWith(Path.GetFullPath("artifacts/rust") + Path.DirectorySeparatorChar,
                OperatingSystem.IsWindows() ? StringComparison.OrdinalIgnoreCase : StringComparison.Ordinal) ||
            File.ReadAllText(Path.Combine(root, "qa.marker")) != "ifw-product-wal-qa-v1")
            throw new ArgumentException("Expected a marked synthetic WAL fixture.");
        var source = Path.Combine(root, "state.db");
        var mainSha = Hash(source);
        if (phase == "baseline")
        {
            Console.Write(JsonSerializer.Serialize(new Captured(mainSha, null, 0)));
            return;
        }
        var wal = source + "-wal";
        var walSha = Hash(wal);
        var dir = Directory.CreateDirectory(Path.Combine(root, "original-" + phase));
        var copy = Path.Combine(dir.FullName, "state.db");
        CopyShared(source, copy);
        CopyShared(wal, copy + "-wal");
        if (Hash(copy) != mainSha || Hash(copy + "-wal") != walSha || Hash(source) != mainSha || Hash(wal) != walSha)
            throw new InvalidDataException("The captured generation differs from the idle SQLite writer.");
        Console.Write(JsonSerializer.Serialize(new Captured(mainSha, walSha, new FileInfo(wal).Length)));
    }

    private static async Task<string> SnapshotAsync(string writer, string root, int sequence, Func<Task> afterPin)
    {
        var start = new ProcessStartInfo(Path.GetFullPath(writer)) { RedirectStandardInput = true, RedirectStandardOutput = true };
        start.ArgumentList.Add(root);
        start.ArgumentList.Add(sequence.ToString(System.Globalization.CultureInfo.InvariantCulture));
        using var proc = Process.Start(start) ?? throw new InvalidOperationException("Could not run the Rust backup writer.");
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(30));
        try
        {
            if (await proc.StandardOutput.ReadLineAsync(deadline.Token) != "pinned")
                throw new InvalidDataException("The Rust reader did not pin its snapshot.");
            await afterPin();
            await proc.StandardInput.WriteLineAsync("save");
            proc.StandardInput.Close();
            var output = await proc.StandardOutput.ReadLineAsync(deadline.Token);
            await proc.WaitForExitAsync(deadline.Token);
            var member = Path.Combine(root, "copies", $"ifw-backup-{sequence:x16}", "snapshot.db");
            if (proc.ExitCode != 0 || output != "saved" || !File.Exists(member))
                throw new InvalidDataException("Expected the checked Rust backup.");
            return member;
        }
        finally
        {
            if (!proc.HasExited) { proc.Kill(entireProcessTree: true); await proc.WaitForExitAsync(); }
        }
    }

    private static string Hash(string path)
    {
        using var file = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete);
        return Convert.ToHexStringLower(SHA256.HashData(file));
    }

    private static void CopyShared(string source, string destination)
    {
        using var original = new FileStream(source, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete);
        using var copy = new FileStream(destination, FileMode.CreateNew, FileAccess.Write);
        original.CopyTo(copy);
    }
}
