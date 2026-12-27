using System.Diagnostics;
using System.Security.Cryptography;
using System.Text.Json;
using ImmichFolderWatch.Core.Models;
using ImmichFolderWatch.Core.Services;
using ImmichFolderWatch.LegacyScalarOracle;
using Microsoft.Data.Sqlite;
using Microsoft.Extensions.Logging.Abstractions;

namespace ImmichFolderWatch.StorageAssessment;

internal static class ProductRepairTransactions
{
    private const string CaseMapSha256 = "02c4363688e37251e1169559be56231d6e9c398ba046ea3773cdf037df72cd2f";

    internal static async Task RunAsync(string writer, string destination, bool queued = false)
    {
        var (os, arch) = CasingCases.NativeTarget();
        var caseMap = Path.GetFullPath("tools/rust-qa/legacy/casing/unicode-15.1.0.tsv");
        if (Hash(caseMap) != CaseMapSha256) throw new InvalidDataException("Unexpected Unicode case reference.");
        await CasingCases.WithFreshDirectoryAsync(destination, async staging =>
        {
            var native = queued ? InvariantUppercaseProfile.Capture() : null;
            string? profile = null;
            var programs = new SortedDictionary<string, string>(StringComparer.Ordinal);
            if (native is not null)
            {
                native.Write(staging);
                var retained = Directory.CreateDirectory(Path.Combine(staging, "programs")).FullName;
                foreach (var file in new[] { writer, typeof(ProductRepairTransactions).Assembly.Location,
                             typeof(SqliteSyncStateStore).Assembly.Location })
                {
                    var name = Path.GetFileName(file);
                    File.Copy(file, Path.Combine(retained, name));
                    programs.Add(name, Hash(file));
                }
                var productTables = Path.Combine("rust", "crates", "ifw-persistence", "src", "mapping");
                profile = new[] { "unicode-15.1.0", "unicode-17.0.0", "managed-invariant-10.0.12" }
                    .Single(name => Hash(Path.Combine(productTables, name + ".tsv")) == native.TableSha256);
            }
            var cases = new List<object>();
            foreach (var mode in new[] { "sensitive", "insensitive" })
                cases.Add(await CompareAsync(writer, caseMap, Path.Combine(staging, mode), os, mode, profile));
            if (Hash(caseMap) != CaseMapSha256) throw new InvalidDataException("The Unicode case reference changed.");
            object result = native is null
                ? new { os, arch, writerSha256 = Hash(writer), caseMapSha256 = CaseMapSha256, cases }
                : new { os, arch, writerSha256 = Hash(writer), caseMapSha256 = native.TableSha256,
                    workerProfile = profile, nativeCasing = native.Manifest, programs,
                    workerReceipts = new[] { "sensitive", "insensitive" }.ToDictionary(mode => mode,
                        mode => Hash(Path.Combine(staging, mode, "worker-receipts.json"))), cases };
            await File.WriteAllTextAsync(Path.Combine(staging, "result.json"), JsonSerializer.Serialize(result));
        });
    }

