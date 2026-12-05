using System;
using System.IO;
using System.Runtime.InteropServices;
using ImmichFolderWatch.App.Linux.Platform;
using ImmichFolderWatch.Core.Platform;

if (!OperatingSystem.IsLinux() || RuntimeInformation.ProcessArchitecture != RuntimeInformation.OSArchitecture ||
    args.Length != 1 || args[0] != "observe" ||
    File.ReadAllText(Path.Combine(Environment.GetEnvironmentVariable("HOME")!, "synthetic-only")) != "private test\n")
    return 2;

using var coordinator = new UnixSingleInstanceCoordinator();
var role = coordinator.IsPrimaryInstance ? "primary" : "secondary";
Console.WriteLine($"{role} {new XdgPlatformPaths().GetConfigPath()}");
if (!coordinator.IsPrimaryInstance)
{
    Console.WriteLine($"signalled={coordinator.TrySignalShowGui(TimeSpan.FromSeconds(2))}");
    return 0;
}
coordinator.StartListening(() => {});
return Console.ReadLine() == "quit" ? 0 : 1;
