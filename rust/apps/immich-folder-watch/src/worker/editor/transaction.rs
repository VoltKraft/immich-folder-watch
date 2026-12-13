//! Reconcile an interrupted ordinary Save under the persistent profile writer.
//! A receipt binds the private roots, writer, original, candidate and approved bytes.
//! A separate copy in the backup directory prevents a substituted live receipt from
//! authorizing cleanup. No filename from a receipt is ever used as a path.
use super::{Profile, Result, hex, keep_exact, read_bytes, read_held};
use crate::profile::{TEXT, sync_directory};
use ifw_persistence::config_file::PrivateProfileWriter;
#[cfg(windows)]
use ifw_persistence::config_yaml::MAX_FILE_BYTES;
use ifw_persistence::config_yaml::decode_with_profile;
use immich_folder_watch::upload_worker::{
    JournalTransition, PendingApproval, PendingUploadEdit, prepare_saved_uploads,
};
use safe_fs::{Directory, EntryKind, VerifiedFile};
use serde_json::{Value, json};
use sha2::{Digest, Sha256};
use std::{ffi::OsStr, io::Write};

const RECEIPT: &str = "settings-save.receipt";
const NEXT: &str = "settings-save-next.yaml";
const PRIOR: &str = "settings-save-prior.yaml";
const ACTIVE: &str = "config.yaml";
const LIMIT: usize = 32768;
const UNCERTAIN: &str =
    "Incomplete or unfamiliar settings transaction. Its files were preserved for inspection.";
type Member = ([u8; 24], [u8; 32]);
const LEGACY: &str = "ifw-prototype-settings-v1";
const CURRENT: &str = "ifw-prototype-settings-v2";

fn transitions(value: &Value) -> Result<Vec<JournalTransition>> {
    let rows = value.as_array().filter(|v| v.len() <= 2).ok_or(UNCERTAIN)?;
    rows.iter()
        .map(|r| serde_json::from_value(r.clone()).map_err(|_| UNCERTAIN.into()))
        .collect()
}

fn digest(bytes: &[u8]) -> [u8; 32] {
    Sha256::digest(bytes).into()
}

fn archive(bytes: &[u8]) -> String {
    format!("settings-receipt-{}.json", hex(digest(bytes)))
}

// A settings save can precede the first opening of an imported database.
// This only permits checking the staged database's identities and digests.
pub(crate) fn only_settings_or_interrupted_backups(
    dir: &Directory,
    mut interrupted: impl FnMut(&OsStr) -> bool,
) -> bool {
    dir.entries(LIMIT).is_ok_and(|rows| {
        rows.iter().all(|entry| match entry.kind {
            EntryKind::File => entry.name.to_str().is_some_and(settings_backup_name),
            EntryKind::Directory => interrupted(&entry.name),
            _ => false,
        })
    })
}

fn settings_backup_name(name: &str) -> bool {
    [
        ("settings-", ".yaml"),
        ("settings-receipt-", ".json"),
        ("upload-resume-", ".json"),
    ]
    .iter()
    .any(|&(prefix, suffix)| {
        name.strip_prefix(prefix)
            .and_then(|part| part.strip_suffix(suffix))
            .is_some_and(|id| {
                id.len() == 64 && id.bytes().all(|b| matches!(b, b'0'..=b'9' | b'a'..=b'f'))
            })
    })
}

#[test]
fn only_exact_settings_archive_names_allow_checking_staged_data() {
    let id = "0123456789abcdef".repeat(4);
    for (prefix, suffix) in [
        ("settings-", ".yaml"),
        ("settings-receipt-", ".json"),
        ("upload-resume-", ".json"),
    ] {
        assert!(settings_backup_name(&format!("{prefix}{id}{suffix}")));
        for invalid in [
            &id[1..],
            &format!("0{id}"),
            &id.to_uppercase(),
            &id.replace('f', "g"),
        ] {
            assert!(!settings_backup_name(&format!("{prefix}{invalid}{suffix}")));
        }
    }
    assert!(!settings_backup_name(&format!("settings-{id}.json")));
    assert!(!settings_backup_name(&format!("snapshot-{id}.yaml")));
}

