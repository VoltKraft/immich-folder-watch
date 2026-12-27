//! Advance the already imported profile under its existing marker lease.
//! The first release stops writing as soon as returning.json is published.
//! Later releases select their grant by its authenticated commit and worker.
use super::super::QA_0BBAF0D7_PROFILE_PACKAGE;
use super::super::QA_00EF48F4_PROFILE_PACKAGE;
use super::super::QA_2D37D918_PROFILE_PACKAGE;
use super::super::QA_3C272064_PROFILE_PACKAGE;
use super::super::QA_6DB1B8EC_PROFILE_PACKAGE;
use super::super::QA_07E3A7EF_PROFILE_PACKAGE;
use super::super::QA_9BD98EB0_PROFILE_PACKAGE;
use super::super::QA_37A79E77_PROFILE_PACKAGE;
use super::super::QA_56A25007_PROFILE_PACKAGE;
use super::super::QA_58D54666_PROFILE_PACKAGE;
use super::super::QA_83B43F00_PROFILE_PACKAGE;
use super::super::QA_448D53B9_PROFILE_PACKAGE;
use super::super::QA_567C8472_PROFILE_PACKAGE;
use super::super::QA_586C6C36_PROFILE_PACKAGE;
use super::super::QA_6860E960_PROFILE_PACKAGE;
use super::super::QA_35097AB0_PROFILE_PACKAGE;
use super::super::QA_89770BE3_PROFILE_PACKAGE;
use super::super::QA_08551812_PROFILE_PACKAGE;
use super::super::QA_AF03720D_PROFILE_PACKAGE;
use super::super::QA_BB98CF11_PROFILE_PACKAGE;
use super::super::QA_BC7B7918_PROFILE_PACKAGE;
use super::super::QA_BCB582C1_PROFILE_PACKAGE;
use super::super::QA_C77A5A00_PROFILE_PACKAGE;
use super::super::QA_D0E8D92E_PROFILE_PACKAGE;
use super::super::QA_E2845A6C_PROFILE_PACKAGE;
use super::super::QA_EB9E9ADB_PROFILE_PACKAGE;
use super::super::QA_EBFBE9F5_PROFILE_PACKAGE;
use super::super::QA_EDBE2024_PROFILE_PACKAGE;
use super::super::QA_F6CA516C_PROFILE_PACKAGE;
use super::super::QA_F69DED14_PROFILE_PACKAGE;
use super::super::{
    ALBUM_SELECTION_PROFILE_PACKAGE, CURRENT_PROFILE_PACKAGE, D5D06CB0_PROFILE_PACKAGE,
    PORTAL_PATH_PROFILE_PACKAGE, PROFILE_METADATA, PROFILE_PACKAGE, Package, REF, check_images,
    deployment, info, lock_predecessor, origin::Origin, run_update, verify_successor,
};
use super::{Donor, invalid, profile, publish, read_receipt};
use profile::{CONFIG, PARKED_CONFIG, READY, RETURNING, WriterState};
use safe_fs::{Directory, FileIdentity};
use serde_json::{Value, json};
use std::io;

// In release order. These builds can upgrade the same imported profile directly
// from an earlier entry. Runtime, command and sandbox metadata must also match.
const APPROVED: &[Package] = &[
    PROFILE_PACKAGE,
    // Installed writer selection and crash recovery from f0659bae.
    Package {
        commit: "4719695a8c04b8c41d13a0cce4232c84b38983b4ade4a65c833709e846f61870",
        bytes: 21_406_224,
        sha256: "16f9f2ed133ae2a843322cff7ba73897fc3720b2780b83e003aab80756ebb5d6",
        images: &[
            (
                "immich-folder-watch",
                "28cade79be0db410c00e8db3e401079374211d13f51be426dbfb3004a5d9cd79",
            ),
            (
                "immich-folder-watch-worker",
                "48074582367e8b5de2bf409efc8b0e09ebc2759bd1f97ea21a7c75ff4cd571c8",
            ),
        ],
    },
    // GNOME login profile selection from 1311dc8c.
    Package {
        commit: "1508b033d66f988343594ac6cffd28138b51592a90a7cbc810ba93c2db0e1a3f",
        bytes: 21_409_664,
        sha256: "8659873bf51f31af2f2defc48fd6e7b021dfae79880ab73843e80b2970b6c699",
        images: &[
            (
                "immich-folder-watch",
                "e53df0fbf26a5d945d2ba390ea69829e26ebd4116b7134e2db98d6d5b9aa9703",
            ),
            (
                "immich-folder-watch-worker",
                "eafd7a1b3db1b2e6620dadead3467bdee834b5c2c17b38577bbacbac04917016",
            ),
        ],
    },
    D5D06CB0_PROFILE_PACKAGE,
    ALBUM_SELECTION_PROFILE_PACKAGE,
    PORTAL_PATH_PROFILE_PACKAGE,
    CURRENT_PROFILE_PACKAGE,
    QA_448D53B9_PROFILE_PACKAGE,
    QA_08551812_PROFILE_PACKAGE,
    QA_0BBAF0D7_PROFILE_PACKAGE,
    QA_EDBE2024_PROFILE_PACKAGE,
    QA_F69DED14_PROFILE_PACKAGE,
    QA_567C8472_PROFILE_PACKAGE,
    QA_00EF48F4_PROFILE_PACKAGE,
    QA_BB98CF11_PROFILE_PACKAGE,
    QA_37A79E77_PROFILE_PACKAGE,
    QA_2D37D918_PROFILE_PACKAGE,
    QA_58D54666_PROFILE_PACKAGE,
    QA_F6CA516C_PROFILE_PACKAGE,
    QA_83B43F00_PROFILE_PACKAGE,
    QA_EBFBE9F5_PROFILE_PACKAGE,
    QA_9BD98EB0_PROFILE_PACKAGE,
    QA_3C272064_PROFILE_PACKAGE,
    QA_EB9E9ADB_PROFILE_PACKAGE,
    QA_89770BE3_PROFILE_PACKAGE,
    QA_586C6C36_PROFILE_PACKAGE,
    QA_BC7B7918_PROFILE_PACKAGE,
    QA_D0E8D92E_PROFILE_PACKAGE,
    QA_BCB582C1_PROFILE_PACKAGE,
    QA_6DB1B8EC_PROFILE_PACKAGE,
    QA_56A25007_PROFILE_PACKAGE,
    QA_07E3A7EF_PROFILE_PACKAGE,
    QA_AF03720D_PROFILE_PACKAGE,
    QA_C77A5A00_PROFILE_PACKAGE,
    QA_35097AB0_PROFILE_PACKAGE,
    QA_6860E960_PROFILE_PACKAGE,
    QA_E2845A6C_PROFILE_PACKAGE,
];

