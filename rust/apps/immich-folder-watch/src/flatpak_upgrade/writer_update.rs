//! Advance the already imported profile under its existing marker lease.
//! The first release stops writing as soon as returning.json is published.
//! Later releases select their grant by its authenticated commit and worker.
use super::super::{
    PROFILE_PACKAGE, Package, REF, check_images, deployment, info, lock_predecessor,
    origin::Origin, run_update, verify_successor,
};
use super::{Donor, invalid, profile, publish, read_receipt};
use profile::{CONFIG, PARKED_CONFIG, READY, RETURNING, WriterState};
use safe_fs::{Directory, FileIdentity};
use serde_json::{Value, json};
use std::io;

// Each adjacent pair is a reviewed forward update. The runtime, command and
// sandbox policy must also match the metadata in the audited OSTree commit.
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
];
const METADATA: &str = "743c2647f9d9a66c3af32f8fc83a1cb3c2f3a5a4a7b01200224f52c9faf53365";

fn grant(record: &Value, from: &Package, to: &Package, state: &str) -> Value {
    json!({
        "format": profile::WRITER_UPDATE, "state": state,
        "generation": record["generation"], "sourcePolicy": record["sourcePolicy"],
        "fromCommit": from.commit, "fromWorkerSha256": from.images[1].1,
        "toCommit": to.commit, "toWorkerSha256": to.images[1].1,
    })
}

fn known_edge(original: &Value, record: &Value, state: &str) -> bool {
    APPROVED
        .windows(2)
        .any(|p| grant(original, &p[0], &p[1], state) == *record)
}

fn active_package<'a>(
    original: &Value,
    state: &WriterState,
    record: &Value,
    known: &'a [Package],
) -> Option<&'a Package> {
    match state {
        WriterState::Original => known.first().filter(|p| {
            original["successor"] == p.commit && original["workerSha256"] == p.images[1].1
        }),
        WriterState::Updated => known
            .windows(2)
            .find(|p| grant(original, &p[0], &p[1], "ready") == *record)
            .map(|p| &p[1]),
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
    before: &Value,
    after: &Value,
    history: &str,
) -> io::Result<()> {
    let active = read_receipt(marker, RETURNING)?;
    if active == *before {
        ensure_record(marker, history, after)?;
        let old = marker.open_private_file(RETURNING.as_ref())?;
        let new = marker.open_private_file(history.as_ref())?;
        old.exchange_private_entry(&new).map_err(io::Error::other)?;
    }
    if read_receipt(marker, RETURNING)? != *after || read_receipt(marker, history)? != *before {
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
        WriterState::Updating if known_edge(original, &active, "updating") => {
            exchange_record(marker, &active, original, "writer-before-return.json")
        }
        WriterState::Updated if known_edge(original, &active, "ready") => {
            exchange_record(marker, &active, original, "writer-before-return.json")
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
    check_images(&root, &[("metadata", METADATA)])?;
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

fn witness(
    marker: &Directory,
    to: &Package,
    intent: &Value,
    current: FileIdentity,
    installation: FileIdentity,
) -> io::Result<()> {
    let value = read_receipt(marker, &witness_name(to))?;
    let old = value["predecessorRef"].as_array().ok_or_else(invalid)?;
    if value["intent"] != *intent
        || value["installation"] != json!(installation.to_bytes())
        || value.as_object().map(|v| v.len()) != Some(3)
        || old.len() != current.to_bytes().len()
        || !old.iter().all(|b| b.as_u64().is_some_and(|x| x <= 255))
        || value["predecessorRef"] == json!(current.to_bytes())
    {
        return Err(invalid());
    }
    Ok(())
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
    let to = &APPROVED[index];
    let donor = Donor::open()?;
    let (marker, lease) = profile::locked_marker(&donor.dir, CONFIG, false)?;
    let baseline = original(&donor, &marker, &policy)?;
    let (state, record) = profile::writer_state(&marker, &baseline)?;
    if active_package(&baseline, &state, &record, APPROVED).is_some_and(|p| p.commit == to.commit) {
        let (_, current) = package_selection(to)?;
        if index > 0 {
            let intent = grant(&baseline, &APPROVED[index - 1], to, "updating");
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
        return Ok(());
    }
    drop(lease);
    let from = index
        .checked_sub(1)
        .map(|i| &APPROVED[i])
        .ok_or_else(invalid)?;
    let (marker, writer) = profile::locked_marker(&donor.dir, CONFIG, true)?;
    if original(&donor, &marker, &policy)? != baseline {
        return Err(invalid());
    }
    let (state, record) = profile::writer_state(&marker, &baseline)?;
    let intent = grant(&baseline, from, to, "updating");
    let pending = matches!(state, WriterState::Updating) && record == intent;
    if !pending
        && !active_package(&baseline, &state, &record, APPROVED)
            .is_some_and(|p| p.commit == from.commit)
    {
        return Err(invalid());
    }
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
        ensure_record(
            &marker,
            &witness_name(to),
            &json!({"intent":intent,"predecessorRef":identity.to_bytes(),"installation":origin.installation().to_bytes()}),
        )?;
        origin.check_current()?;
        if !pending {
            if matches!(state, WriterState::Original) {
                publish(&marker, RETURNING, &intent)?;
            } else {
                exchange_record(
                    &marker,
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
    origin.verify_ref(to.commit)?;
    if original(&donor, &marker, &policy)? != baseline || package_selection(to)?.1 != current {
        return Err(invalid());
    }
    donor.sync_visible(&marker, CONFIG)?;
    let completed = grant(&baseline, from, to, "ready");
    exchange_record(
        &marker,
        &intent,
        &completed,
        &format!("intent-{}.json", to.commit),
    )?;
    donor.sync_visible(&marker, CONFIG)?;
    drop(prior_guard);
    println!(
        "Updated {REF} to {}. The installed desktop can reopen the imported profile.",
        to.commit
    );
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    const NEXT: Package = APPROVED[1];

    #[test]
    fn interrupted_writer_update_preserves_the_original_and_never_admits_a_pending_writer() {
        let (_fixture, donor, predecessor) = super::super::tests::fixture();
        let policy = format!("origin:{}", "a".repeat(64));
        donor.prepare(&predecessor, &policy).unwrap();
        donor
            .confirm_update(&policy, donor.dir.directory_identity().unwrap())
            .unwrap();
        donor.park_with(|| Ok(())).unwrap();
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
        exchange_record(&marker, &intent, &done, &history).unwrap();
        exchange_record(&marker, &intent, &done, &history).unwrap();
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
