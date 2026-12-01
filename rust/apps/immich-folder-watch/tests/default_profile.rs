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
    fn new() -> Self {
        let path =
            std::env::temp_dir().join(format!("ifw-default-selection-{}", std::process::id()));
        fs::DirBuilder::new().mode(0o700).create(&path).unwrap();
        Self(path)
    }

    fn run(&self, args: &[&str]) -> Output {
        Command::new(env!("CARGO_BIN_EXE_immich-folder-watch-worker"))
            .args(args)
            .env("HOME", &self.0)
            .env("XDG_DATA_HOME", self.0.join("data"))
            .env("XDG_CONFIG_HOME", self.0.join("config"))
            .output()
            .unwrap()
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
fn ordinary_selection_is_read_only_and_an_invalid_claim_never_bootstraps_a_substitute() {
    let home = Home::new();
    let initial = home.read(&["select-profile"]);
    assert_eq!(initial["selection"], "default");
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
    assert_eq!(
        fs::read(Path::new(missing).join("active/config.yaml")).unwrap(),
        original
    );
    assert_eq!(
        fs::read_to_string(registry.join("installed-profile-v1.json")).unwrap(),
        claim
    );
}