fn reserved(dir: &Directory) -> Result<[bool; 3]> {
    let mut present = [false; 3];
    for entry in dir.entries(LIMIT)? {
        let lower = entry.name.as_encoded_bytes().to_ascii_lowercase();
        if [
            b"settings-save".as_slice(),
            b"settings-next-",
            b"settings-prior-",
        ]
        .iter()
        .any(|prefix| lower.starts_with(prefix))
        {
            let i = [RECEIPT, NEXT, PRIOR]
                .iter()
                .position(|s| entry.name == OsStr::new(s))
                .filter(|_| entry.kind == EntryKind::File)
                .ok_or(UNCERTAIN)?;
            present[i] = true;
        }
    }
    if !present[0] && (present[1] || present[2]) {
        return Err(UNCERTAIN.into());
    }
    Ok(present)
}

pub(crate) fn pending(dir: &Directory) -> Result<bool> {
    Ok(reserved(dir)?[0])
}

fn record(
    backups: &Directory,
    dir: &Directory,
    receipt_id: [u8; 24],
    old: Member,
    new: Member,
    approved: Option<&[JournalTransition]>,
) -> Result<(Value, Vec<u8>)> {
    let backup_name = format!("settings-{}.yaml", hex(old.1));
    let mut backup = backups.open_single_link_file(OsStr::new(&backup_name))?;
    let original_bytes = read_held(&mut backup)?;
    if digest(&original_bytes) != old.1 || old.0 == new.0 || old.1 == new.1 {
        return Err(UNCERTAIN.into());
    }
    let mut data = json!({
        "format": LEGACY,
        "profile": Profile::directory_id(dir)?, "backupDirectory": backups.directory_identity()?.to_bytes(),
        "writer": dir.single_link_identity(OsStr::new("writer.lock"))?.to_bytes(),
        "backup": backup.identity().to_bytes(), "receipt": receipt_id, "original": old, "replacement": new
    });
    if let Some(rows) = approved {
        data["format"] = CURRENT.into();
        data["uploadJournals"] = json!(rows);
    }
    Ok((data, original_bytes))
}

fn check(file: &mut VerifiedFile, expected: Member) -> Result<Vec<u8>> {
    if file.identity().to_bytes() == expected.0 {
        let contents = read_held(file)?;
        if digest(&contents) == expected.1 {
            return Ok(contents);
        }
    }
    Err(UNCERTAIN.into())
}

fn checked(dir: &Directory, name: &str, expected: Member) -> Result<VerifiedFile> {
    let mut file = dir.open_single_link_file(OsStr::new(name))?;
    check(&mut file, expected)?;
    Ok(file)
}

fn pending_upload_edit(
    profile: &Profile,
    old: &[u8],
    new: &[u8],
    approval: PendingApproval<'_>,
) -> Result<Option<PendingUploadEdit>> {
    Ok(prepare_saved_uploads(
        profile.root_directory.clone(),
        profile
            .live
            .parent()
            .ok_or("missing private profile root")?,
        &profile.id,
        &profile.config_base,
        decode_with_profile(old, TEXT)?,
        decode_with_profile(new, TEXT)?,
        approval,
    )?)
}

