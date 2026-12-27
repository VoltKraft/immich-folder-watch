using System.Runtime.InteropServices;
using System.Text.Json;
using ImmichFolderWatch.Core.Services;
using Microsoft.Extensions.Logging.Abstractions;

namespace ImmichFolderWatch.StorageAssessment;

internal static class ProductRepairCodec
{
    private sealed record Trial(string Scope, string Source, bool Sensitive);

    // The driver creates self-contained synthetic databases in this new directory.
    // GetTimestampRepairsAsync initializes each copy before it reads its journal.
    internal static async Task RunAsync(string privateDirectory)
    {
        var trials = JsonSerializer.Deserialize<Trial[]>(
            await File.ReadAllTextAsync(Path.Combine(privateDirectory, "trials.json")))
            ?? throw new InvalidDataException("Missing synthetic repair trials.");
        var results = new List<object>();
        for (var index = 0; index < trials.Length; index++)
        {
            var path = Path.Combine(privateDirectory, $"{index}.db");
            if (!File.Exists(path)) throw new InvalidDataException("Missing synthetic repair database.");
            var trial = trials[index];
            var store = new SqliteSyncStateStore(path, NullLogger<SqliteSyncStateStore>.Instance, trial.Sensitive);
            try
            {
                var rows = await store.GetTimestampRepairsAsync(trial.Scope, trial.Source);
                results.Add(new { rows });
            }
            catch (Exception error) when (error is ArgumentException or InvalidDataException or JsonException)
            {
                results.Add(new { error = error.GetType().Name });
            }
        }
        Console.WriteLine(JsonSerializer.Serialize(new {
            runtime = RuntimeInformation.FrameworkDescription,
            jsonVersion = typeof(JsonSerializer).Assembly.GetName().Version?.ToString(),
            os = RuntimeInformation.OSDescription,
            architecture = RuntimeInformation.ProcessArchitecture.ToString(),
            results,
        }));
    }
}
