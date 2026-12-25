using ImmichFolderWatch.Core.Configuration;
using ImmichFolderWatch.Core.Models;
using ImmichFolderWatch.Core.Services;

namespace ImmichFolderWatch.Tests.Core.Services;

public sealed partial class FolderWatchWorkerPersistenceTests
{
    [Fact]
    public async Task Sync_AmbiguousAlbumTitlesStillDownloadIndependentOriginals()
    {
        using var directory = new TemporaryDirectory();
        var root = Directory.CreateDirectory(Path.Combine(directory.Path, "mirror")).FullName;
        var database = Path.Combine(directory.Path, "state.db");
        var config = CreateConfig(root, WatchSourceSyncModes.Sync);
        config.Watch.Sources[0].AlbumName = "";
        var client = new RecordingAssetClient
        {
            RemoteAlbums = [new("left", "Holiday"), new("family", "Family"), new("right", "Holiday")],
            UnassignedAssets = [new("unassigned", "root.jpg")],
            AlbumAssetsHandler = title => title == "Family"
                ? AlbumAssetsResult.Success([new("family-photo", "family.jpg")])
                : AlbumAssetsResult.Failure(null, "Multiple albums match the requested name."),
        };
        var logger = new InitialReconciliationLogger(WatchSourceSyncModes.Sync);
        using var worker = CreateWorker(config, database, client, workerLogger: logger);
        await worker.StartAsync(CancellationToken.None);
        await logger.WaitUntilReadyAsync(TimeSpan.FromSeconds(8));
        await worker.StopAsync(CancellationToken.None);

        Assert.Equal(new[] { "unassigned", "family-photo" }, client.DownloadedAssets.ToArray());
        Assert.Equal("unassigned", await File.ReadAllTextAsync(Path.Combine(root, "root.jpg")));
        Assert.Equal("family-photo", await File.ReadAllTextAsync(Path.Combine(root, "Family", "family.jpg")));
        Assert.Equal(0, client.UploadCount);
        Assert.Empty(client.TrashedAssets);
        var store = new SqliteSyncStateStore(database);
        var account = SyncAccountScope.Create(config.Immich.ServerApiUrl, config.Immich.ApiKey);
        var entries = await store.GetSourceEntriesAsync(account, root);
        Assert.Equal(2, entries.Count);
        Assert.Contains(entries, e => e.AssetId == "unassigned" && e.AlbumName == "");
        Assert.Contains(entries, e => e.AssetId == "family-photo" && e.AlbumName == "Family");
    }

    [Theory]
    [InlineData(TransferOrders.OldestFirst, 2025, "camera-a")]
    [InlineData(TransferOrders.NewestFirst, 2025, "camera-b")]
    [InlineData(TransferOrders.OldestFirst, 2024, "camera-b")]
    public async Task Sync_OneFilenameKeepsItsSelectedOriginalAfterRestart(string order, int secondYear, string expected)
    {
        using var directory = new TemporaryDirectory();
        var root = Directory.CreateDirectory(Path.Combine(directory.Path, "mirror")).FullName;
        var database = Path.Combine(directory.Path, "state.db");
        var config = CreateConfig(root, WatchSourceSyncModes.Sync);
        config.Watch.TransferOrder = order;
        const string filename = "IMG_0001.jpg";
        AlbumAssetSummary[] assets =
        [
            OrderAsset("camera-b", secondYear, 2023) with { OriginalFileName = filename },
            OrderAsset("camera-a", 2024, 2023) with { OriginalFileName = filename },
        ];
        var store = new SqliteSyncStateStore(database);
        var account = SyncAccountScope.Create(config.Immich.ServerApiUrl, config.Immich.ApiKey);
        async Task<SyncStateEntry> RunAsync(string[] expectedDownloads)
        {
            var client = new RecordingAssetClient { RemoteAssets = assets };
            var logger = new InitialReconciliationLogger(WatchSourceSyncModes.Sync);
            using var worker = CreateWorker(config, database, client, workerLogger: logger);
            await worker.StartAsync(CancellationToken.None);
            await logger.WaitUntilReadyAsync(TimeSpan.FromSeconds(8));
            await worker.StopAsync(CancellationToken.None);
            Assert.Equal(expectedDownloads, client.DownloadedAssets.ToArray());
            Assert.Equal(0, client.UploadCount);
            Assert.Empty(client.TrashedAssets);
            Assert.Equal(expected, await File.ReadAllTextAsync(Path.Combine(root, filename)));
            return Assert.Single(await store.GetSourceEntriesAsync(account, root));
        }

        var original = await RunAsync([expected]);
        Assert.Equal(expected, original.AssetId);
        Array.Reverse(assets);
        config.Watch.TransferOrder = order == TransferOrders.OldestFirst ? TransferOrders.NewestFirst : TransferOrders.OldestFirst;
        Assert.Equal(original, await RunAsync([]));
    }

}
