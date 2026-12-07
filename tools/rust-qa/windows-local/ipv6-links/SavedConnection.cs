using System;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text.Json;
using System.Threading;
using ImmichFolderWatch.App.Shared.Services;
using ImmichFolderWatch.Core.Configuration;

var config = new AppConfigLoader().LoadForEditing(args[0]);
var checkedAccess = await new ConfigVerificationRunner().CheckImmichAccessAsync(config, args[0], CancellationToken.None);
var names = new[]{"ImmichFolderWatch.Core", "ImmichFolderWatch.Immich", "ImmichFolderWatch.App.Shared"};
var loaded = AppDomain.CurrentDomain.GetAssemblies().Where(assembly => names.Contains(assembly.GetName().Name));
var assemblies = loaded.ToDictionary(assembly => Path.GetFileName(assembly.Location), assembly =>
{
    using var file = File.OpenRead(assembly.Location);
    return Convert.ToHexString(SHA256.HashData(file)).ToLowerInvariant();
});
Console.WriteLine(JsonSerializer.Serialize(new {
    url = checkedAccess.UrlState.ToString(), key = checkedAccess.ApiKeyState.ToString(),
    permissions = checkedAccess.PermissionsState.ToString(), count = checkedAccess.PermissionResults.Count,
    assemblies
}));