fn grant(record: &Value, from: &Package, to: &Package, state: &str) -> Value {
    json!({
        "format": profile::WRITER_UPDATE, "state": state,
        "generation": record["generation"], "sourcePolicy": record["sourcePolicy"],
        "fromCommit": from.commit, "fromWorkerSha256": from.images[1].1,
        "toCommit": to.commit, "toWorkerSha256": to.images[1].1,
    })
}

fn recorded_edge<'a>(
    original: &Value,
    record: &Value,
    state: &str,
    known: &'a [Package],
) -> Option<(&'a Package, &'a Package)> {
    let index = known
        .iter()
        .position(|p| record["fromCommit"] == p.commit)?;
    if !known[..=index]
        .iter()
        .any(|p| original["successor"] == p.commit && original["workerSha256"] == p.images[1].1)
    {
        return None;
    }
    let from = &known[index];
    let to = known[index + 1..]
        .iter()
        .find(|p| record["toCommit"] == p.commit)?;
    (grant(original, from, to, state) == *record).then_some((from, to))
}

fn active_package<'a>(
    original: &Value,
    state: &WriterState,
    record: &Value,
    known: &'a [Package],
) -> Option<&'a Package> {
    match state {
        WriterState::Original => known.iter().find(|p| {
            original["successor"] == p.commit && original["workerSha256"] == p.images[1].1
        }),
        WriterState::Updated => recorded_edge(original, record, "ready", known).map(|(_, to)| to),
        _ => None,
    }
}

fn ensure_record(marker: &Directory, name: &str, record: &Value) -> io::Result<()> {
    if marker.entry_present(name.as_ref())? {
        if read_receipt(marker, name)? != *record {
            return Err(invalid());
        }
        marker.sync_entries()
    } else {
        publish(marker, name, record)
    }
}

// Keep both complete files. If the exchange became visible before its fsync,
// the retry checks their contents at their new names and repeats the flush.
fn exchange_record(
    marker: &Directory,
    name: &str,
    before: &Value,
    after: &Value,
    history: &str,
) -> io::Result<()> {
    let active = read_receipt(marker, name)?;
    if active == *before {
        ensure_record(marker, history, after)?;
        let old = marker.open_private_file(name.as_ref())?;
        let new = marker.open_private_file(history.as_ref())?;
        old.exchange_private_entry(&new).map_err(io::Error::other)?;
    }
    if read_receipt(marker, name)? != *after || read_receipt(marker, history)? != *before {
        return Err(invalid());
    }
    marker.sync_entries()
}

pub(super) fn begin_return(marker: &Directory, original: &Value) -> io::Result<()> {
    if !marker.entry_present(RETURNING.as_ref())? {
        return publish(marker, RETURNING, original);
    }
    let (state, active) = profile::writer_state(marker, original)?;
    match state {
        WriterState::Returning => marker.sync_entries(),
        WriterState::Updating
            if recorded_edge(original, &active, "updating", APPROVED).is_some() =>
        {
            exchange_record(
                marker,
                RETURNING,
                &active,
                original,
                "writer-before-return.json",
            )
        }
        WriterState::Updated if recorded_edge(original, &active, "ready", APPROVED).is_some() => {
            exchange_record(
                marker,
                RETURNING,
                &active,
                original,
                "writer-before-return.json",
            )
        }
        _ => Err(invalid()),
    }
}

fn original(donor: &Donor, marker: &Directory, policy: &str) -> io::Result<Value> {
    let original = donor.expected(marker, PARKED_CONFIG)?;
    donor.check_updated(marker, &original)?;
    if original["sourcePolicy"] != policy || read_receipt(marker, READY)? != original {
        return Err(invalid());
    }
    Ok(original)
}