// A v1 settings exchange could already be on disk at upgrade. Keep two
// matching copies of its journal approval before changing either account.
// Both names are derived from the verified original settings receipt.
fn legacy_upload_edit(
    profile: &Profile,
    receipt: &[u8],
    old: &[u8],
    new: &[u8],
) -> Result<Option<PendingUploadEdit>> {
    let settings_digest = hex(digest(receipt));
    let name = format!("upload-resume-{settings_digest}.json");
    let root = &profile.root_directory;
    let root_path = profile
        .live
        .parent()
        .ok_or("missing private profile root")?;
    let backup = &profile.backup_directory;
    let entry = OsStr::new(&name);
    if root.entry_present(entry)? {
        let bytes = read_bytes(root, &name)?;
        if bytes != read_bytes(backup, &name)? {
            return Err(UNCERTAIN.into());
        }
        let approval: Value = serde_json::from_slice(&bytes)?;
        let rows = transitions(&approval["uploadJournals"])?;
        if approval != json!({"settingsReceiptSha256": settings_digest, "uploadJournals": rows}) {
            return Err(UNCERTAIN.into());
        }
        let edit = pending_upload_edit(profile, old, new, PendingApproval::Published(&rows))?;
        // The previous owner may have published the root copy just before stopping.
        // Persist its directory entry before retiring the remaining settings file.
        sync_directory(root_path, root)?;
        return Ok(edit);
    }
    // The v1 receipt identifies both YAML files but never identifies the journal.
    // A row already keyed only to the replacement can belong to an earlier Save.
    let edit = pending_upload_edit(profile, old, new, PendingApproval::Legacy)?;
    if let Some(plan) = &edit
        && plan
            .transitions()
            .iter()
            .any(|[_, input, output]| input != output)
    {
        let bytes = serde_json::to_vec(&json!({
            "settingsReceiptSha256": settings_digest, "uploadJournals": plan.transitions()
        }))?;
        keep_exact(backup, &name, &bytes)?;
        sync_directory(&profile.backups, backup)?;
        keep_exact(root, &name, &bytes)?;
        sync_directory(root_path, root)?;
    } else if backup.entry_present(entry)? {
        return Err(UNCERTAIN.into());
    }
    Ok(edit)
}

pub(super) fn publish(
    profile: &Profile,
    writer: &PrivateProfileWriter,
    original: VerifiedFile,
    old_bytes: &[u8],
    new_bytes: &[u8],
) -> Result<()> {
    // Detect a damaged or ambiguous queue while the original settings are still active.
    let approved = pending_upload_edit(profile, old_bytes, new_bytes, PendingApproval::Prepare)?
        .map(|edit| edit.transitions().to_vec())
        .unwrap_or_default();
    #[cfg(target_os = "linux")]
    let portal = super::portal_history::prepare(profile, writer, old_bytes, new_bytes)?;
    let dir = writer.directory();
    #[cfg(target_os = "linux")]
    original.sync_contents()?;
    #[cfg(windows)]
    original.sync_private_ntfs()?;
    let old = (original.identity().to_bytes(), digest(old_bytes));
    keep_exact(
        &profile.backup_directory,
        &format!("settings-{}.yaml", hex(old.1)),
        old_bytes,
    )?;
    let mut candidate = dir.begin_download(OsStr::new(NEXT))?;
    let new = (candidate.identity()?.to_bytes(), digest(new_bytes));
    candidate.write_all(new_bytes)?;
    let mut marker = dir.begin_download(OsStr::new(RECEIPT))?;
    let receipt_id = marker.identity()?.to_bytes();
    let (receipt, _) = record(
        &profile.backup_directory,
        dir,
        receipt_id,
        old,
        new,
        Some(&approved),
    )?;
    #[cfg(target_os = "linux")]
    let receipt = {
        let mut receipt = receipt;
        if let Some(change) = &portal {
            change.record(&mut receipt)?;
        }
        receipt
    };
    let data = serde_json::to_vec(&receipt)?;
    marker.write_all(&data)?;
    keep_exact(&profile.backup_directory, &archive(&data), &data)?;
    sync_directory(&profile.backups, &profile.backup_directory)?;
    profile.check_writer(writer)?;
    if reserved(dir)? != [false; 3] {
        return Err(UNCERTAIN.into());
    }
    marker.publish()?;
    sync_directory(&profile.live, dir)?;
    candidate.publish()?;
    let staged = checked(dir, NEXT, new)?;
    let mut original = original;
    check(&mut original, old)?;
    profile.check_writer(writer)?;
    #[cfg(target_os = "linux")]
    {
        staged.sync_contents()?;
        if let Some(change) = &portal {
            change.verify(old_bytes, new_bytes)?;
        }
        original.exchange_private_entry(&staged)?;
    }
    #[cfg(windows)]
    {
        staged.sync_private_ntfs()?;
        dir.link_verified_file_noreplace(&original, OsStr::new(ACTIVE), OsStr::new(PRIOR), LIMIT)?;
        sync_directory(&profile.live, dir)?;
        dir.replace_witnessed_original(
            OsStr::new(NEXT),
            OsStr::new(ACTIVE),
            OsStr::new(PRIOR),
            LIMIT,
            new.0,
            old.0,
        )?;
    }
    drop(staged);
    drop(original);
    sync_directory(&profile.live, dir)?;
    // The normal call must see the published replacement. Only a fresh owner
    // is allowed to interpret a pre-exchange state as an interrupted Save.
    checked(dir, ACTIVE, new)?;
    recover(profile, writer)
}

