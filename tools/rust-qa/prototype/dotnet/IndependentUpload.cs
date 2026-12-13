// Use the signed client and store directly. This comparison needs no filesystem watcher.
using System;
using System.IO;
using System.Net.Http;
using ImmichFolderWatch.Core.Configuration;
using ImmichFolderWatch.Core.Models;
using ImmichFolderWatch.Core.Services;
using ImmichFolderWatch.Immich;
using Microsoft.Extensions.Logging.Abstractions;

var cfg = new AppConfigLoader().Load(args[0]);
var server = new Uri(cfg.Immich.ServerApiUrl.TrimEnd('/') + "/");
if (!server.IsLoopback || server.Scheme != Uri.UriSchemeHttp || !cfg.Immich.AllowInsecureHttp)
    throw new InvalidOperationException("The private loopback endpoint is required.");
using var http = new HttpClient(new HttpClientHandler { UseProxy = false, AllowAutoRedirect = false })
{
    BaseAddress = server
};
http.DefaultRequestHeaders.Add("x-api-key", cfg.Immich.ApiKey);
var client = new ImmichAssetClient(http, cfg.Retry, NullLogger<ImmichAssetClient>.Instance);
var source = cfg.Watch.Sources[0];
var file = new FileInfo(Path.Combine(source.Path, "both.jpg"));
var result = await client.UploadAssetAsync(new UploadAssetRequest(file.FullName, source.AlbumName, source.Path), default);
if (!result.IsSuccess || result.AssetId != "id-both.jpg")
    throw new InvalidOperationException("Expected one accepted .NET upload.");

var scope = SyncAccountScope.Create(cfg.Immich.ServerApiUrl, cfg.Immich.ApiKey);
var store = new SqliteSyncStateStore(args[1]);
var now = DateTimeOffset.UtcNow;
await store.UpsertAsync(new SyncStateEntry(scope, source.Path, file.Name, result.AssetId, source.AlbumName,
    file.Length, file.LastWriteTimeUtc, SyncTransferDirection.Upload, SyncEntryStatus.Synchronized, now));
await store.RecordSuccessfulSyncAsync(scope, now);
