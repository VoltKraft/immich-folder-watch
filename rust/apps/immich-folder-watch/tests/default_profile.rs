//! Use a separate Linux home so registry failures cannot affect the real desktop.
#![cfg(target_os = "linux")]

use serde_json::{Value, json};
use std::{
    fs,
    os::unix::fs::DirBuilderExt,
    path::{Path, PathBuf},
    process::{Command, Output},
};

struct Home(PathBuf);

impl Home {
    fn new(name: &str) -> Self {
        let path = std::env::temp_dir().join(format!("ifw-{name}-{}", std::process::id()));
        fs::DirBuilder::new().mode(0o700).create(&path).unwrap();
        Self(path)
    }

    fn command(&self, args: &[&str]) -> Command {
        let mut command = Command::new(env!("CARGO_BIN_EXE_immich-folder-watch-worker"));
        command
            .args(args)
            .env("HOME", &self.0)
            .env("XDG_DATA_HOME", self.0.join("data"))
            .env("XDG_CONFIG_HOME", self.0.join("config"));
        command
    }

    fn run(&self, args: &[&str]) -> Output {
        self.command(args).output().unwrap()
    }

    fn read(&self, args: &[&str]) -> Value {
        let output = self.run(args);
        assert!(
            output.status.success(),
            "{}",
            String::from_utf8_lossy(&output.stderr)
        );
        serde_json::from_slice(&output.stdout).unwrap()
    }
}

impl Drop for Home {
    fn drop(&mut self) {
        fs::remove_dir_all(&self.0).unwrap();
    }
}

#[test]
fn foreign_or_missing_log_target_is_displayed_natively_and_saved_only_on_request() {
    use ifw_persistence::config_yaml::{LegacyTextProfile, decode_with_profile};
    let home = Home::new("log-target");
    for (name, target) in [("foreign", "target: eventLog, "), ("missing", "")] {
        let profile = home.0.join(name);
        let path = profile.to_str().unwrap();
        home.read(&["--profile", path, "describe"]);
        let config = profile.join("active/config.yaml");
        let original = format!(
            "immich: {{serverApiUrl: 'https://example.invalid/api'}}\nlogging: {{{target}logDirectory: old-logs}}\n"
        );
        fs::write(&config, &original).unwrap();

        let shown = home.read(&["--profile", path, "describe"]);
        assert_eq!(shown["logging"]["target"], "journald");
        assert_eq!(shown["logging"]["logDirectory"], "old-logs");
        assert_eq!(
            home.read(&["--profile", path, "logs"])["viewer"]["target"],
            "activity"
        );
        assert_eq!(fs::read(&config).unwrap(), original.as_bytes());
        assert_eq!(fs::read_dir(profile.join("backups")).unwrap().count(), 0);

        let edit = json!({
            "revision": shown["revision"], "serverUrl": shown["serverUrl"],
            "sources": shown["sources"], "maxAttempts": 12
        });
        let (reader, writer) = std::io::pipe().unwrap();
        serde_json::to_writer(writer, &edit).unwrap();
        let output = home
            .command(&["--profile", path, "save"])
            .stdin(reader)
            .output()
            .unwrap();
        assert!(
            output.status.success(),
            "{}",
            String::from_utf8_lossy(&output.stderr)
        );
        let reopened = home.read(&["--profile", path, "describe"]);
        assert_eq!(reopened["logging"], shown["logging"]);
        assert_eq!(reopened["maxAttempts"], 12);
        let saved = decode_with_profile(
            &fs::read(config).unwrap(),
            LegacyTextProfile::IcuUnicode15_1,
        )
        .unwrap();
        assert_eq!(saved.settings().logging.target(), "journald");
        assert_eq!(saved.settings().logging.log_directory, "old-logs");
        let revision = shown["revision"].as_str().unwrap();
        assert_eq!(
            fs::read(profile.join(format!("backups/settings-{revision}.yaml"))).unwrap(),
            original.as_bytes()
        );
    }
}

#[test]
fn saved_key_display_is_bound_to_the_profile_and_uses_only_the_private_reply() {
    use std::io::Read;
    let home = Home::new("key-display");
    let make_profile = |name| {
        let path = home.0.join(name);
        home.read(&["--profile", path.to_str().unwrap(), "describe"]);
        path
    };
    let profile = make_profile("shown");
    let other = make_profile("other");
    let key = format!("sample-for-key-display-{}", std::process::id());
    let yaml = serde_json::to_vec(&json!({"immich":{"apiKey":key}})).unwrap();
    for path in [&profile, &other] {
        fs::write(path.join("active/config.yaml"), &yaml).unwrap();
    }
    let report = home.read(&["--profile", profile.to_str().unwrap(), "describe"]);
    assert!(report["canRevealSavedKey"] == true && !report.to_string().contains(&key));
    let command = |path: &Path| {
        home.command(&[
            "--profile",
            path.to_str().unwrap(),
            "editor-key-view",
            report["profileId"].as_str().unwrap(),
            report["revision"].as_str().unwrap(),
        ])
    };
    let display = |path: &Path| {
        let (mut reader, writer) = std::io::pipe().unwrap();
        let output = command(path).stdin(writer).output().unwrap();
        let mut displayed = String::new();
        reader.read_to_string(&mut displayed).unwrap();
        assert!(
            output.stdout.is_empty() && !String::from_utf8_lossy(&output.stderr).contains(&key)
        );
        (output.status.success(), displayed)
    };
    let (ok, shown) = display(&profile);
    assert!(ok && shown == key);
    let (ok, shown) = display(&other);
    assert!(!ok && shown.is_empty());
    let ordinary_streams = command(&profile).output().unwrap();
    assert!(!ordinary_streams.status.success() && ordinary_streams.stdout.is_empty());
    assert!(!String::from_utf8_lossy(&ordinary_streams.stderr).contains(&key));
    let config = profile.join("active/config.yaml");
    fs::write(&config, b"immich: {apiKey: REPLACE_WITH_IMMICH_API_KEY}\n").unwrap();
    let (ok, shown) = display(&profile);
    assert!(!ok && shown.is_empty());
    assert!(
        home.read(&["--profile", profile.to_str().unwrap(), "describe"])["canRevealSavedKey"]
            == false
    );
}

