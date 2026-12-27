using System;
using System.IO;
using System.Linq;
using System.Text.Json;
using ImmichFolderWatch.Core.Configuration;
using ImmichFolderWatch.Core.Services;

internal static class FilterReference
{
    public static void Main(string[] args)
    {
        var source = new WatchSourceSettings
        {
            Path = "../../synthetic-media",
            IncludeSubdirectories = true,
            SyncMode = "uploadAll",
            Extensions = [".jpg"],
            ExcludeFileNames = ["??.jpg"],
            ExcludeDirectories = ["Trips/??"],
        };
        var config = new AppConfig();
        config.Immich.ServerApiUrl = "http://127.0.0.1:1/api";
        config.Immich.ApiKey = "synthetic-prototype-test-key";
        config.Immich.AllowInsecureHttp = true;
        config.Watch.Sources = [source];
        config.Watch.FileReadyTimeoutSeconds = 2;
        config.Retry.MaxAttempts = 1;
        File.WriteAllText(args[1], new AppConfigWriter().Serialize(config));

        var root = Path.GetFullPath(args[0]);
        var filter = new WatchSourceFileFilter(root, source.Extensions, source.ExcludeDirectories, source.ExcludeFileNames);
        var results = args.Skip(2).ToDictionary(name => name, name => filter.IsMatch(Path.Combine(root, name)));
        Console.WriteLine(JsonSerializer.Serialize(results));
    }
}
