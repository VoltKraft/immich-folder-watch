//! A private digest ties a complete named-album observation to its committed
//! mapping and local object. It never supplies a name or an asset ID to act on.
use super::*;
use ifw_persistence::SyncEntry;
use sha2::{Digest, Sha256};

pub(super) fn source_scope(
    source: &ifw_persistence::config_yaml::WatchSource,
) -> io::Result<pending::Token> {
    Ok(Sha256::digest(serde_json::to_vec(source)?).into())
}

pub(super) fn mapping_key(
    source: &pending::Token,
    parent: safe_fs::FileIdentity,
    album: &str,
    row: &SyncEntry,
) -> pending::Key {
    let mut digest = Sha256::new();
    for text in [
        album,
        &row.account_scope,
        &row.source_path,
        &row.relative_path,
        &row.album_name,
        row.asset_id.as_deref().unwrap_or_default(),
    ] {
        digest.update((text.len() as u64).to_le_bytes());
        digest.update(text);
    }
    digest.update(row.rowid.to_le_bytes());
    digest.update((row.direction as i32).to_le_bytes());
    digest.update(row.file_size.to_le_bytes());
    digest.update(row.last_write_time_utc.ticks().to_le_bytes());
    digest.update(row.last_synchronized_at_utc.ticks().to_le_bytes());
    let mut key = [0; 88];
    key[..32].copy_from_slice(source);
    key[32..56].copy_from_slice(&parent.to_bytes());
    key[56..].copy_from_slice(&digest.finalize());
    key
}

/// Member keys are sorted by source, parent and mapping digest. A different
/// parent can veto expiry, but no receipt alone authorizes a recovery move.
pub(super) fn conflicting_parent(
    journal: &pending::Journal,
    scope: &pending::Token,
    parent: safe_fs::FileIdentity,
) -> bool {
    let mut start = [0; 88];
    let mut end = [u8::MAX; 88];
    start[..32].copy_from_slice(scope);
    end[..32].copy_from_slice(scope);
    let mut keys = journal.entries.range(start..=end);
    let different = |(key, _): (&pending::Key, &pending::Token)| key[32..56] != parent.to_bytes();
    keys.next().is_some_and(different) || keys.next_back().is_some_and(different)
}

fn object_stamp(
    folder: Option<[u8; 32]>,
    file: safe_fs::FileIdentity,
    generation: Option<[u8; 32]>,
    change: [u8; 16],
) -> Option<pending::Token> {
    Some(
        Sha256::new()
            .chain_update(folder?)
            .chain_update(file.to_bytes())
            .chain_update(generation?)
            .chain_update(change)
            .finalize()
            .into(),
    )
}

impl UploadWorker {
    pub(super) fn finish_membership_pass(&mut self, report: &mut ScanReport) {
        for source in &mut self.sources {
            if let Some(error) = source.membership_error.take() {
                report.deferred(
                    &source.path,
                    &format!("could not save offline album membership history: {error}"),
                );
            }
        }
        if let Some(journal) = &mut self.membership
            && let Err(error) = journal.save()
        {
            report.deferred(Path::new("Album membership history"), &error.to_string());
        }
    }
}

impl Source {
    pub(super) fn membership_observed(&mut self, result: io::Result<bool>) -> bool {
        result.unwrap_or_else(|error| {
            self.membership_error = Some(error.to_string());
            false
        })
    }