fn package_selection(package: &Package) -> io::Result<(Directory, FileIdentity)> {
    let root = deployment(package.commit)?;
    check_images(&root, &[("metadata", PROFILE_METADATA)])?;
    let identity = verify_successor(None, package)?;
    let reference = root
        .open_directory("files".as_ref())?
        .open_single_link_file(".ref".as_ref())?;
    use std::os::unix::fs::MetadataExt;
    let metadata = reference.metadata()?;
    if reference.identity() != identity
        || metadata.uid() != unsafe { libc::geteuid() }
        || metadata.len() != 0
        || !root.same_directory(&deployment(package.commit)?)?
    {
        return Err(invalid());
    }
    Ok((root, identity))
}

fn witness_name(to: &Package) -> String {
    format!("source-deployment-{}.json", to.commit)
}

fn previous_ref(value: &Value, intent: &Value, installation: FileIdentity) -> io::Result<[u8; 24]> {
    let old: [u8; 24] =
        serde_json::from_value(value["predecessorRef"].clone()).map_err(|_| invalid())?;
    if value["intent"] != *intent
        || value["installation"] != json!(installation.to_bytes())
        || value.as_object().map(|v| v.len()) != Some(3)
        || old[8..16] != [0; 8] // Linux stores a 64-bit inode in the 128-bit file field.
        || old[16..] == [0; 8]
    {
        return Err(invalid());
    }
    Ok(old)
}

fn witness(
    marker: &Directory,
    to: &Package,
    intent: &Value,
    current: FileIdentity,
    installation: FileIdentity,
) -> io::Result<()> {
    let value = read_receipt(marker, &witness_name(to))?;
    if previous_ref(&value, intent, installation)? == current.to_bytes() {
        return Err(invalid());
    }
    Ok(())
}

// A direct update can stop after sealing A's .ref for C, before revoking A.
// If the same origin then offered B, its completed A→B transition is evidence
// for that exact A deployment. Preserve the orphan before sealing B for C.
fn verify_superseded_witness(
    marker: &Directory,
    previous: &Value,
    to: &Package,
    intent: &Value,
    current: FileIdentity,
    installation: FileIdentity,
) -> io::Result<()> {
    let baseline = read_receipt(marker, READY)?;
    let ready = read_receipt(marker, RETURNING)?;
    let (earlier, active) =
        recorded_edge(&baseline, &ready, "ready", APPROVED).ok_or_else(invalid)?;
    if *intent != grant(&baseline, active, to, "updating")
        || marker.entry_present(format!("prior-{}.json", to.commit).as_ref())?
    {
        return Err(invalid());
    }
    let abandoned = grant(&baseline, earlier, to, "updating");
    let earlier_ref = previous_ref(previous, &abandoned, installation)?;
    let completed = grant(&baseline, earlier, active, "updating");
    let active_source = read_receipt(marker, &witness_name(active))?;
    if read_receipt(marker, &format!("intent-{}.json", active.commit))? != completed
        || previous_ref(&active_source, &completed, installation)? != earlier_ref
        || current.to_bytes() == earlier_ref
    {
        return Err(invalid());
    }
    Ok(())
}

// Both the marker and the currently installed predecessor .ref are locked exclusively.
fn prepare_witness(
    marker: &Directory,
    to: &Package,
    intent: &Value,
    current: FileIdentity,
    installation: FileIdentity,
    state: WriterState,
    verify_redeployment: impl FnOnce() -> io::Result<()>,
) -> io::Result<()> {
    let name = witness_name(to);
    let expected = json!({"intent":intent,"predecessorRef":current.to_bytes(),"installation":installation.to_bytes()});
    if !marker.entry_present(name.as_ref())? {
        if state == WriterState::Updating {
            return Err(invalid());
        }
        return publish(marker, &name, &expected);
    }
    let previous = read_receipt(marker, &name)?;
    if previous["intent"] == *intent {
        if previous_ref(&previous, intent, installation)? == current.to_bytes() {
            return marker.sync_entries();
        }
    } else {
        verify_superseded_witness(marker, &previous, to, intent, current, installation)?;
    }
    let unused = match state {
        WriterState::Original => !marker.entry_present(RETURNING.as_ref())?,
        WriterState::Updated => {
            let active = read_receipt(marker, RETURNING)?;
            active["state"] == "ready"
                && active["toCommit"] == intent["fromCommit"]
                && active["toWorkerSha256"] == intent["fromWorkerSha256"]
        }
        _ => false,
    };
    if !unused || marker.entry_present(format!("intent-{}.json", to.commit).as_ref())? {
        return Err(invalid());
    }
    verify_redeployment()?;
    // Include the witness inode and the proposed .ref. Even another ordinary
    // redeployment during crash recovery cannot collide with an earlier stage.
    let id = marker.single_link_identity(name.as_ref())?.to_bytes();
    let key = [id, current.to_bytes()].concat();
    let history = format!("unused-source-{}.json", super::super::digest(&key[..])?);
    exchange_record(marker, &name, &previous, &expected, &history)
}