    private static async Task<object> CompareAsync(string writer, string caseMap, string directory, string os, string mode, string? profile)
    {
        Directory.CreateDirectory(directory);
        var fixture = Path.Combine("rust/tests/fixtures/legacy", os, "sqlite", mode);
        using var expected = JsonDocument.Parse(await File.ReadAllBytesAsync(fixture + ".expected.json"));
        var repair = expected.RootElement.GetProperty("Repairs")[0].Deserialize<SyncTimestampRepair>()!;
        var other = expected.RootElement.GetProperty("OtherAccount").GetString()!;
        var entry = repair.OriginalEntry;
        var sensitive = mode == "sensitive";
        var original = Path.Combine(directory, "original.db");
        using (var connection = Open(original, SqliteOpenMode.ReadWriteCreate))
        using (var command = connection.CreateCommand())
        {
            command.CommandText = await File.ReadAllTextAsync(fixture + ".sql");
            command.ExecuteNonQuery();
        }
        var originalSha256 = Hash(original);
        var returned = Path.Combine(directory, "returned.db");
        var reference = Path.Combine(directory, "reference.db");
        File.Copy(original, returned);
        File.Copy(original, reference);
        var marker = returned + ".ifw-repair-qa";
        await File.WriteAllTextAsync(marker, "ifw-synthetic-repair-v1");
        var subject = new SqliteSyncStateStore(returned, NullLogger<SqliteSyncStateStore>.Instance, sensitive);
        var oracle = new SqliteSyncStateStore(reference, NullLogger<SqliteSyncStateStore>.Instance, sensitive);
        var actions = new List<object>();
        var receipts = new List<object>();
        var inputs = new SortedDictionary<string, string>(StringComparer.Ordinal);

        string Input(SyncTimestampRepair value)
        {
            var bytes = JsonSerializer.SerializeToUtf8Bytes(value);
            var digest = Convert.ToHexStringLower(SHA256.HashData(bytes));
            var file = digest + ".json";
            if (inputs.TryAdd(file, digest)) File.WriteAllBytes(Path.Combine(directory, file), bytes);
            return Path.Combine(directory, file);
        }

        async Task Both(Func<SqliteSyncStateStore, Task> operation)
        {
            await operation(subject);
            await operation(oracle);
        }

        async Task CheckStores()
        {
            // Compare every stored column and rowid, allowing JSON spelling to vary.
            if (!Rows(returned, entry.AccountScope).SequenceEqual(Rows(reference, entry.AccountScope)))
                throw new InvalidDataException("Rust and shipping C# produced different SQLite rows.");
            foreach (var scope in new[] { entry.AccountScope, other })
            {
                var actual = await subject.GetTimestampRepairsAsync(scope, entry.SourcePath);
                var wanted = await oracle.GetTimestampRepairsAsync(scope, entry.SourcePath);
                if (!actual.SequenceEqual(wanted))
                    throw new InvalidDataException("The shipping store read different pending repairs.");
            }
        }

        async Task Rust(string name, string verb, SyncTimestampRepair intent, SyncStateEntry? update,
            int exit, bool unchanged = false)
        {
            // The shipping store enables WAL and pools its connections. Hand the
            // child only a closed, independent database, including committed frames.
            Detach(returned);
            var before = Rows(returned);
            string? generation = null;
            if (profile is not null)
            {
                generation = Directory.CreateDirectory(Path.Combine(directory, $"worker-{actions.Count:D2}")).FullName;
                File.Copy(returned, Path.Combine(generation, "before.db"));
            }
            var arguments = new List<string> { verb, returned, mode, Input(intent) };
            if (verb == "complete")
                arguments.Add(update is null ? "-" : Input(intent with { OriginalEntry = update }));
            var workerArgs = profile is null ? arguments : new List<string> { "--worker", profile, Input(repair) }.Concat(arguments);
            var (stderr, failedWrites) = await RunRustAsync(writer, caseMap, workerArgs, exit, profile is not null);
            await ExpectCSharpAsync(exit, () => verb == "save"
                ? oracle.SaveTimestampRepairAsync(intent)
                : oracle.CompleteTimestampRepairAsync(intent, update));
            var preserved = before.SequenceEqual(Rows(returned));
            if (preserved != (unchanged || exit != 0))
                throw new InvalidDataException($"Unexpected SQLite row changes during {mode}/{name}.");
            await CheckStores();
            if (generation is not null)
            {
                Detach(returned);
                Detach(reference);
                File.Copy(returned, Path.Combine(generation, "returned.db"));
                File.Copy(reference, Path.Combine(generation, "reference.db"));
                receipts.Add(new { name, failedWrites, before = Hash(Path.Combine(generation, "before.db")),
                    returned = Hash(returned), reference = Hash(reference) });
            }
            actions.Add(new { name, verb, intent = Path.GetFileName(arguments[3]),
                update = arguments.Count == 5 ? Path.GetFileName(arguments[4]) : null, exit, stderr, preserved });
        }

        if (!(await subject.GetTimestampRepairsAsync(entry.AccountScope, entry.SourcePath)).SequenceEqual([repair]))
            throw new InvalidDataException("The original pending repair does not match the signed-off corpus.");
        await Both(store => store.CompleteTimestampRepairAsync(repair, null));
        var nonCanonical = repair with
        {
            OriginalEntry = entry with { SourcePath = Path.Join(entry.SourcePath, ".") },
            CreationTimeUtc = repair.CreationTimeUtc.ToOffset(TimeSpan.FromHours(2)),
            ContentSha256 = repair.ContentSha256.ToLowerInvariant(),
        };
        await Rust("save-empty", "save", nonCanonical, null, 0);
        Detach(returned);
        var rustPending = Path.Combine(directory, "rust-pending.db");
        File.Copy(returned, rustPending);
        var control = repair with { OriginalEntry = entry with { AccountScope = other } };
        await Both(store => store.SaveTimestampRepairAsync(control));
        await Rust("save-idempotent", "save", repair, null, 0, unchanged: true);
        var stored = Rows(returned);
        var conflict = repair with { LastWriteTimeUtc = repair.LastWriteTimeUtc.AddTicks(1) };
        await Both(store => store.SaveTimestampRepairAsync(repair));
        await Both(store => ExpectCSharpAsync(3, () => store.SaveTimestampRepairAsync(conflict)));
        if (!stored.SequenceEqual(Rows(returned)))
            throw new InvalidDataException("Shipping idempotence or conflict changed the Rust journal.");

        var caseVariant = repair with { OriginalEntry = entry with { RelativePath = entry.RelativePath.ToUpperInvariant() } };
        await Rust("save-path-case", "save", caseVariant, null, 0, unchanged: !sensitive);
        if (sensitive) await Rust("clear-distinct-path", "complete", caseVariant, null, 0);
        var updated = entry with { LastWriteTimeUtc = repair.LastWriteTimeUtc, FileSize = entry.FileSize + 2,
            LastSynchronizedAtUtc = entry.LastSynchronizedAtUtc.AddTicks(1), AssetId = "asset-after-repair" };
        await Rust("reject-save-conflict", "save", conflict, null, 3);
        await Rust("reject-pending-conflict", "complete", conflict, updated, 3);
        await Rust("reject-pending-conflict-with-null", "complete", conflict, null, 3);
        var wrong = updated with { AccountScope = other };
        await Rust("reject-wrong-identity", "complete", repair, wrong, 5);
        var stale = entry with { LastSynchronizedAtUtc = entry.LastSynchronizedAtUtc.AddTicks(-1) };
        await Both(store => store.UpsertAsync(stale));
        await Rust("reject-stale-mapping", "complete", repair, updated, 4);
        await Rust("clear-stale-with-null", "complete", repair, null, 0);
        if (await subject.GetAsync(entry.AccountScope, entry.SourcePath, entry.RelativePath) != stale)
            throw new InvalidDataException("Completing with null changed the stale mapping.");
        await Rust("absent-pending", "complete", repair, updated, 0, unchanged: true);
        await Rust("reject-wrong-identity-when-absent", "complete", repair, wrong, 5);

        var missing = repair with { OriginalEntry = entry with { RelativePath = "no-such-mapping.jpg" } };
        await Both(store => store.SaveTimestampRepairAsync(missing));
        await Rust("reject-missing-mapping", "complete", missing, missing.OriginalEntry, 4);
        await Rust("clear-missing-with-null", "complete", missing, null, 0);
        await Both(store => store.UpsertAsync(entry));
        await Both(store => store.SaveTimestampRepairAsync(repair));
        Detach(returned);
        var shippingPending = Path.Combine(directory, "shipping-pending.db");
        File.Copy(returned, shippingPending);
        await Rust("complete-shipping-pending", "complete", repair, updated, 0);
        if (await subject.GetAsync(entry.AccountScope, entry.SourcePath, entry.RelativePath) != updated ||
            (await subject.GetTimestampRepairsAsync(entry.AccountScope, entry.SourcePath)).Count != 0 ||
            !(await subject.GetTimestampRepairsAsync(other, entry.SourcePath)).SequenceEqual([control]))
            throw new InvalidDataException("The shipping reader did not recover the updated entry and its control.");
        Detach(returned);
        Detach(reference);
        File.Delete(marker);
        if (Hash(original) != originalSha256)
            throw new InvalidDataException("The untouched original repair database changed.");
        if (profile is not null)
            await File.WriteAllTextAsync(Path.Combine(directory, "worker-receipts.json"), JsonSerializer.Serialize(receipts));
        return new { mode, fixtureSha256 = Hash(fixture + ".sql"), originalSha256,
            rustPendingSha256 = Hash(rustPending), shippingPendingSha256 = Hash(shippingPending),
            returnedSha256 = Hash(returned), referenceSha256 = Hash(reference), inputs, actions };
    }