struct Receipt {
    marker: VerifiedFile,
    bytes: Vec<u8>,
    old: Member,
    new: Member,
    approved: Option<Vec<JournalTransition>>,
    original_bytes: Vec<u8>,
    #[cfg(target_os = "linux")]
    data: Value,
}

fn read_receipt(dir: &Directory, backups: &Directory) -> Result<Receipt> {
    let mut marker = dir.open_single_link_file(OsStr::new(RECEIPT))?;
    let bytes = read_held(&mut marker)?;
    let data: Value = serde_json::from_slice(&bytes).map_err(|_| UNCERTAIN)?;
    let old: Member = serde_json::from_value(data["original"].clone()).map_err(|_| UNCERTAIN)?;
    let new: Member = serde_json::from_value(data["replacement"].clone()).map_err(|_| UNCERTAIN)?;
    let approved = match data["format"].as_str() {
        Some(LEGACY) => None,
        Some(CURRENT) => Some(transitions(&data["uploadJournals"])?),
        #[cfg(target_os = "linux")]
        _ if super::portal_history::recorded(&data) => Some(transitions(&data["uploadJournals"])?),
        _ => return Err(UNCERTAIN.into()),
    };
    let (expected, original_bytes) = record(
        backups,
        dir,
        marker.identity().to_bytes(),
        old,
        new,
        approved.as_deref(),
    )?;
    #[cfg(target_os = "linux")]
    let expected = {
        let mut expected = expected;
        super::portal_history::restore(&data, &mut expected)?;
        expected
    };
    if data != expected || read_bytes(backups, &archive(&bytes))? != bytes {
        return Err(UNCERTAIN.into());
    }

    Ok(Receipt {
        marker,
        bytes,
        old,
        new,
        approved,
        original_bytes,
        #[cfg(target_os = "linux")]
        data,
    })
}

#[cfg(windows)]
fn check_linked_original(dir: &Directory, old: Member, new: Member) -> Result<()> {
    use std::io::Read;
    let (_, mut saved) =
        dir.open_linked_pair(OsStr::new(ACTIVE), OsStr::new(PRIOR), LIMIT, old.0)?;
    let mut payload = Vec::new();
    (&mut saved)
        .take(MAX_FILE_BYTES as u64 + 1)
        .read_to_end(&mut payload)?;
    if payload.len() > MAX_FILE_BYTES || digest(&payload) != old.1 {
        return Err(UNCERTAIN.into());
    }
    checked(dir, NEXT, new)?;
    Ok(())
}

fn remaining_witness(
    dir: &Directory,
    old: Member,
    new: Member,
    applied: bool,
    next: bool,
    prior: bool,
) -> Result<Option<VerifiedFile>> {
    #[cfg(target_os = "linux")]
    let cleanup = {
        if prior {
            return Err(UNCERTAIN.into());
        }
        next.then_some((NEXT, if applied { old } else { new }))
    };
    #[cfg(windows)]
    let cleanup = match (applied, next, prior) {
        (true, false, true) => Some((PRIOR, old)),
        (false, true, _) => Some((NEXT, new)),
        (_, false, false) => None,
        _ => return Err(UNCERTAIN.into()),
    };
    cleanup
        .map(|(name, member)| checked(dir, name, member))
        .transpose()
}