pub(super) fn run() -> io::Result<()> {
    let origin = Origin::selected()?;
    let policy = origin.profile_binding()?;
    let advertised = origin.signed_ref()?;
    let index = APPROVED
        .iter()
        .position(|p| p.commit == advertised)
        .ok_or_else(|| {
            io::Error::other("The signed origin advertises an unapproved Rust package.")
        })?;
    let donor = Donor::open()?;
    while !update_once(&origin, &policy, &donor, index)? {}
    Ok(())
}

// If the signed origin advanced while an update was interrupted, first finish
// the recorded transition, then select the advertised release from that state.
fn update_once(origin: &Origin, policy: &str, donor: &Donor, index: usize) -> io::Result<bool> {
    let advertised = &APPROVED[index];
    let (marker, lease) = profile::locked_marker(&donor.dir, CONFIG, false)?;
    let baseline = original(donor, &marker, policy)?;
    let (state, record) = profile::writer_state(&marker, &baseline)?;
    if active_package(&baseline, &state, &record, APPROVED)
        .is_some_and(|p| p.commit == advertised.commit)
    {
        let to = advertised;
        let (_, current) = package_selection(to)?;
        if state == WriterState::Updated {
            let (from, _) =
                recorded_edge(&baseline, &record, "ready", APPROVED).ok_or_else(invalid)?;
            let intent = grant(&baseline, from, to, "updating");
            witness(&marker, to, &intent, current, origin.installation())?;
            if read_receipt(&marker, &format!("intent-{}.json", to.commit))? != intent {
                return Err(invalid());
            }
        }
        origin.check_current()?;
        donor.sync_visible(&marker, CONFIG)?;
        println!(
            "Already verified {REF} at {} for the imported profile.",
            to.commit
        );
        return Ok(true);
    }
    drop(lease);
    let (marker, writer) = profile::locked_marker(&donor.dir, CONFIG, true)?;
    if original(donor, &marker, policy)? != baseline {
        return Err(invalid());
    }
    let (state, record) = profile::writer_state(&marker, &baseline)?;
    let pending = state == WriterState::Updating;
    let (from, to) = if pending {
        recorded_edge(&baseline, &record, "updating", &APPROVED[..=index])
    } else {
        active_package(&baseline, &state, &record, &APPROVED[..index])
            .map(|from| (from, advertised))
    }
    .ok_or_else(invalid)?;
    let latest = to.commit == advertised.commit;
    if !latest {
        origin.verify_historical(to.commit)?;
    }
    let intent = grant(&baseline, from, to, "updating");
    let installed = info("--show-commit")?;
    // On a recovered transaction, the former deployment may already have
    // been collected. Its file identity was sealed before writer revocation.
    let prior_guard = if installed == from.commit {
        let (prior, identity) = package_selection(from)?;
        let guard = lock_predecessor(&prior, "installed Rust Flatpak")?;
        let (current, active_id) = package_selection(from)?;
        if !current.same_directory(&prior)?
            || identity != active_id
            || identity != FileIdentity::from_file(&guard)?
        {
            return Err(invalid());
        }
        prepare_witness(
            &marker,
            to,
            &intent,
            identity,
            origin.installation(),
            state,
            || {
                origin.verify_historical(from.commit)?;
                let (selected, selected_id) = package_selection(from)?;
                if selected_id != identity || !current.same_directory(&selected)? {
                    return Err(invalid());
                }
                Ok(())
            },
        )?;
        origin.check_current()?;
        if !pending {
            if matches!(state, WriterState::Original) {
                publish(&marker, RETURNING, &intent)?;
            } else {
                exchange_record(
                    &marker,
                    RETURNING,
                    &record,
                    &intent,
                    &format!("prior-{}.json", to.commit),
                )?;
            }
        }
        donor.sync_visible(&marker, CONFIG)?;
        if read_receipt(&marker, RETURNING)? != intent {
            return Err(invalid());
        }
        run_update(None, &guard, Some(&writer), to.commit)?;
        Some(guard)
    } else if pending && installed == to.commit {
        None
    } else {
        return Err(io::Error::other(
            "The installed Rust commit does not match the recorded update. Keep the profile and retry the verified update.",
        ));
    };
    let (_, current) = package_selection(to)?;
    witness(&marker, to, &intent, current, origin.installation())?;
    origin.verify_ref(advertised.commit)?;
    if !latest {
        origin.verify_historical(to.commit)?;
    }
    if original(donor, &marker, policy)? != baseline || package_selection(to)?.1 != current {
        return Err(invalid());
    }
    donor.sync_visible(&marker, CONFIG)?;
    let completed = grant(&baseline, from, to, "ready");
    exchange_record(
        &marker,
        RETURNING,
        &intent,
        &completed,
        &format!("intent-{}.json", to.commit),
    )?;
    donor.sync_visible(&marker, CONFIG)?;
    drop(prior_guard);
    if latest {
        println!(
            "Updated {REF} to {}. The installed desktop can reopen the imported profile.",
            to.commit
        );
    }
    Ok(latest)
}

#[cfg(test)]
mod tests {
    use super::*;
    const NEXT: Package = APPROVED[1];