#[test]
fn a_scan_bound_to_the_displayed_revision_cannot_initialize_or_scan_a_changed_profile() {
    let home = Home::new("displayed-revision");
    let profile = home.0.join("prototype");
    let path = profile.to_str().unwrap();
    let scan =
        |revision: &str| home.run(&["--profile", path, "scan", "--expect-revision", revision]);
    assert!(!scan("missing").status.success());
    assert!(!profile.exists());

    let original = home.read(&["--profile", path, "describe"]);
    let config = profile.join("active/config.yaml");
    let mut edited = fs::read(&config).unwrap();
    edited.extend_from_slice(b"\n# External edit\n");
    fs::write(&config, &edited).unwrap();
    let database = profile.join("active/sync-state.db");
    let before = fs::read(&database).unwrap();
    let refused = scan(original["revision"].as_str().unwrap());
    assert!(!refused.status.success() && refused.stdout.is_empty());
    assert_eq!(
        serde_json::from_slice::<Value>(&refused.stderr).unwrap()["error"],
        "Saved settings changed before the scan could start. Reload the profile."
    );
    assert_eq!(fs::read(config).unwrap(), edited);
    assert_eq!(fs::read(database).unwrap(), before);
    assert_eq!(fs::read_dir(profile.join("backups")).unwrap().count(), 0);
}

#[test]
fn ordinary_selection_is_read_only_and_an_invalid_claim_never_bootstraps_a_substitute() {
    let home = Home::new("default-selection");
    let initial = home.read(&["select-profile"]);
    assert_eq!(initial["selection"], "default");
    assert_eq!(home.read(&["select-profile", "--offer-import"]), initial);
    let source = home
        .0
        .join(".var/app/io.github.voltkraft.immich-folder-watch/config/immich-folder-watch");
    fs::create_dir_all(source.join("config.yaml")).unwrap();
    // An unusable donor leaves the ordinary default available, including for a
    // foreground second launch. The worker must not bootstrap it while looking.
    let warning = home.read(&["select-profile", "--offer-import"]);
    assert_eq!(warning["selection"], "default");
    assert!(warning["importWarning"].is_string());
    assert_eq!(home.read(&["select-profile", "--background"]), initial);
    assert!(
        !home
            .run(&["--profile", "/unused", "select-profile", "--offer-import"])
            .status
            .success()
    );
    let default = initial["path"].as_str().unwrap();
    let registry = home.0.join(".local/share/immich-folder-watch-imports");
    assert!(!registry.exists() && !Path::new(default).exists());
    fs::create_dir_all(&registry).unwrap();
    assert_eq!(home.read(&["select-profile"]), initial);
    let explicit = home.0.join("independent");
    let explicit = explicit.to_str().unwrap();
    fs::write(registry.join("installed-profile-v1.json"), b"{").unwrap();
    assert!(
        !home
            .run(&["select-profile", "--background"])
            .status
            .success()
    );
    assert!(
        !home
            .run(&[
                "--profile",
                default,
                "--expect-profile",
                "default",
                "describe"
            ])
            .status
            .success()
    );
    assert!(home.read(&["--profile", explicit, "describe"])["revision"].is_string());
    assert!(
        home.read(&["--profile", explicit, "select-profile", "--background"])["selection"]
            .is_null()
    );
    let missing = home.0.join("registered");
    let missing = missing.to_str().unwrap();
    assert!(
        !home
            .run(&["--profile", missing, "select-profile", "--background"])
            .status
            .success()
    );
    let claim = json!({"version":1,"destination":missing}).to_string();
    fs::write(registry.join("installed-profile-v1.json"), &claim).unwrap();
    assert!(!home.run(&["describe"]).status.success());
    assert!(
        !home
            .run(&["--profile", missing, "describe"])
            .status
            .success()
    );
    assert!(!Path::new(missing).exists() && !Path::new(default).exists());
    fs::rename(explicit, missing).unwrap();
    let original = fs::read(Path::new(missing).join("active/config.yaml")).unwrap();
    assert!(!home.run(&["select-profile"]).status.success());
    assert!(
        !home
            .run(&["select-profile", "--offer-import"])
            .status
            .success()
    );
    assert_eq!(
        fs::read(Path::new(missing).join("active/config.yaml")).unwrap(),
        original
    );
    assert_eq!(
        fs::read_to_string(registry.join("installed-profile-v1.json")).unwrap(),
        claim
    );
}
