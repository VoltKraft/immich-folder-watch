use super::{ID, OTHER_ID, Profile, SourceJournal};
use ifw_legacy::{EntryStatus, timestamp::UtcTicks};
use ifw_persistence::{
    Snapshot, SnapshotError, SyncEntry,
    recovery::{AlbumCheckpointHistory, RecoveryError},
};
use std::fs;

fn rows(profile: &Profile) -> Vec<SyncEntry> {
    let mut entries = Vec::new();
    Snapshot::open(&profile.database())
        .unwrap()
        .visit_entries::<SnapshotError>(|row| {
            entries.push(row);
            Ok(())
        })
        .unwrap();
    entries
}

#[test]
fn an_imported_tombstone_requires_the_exact_row_in_the_registered_generation() {
    let fixture = Profile::new();
    let marked = rows(&fixture)
        .into_iter()
        .find(|row| row.status == EntryStatus::Tombstone)
        .unwrap();
    fixture.initialize(SourceJournal::Rollback, 1, ID).unwrap();
    let mut history = AlbumCheckpointHistory::new(fixture.backups(), ID);
    assert!(history.checkpoint_has_album_tombstone(1, &marked).unwrap());
    let mut different = marked.clone();
    different.relative_path.push('X');
    assert!(
        !history
            .checkpoint_has_album_tombstone(1, &different)
            .unwrap()
    );
    let mut other = AlbumCheckpointHistory::new(fixture.backups(), OTHER_ID);
    assert_eq!(
        other.checkpoint_has_album_tombstone(1, &marked),
        Err(RecoveryError::WrongGeneration)
    );
}

#[test]
fn a_pre_removal_row_is_read_from_the_verified_image_with_its_original_time() {
    let fixture = Profile::new();
    let original = rows(&fixture)
        .into_iter()
        .find(|row| row.status == EntryStatus::Synchronized && !row.album_name.is_empty())
        .unwrap();
    fixture.initialize(SourceJournal::Rollback, 2, ID).unwrap();
    let mut marked = original.clone();
    marked.status = EntryStatus::Tombstone;
    let sync = original.last_synchronized_at_utc.ticks() + 1;
    marked.last_synchronized_at_utc = UtcTicks::from_ticks(sync).unwrap();
    marked.tombstone_expires_at_utc = Some(UtcTicks::from_ticks(sync + 1_200_000_000).unwrap());
    let mut history = AlbumCheckpointHistory::new(fixture.backups(), ID);
    assert_eq!(
        history.prior_album_mapping(&marked).unwrap(),
        Some(original.clone())
    );
    let mut different = marked.clone();
    different.asset_id = Some("different-asset".into());
    assert_eq!(history.prior_album_mapping(&different).unwrap(), None);

    let config = fixture.generation(2).join("config.yaml");
    fs::write(config, b"changed after the sealed image was opened").unwrap();
    // A worker keeps its already verified bytes. A new worker must reject this generation.
    assert_eq!(
        history.prior_album_mapping(&marked).unwrap(),
        Some(original)
    );
    let mut reopened = AlbumCheckpointHistory::new(fixture.backups(), ID);
    assert_eq!(
        reopened.prior_album_mapping(&marked),
        Err(RecoveryError::ContentMismatch)
    );
}
