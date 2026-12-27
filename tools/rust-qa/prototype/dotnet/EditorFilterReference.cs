using System;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using ImmichFolderWatch.App.Shared.Services;
using ImmichFolderWatch.App.Shared.ViewModels;
using ImmichFolderWatch.Core.Configuration;
using ImmichFolderWatch.Core.Logging;
using ImmichFolderWatch.Core.Platform;
using ImmichFolderWatch.Core.Services;

internal static class EditorFilterReference
{
    public static void Main(string[] args)
    {
        var editor = new MainWindowViewModel(new SyncStatusProvider(), new InactiveAutostart(),
            new LocalizationService(), new InlineDispatcher(), new LinuxLoggingCapabilities());
        var source = editor.Sources.Single();
        source.Path = args[0];
        source.IncludeSubdirectories = true;
        source.ExtensionsText = " .jpg, .png;\r\n\t.tif ;,";
        source.ExcludeFileNamesText = " private.jpg; passport.jpg,\r\n cover.png ;";
        source.ExcludeDirectoriesText = " Hidden, Archive;\rExpired\n";
        if (!editor.TryCreateConfig(out var saved, out var errors))
            throw new InvalidOperationException(string.Join(", ", errors));
        Console.WriteLine(JsonSerializer.Serialize(new
        {
            saved = Lists(saved),
            connectionDraft = Lists(editor.CreateImmichCheckConfig()),
        }));
    }

    private static object Lists(AppConfig config)
    {
        var source = config.Watch.Sources.Single();
        return new { source.Extensions, source.ExcludeFileNames, source.ExcludeDirectories };
    }

    private sealed class InactiveAutostart : IAutoStartManager
    {
        public Task<bool> IsEnabledAsync(CancellationToken token = default) => Task.FromResult(false);
        public Task EnableAsync(CancellationToken token = default) => throw new InvalidOperationException();
        public Task DisableAsync(CancellationToken token = default) => throw new InvalidOperationException();
    }

    private sealed class InlineDispatcher : IUiDispatcher
    {
        public bool IsOnUiThread => true;
        public void Post(Action action) => action();
    }
}