    #[test]
    fn installed_update_from_6860e960_to_e2845a6c() {
        verify_installed_update(QA_6860E960_PROFILE_PACKAGE, QA_E2845A6C_PROFILE_PACKAGE);
    }

    #[test]
    fn installed_update_from_35097ab0_to_6860e960() {
        verify_installed_update(QA_35097AB0_PROFILE_PACKAGE, QA_6860E960_PROFILE_PACKAGE);
    }

    #[test]
    fn installed_update_from_c77a5a00_to_35097ab0() {
        verify_installed_update(QA_C77A5A00_PROFILE_PACKAGE, QA_35097AB0_PROFILE_PACKAGE);
    }

    #[test]
    fn installed_update_from_af03720d_to_c77a5a00() {
        verify_installed_update(QA_AF03720D_PROFILE_PACKAGE, QA_C77A5A00_PROFILE_PACKAGE);
    }

    #[test]
    fn installed_update_from_07e3a7ef_to_af03720d() {
        verify_installed_update(QA_07E3A7EF_PROFILE_PACKAGE, QA_AF03720D_PROFILE_PACKAGE);
    }

    #[test]
    fn installed_update_from_56a25007_to_07e3a7ef() {
        verify_installed_update(QA_56A25007_PROFILE_PACKAGE, QA_07E3A7EF_PROFILE_PACKAGE);
    }

    #[test]
    fn installed_update_from_6db1b8ec_to_56a25007() {
        verify_installed_update(QA_6DB1B8EC_PROFILE_PACKAGE, QA_56A25007_PROFILE_PACKAGE);
    }

    #[test]
    fn installed_update_from_bcb582c1_to_6db1b8ec() {
        verify_installed_update(QA_BCB582C1_PROFILE_PACKAGE, QA_6DB1B8EC_PROFILE_PACKAGE);
    }

    #[test]
    fn installed_update_from_d0e8d92e_to_bcb582c1() {
        verify_installed_update(QA_D0E8D92E_PROFILE_PACKAGE, QA_BCB582C1_PROFILE_PACKAGE);
    }

    #[test]
    fn installed_update_from_bc7b7918_to_d0e8d92e() {
        verify_installed_update(QA_BC7B7918_PROFILE_PACKAGE, QA_D0E8D92E_PROFILE_PACKAGE);
    }

    #[test]
    fn installed_update_from_586c6c36_to_bc7b7918() {
        verify_installed_update(QA_586C6C36_PROFILE_PACKAGE, QA_BC7B7918_PROFILE_PACKAGE);
    }

    #[test]
    fn installed_update_from_89770be3_to_586c6c36() {
        verify_installed_update(QA_89770BE3_PROFILE_PACKAGE, QA_586C6C36_PROFILE_PACKAGE);
    }

    #[test]
    fn installed_update_from_eb9e9adb_to_89770be3() {
        verify_installed_update(QA_EB9E9ADB_PROFILE_PACKAGE, QA_89770BE3_PROFILE_PACKAGE);
    }

    #[test]
    fn installed_update_from_3c272064_to_eb9e9adb() {
        verify_installed_update(QA_3C272064_PROFILE_PACKAGE, QA_EB9E9ADB_PROFILE_PACKAGE);
    }

    #[test]
    fn installed_update_from_9bd98eb0_to_3c272064() {
        verify_installed_update(QA_9BD98EB0_PROFILE_PACKAGE, QA_3C272064_PROFILE_PACKAGE);
    }

    #[test]
    fn installed_update_from_ebfbe9f5_to_9bd98eb0() {
        verify_installed_update(QA_EBFBE9F5_PROFILE_PACKAGE, QA_9BD98EB0_PROFILE_PACKAGE);
    }

    #[test]
    fn installed_update_from_83b43f00_to_ebfbe9f5() {
        verify_installed_update(QA_83B43F00_PROFILE_PACKAGE, QA_EBFBE9F5_PROFILE_PACKAGE);
    }

    #[test]
    fn installed_update_from_f6ca516c_to_83b43f00() {
        verify_installed_update(QA_F6CA516C_PROFILE_PACKAGE, QA_83B43F00_PROFILE_PACKAGE);
    }

    #[test]
    fn installed_update_from_58d54666_to_f6ca516c() {
        verify_installed_update(QA_58D54666_PROFILE_PACKAGE, QA_F6CA516C_PROFILE_PACKAGE);
    }

    #[test]
    fn installed_update_from_2d37d918_to_58d54666() {
        verify_installed_update(QA_2D37D918_PROFILE_PACKAGE, QA_58D54666_PROFILE_PACKAGE);
    }

    #[test]
    fn installed_update_from_37a79e77_to_2d37d918() {
        verify_installed_update(QA_37A79E77_PROFILE_PACKAGE, QA_2D37D918_PROFILE_PACKAGE);
    }

    #[test]
    fn installed_update_from_bb98cf11_to_37a79e77() {
        verify_installed_update(QA_BB98CF11_PROFILE_PACKAGE, QA_37A79E77_PROFILE_PACKAGE);
    }