    pub(super) fn retain_album_members<'a>(
        &self,
        journal: &mut pending::Journal,
        parent: &Directory,
        album: &str,
        rows: impl Iterator<Item = &'a SyncEntry>,
    ) -> io::Result<()> {
        if !journal.entries.is_empty() {
            let parent = parent.directory_identity()?;
            let current = rows
                .filter(|r| r.status == EntryStatus::Synchronized)
                .map(|r| mapping_key(&self.resume_scope, parent, album, r))
                .collect();
            journal.retain_memberships(&self.resume_scope, &current);
        }
        Ok(())
    }

    pub(super) fn pin_album_member(
        &self,
        enabled: bool,
        parent: &Directory,
        name: &OsStr,
        expected: safe_fs::FileIdentity,
    ) -> Option<safe_fs::FileObservation> {
        if enabled && self.flat_album_in_inventory {
            // The caller still holds the selected reader or publication handle.
            // Keep the same object alive across the NTFS writer-to-reader handoff.
            parent
                .observe_child_file(name)
                .ok()
                .filter(|pin| pin.identity() == expected)
        } else {
            None
        }
    }

    /// Re-observing an existing mapping cannot give a competing object the
    /// previous object's membership, even when its size, time and bytes match.
    pub(super) fn record_album_member(
        &self,
        journal: &mut pending::Journal,
        row: &SyncEntry,
        parent: &Directory,
        pin: Option<&safe_fs::FileObservation>,
        fingerprint: Fingerprint,
    ) -> io::Result<bool> {
        let Some(album) = self
            .flat_album_id
            .as_deref()
            .filter(|_| self.flat_album_in_inventory)
        else {
            return Ok(false);
        };
        if row.status != EntryStatus::Synchronized
            || row.album_name != self.album
            || row.file_size != fingerprint.size
            || row.last_write_time_utc != fingerprint.modified
        {
            return Ok(false);
        }
        let name = Path::new(&row.relative_path).file_name();
        let key = mapping_key(&self.resume_scope, parent.directory_identity()?, album, row);
        let Some((pin, name)) = pin.zip(name) else {
            return Ok(!journal.entries.contains_key(&key));
        };
        if parent.single_link_identity(name)? != pin.identity() {
            return Ok(false);
        }
        if self
            .confirmed
            .get(&self.path_key(Path::new(&row.relative_path)))
            .is_some_and(|prior| !prior.identifies(pin.identity()))
        {
            return Ok(false);
        }
        let stamp = object_stamp(
            parent.recorded_generation()?,
            pin.identity(),
            pin.recorded_generation()?,
            pin.change_stamp()?,
        );
        if let Some(expected) = journal.entries.get(&key) {
            return Ok(stamp.as_ref() == Some(expected));
        }
        if let Some(stamp) = stamp {
            journal.remember(key, stamp)?;
        }
        Ok(true)
    }

    pub(super) fn record_upload_member(
        &self,
        journal: &mut pending::Journal,
        album: &str,
        row: &SyncEntry,
        parent: &Directory,
        file: &VerifiedFile,
    ) -> io::Result<()> {
        let key = mapping_key(&self.resume_scope, parent.directory_identity()?, album, row);
        if row.album_name == self.album
            && row.status == EntryStatus::Synchronized
            && row.direction == TransferDirection::Upload
            && !journal.entries.contains_key(&key)
            && let Some(stamp) = object_stamp(
                parent.recorded_generation()?,
                file.identity(),
                file.recorded_generation()?,
                file.change_stamp()?,
            )
        {
            journal.remember(key, stamp)?;
        }
        Ok(())
    }

    /// An existing receipt takes precedence over an observation restored from
    /// file size and time. A prior mapping never transfers to a replacement.
    pub(super) fn recorded_member_matches(
        &self,
        journal: Option<&pending::Journal>,
        album: &str,
        row: &SyncEntry,
        parent: &Directory,
        file: &VerifiedFile,
    ) -> io::Result<Option<bool>> {
        let Some(journal) = journal else {
            return Ok(None);
        };
        let key = mapping_key(&self.resume_scope, parent.directory_identity()?, album, row);
        Ok(matches_member(journal, &key, parent, file)?.map(|(_, matched)| matched))
    }
}

/// A stored proof cannot be established by this read. Return the original
/// digest as well so the caller can bind the same observed object to a new row.
pub(super) fn matches_member(
    journal: &pending::Journal,
    key: &pending::Key,
    parent: &Directory,
    file: &VerifiedFile,
) -> io::Result<Option<(pending::Token, bool)>> {
    let Some(expected) = journal.entries.get(key) else {
        return Ok(None);
    };
    let stamp = object_stamp(
        parent.recorded_generation()?,
        file.identity(),
        file.recorded_generation()?,
        file.change_stamp()?,
    );
    Ok(Some((*expected, stamp.as_ref() == Some(expected))))
}

#[cfg(test)]
mod tests {
    use super::*;
    use ifw_persistence::config_yaml::{LegacyTextProfile, decode_with_profile};

    #[test]
    fn former_album_scope_matches_the_original_typed_source_only() {
        let config = |album: &str, extensions: &str| {
            let yaml = format!(
                "watch:\n  sources:\n    - path: 'Sample photos'\n      syncMode: sync\n      albumName: '{album}'\n      extensions: [{extensions}]\n"
            );
            decode_with_profile(yaml.as_bytes(), LegacyTextProfile::IcuUnicode15_1)
                .unwrap()
                .into_editable()
                .unwrap()
                .runtime_settings(&std::env::temp_dir())
                .unwrap()
        };
        let old = config("Old album", "jpg");
        let selected = config("New album", "jpg");
        let previous = &old.settings().watch.sources[0];
        let historical: pending::Token =
            Sha256::digest(serde_json::to_vec(previous).unwrap()).into();
        let recovered = selected.settings().watch.sources[0].with_album_name("Old album");
        assert_eq!(
            serde_json::to_vec(&recovered).unwrap(),
            serde_json::to_vec(previous).unwrap()
        );
        assert_eq!(source_scope(&recovered).unwrap(), historical);
        assert_ne!(
            source_scope(&selected.settings().watch.sources[0]).unwrap(),
            historical
        );
        let different = config("New album", "jpg, png");
        assert_ne!(
            source_scope(&different.settings().watch.sources[0].with_album_name("Old album"))
                .unwrap(),
            historical
        );
    }
}
