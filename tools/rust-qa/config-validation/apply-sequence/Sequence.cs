using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using ImmichFolderWatch.App.Shared.Services;
using ImmichFolderWatch.Core.Configuration;
using ImmichFolderWatch.Core.Models;

var root = Path.GetFullPath(args.Single());
if (File.ReadAllText(Path.Combine(root, "qa.marker")) != "private-signed-apply" ||
    Directory.GetFileSystemEntries(root).Length != 1)
{
    throw new InvalidOperationException("The observer requires a new marked synthetic directory.");
}
string[] cases = ["allowed", "optional-denied", "required-warning", "required-denied", "bad-url", "bad-key",
    "invalid-local", "cancel-before", "cancel-in-check", "cancel-in-notification", "cancel-in-saving",
    "throw-in-check", "throw-in-notification", "throw-in-saving", "throw-in-restart",
    "cancel-in-restart", "existing-directory"];
foreach (var policy in cases)
{
    var dir = Path.Combine(root, policy);
    Directory.CreateDirectory(dir, UnixFileMode.UserRead | UnixFileMode.UserWrite | UnixFileMode.UserExecute);
    Directory.CreateDirectory(Path.Combine(dir, "media"));
    string target = Path.Combine(dir, "config.yaml");
    byte[] original = new UTF8Encoding(true).GetPreamble().Concat(Encoding.UTF8.GetBytes("watch: {}\n")).ToArray();
    if (policy == "existing-directory")
    {
        Directory.CreateDirectory(target);
    }
    else
    {
        File.WriteAllBytes(target, original);
    }
    string Digest() => File.Exists(target) ? Convert.ToHexString(SHA256.HashData(File.ReadAllBytes(target))) : "directory";
    var before = Digest();
    var events = new List<object>();
    using var cancel = new CancellationTokenSource();
    var config = new AppConfig
    {
        Immich = new ImmichSettings { ServerApiUrl = "https://fixture.invalid/api", ApiKey = "synthetic-sequence-key" },
        Watch = new WatchSettings { Sources = [new() { Path = policy == "invalid-local" ? "missing" : "media", Extensions = [" .JpG "] }] },
        Logging = new LoggingSettings { Target = LogTargets.File, LogDirectory = "logs" },
        Localization = new LocalizationSettings { Language = "de" }
    };
    AppConfig? checkedConfig = null;
    var permission = policy switch
    {
        "optional-denied" or "required-denied" => CheckState.Failed,
        "required-warning" => CheckState.Warning,
        _ => CheckState.Passed,
    };
    var access = new ImmichAccessCheckResult
    {
        UrlState = policy == "bad-url" ? CheckState.Failed : CheckState.Passed, UrlMessage = "synthetic URL",
        ApiKeyState = policy == "bad-key" ? CheckState.Failed : CheckState.Passed, ApiKeyMessage = "synthetic key",
        PermissionsState = policy == "optional-denied" ? CheckState.Passed : permission,
        PermissionResults = [new() { PermissionName = "asset.upload", DisplayName = "Asset Upload",
            State = permission,
            BlocksConfigVerification = policy != "optional-denied", Message = "synthetic permission" }]
    };
    void Inject(string step)
    {
        if (policy == "throw-in-" + step)
        {
            throw new IOException("Synthetic " + step + " failure.");
        }
        if (policy == "cancel-in-" + step)
        {
            cancel.Cancel();
        }
    }

    var service = new ConfigApplyService((normalized, path, token) =>
    {
        if (path != target || token != cancel.Token || normalized.Watch.Sources.Single().Path != Path.Combine(dir, "media"))
        {
            throw new InvalidProgramException("Unexpected configuration, path or token at the access check.");
        }
        events.Add(new { stage = "check", digest = Digest() });
        checkedConfig = normalized;
        Inject("check");
        return Task.FromResult(access);
    });
    if (policy == "cancel-before")
    {
        cancel.Cancel();
    }
    VerificationResult? result = null;
    Exception? error = null;
    bool sameReference = false;
    try
    {
        result = await service.ApplyAsync(config, target, (normalized, token) =>
        {
            sameReference = ReferenceEquals(checkedConfig, normalized);
            if (!sameReference || token != cancel.Token)
            {
                throw new InvalidProgramException("The restart received a different draft or token.");
            }
            events.Add(new { stage = "restart", digest = Digest() });
            Inject("restart");
            token.ThrowIfCancellationRequested();
            return Task.CompletedTask;
        }, report =>
        {
            events.Add(new { stage = "report", digest = Digest(), url = report.UrlState.ToString(),
                             errors = report.GetBlockingErrors().ToArray() });
            Inject("notification");
        }, () =>
        {
            events.Add(new { stage = "saving", digest = Digest() });
            Inject("saving");
        }, cancel.Token);
    }
    catch (Exception ex)
    {
        error = ex;
    }

    var after = Digest();
    bool saved = before != after;
    if (saved)
    {
        var actual = new AppConfigLoader().Load(target);
        if (actual.Localization.Language != "de" || actual.Watch.Sources.Single().Path != Path.Combine(dir, "media"))
        {
            throw new InvalidProgramException("The saved file did not reopen with the checked settings.");
        }
    }
    Console.WriteLine(JsonSerializer.Serialize(new
    {
        policy, before, after, saved, events, sameReference,
        success = result?.Success, errors = result?.Errors, exception = error?.GetType().Name,
        directory = Directory.GetFileSystemEntries(dir).Select(Path.GetFileName).OrderBy(name => name).ToArray(),
    }));
}
