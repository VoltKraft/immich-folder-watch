using System;
using System.IO;
using System.Threading.Tasks;
using ImmichFolderWatch.App.Linux.Hosting;
using ImmichFolderWatch.App.Linux.Logging;
using ImmichFolderWatch.Core.Configuration;
using ImmichFolderWatch.Core.Logging;
using ImmichFolderWatch.Core.Platform;
using ImmichFolderWatch.Core.Services;

var paths = new XdgPlatformPaths();
Directory.CreateDirectory(paths.GetUserDataRoot());
var settings = new AppConfigLoader().Load(args[0]);
await using var host = new AppHost(new SyncStatusProvider(), paths, new LinuxLoggingCapabilities(), new SessionLogBuffer());
await host.StartAsync(settings);
var deadline = DateTime.UtcNow.AddSeconds(35);
while (DateTime.UtcNow < deadline && !File.Exists(args[1])) await Task.Delay(150);
await host.StopAsync();
return File.Exists(args[1]) ? 0 : 1;
