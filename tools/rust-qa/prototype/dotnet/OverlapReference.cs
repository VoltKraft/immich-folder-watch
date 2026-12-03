using System;
using System.Net.Http;
using System.Threading;
using ImmichFolderWatch.Core.Configuration;
using ImmichFolderWatch.Core.Services;
using ImmichFolderWatch.Immich;
using Microsoft.Extensions.Logging.Abstractions;

var cfg = new AppConfigLoader().Load(args[0]);
var server = new Uri(cfg.Immich.ServerApiUrl.TrimEnd('/') + "/");
if (!server.IsLoopback || !cfg.Immich.AllowInsecureHttp) throw new Exception("Test requires private loopback");
using var http = new HttpClient(new HttpClientHandler { UseProxy = false, AllowAutoRedirect = false }) { BaseAddress = server };
http.DefaultRequestHeaders.Add("x-api-key", cfg.Immich.ApiKey);
var client = new ImmichAssetClient(http, cfg.Retry, NullLogger<ImmichAssetClient>.Instance);
var status = new SyncStatusProvider();
var store = new SqliteSyncStateStore(args[1]);
using var worker = new FolderWatchWorker(cfg, new FileReadinessChecker(), new LocalFileDeletionService(),
    new UploadBatchQueue(), client, store, status, NullLogger<FolderWatchWorker>.Instance);
await worker.StartAsync(CancellationToken.None);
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
if (status.LastSyncErrorMessage is string error && error.Length != 0) throw new Exception(error);
