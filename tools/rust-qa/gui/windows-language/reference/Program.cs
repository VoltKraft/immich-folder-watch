using System.Globalization;
using System.Runtime.InteropServices;
using System.Text.Json;
using ImmichFolderWatch.App.Shared.Services;
using ImmichFolderWatch.Core.Installation;

if (args.Length != 1 || args[0] is not ("de" or "en" or "auto") ||
    !OperatingSystem.IsWindows() || RuntimeInformation.ProcessArchitecture != Architecture.X64 ||
    !string.Equals(Environment.MachineName, "IFW-QA25", StringComparison.OrdinalIgnoreCase) ||
    !string.Equals(Environment.UserName, "ifw-test", StringComparison.OrdinalIgnoreCase))
{
    return 2;
}

var uiCulture = CultureInfo.CurrentUICulture;
Console.WriteLine(JsonSerializer.Serialize(new
{
    pid = Environment.ProcessId,
    runtime = Environment.Version.ToString(),
    architecture = RuntimeInformation.ProcessArchitecture.ToString(),
    preference = args[0],
    uiCulture = uiCulture.Name,
    resolved = LocalizationService.ResolveCulture(args[0]).TwoLetterISOLanguageName,
    knownFolder = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
    config = InstallationPaths.GetConfigPath(),
    environmentLocal = Environment.GetEnvironmentVariable("LOCALAPPDATA"),
}));
return 0;