    #[test]
    fn installed_update_from_00ef48f4_to_bb98cf11() {
        verify_installed_update(QA_00EF48F4_PROFILE_PACKAGE, QA_BB98CF11_PROFILE_PACKAGE);
    }

    #[test]
    fn installed_update_from_567c8472_to_00ef48f4() {
        verify_installed_update(QA_567C8472_PROFILE_PACKAGE, QA_00EF48F4_PROFILE_PACKAGE);
    }

    #[test]
    fn installed_update_from_f69ded14_to_567c8472() {
        verify_installed_update(QA_F69DED14_PROFILE_PACKAGE, QA_567C8472_PROFILE_PACKAGE);
    }

    #[test]
    fn installed_update_from_edbe2024_to_f69ded14() {
        verify_installed_update(QA_EDBE2024_PROFILE_PACKAGE, QA_F69DED14_PROFILE_PACKAGE);
    }

    #[test]
    fn installed_update_from_0bbaf0d7_to_edbe2024() {
        verify_installed_update(QA_0BBAF0D7_PROFILE_PACKAGE, QA_EDBE2024_PROFILE_PACKAGE);
    }

    #[test]
    fn installed_update_from_08551812_to_0bbaf0d7() {
        verify_installed_update(QA_08551812_PROFILE_PACKAGE, QA_0BBAF0D7_PROFILE_PACKAGE);
    }

    #[test]
    fn installed_update_from_448d53b9_to_08551812() {
        verify_installed_update(QA_448D53B9_PROFILE_PACKAGE, QA_08551812_PROFILE_PACKAGE);
    }

    #[test]
    fn advance_only_to_the_authenticated_writer_after_an_installed_update() {
        verify_installed_update(ALBUM_SELECTION_PROFILE_PACKAGE, PORTAL_PATH_PROFILE_PACKAGE);
        verify_installed_update(PORTAL_PATH_PROFILE_PACKAGE, CURRENT_PROFILE_PACKAGE);
        verify_installed_update(CURRENT_PROFILE_PACKAGE, QA_448D53B9_PROFILE_PACKAGE);
    }

    fn verify_installed_update(from: Package, to: Package) {
        let original = json!({"generation":"profile", "sourcePolicy":"signed",
            "successor":from.commit, "workerSha256":from.images[1].1});
        let ready = grant(&original, &from, &to, "ready");
        let active = active_package(&original, &WriterState::Updated, &ready, APPROVED).unwrap();
        assert_eq!(active.commit, to.commit);
        assert_eq!(active.images, to.images);
        for field in ["fromWorkerSha256", "toWorkerSha256", "toCommit"] {
            let mut other = ready.clone();
            other[field] = json!("unapproved");
            assert!(active_package(&original, &WriterState::Updated, &other, APPROVED).is_none());
        }
        let backwards = grant(&original, &to, &from, "ready");
        assert!(recorded_edge(&original, &backwards, "ready", APPROVED).is_none());
    }

    #[test]
    fn authenticate_the_actual_predecessor_when_updating_across_releases() {
        let last = Package {
            commit: "third",
            ..NEXT
        };
        let releases = [PROFILE_PACKAGE, NEXT, last];
        let original = json!({"generation":"profile", "sourcePolicy":"signed",
            "successor": PROFILE_PACKAGE.commit, "workerSha256": PROFILE_PACKAGE.images[1].1});
        for from in &releases[..2] {
            let ready = grant(&original, from, &last, "ready");
            let (source, target) = recorded_edge(&original, &ready, "ready", &releases).unwrap();
            assert_eq!((source.commit, target.commit), (from.commit, last.commit));
            assert!(recorded_edge(&original, &ready, "updating", &releases).is_none());
            assert!(recorded_edge(&original, &ready, "ready", &releases[..2]).is_none());
            let mut changed = ready;
            changed["generation"] = json!("another profile");
            assert!(recorded_edge(&original, &changed, "ready", &releases).is_none());
        }
        let backwards = grant(&original, &last, &NEXT, "updating");
        assert!(recorded_edge(&original, &backwards, "updating", &releases).is_none());
        let latest_start = json!({"generation":"profile", "sourcePolicy":"signed",
            "successor":last.commit, "workerSha256":last.images[1].1});
        assert_eq!(
            active_package(
                &latest_start,
                &WriterState::Original,
                &latest_start,
                &releases
            )
            .unwrap()
            .commit,
            last.commit
        );
        let obsolete = grant(&latest_start, &PROFILE_PACKAGE, &NEXT, "ready");
        assert!(recorded_edge(&latest_start, &obsolete, "ready", &releases).is_none());
    }