    private static async Task<(string Stderr, int? FailedWrites)> RunRustAsync(string writer, string caseMap, IEnumerable<string> arguments, int expected, bool queued)
    {
        var start = new ProcessStartInfo(Path.GetFullPath(writer))
            { RedirectStandardError = true, RedirectStandardOutput = true, UseShellExecute = false };
        if (!queued) start.Environment["IFW_REPAIR_QA_CASE_MAP"] = caseMap;
        foreach (var argument in arguments) start.ArgumentList.Add(argument);
        using var process = Process.Start(start) ?? throw new InvalidOperationException("Could not start repair writer.");
        var stdoutTask = process.StandardOutput.ReadToEndAsync();
        var stderr = (await process.StandardError.ReadToEndAsync()).Trim();
        var stdout = (await stdoutTask).Trim();
        await process.WaitForExitAsync();
        var reason = expected switch
        {
            0 => "",
            3 => "a different timestamp repair is pending",
            4 => "the original synchronization mapping changed",
            5 => "the updated mapping identifies a different file",
            _ => throw new InvalidOperationException("Unknown repair outcome."),
        };
        if (process.ExitCode != expected || (expected != 0 && stderr != reason))
            throw new InvalidDataException($"Expected repair exit {expected}, received {process.ExitCode}: {stderr}");
        if (stdout != (queued ? expected == 0 ? "0" : "1" : ""))
            throw new InvalidDataException("Unexpected repair worker shutdown result.");
        return (stderr, queued ? int.Parse(stdout, System.Globalization.CultureInfo.InvariantCulture) : null);
    }

