using System.Globalization;
using System.Security.Cryptography;
using System.Text.Json;
using ImmichFolderWatch.Core.Configuration;
using ImmichFolderWatch.Core.Services;
using Microsoft.Data.Sqlite;
using Microsoft.Extensions.Logging.Abstractions;
using YamlDotNet.Core;

namespace ImmichFolderWatch.StorageAssessment;

internal static class ProductRecovery
{
    private static string Hash(string path)
    {
        using var file = File.OpenRead(path);
        return Convert.ToHexStringLower(SHA256.HashData(file));
    }

    private static string MarkedConfigFile(string root)
    {
        var marker = Path.Combine(root, "qa.marker");
        var source = Path.Combine(root, "config.yaml");
        foreach (var file in new[] { marker, source })
        {
            if ((File.GetAttributes(file) & (FileAttributes.Directory | FileAttributes.ReparsePoint)) != 0)
                throw new IOException("Expected ordinary synthetic input files.");
        }
        if (!File.ReadAllBytes(marker).AsSpan().SequenceEqual("ifw-recovery-profile-v1"u8))
            throw new InvalidDataException("Expected a marked recovery trial.");
        return source;
    }

    internal static void CheckLocalSettings(string directory)
    {
        var root = CasingCases.ArtifactDirectory(directory);
        var source = MarkedConfigFile(root);
        var editing = new AppConfigLoader().LoadForEditing(source);
        if (editing.Watch.Sources.Any(s => s.Path is not ("" or "Média" or "ordinary-file" or "missing")))
            throw new InvalidDataException("Unexpected path in synthetic watch source trial.");
        var config = AppConfigLoader.NormalizeForRuntime(editing, root);
        var messages = AppConfigValidator.Validate(config);
        var (os, arch) = CasingCases.NativeTarget();
        Console.WriteLine(JsonSerializer.Serialize(new { os, arch, runtime = Environment.Version.ToString(),
            assembly = Hash(typeof(ProductRecovery).Assembly.Location), core = Hash(typeof(AppConfigLoader).Assembly.Location),
            sha256 = Hash(source), messages }));
    }

    internal static void ReadPreparedConfig(string directory, bool includePaths = false, int? editAttempts = null)
    {
        var root = CasingCases.ArtifactDirectory(directory);
        var source = MarkedConfigFile(root);
        var identity = Hash(source);
        var editing = new AppConfigLoader().LoadForEditing(source);
        if (editAttempts.HasValue)
            editing.Retry.MaxAttempts = editAttempts.Value;
        var editingAttempts = editing.Retry.MaxAttempts;
        var runtimeConfig = AppConfigLoader.NormalizeForRuntime(editing, root);
        if (Hash(source) != identity)
            throw new InvalidDataException("The prepared configuration changed during readback.");
        var (os, arch) = CasingCases.NativeTarget();
        var assembly = Hash(typeof(ProductRecovery).Assembly.Location);
        var core = Hash(typeof(AppConfigLoader).Assembly.Location);
        var runtime = Environment.Version.ToString();
        if (includePaths)
        {
            static object View(AppConfig config) => new { sources = config.Watch.Sources.Select(source => source.Path).ToArray(),
                logDirectory = config.Logging.LogDirectory, attempts = config.Retry.MaxAttempts };
            static string ModelHash(AppConfig config) =>
                Convert.ToHexStringLower(SHA256.HashData(JsonSerializer.SerializeToUtf8Bytes(config)));
            Console.WriteLine(JsonSerializer.Serialize(new { os, arch, runtime, assembly, core, sha256 = identity,
                editing = View(editing), normalized = View(runtimeConfig),
                editingModel = ModelHash(editing), normalizedModel = ModelHash(runtimeConfig) }));
            return;
        }
        Console.WriteLine(JsonSerializer.Serialize(new { os, arch, runtime, assembly, core,
            sha256 = identity, editingAttempts, runtimeAttempts = runtimeConfig.Retry.MaxAttempts }));
    }

    internal static void CheckMigrationConfig(string directory, string name)
    {
        var root = CasingCases.ArtifactDirectory(directory);
        if (name != "profile/config.yaml")
            throw new ArgumentException("Expected the synthetic profile configuration.");
        var profile = CasingCases.ArtifactDirectory(Path.Combine(root, "profile"));
        var marker = Path.Combine(root, "qa.marker");
        var source = Path.Combine(profile, "config.yaml");
        foreach (var path in new[] { marker, source })
        {
            if ((File.GetAttributes(path) & (FileAttributes.ReparsePoint | FileAttributes.Directory)) != 0)
                throw new IOException("Expected an ordinary synthetic input file.");
        }
        if (!File.ReadAllBytes(marker).AsSpan().SequenceEqual("ifw-recovery-profile-v1"u8))
            throw new InvalidDataException("Expected the synthetic recovery profile.");

        var (os, arch) = CasingCases.NativeTarget();
        var bytes = File.ReadAllBytes(source);
        var category = ValidateCapturedConfig(bytes, profile);
        Console.WriteLine(JsonSerializer.Serialize(new { os, arch, runtime = Environment.Version.ToString(),
            assembly = Hash(typeof(ProductRecovery).Assembly.Location), core = Hash(typeof(AppConfigLoader).Assembly.Location),
            sha256 = Convert.ToHexStringLower(SHA256.HashData(bytes)), valid = category == "valid", category }));
    }

    private static string ValidateCapturedConfig(byte[] bytes, string profile)
    {
        // The shipping YAML loader opens by name. Feed it a private snapshot of the
        // hashed bytes and resolve relative watch paths against the original profile.
        var scratch = Directory.CreateTempSubdirectory("ifw-migration-config-");
        var captured = Path.Combine(scratch.FullName, "config.yaml");
        try
        {
            File.WriteAllBytes(captured, bytes);
            AppConfig editing;
            try
            {
                editing = new AppConfigLoader().LoadForEditing(captured);
            }
            catch (Exception ex) when (ex is YamlException or InvalidOperationException or FormatException or OverflowException)
            {
                return "parse";
            }

            AppConfig config;
            try
            {
                config = AppConfigLoader.NormalizeForRuntime(editing, profile);
            }
            catch (Exception ex) when (ex is ArgumentException or NotSupportedException or PathTooLongException)
            {
                return "validation";
            }
            var comparison = OperatingSystem.IsWindows() ? StringComparison.OrdinalIgnoreCase : StringComparison.Ordinal;
            foreach (var source in config.Watch.Sources.Where(source => source.Path.Length > 0))
            {
                // The shipping validator probes directories. Only synthetic fixture
                // paths may reach that probe; links or paths outside this profile are setup errors.
                if (!source.Path.Equals(profile, comparison) &&
                    !source.Path.StartsWith(profile + Path.DirectorySeparatorChar, comparison))
                    throw new InvalidDataException("Watch directory outside the synthetic profile.");
                CasingCases.ArtifactDirectory(source.Path);
            }
            return AppConfigValidator.Validate(config).Count == 0 ? "valid" : "validation";
        }
        finally
        {
            File.Delete(captured);
            scratch.Delete();
        }
    }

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
        Console.WriteLine(JsonSerializer.Serialize(new { os, arch, runtime = Environment.Version.ToString(),
            assembly = Hash(typeof(ProductRecovery).Assembly.Location), core = Hash(typeof(SqliteSyncStateStore).Assembly.Location),
            language = config.Localization.Language, sources = config.Watch.Sources.Count, entries = entries.Count,
            bytes = marker.FileSize, history = clock?.ToString("O", CultureInfo.InvariantCulture) }));
    }
}