    #[test]
    fn redeployed_predecessor_replaces_only_an_unused_verified_witness() {
        let (_fixture, donor, predecessor) = super::super::tests::fixture();
        let policy = format!("origin:{}", "a".repeat(64));
        donor
            .prepare(&PROFILE_PACKAGE, &predecessor, &policy)
            .unwrap();
        donor
            .confirm_update(
                &PROFILE_PACKAGE,
                &policy,
                donor.dir.directory_identity().unwrap(),
            )
            .unwrap();
        donor.park_with(|_| Ok(())).unwrap();
        let (marker, _lease) = profile::locked_marker(&donor.dir, CONFIG, true).unwrap();
        let original = original(&donor, &marker, &policy).unwrap();
        let intent = grant(&original, &PROFILE_PACKAGE, &NEXT, "updating");
        let old = FileIdentity::from_file(&predecessor).unwrap();
        let new = marker.directory_identity().unwrap();
        let installation = donor.dir.directory_identity().unwrap();
        let name = witness_name(&NEXT);
        let prepare = |id, installation, state, valid| {
            prepare_witness(&marker, &NEXT, &intent, id, installation, state, || {
                if valid { Ok(()) } else { Err(invalid()) }
            })
        };
        assert!(prepare(old, installation, WriterState::Updating, true).is_err());
        prepare(old, installation, WriterState::Original, false).unwrap();
        let receipt = read_receipt(&marker, &name).unwrap();
        let first = marker.single_link_identity(name.as_ref()).unwrap();
        assert!(prepare(new, installation, WriterState::Updating, true).is_err());
        assert!(prepare(new, old, WriterState::Original, true).is_err());
        assert!(prepare(new, installation, WriterState::Original, false).is_err());
        assert_eq!(marker.single_link_identity(name.as_ref()).unwrap(), first);
        prepare(new, installation, WriterState::Original, true).unwrap();
        let archived = marker
            .entries(20)
            .unwrap()
            .into_iter()
            .find(|e| e.name.to_str().unwrap().starts_with("unused-source-"))
            .unwrap()
            .name;
        assert_eq!(marker.single_link_identity(&archived).unwrap(), first);
        assert_eq!(
            read_receipt(&marker, archived.to_str().unwrap()).unwrap(),
            receipt
        );
        let replacement = marker.single_link_identity(name.as_ref()).unwrap();
        assert_ne!(replacement, first);
        assert_eq!(
            read_receipt(&marker, &name).unwrap()["predecessorRef"],
            json!(new.to_bytes())
        );
        prepare(new, installation, WriterState::Original, false).unwrap();
        publish(&marker, RETURNING, &intent).unwrap();
        assert!(prepare(old, installation, WriterState::Original, true).is_err());
        prepare(new, installation, WriterState::Updating, false).unwrap();
        assert_eq!(
            marker.single_link_identity(name.as_ref()).unwrap(),
            replacement
        );
        let mut malformed = receipt;
        malformed["predecessorRef"] = json!(vec![0; 24]);
        assert!(previous_ref(&malformed, &intent, installation).is_err());
    }

    #[test]
    fn retain_an_unused_direct_witness_after_a_verified_intermediate_release() {
        let (_fixture, donor, predecessor) = super::super::tests::fixture();
        let policy = format!("origin:{}", "a".repeat(64));
        donor
            .prepare(&PROFILE_PACKAGE, &predecessor, &policy)
            .unwrap();
        donor
            .confirm_update(
                &PROFILE_PACKAGE,
                &policy,
                donor.dir.directory_identity().unwrap(),
            )
            .unwrap();
        donor.park_with(|_| Ok(())).unwrap();
        let (marker, _lease) = profile::locked_marker(&donor.dir, CONFIG, true).unwrap();
        let baseline = original(&donor, &marker, &policy).unwrap();
        let (a, b, c) = (&APPROVED[0], &APPROVED[1], &APPROVED[2]);
        let a_ref = FileIdentity::from_file(&predecessor).unwrap();
        let b_ref = marker.directory_identity().unwrap();
        let installation = donor.dir.directory_identity().unwrap();
        let bc = grant(&baseline, b, c, "updating");
        for target in [c, b] {
            prepare_witness(
                &marker,
                target,
                &grant(&baseline, a, target, "updating"),
                a_ref,
                installation,
                WriterState::Original,
                || Ok(()),
            )
            .unwrap();
        }
        let name = witness_name(c);
        let abandoned = read_receipt(&marker, &name).unwrap();
        let inode = marker.single_link_identity(name.as_ref()).unwrap();
        let ab = grant(&baseline, a, b, "updating");
        let ready = grant(&baseline, a, b, "ready");
        let history = format!("intent-{}.json", b.commit);
        publish(&marker, RETURNING, &ab).unwrap();
        let advance = |id, installation, verified| {
            prepare_witness(
                &marker,
                c,
                &bc,
                id,
                installation,
                WriterState::Updated,
                || {
                    if verified { Ok(()) } else { Err(invalid()) }
                },
            )
        };
        assert!(advance(b_ref, installation, true).is_err());
        exchange_record(&marker, RETURNING, &ab, &ready, &history).unwrap();
        assert!(advance(b_ref, a_ref, true).is_err());
        assert!(advance(a_ref, installation, true).is_err());
        assert!(advance(b_ref, installation, false).is_err());
        for field in ["generation", "sourcePolicy", "fromWorkerSha256", "toCommit"] {
            let mut other = abandoned.clone();
            other["intent"][field] = json!("foreign");
            assert!(
                verify_superseded_witness(&marker, &other, c, &bc, b_ref, installation).is_err()
            );
        }
        let mut other = abandoned.clone();
        other["predecessorRef"] = json!(installation.to_bytes());
        assert!(verify_superseded_witness(&marker, &other, c, &bc, b_ref, installation).is_err());
        for existing in [
            format!("intent-{}.json", c.commit),
            format!("prior-{}.json", c.commit),
        ] {
            publish(&marker, &existing, &bc).unwrap();
            assert!(advance(b_ref, installation, true).is_err());
            marker
                .open_private_file(existing.as_ref())
                .unwrap()
                .delete_current()
                .unwrap();
        }
        assert_eq!(marker.single_link_identity(name.as_ref()).unwrap(), inode);
        advance(b_ref, installation, true).unwrap();
        let archived = marker
            .entries(30)
            .unwrap()
            .into_iter()
            .find(|e| e.name.to_str().unwrap().starts_with("unused-source-"))
            .unwrap()
            .name;
        assert_eq!(marker.single_link_identity(&archived).unwrap(), inode);
        assert_eq!(
            read_receipt(&marker, archived.to_str().unwrap()).unwrap(),
            abandoned
        );
        let current = read_receipt(&marker, &name).unwrap();
        assert_eq!(
            previous_ref(&current, &bc, installation).unwrap(),
            b_ref.to_bytes()
        );
        advance(b_ref, installation, false).unwrap();
        assert_eq!(read_receipt(&marker, RETURNING).unwrap(), ready);
    }

