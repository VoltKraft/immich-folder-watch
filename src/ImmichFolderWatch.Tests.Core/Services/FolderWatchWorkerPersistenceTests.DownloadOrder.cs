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

    [Theory]
    [InlineData(TransferOrders.NewestFirst)]
    [InlineData(TransferOrders.OldestFirst)]
    public async Task Sync_DownloadOrderSpansAlbumsAndSourcesUsingOriginalCreation(string order)
    {
        using var directory = new TemporaryDirectory();
        var root = Directory.CreateDirectory(Path.Combine(directory.Path, "library")).FullName;
        var other = Directory.CreateDirectory(Path.Combine(directory.Path, "other")).FullName;
        var config = CreateConfig(root, WatchSourceSyncModes.Sync);
        config.Watch.Sources[0].AlbumName = "";
        config.Watch.TransferOrder = order;
        config.Watch.Sources.Add(new WatchSourceSettings { Path = other, AlbumName = "Single", SyncMode = WatchSourceSyncModes.Sync, Extensions = [".jpg"] });
        var prematureDownload = false;
        RecordingAssetClient? client = null;
        client = new RecordingAssetClient
        {
            UnassignedAssets = [OrderAsset("unassigned", 2025, 2029), new("unknown", "unknown.jpg")],
            RemoteAlbums = [new("a", "Older"), new("b", "Latest")],
            AlbumAssetsHandler = album =>
            {
                prematureDownload |= !client!.DownloadedAssets.IsEmpty;
                return AlbumAssetsResult.Success(album switch
                {
                    "Older" => [OrderAsset("old-album", 2024, 2028)],
                    "Latest" => [OrderAsset("today", 2026, 2023)],
                    _ => [OrderAsset("other-source", 2025, 2027) with { FileCreatedAt = new DateTimeOffset(2025, 6, 1, 0, 0, 0, TimeSpan.Zero) }],
                });
            },
        };
        var databasePath = Path.Combine(directory.Path, "state.db");
        var logger = new InitialReconciliationLogger(WatchSourceSyncModes.Sync, sourceCount: 2);
        using var worker = CreateWorker(config, databasePath, client, workerLogger: logger);
        await worker.StartAsync(CancellationToken.None);
        await logger.WaitUntilReadyAsync(TimeSpan.FromSeconds(8));
        await worker.StopAsync(CancellationToken.None);
        Assert.False(prematureDownload);
        var dated = new[] { "old-album", "unassigned", "other-source", "today" };
        Assert.Equal((order == TransferOrders.NewestFirst ? dated.Reverse() : dated).Append("unknown"), client.DownloadedAssets.ToArray());
        Assert.Equal("today", await File.ReadAllTextAsync(Path.Combine(root, "Latest", "today.jpg")));
        Assert.Equal(0, client.UploadCount);
        var store = new SqliteSyncStateStore(databasePath);
        var scope = SyncAccountScope.Create(config.Immich.ServerApiUrl, config.Immich.ApiKey);
        var entries = (await store.GetSourceEntriesAsync(scope, root))
            .Concat(await store.GetSourceEntriesAsync(scope, other)).ToArray();
        Assert.Equal(5, entries.Length);
        Assert.All(entries, entry => Assert.Equal(SyncEntryStatus.Synchronized, entry.Status));
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task Sync_GlobalDownloadOrderProtectsLocalFilesAndListingFailures(bool listingFailure)
    {
        using var directory = new TemporaryDirectory();
        var seed = await SeedTimestampFileAsync(directory.Path);
        seed.Config.Watch.Sources[0].AlbumName = "";
        await seed.Store.UpsertAsync(seed.Entry with { AlbumName = "" });
        var root = Path.GetDirectoryName(seed.Path)!;
        var local = Path.Combine(root, "unassigned.jpg");
        var client = new RecordingAssetClient
        {
            UnassignedAssets = [OrderAsset("unassigned", 2025, 2025)],
            RemoteAlbums = [new("a", "First"), new("b", "Latest")],
            AlbumAssetsHandler = album =>
            {
                if (album == "Latest") return AlbumAssetsResult.Success([OrderAsset("today", 2026, 2026)]);
                if (listingFailure) return AlbumAssetsResult.Failure(null, "Synthetic listing error");
                File.WriteAllText(local, "local-edit");
                return AlbumAssetsResult.Success([new AlbumAssetSummary("remote", "photo.jpg")]);
            },
        };
        var logger = new InitialReconciliationLogger(WatchSourceSyncModes.Sync);
        using var worker = CreateWorker(seed.Config, seed.Store.DatabasePath, client, workerLogger: logger);
        await worker.StartAsync(CancellationToken.None);
        await logger.WaitUntilReadyAsync(TimeSpan.FromSeconds(8));
        await worker.StopAsync(CancellationToken.None);
        if (listingFailure)
        {
            Assert.True(File.Exists(seed.Path));
            Assert.Equal(new[] { "today", "unassigned" }, client.DownloadedAssets.ToArray());
        }
        else
        {
            Assert.Equal("local-edit", await File.ReadAllTextAsync(local));
            Assert.DoesNotContain("unassigned", client.DownloadedAssets);
            Assert.Equal("today", client.DownloadedAssets.First());
        }
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task Sync_GlobalDownloadOrderPreservesDownloadsInOverlappingRoots(bool identicalRoot)
    {
        using var directory = new TemporaryDirectory();
        var parent = Directory.CreateDirectory(Path.Combine(directory.Path, "library")).FullName;
        var child = identicalRoot ? parent : Directory.CreateDirectory(Path.Combine(parent, "nested")).FullName;
        var config = CreateConfig(parent, WatchSourceSyncModes.Sync);
        config.Watch.Sources[0].AlbumName = "Empty";
        config.Watch.Sources.Add(new WatchSourceSettings { Path = child, AlbumName = "Latest", SyncMode = WatchSourceSyncModes.Sync, Extensions = [".jpg"] });
        var client = new RecordingAssetClient
        {
            AlbumAssetsHandler = album => AlbumAssetsResult.Success(album == "Latest" ? [OrderAsset("today", 2026, 2026)] : []),
        };
        var logger = new InitialReconciliationLogger(WatchSourceSyncModes.Sync, sourceCount: 2);
        using var worker = CreateWorker(config, Path.Combine(directory.Path, "state.db"), client, workerLogger: logger);
        await worker.StartAsync(CancellationToken.None);
        await logger.WaitUntilReadyAsync(TimeSpan.FromSeconds(8));
        await worker.StopAsync(CancellationToken.None);
        Assert.Equal(new[] { "today" }, client.DownloadedAssets.ToArray());
        Assert.Equal("today", await File.ReadAllTextAsync(Path.Combine(child, "today.jpg")));
    }

    private static AlbumAssetSummary OrderAsset(string id, int createdYear, int modifiedYear) => new(id, id + ".jpg",
        new DateTimeOffset(modifiedYear, 1, 1, 0, 0, 0, TimeSpan.Zero), new DateTimeOffset(createdYear, 1, 1, 0, 0, 0, TimeSpan.Zero));
}