    private static async Task ExpectCSharpAsync(int expected, Func<Task> operation)
    {
        try { await operation(); }
        catch (InvalidOperationException error) when (expected == 3 && error.Message is
            "A different timestamp repair is already pending for this file." or "The pending timestamp repair has changed.") { return; }
        catch (InvalidOperationException error) when (expected == 4 &&
            error.Message == "The synchronization mapping changed while timestamp repair was pending.") { return; }
        catch (ArgumentException error) when (expected == 5 && error.ParamName == "updatedEntry") { return; }
        if (expected != 0) throw new InvalidDataException($"The shipping store unexpectedly accepted failure case {expected}.");
    }

    private static SqliteConnection Open(string path, SqliteOpenMode mode)
    {
        var connection = new SqliteConnection(new SqliteConnectionStringBuilder
            { DataSource = path, Mode = mode, Pooling = false }.ToString());
        connection.Open();
        return connection;
    }

    private static void Detach(string path)
    {
        SqliteConnection.ClearAllPools();
        using var connection = Open(path, SqliteOpenMode.ReadWrite);
        using var command = connection.CreateCommand();
        command.CommandText = "PRAGMA journal_mode=DELETE";
        if ((string?)command.ExecuteScalar() != "delete")
            throw new InvalidDataException("Could not detach the synthetic repair database.");
    }

    private static List<string> Rows(string path, string? canonicalAccount = null)
    {
        using var connection = Open(path, SqliteOpenMode.ReadOnly);
        var rows = new List<string>();
        foreach (var table in new[] { "owned_albums", "sync_account_status", "sync_entries", "sync_timestamp_repairs" })
        {
            using var command = connection.CreateCommand();
            command.CommandText = $"SELECT rowid, * FROM {table} ORDER BY rowid";
            using var reader = command.ExecuteReader();
            while (reader.Read())
            {
                var row = Enumerable.Range(0, reader.FieldCount)
                    .Select(i => reader.IsDBNull(i) ? null : reader.GetValue(i)).ToArray();
                if (table == "sync_timestamp_repairs" && reader.GetString(1) == canonicalAccount)
                    row[^1] = JsonSerializer.Deserialize<SyncTimestampRepair>((string)row[^1]!);
                rows.Add(table + " " + JsonSerializer.Serialize(row));
            }
        }
        return rows;
    }

    private static string Hash(string path)
    {
        using var file = File.OpenRead(path);
        return Convert.ToHexStringLower(SHA256.HashData(file));
    }
}