/// A changed donor prevents opening the original profile for recovery.
/// Validate its interrupted Save without applying it, dropping a witness,
/// or replaying a journal against the newly selected account.
pub(crate) fn retained_settings(dir: &Directory, backups: &Directory) -> Result<()> {
    let [receipt, next, prior] = reserved(dir)?;
    if !receipt {
        let (_, settings) = ifw_persistence::config_file::ActiveConfigFile::open(dir, TEXT)?;
        if settings.had_decoding_errors() {
            return Err("Restore the previous Rust configuration before switching again.".into());
        }
        return Ok(());
    }
    let saved = read_receipt(dir, backups)?;
    let old = saved.old;
    let new = saved.new;
    #[cfg(windows)]
    if next && prior {
        check_linked_original(dir, old, new)?;
        if decode_with_profile(&saved.original_bytes, TEXT)?.had_decoding_errors() {
            return Err(UNCERTAIN.into());
        }
        return Ok(());
    }
    let mut active = dir.open_single_link_file(OsStr::new(ACTIVE))?;
    let applied = active.identity().to_bytes() == new.0;
    let bytes = check(&mut active, if applied { new } else { old })?;
    if decode_with_profile(&bytes, TEXT)?.had_decoding_errors() {
        return Err(UNCERTAIN.into());
    }
    remaining_witness(dir, old, new, applied, next, prior)?;
    Ok(())
}

pub(crate) fn recover(profile: &Profile, writer: &PrivateProfileWriter) -> Result<()> {
    profile.check_writer(writer)?;
    let dir = writer.directory();
    let [receipt, next, prior] = reserved(dir)?;
    if !receipt {
        return Ok(());
    }
    let Receipt {
        mut marker,
        bytes,
        old,
        new,
        approved,
        original_bytes,
        #[cfg(target_os = "linux")]
        data,
    } = read_receipt(dir, &profile.backup_directory)?;
    #[cfg(windows)]
    if next && prior {
        // A failed replacement left the active YAML and its original witness
        // hard-linked. Validate the entire state before removing either name.
        check_linked_original(dir, old, new)?;
        dir.withdraw_linked_witness(OsStr::new(ACTIVE), OsStr::new(PRIOR), LIMIT, old.0)?;
        sync_directory(&profile.live, dir)?;
    }
    let mut active = dir.open_single_link_file(OsStr::new(ACTIVE))?;
    let applied = active.identity().to_bytes() == new.0;
    check(&mut active, if applied { new } else { old })?;

    // A previous owner can have stopped after replacement or cleanup and
    // before its directory flush. Persist the observed state at each boundary.
    let remaining = remaining_witness(dir, old, new, applied, next, prior)?;
    sync_directory(&profile.live, dir)?;
    // Seal a v1 transition before removing the last witness of the exchange.
    // If recovery stops here, the next owner resumes the same approval.
    let legacy_edit = if applied && approved.is_none() {
        let active_bytes = check(&mut active, new)?;
        legacy_upload_edit(profile, &bytes, &original_bytes, &active_bytes)?
    } else {
        None
    };
    if let Some(file) = remaining {
        file.delete_current()?;
        drop(file);
        sync_directory(&profile.live, dir)?;
    }
    profile.check_writer(writer)?;
    let active_bytes = check(&mut active, if applied { new } else { old })?;
    // On Windows an unrelated reader can keep a delete-pending witness visible.
    // Retain the receipt until every recorded cleanup has actually taken effect.
    if reserved(dir)? != [true, false, false] || read_held(&mut marker)? != bytes {
        return Err(UNCERTAIN.into());
    }
    if applied {
        let edit = match &approved {
            Some(rows) => pending_upload_edit(
                profile,
                &original_bytes,
                &active_bytes,
                PendingApproval::Published(rows),
            )?,
            None => legacy_edit,
        };
        if let Some(edit) = edit {
            edit.commit()?;
            profile.check_writer(writer)?;
            check(&mut active, new)?;
        }
        #[cfg(target_os = "linux")]
        if super::portal_history::recorded(&data) {
            super::portal_history::apply(profile, writer, &original_bytes, &active_bytes, &data)?;
            profile.check_writer(writer)?;
            check(&mut active, new)?;
            if reserved(dir)? != [true, false, false] || read_held(&mut marker)? != bytes {
                return Err(UNCERTAIN.into());
            }
        }
    }
    marker.delete_current()?;
    drop(marker);
    sync_directory(&profile.live, dir)?;
    Ok(())
}
