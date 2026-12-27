use super::*;
use ifw_persistence::SnapshotError;
use std::fs;

#[tokio::test(flavor = "current_thread")]
async fn changed_schema_rejects_the_draft_before_publishing_or_backing_up() -> Result<()> {
    let root = std::env::temp_dir().join(format!("ifw-save-schema-{}", std::process::id()));
    crate::profile::private_dir(&root)?;
    let profile = Profile::open(&root)?;
    let (_, doc) = profile.configuration()?;
    let mut edit = describe(&profile, &doc)?;
    edit["serverUrl"] = json!("https://example.invalid/api");
    edit["apiKey"] = json!("synthetic-only");
    edit["logging"]["target"] = json!("file");
    let mut draft = save_edit(&profile, &edit, false).await?;
    draft["maxAttempts"] = json!(7);

    let yaml = profile.live.join("config.yaml");
    let database = profile.live.join("sync-state.db");
    let original = fs::read(&yaml)?;
    let active = profile.active_directory()?.directory();
    let identity = || active.single_link_identity(OsStr::new("config.yaml"));
    let before = identity()?;
    let backup = profile.backups.join(format!(
        "settings-{}.yaml",
        draft["revision"].as_str().unwrap()
    ));
    assert!(!backup.try_exists()?);
    // Change only PRAGMA user_version in the closed, synthetic rollback database.
    let supported = fs::read(&database)?;
    let mut future = supported.clone();
    assert_eq!(&future[60..64], &1i32.to_be_bytes());
    future[60..64].copy_from_slice(&99i32.to_be_bytes());
    fs::write(&database, &future)?;
    let error = save_edit(&profile, &draft, false).await.unwrap_err();
    assert_eq!(
        error.downcast_ref(),
        Some(&HistoryError::Source(SnapshotError::UnsupportedVersion(99)))
    );
    assert_eq!(fs::read(&yaml)?, original);
    assert!(identity()? == before);
    assert_eq!(fs::read(&database)?, future);
    assert!(!backup.try_exists()?);
    assert!(!transaction::pending(active)?);

    fs::write(&database, supported)?;
    let saved = save_edit(&profile, &draft, false).await?;
    assert_eq!(saved["maxAttempts"], 7);
    assert_eq!(fs::read(backup)?, original);
    let (_, reopened) = profile.configuration()?;
    assert_eq!(saved, describe(&profile, &reopened)?);
    drop(profile);
    fs::remove_dir_all(root)?;
    Ok(())
}