    #[test]
    fn interrupted_writer_update_preserves_the_original_and_never_admits_a_pending_writer() {
        let (_fixture, donor, predecessor) = super::super::tests::fixture();
        let policy = format!("origin:{}", "a".repeat(64));
        donor
            .prepare(&PROFILE_PACKAGE, &predecessor, &policy)
            .unwrap();
        donor
            .confirm_update(
                &PROFILE_PACKAGE,
                &policy,
                donor.dir.directory_identity().unwrap(),
            )
            .unwrap();
        donor.park_with(|_| Ok(())).unwrap();
        let (marker, lease) = profile::locked_marker(&donor.dir, CONFIG, true).unwrap();
        let baseline = original(&donor, &marker, &policy).unwrap();
        assert!(original(&donor, &marker, "other origin").is_err());
        let initial = marker.single_link_identity(READY.as_ref()).unwrap();
        let intent = grant(&baseline, &PROFILE_PACKAGE, &NEXT, "updating");
        let done = grant(&baseline, &PROFILE_PACKAGE, &NEXT, "ready");
        let old_id = FileIdentity::from_file(&predecessor).unwrap();
        let installation = donor.dir.directory_identity().unwrap();
        let new_id = marker.directory_identity().unwrap();
        let source_receipt = json!({"intent":intent,"predecessorRef":old_id.to_bytes(),"installation":installation.to_bytes()});
        ensure_record(&marker, &witness_name(&NEXT), &source_receipt).unwrap();
        assert!(witness(&marker, &NEXT, &intent, old_id, installation).is_err());
        assert!(witness(&marker, &NEXT, &intent, new_id, old_id).is_err());
        witness(&marker, &NEXT, &intent, new_id, installation).unwrap();
        publish(&marker, RETURNING, &intent).unwrap();
        drop(lease);
        assert!(profile::Guard::acquire(&donor.dir).is_err());
        let (marker, lease) = profile::locked_marker(&donor.dir, CONFIG, true).unwrap();
        let history = format!("intent-{}.json", NEXT.commit);
        // Simulate process loss with the replacement file durable but not yet selected.
        ensure_record(&marker, &history, &done).unwrap();
        assert_eq!(
            profile::writer_state(&marker, &baseline).unwrap().0,
            WriterState::Updating
        );
        exchange_record(&marker, RETURNING, &intent, &done, &history).unwrap();
        exchange_record(&marker, RETURNING, &intent, &done, &history).unwrap();
        assert_eq!(read_receipt(&marker, &history).unwrap(), intent);
        let (state, active) = profile::writer_state(&marker, &baseline).unwrap();
        let known = [PROFILE_PACKAGE, NEXT];
        assert_eq!(
            active_package(&baseline, &state, &active, &known)
                .unwrap()
                .commit,
            NEXT.commit
        );
        assert!(active_package(&baseline, &state, &active, &known[..1]).is_none());
        drop(lease);
        let guard = profile::Guard::acquire(&donor.dir).unwrap();
        assert!(
            guard
                .verify_successor(PROFILE_PACKAGE.commit, PROFILE_PACKAGE.images[1].1)
                .is_err()
        );
        guard
            .verify_successor(NEXT.commit, NEXT.images[1].1)
            .unwrap();
        assert!(profile::locked_marker(&donor.dir, CONFIG, true).is_err());
        drop(guard);
        assert_eq!(
            marker.single_link_identity(READY.as_ref()).unwrap(),
            initial
        );
        assert_eq!(original(&donor, &marker, &policy).unwrap(), baseline);
        donor.restore().unwrap();
        assert_eq!(read_receipt(&marker, RETURNING).unwrap(), baseline);
        assert_eq!(
            read_receipt(&marker, "writer-before-return.json").unwrap(),
            done
        );
        assert!(!donor.dir.entry_present(PARKED_CONFIG.as_ref()).unwrap());
    }
}
