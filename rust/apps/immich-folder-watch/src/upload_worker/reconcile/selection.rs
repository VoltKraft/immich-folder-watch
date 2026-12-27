//! A stopped named mirror may select another album containing the very same asset.
use super::*;

pub(super) fn named_albums(albums: &[(String, String)]) -> HashMap<&str, Option<&str>> {
    let mut by_title = HashMap::new();
    for (id, title) in albums {
        by_title
            .entry(title.as_str())
            .and_modify(|previous| *previous = None)
            .or_insert(Some(id.as_str()));
    }
    by_title
}

/// Preserve a former source scope only while an active named mirror has a
/// synchronized SQL row for that exact former configuration. No old receipt
/// becomes a current membership or confers removal authority through this step.
pub(super) fn retain_receipts(
    sources: &[Source],
    storage: &StorageHandle,
    journal: &mut pending::Journal,
) -> io::Result<()> {
    let mut keep: HashSet<_> = sources
        .iter()
        .filter(|s| s.membership_source.is_some())
        .map(|s| s.resume_scope)
        .collect();
    let inactive: HashSet<pending::Token> = journal
        .entries
        .keys()
        .map(|key| key[..32].try_into().unwrap())
        .filter(|scope| !keep.contains(scope))
        .collect();
    if inactive.is_empty() {
        return Ok(());
    }
    for source in sources {
        let Some(settings) = &source.membership_source else {
            continue;
        };
        // A filter edit leaves the previous membership scope inactive.
        // Retain at most the tokens already in the journal and cache one
        // repeated title, even when the mirror has years of excluded rows.
        let mut previous = None;
        source.visit_history(storage, |row, _| {
            if row.status == EntryStatus::Synchronized
                && row.asset_id.is_some()
                && !row.album_name.is_empty()
                && row.album_name != source.album
                && previous.as_ref() != Some(&row.album_name)
            {
                let scope = membership::source_scope(&settings.with_album_name(&row.album_name))?;
                if inactive.contains(&scope) {
                    keep.insert(scope);
                }
                previous = Some(row.album_name);
            }
            Ok(())
        })?;
    }
    // A busy SQL reader or unavailable mapped source leaves all proofs intact for retry.
    journal.retain_sources(&keep);
    Ok(())
}

impl Source {
    #[allow(clippy::too_many_arguments)]
    pub(super) async fn adopt_album_selection(
        &self,
        http: &AccessHttp<'_>,
        storage: &StorageHandle,
        root: &Directory,
        remote: &RemoteFile,
        row: &SyncEntry,
        old_album: &str,
        journal: Option<&mut pending::Journal>,
        others: OtherSources<'_>,
    ) -> Result<PullOutcome, Failure> {
        let refused =
            || problem("previous album mapping could not be verified; both originals retained");
        let journal = journal.ok_or_else(refused)?;
        let name = remote.path.file_name().ok_or_else(refused)?;
        if remote.path.components().count() != 1
            || row.relative_path.as_str() != remote.path.to_str().ok_or_else(refused)?
            || row.album_name == self.album
            || row.asset_id.as_deref() != Some(&remote.asset.id)
            || row.status != EntryStatus::Synchronized
            || row.tombstone_expires_at_utc.is_some()
        {
            return Err(refused());
        }
        let mut held = root.open_single_link_file(name)?;
        let before = Fingerprint::read(&held)?;
        let stamp = held.change_stamp()?;
        let settings = self.membership_source.as_ref().ok_or_else(refused)?;
        let old_scope = membership::source_scope(&settings.with_album_name(&row.album_name))?;
        let parent_id = root.directory_identity()?;
        let prior = membership::mapping_key(&old_scope, parent_id, old_album, row);
        let Some((proof, true)) = membership::matches_member(journal, &prior, root, &held)? else {
            return Err(refused());
        };
        if row.file_size != before.size
            || row.last_write_time_utc != before.modified
            || !self.check_root(root)?
        {
            return Err(refused());
        }
        let mut remaining = SCAN_LIMIT;
        others.check_album_mirror(root, &held, &mut remaining)?;
        let original = http
            .active_original_digest(&remote.asset.id, row.file_size)
            .await?;
        if repairs::digest(&mut held)? != original {
            return Err(refused());
        }
        let albums = http.list_albums().await?;
        let names = named_albums(&albums);
        let selected = self.flat_album_id.as_deref().ok_or_else(refused)?;
        if names.get(self.album.as_str()) != Some(&Some(selected))
            || names.get(row.album_name.as_str()) != Some(&Some(old_album))
        {
            return Err(refused());
        }
        let assets = http.album_assets(selected).await?;
        if assets.len() > SCAN_LIMIT {
            return Err(refused());
        }
        let key = self.path_key(&remote.path);
        let inventory = Inventory::new(root.clone());
        let mut found = false;
        for asset in assets {
            let (path, present) = inventory
                .destination(self, Path::new(""), &asset.filename)?
                .ok_or_else(refused)?;
            if self.path_key(&path) == key {
                if found || !present || asset.id != remote.asset.id {
                    return Err(refused());
                }
                found = true;
            }
        }
        if !found {
            return Err(refused());
        }
        others.check_album_mirror(root, &held, &mut remaining)?;
        let next = SyncEntry {
            album_name: self.album.clone(),
            ..row.clone()
        };
        let update = self
            .mapping()?
            .validate_stored(&next)
            .map_err(io::Error::other)?;
        let source = self.path.clone();
        let parent = root.clone();
        let next_key = membership::mapping_key(&self.resume_scope, parent_id, selected, &next);
        if journal
            .entries
            .get(&next_key)
            .is_some_and(|existing| *existing != proof)
            || membership::matches_member(journal, &prior, root, &held)? != Some((proof, true))
            || !held.is_current_single_link()?
        {
            return Err(refused());
        }
        // Save the new observation before the SQL commit. Its key contains the
        // exact future row (including album, rowid and transfer time) so it is
        // unusable while SQLite still holds the former selection.
        journal.remember(next_key, proof)?;
        journal.save()?;
        let result =
            committed(
                storage.try_replace_mapping_with_move(row.clone(), update, move || {
                    let check = || -> io::Result<()> {
                        if held.change_stamp()? != stamp
                            || Fingerprint::read(&held)? != before
                            || !held.is_current_single_link()?
                            || !parent.same_directory(&media_root(&source)?)?
                        {
                            return Err(io::Error::other(
                                "local original changed during album re-selection",
                            ));
                        }
                        Ok(())
                    };
                    check().map_err(safe_fs::PublishError::BeforeRename)
                }),
            );
        if let Err(error) = result {
            journal.forget(&next_key);
            journal.save()?;
            return Err(error.into());
        }
        journal.forget(&prior);
        Ok(PullOutcome::Existing)
    }
}
