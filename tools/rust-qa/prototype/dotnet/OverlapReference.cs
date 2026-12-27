using System;
using System.Net.Http;
using System.Threading;
using ImmichFolderWatch.Core.Configuration;
using ImmichFolderWatch.Core.Services;
using ImmichFolderWatch.Immich;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Abstractions;

var cfg = new AppConfigLoader().Load(args[0]);
var server = new Uri(cfg.Immich.ServerApiUrl.TrimEnd('/') + "/");
if (!server.IsLoopback || !(server.Scheme == Uri.UriSchemeHttps ||
    (server.Scheme == Uri.UriSchemeHttp && cfg.Immich.AllowInsecureHttp)))
    throw new Exception("Test requires HTTPS on loopback or explicitly enabled loopback HTTP");
using var http = new HttpClient(new HttpClientHandler { UseProxy = false, AllowAutoRedirect = false }) { BaseAddress = server };
http.DefaultRequestHeaders.Add("x-api-key", cfg.Immich.ApiKey);
var client = new ImmichAssetClient(http, cfg.Retry, NullLogger<ImmichAssetClient>.Instance);
var status = new SyncStatusProvider();
var store = new SqliteSyncStateStore(args[1]);
ILogger<FolderWatchWorker> logger = args.Length == 3 && args[2] == "--observe-queue"
    ? new QueueObserver()
    : NullLogger<FolderWatchWorker>.Instance;
using var worker = new FolderWatchWorker(cfg, new FileReadinessChecker(), new LocalFileDeletionService(),
    new UploadBatchQueue(), client, store, status, logger);
await worker.StartAsync(CancellationToken.None);
if (args.Length == 3 && args[2] == "--download-status")
{
    for (int i = 0; i < 200 && status.LastSyncErrorMessage == null && status.LastSyncCompletedUtc == null; i++)
        await System.Threading.Tasks.Task.Delay(50);
    Console.WriteLine(System.Text.Json.JsonSerializer.Serialize(new
    {
        syncError = status.LastSyncErrorMessage,
        lastSuccessfulSync = status.LastSyncCompletedUtc
    }));
    await worker.StopAsync(CancellationToken.None);
    return;
}
if (args.Length == 3 && args[2] == "--wait-for-mapping-refusal")
{
    try
    {
        await worker.ExecuteTask!.WaitAsync(TimeSpan.FromSeconds(30));
    }
    catch (Exception ex) when (ex.Message.Contains("private QA mapping refusal", StringComparison.Ordinal))
    {
        Console.WriteLine("Shipping worker observed the private QA mapping refusal");
        return;
    }
    throw new Exception("The shipping worker did not report the expected mapping failure");
}
// The observer reads the committed rows from a separate connection before stopping the worker.
if (await Console.In.ReadLineAsync() != "stop") throw new Exception("Missing stop request");
await worker.StopAsync(CancellationToken.None);
if (status.LastSyncErrorMessage is string error && error.Length != 0)
{
    // The released watcher keeps its last error after a later successful retry.
    if (logger is QueueObserver && error.StartsWith("HTTP 503:", StringComparison.Ordinal))
        Console.WriteLine("Last sync error at shutdown: " + error);
    else
        throw new Exception(error);
}

sealed class QueueObserver : ILogger<FolderWatchWorker>
{
    public IDisposable BeginScope<TState>(TState state) where TState : notnull => null;
    public bool IsEnabled(LogLevel level) => level >= LogLevel.Information;
    public void Log<TState>(LogLevel level, EventId id, TState state, Exception error,
        Func<TState, Exception, string> format)
    {
        if (IsEnabled(level)) Console.WriteLine($"{DateTime.UtcNow:O} {level} {format(state, error)}");
    }
}
