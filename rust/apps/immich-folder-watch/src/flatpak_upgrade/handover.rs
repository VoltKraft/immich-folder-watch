//! Host-only two-step profile transition. A normal package update never
//! reserves the profile. No command accepts a caller-selected donor path.
#[cfg(test)]
use super::PROFILE_PACKAGE;
use super::{
    Package, SHIPPING, initial_profile_package, origin::Origin, profile, verify_successor,
};
use profile::{CONFIG, PARKED_CONFIG, PREPARED, READY, RETURNING, invalid, read_receipt};
use safe_fs::Directory;
use serde_json::{Value, json};
use std::{
    ffi::OsStr,
    fs::{self, File},
    io::{self, Read, Write},
    os::{
        fd::AsRawFd,
        unix::{ffi::OsStrExt, fs::MetadataExt},
    },
    path::{Component, Path, PathBuf},
};

const UPDATED: &str = "updated.json";

#[path = "writer_update.rs"]
mod writer_update;

pub(super) fn update_imported() -> io::Result<()> {
    writer_update::run()
}

fn recorded_package(record: &Value) -> io::Result<&'static Package> {
    let package = initial_profile_package(record["successor"].as_str().ok_or_else(invalid)?)
        .map_err(|_| invalid())?;
    if record["workerSha256"] != package.images[1].1 {
        return Err(invalid());
    }
    Ok(package)
}

fn unique() -> io::Result<String> {
    let mut random = [0u8; 32];
    File::open("/dev/urandom")?.read_exact(&mut random)?;
    Ok(random.iter().map(|b| format!("{b:02x}")).collect())
}

// Publish the complete receipt before exposing its name. An interrupted write
// leaves only a private, unreferenced stage and never grants writer admission.
fn publish(dir: &Directory, name: &str, record: &Value) -> io::Result<()> {
    let staging = format!("receipt-{}.tmp", unique()?);
    let mut file = dir.create_private_file_noreplace(staging.as_ref())?;
    serde_json::to_writer(&mut file, record)?;
    file.write_all(b"\n")?;
    file.sync_all()?;
    let held = dir.open_private_file(staging.as_ref())?;
    if held.identity() != safe_fs::FileIdentity::from_file(&file)? {
        return Err(invalid());
    }
    held.rename_private_noreplace(name.as_ref())
        .map_err(io::Error::other)?;
    dir.sync_entries()?;
    if read_receipt(dir, name)? != *record {
        return Err(invalid());
    }
    Ok(())
}

pub(super) struct Donor {
    path: PathBuf,
    dir: Directory,
    fd: File,
    #[cfg(test)]
    fail_parent_sync: std::cell::Cell<bool>,
}

impl Donor {
    pub(super) fn open() -> io::Result<Self> {
        let home =
            std::env::home_dir().ok_or_else(|| io::Error::other("Missing home directory."))?;
        let path = home
            .join(".var/app/io.github.voltkraft.immich-folder-watch/config/immich-folder-watch");
        Self::open_at(&path)
    }

    fn open_at(path: &Path) -> io::Result<Self> {
        let uid = unsafe { libc::geteuid() };
        let mut prefix = PathBuf::new();
        for c in path.components() {
            if !matches!(c, Component::Normal(_) | Component::RootDir) {
                return Err(invalid());
            }
            prefix.push(c);
            let meta = fs::symlink_metadata(&prefix)?;
            if !meta.is_dir()
                || (meta.uid() != 0 && meta.uid() != uid)
                || (meta.mode() & 0o022 != 0 && meta.mode() & 0o1000 == 0)
            {
                return Err(invalid());
            }
        }
        Self::open_selected(path)
    }

    fn open_selected(path: &Path) -> io::Result<Self> {
        let parent = Directory::open_root(path.parent().ok_or_else(invalid)?)?;
        let name = path.file_name().ok_or_else(invalid)?;
        let dir = parent.open_directory(name)?;
        let fd = parent.observe_child_directory(name)?;
        let metadata = fd.metadata()?;
        if !dir.matches_observation(&fd)?
            || metadata.uid() != unsafe { libc::geteuid() }
            || metadata.mode() & 0o022 != 0
        {
            return Err(invalid());
        }
        Ok(Self {
            path: path.to_owned(),
            dir,
            fd,
            #[cfg(test)]
            fail_parent_sync: std::cell::Cell::new(false),
        })
    }

    fn current(&self) -> io::Result<()> {
        if !self
            .dir
            .same_directory(&Directory::open_root(&self.path)?)?
        {
            return Err(invalid());
        }
        Ok(())
    }

    fn sync_parent(&self) -> io::Result<()> {
        #[cfg(test)]
        if self.fail_parent_sync.get() {
            return Err(io::Error::from_raw_os_error(libc::EIO));
        }
        self.dir.sync_entries()?;
        self.current()
    }

    // A prior invocation may have renamed an entry and stopped before the
    // directory fsync. Verify and flush the visible state before advancing or
    // acknowledging it, including on an otherwise idempotent retry.
    fn sync_visible(&self, marker: &Directory, name: &str) -> io::Result<()> {
        marker.sync_entries()?;
        self.sync_parent()?;
        if !marker.same_directory(&self.dir.open_private_directory(name.as_ref())?)? {
            return Err(invalid());
        }
        Ok(())
    }

    pub(super) fn explain(&self) {
        println!(
            "Original .NET profile: {}\nParked YAML: {}\nThe SQLite database and transfer history stay in the original directory.",
            self.path.display(),
            self.path.join(PARKED_CONFIG).display()
        );
    }

    fn position(&self) -> (&'static str, &'static str) {
        if self
            .dir
            .open_private_directory(PARKED_CONFIG.as_ref())
            .is_ok()
        {
            (PARKED_CONFIG, CONFIG)
        } else {
            (CONFIG, PARKED_CONFIG)
        }
    }

    pub(super) fn pending_target(&self, policy: &str) -> io::Result<Option<&'static Package>> {
        if !self.dir.entry_present(PARKED_CONFIG.as_ref())? {
            return Ok(None);
        }
        let (marker_name, yaml_name) = self.position();
        let (marker, _lease) = profile::locked_marker(&self.dir, marker_name, false)?;
        let record = self.expected(&marker, yaml_name)?;
        if record["sourcePolicy"] != policy || marker.entry_present(RETURNING.as_ref())? {
            return Err(invalid());
        }
        if marker.entry_present(UPDATED.as_ref())? {
            self.check_updated(&marker, &record)?;
            return Ok(None);
        }
        if marker_name != PARKED_CONFIG || marker.entry_present(READY.as_ref())? {
            return Err(invalid());
        }
        recorded_package(&record).map(Some)
    }

    /// Only a verified transaction or a verified repeat can acknowledge the
    /// update. A prepare that stopped while the package was being installed
    /// cannot authorize parking on its own.
    pub(super) fn confirm_update(
        &self,
        target: &Package,
        policy: &str,
        successor_ref: safe_fs::FileIdentity,
    ) -> io::Result<()> {
        let (marker_name, yaml_name) = self.position();
        let (marker, lease) = profile::locked_marker(&self.dir, marker_name, false)?;
        let record = self.expected(&marker, yaml_name)?;
        if record["sourcePolicy"] != policy
            || record["successor"] != target.commit
            || record["predecessorRef"] == json!(successor_ref.to_bytes())
            || marker.entry_present(RETURNING.as_ref())?
        {
            return Err(invalid());
        }
        if marker.entry_present(UPDATED.as_ref())? {
            self.check_updated(&marker, &record)?;
            return self.sync_visible(&marker, marker_name);
        }
        drop(lease);
        let (marker, _lock) = profile::locked_marker(&self.dir, marker_name, true)?;
        if self.expected(&marker, yaml_name)? != record
            || marker.entry_present(RETURNING.as_ref())?
        {
            return Err(invalid());
        }
        self.sync_visible(&marker, marker_name)?;
        if marker.entry_present(UPDATED.as_ref())? {
            self.check_updated(&marker, &record)
        } else {
            publish(&marker, UPDATED, &record)
        }
    }

    fn check_updated(&self, marker: &Directory, record: &Value) -> io::Result<()> {
        if read_receipt(marker, UPDATED)? != *record {
            return Err(invalid());
        }
        Ok(())
    }

    fn expected(&self, marker: &Directory, yaml_name: &str) -> io::Result<Value> {
        self.current()?;
        let approval = read_receipt(marker, PREPARED)?;
        profile::validate(&self.dir, marker, &approval, yaml_name)?;
        if approval["predecessor"] != SHIPPING {
            return Err(invalid());
        }
        recorded_package(&approval)?;
        Ok(approval)
    }

    /// Caller holds the verified signed shipping deployment's actual .ref.
    pub(super) fn prepare(
        &self,
        target: &Package,
        predecessor: &File,
        policy: &str,
    ) -> io::Result<()> {
        self.current()?;
        let old_guard = json!(safe_fs::FileIdentity::from_file(predecessor)?.to_bytes());
        if self.dir.entry_present(OsStr::new(PARKED_CONFIG))? {
            let (marker, _lock) = profile::locked_marker(&self.dir, PARKED_CONFIG, true)?;
            let record = self.expected(&marker, CONFIG)?;
            if record["predecessorRef"] != old_guard
                || record["successor"] != target.commit
                || record["sourcePolicy"] != policy
                || marker.entry_present(READY.as_ref())?
                || marker.entry_present(RETURNING.as_ref())?
            {
                return Err(invalid());
            }
            return self.sync_visible(&marker, PARKED_CONFIG);
        }
        let yaml = profile::yaml_fingerprint(&self.dir, CONFIG)?;
        let database = profile::database_identity(&self.dir)?;
        let generation = unique()?;
        let staging = format!("ifw-profile-preparation-{generation}");
        let marker = self.dir.create_private_directory_new(staging.as_ref())?;
        let held = self.dir.observe_child_directory(staging.as_ref())?;
        let record = json!({"format":"ifw-flatpak-profile-v1","generation":generation,
            "predecessor":SHIPPING,"predecessorRef":old_guard,"sourcePolicy":policy,"successor":target.commit,
            "workerSha256":target.images[1].1,"directory":self.dir.directory_identity()?.to_bytes(),
            "marker":marker.directory_identity()?.to_bytes(),
            "yaml":yaml,"database":database});
        publish(&marker, PREPARED, &record)?;
        self.expected(&marker, CONFIG)?;
        self.dir.rename_child_directory_noreplace(
            staging.as_ref(),
            PARKED_CONFIG.as_ref(),
            &held,
        )?;
        self.sync_visible(&marker, PARKED_CONFIG)
    }

    fn exchange(
        &self,
        marker: &Directory,
        marker_name: &str,
        yaml_name: &str,
        record: &Value,
    ) -> io::Result<()> {
        let check = |marker_name: &str, yaml_name: &str| -> io::Result<()> {
            self.current()?;
            if !marker.same_directory(&self.dir.open_private_directory(marker_name.as_ref())?)?
                || self.expected(marker, yaml_name)? != *record
            {
                return Err(invalid());
            }
            Ok(())
        };
        // Keep both selected objects open through the atomic mixed-type exchange.
        let yaml = self.dir.open_single_link_file(yaml_name.as_ref())?;
        check(marker_name, yaml_name)?;
        if !yaml.is_current_single_link()? {
            return Err(invalid());
        }
        // SAFETY: fd is the held donor directory; both fixed C strings are
        // distinct single components within it. No path is supplied by the UI.
        let rc = unsafe {
            libc::renameat2(
                self.fd.as_raw_fd(),
                c"config.yaml".as_ptr(),
                self.fd.as_raw_fd(),
                c"ifw-retired-config-v1".as_ptr(),
                libc::RENAME_EXCHANGE,
            )
        };
        if rc != 0 {
            return Err(io::Error::last_os_error());
        }
        self.sync_parent()?;
        check(yaml_name, marker_name)?;
        if yaml.identity() != self.dir.single_link_identity(marker_name.as_ref())? {
            return Err(invalid());
        }
        Ok(())
    }

    fn park_with(&self, mut check_host: impl FnMut(&Value) -> io::Result<()>) -> io::Result<()> {
        if profile::ready(&self.dir)? {
            let guard = profile::Guard::acquire(&self.dir)?;
            let marker = self.dir.open_private_directory(CONFIG.as_ref())?;
            let record = self.expected(&marker, PARKED_CONFIG)?;
            let target = recorded_package(&record)?;
            guard.verify_successor(target.commit, target.images[1].1)?;
            check_host(&record)?;
            self.check_updated(&marker, &record)?;
            self.sync_visible(&marker, CONFIG)?;
            return guard.check(&self.dir);
        }
        let (marker_name, yaml_name) = self.position();
        let (marker, _lock) = profile::locked_marker(&self.dir, marker_name, true)?;
        let record = self.expected(&marker, yaml_name)?;
        self.check_updated(&marker, &record)?;
        check_host(&record)?;
        if marker.entry_present(RETURNING.as_ref())? || marker.entry_present(READY.as_ref())? {
            return Err(invalid());
        }
        if marker_name == PARKED_CONFIG {
            self.exchange(&marker, PARKED_CONFIG, CONFIG, &record)?;
        }
        // The shipping desktop cannot reload this YAML or replace its name by
        // rename. Any previously running instance still has to leave first.
        check_host(&record)?;
        self.sync_visible(&marker, CONFIG)?;
        if self.expected(&marker, PARKED_CONFIG)? != record {
            return Err(invalid());
        }
        publish(&marker, READY, &record)?;
        self.current()
    }

    fn restore(&self) -> io::Result<()> {
        self.current()?;
        if !self.dir.entry_present(PARKED_CONFIG.as_ref())? {
            self.dir.open_single_link_file(CONFIG.as_ref())?;
            return self.sync_parent();
        }
        let (marker_name, yaml_name) = self.position();
        let (marker, _lock) = profile::locked_marker(&self.dir, marker_name, true)?;
        let record = self.expected(&marker, yaml_name)?;
        if marker.entry_present(READY.as_ref())? && read_receipt(&marker, READY)? != record {
            return Err(invalid());
        }
        writer_update::begin_return(&marker, &record)?;
        self.sync_visible(&marker, marker_name)?;
        if marker_name == CONFIG {
            self.exchange(&marker, CONFIG, PARKED_CONFIG, &record)?;
        }
        self.current()?;
        let fd = self.dir.observe_child_directory(PARKED_CONFIG.as_ref())?;
        if !marker.matches_observation(&fd)? {
            return Err(invalid());
        }
        let generation = record["generation"].as_str().ok_or_else(invalid)?;
        let history = format!("ifw-profile-returned-{generation}");
        self.dir
            .rename_child_directory_noreplace(PARKED_CONFIG.as_ref(), history.as_ref(), &fd)?;
        self.sync_visible(&marker, &history)
    }
}

pub(super) fn park() -> io::Result<()> {
    let donor = Donor::open()?;
    donor.explain();
    donor.park_with(|record| {
        let target = recorded_package(record)?;
        if record["sourcePolicy"]
            .as_str()
            .is_some_and(|s| s.starts_with("origin:"))
        {
            let origin = Origin::selected()?;
            if record["sourcePolicy"] != origin.profile_binding()? {
                return Err(invalid());
            }
        } else if target.commit != super::PROFILE_PACKAGE.commit
            || record["sourcePolicy"] != format!("bundle:{}", target.sha256)
        {
            return Err(invalid());
        }
        verify_successor(None, target)?;
        no_shipping_process()
    })?;
    println!("Profile handover ready. Open the installed Rust desktop to confirm the import.");
    Ok(())
}

pub(super) fn restore(confirm_original: bool) -> io::Result<()> {
    let donor = Donor::open()?;
    donor.explain();
    println!(
        "Restoring the original donor reopens its previous transfer history. Later Rust transfers remain in the Rust copy. To continue with those transfers, use the verified .NET return export after quitting Rust."
    );
    if !confirm_original {
        println!(
            "To restore the original donor explicitly, use --restore-parked-profile --original-donor-keep-rust-copy."
        );
        return Ok(());
    }
    no_shipping_process()?;
    donor.restore()?;
    println!("The original .NET configuration is back at its original path.");
    Ok(())
}

pub(super) fn no_shipping_process() -> io::Result<()> {
    let uid = fs::metadata("/proc/self")?.uid();
    for proc in fs::read_dir("/proc")? {
        let proc = proc?;
        if !proc.file_name().as_bytes().iter().all(u8::is_ascii_digit) {
            continue;
        }
        let attempt = || -> io::Result<()> {
            if proc.metadata()?.uid() != uid {
                return Ok(());
            }
            let comm = fs::read(proc.path().join("comm"))?;
            if comm.trim_ascii_end() != &b"immich-folder-watch"[..15] {
                return Ok(());
            }
            let exe = fs::read_link(proc.path().join("exe")).map_err(|error| {
                if error.kind() == io::ErrorKind::PermissionDenied {
                    io::Error::new(error.kind(), format!(
                        "Cannot verify the executable of a matching process (PID {}). Close any running Immich Folder Watch sessions or retry from a host session with access to that process. {error}",
                        proc.file_name().to_string_lossy()
                    ))
                } else {
                    error
                }
            })?;
            let image = exe.as_os_str().as_bytes();
            if image
                .strip_suffix(b" (deleted)")
                .unwrap_or(image)
                .ends_with(b"/lib/immich-folder-watch/immich-folder-watch")
            {
                return Err(io::Error::other(
                    "Close the shipping .NET Flatpak in every session before continuing the profile handover.",
                ));
            }
            Ok(())
        };
        match attempt() {
            Err(e) if e.kind() == io::ErrorKind::NotFound => (),
            result => result?,
        }
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::os::unix::fs::{DirBuilderExt, PermissionsExt};

    pub(super) struct Fixture(PathBuf);
    impl Drop for Fixture {
        fn drop(&mut self) {
            fs::remove_dir_all(&self.0).unwrap();
        }
    }
    pub(super) fn fixture() -> (Fixture, Donor, File) {
        let path = std::env::temp_dir().join(format!("ifw-profile-test-{}", unique().unwrap()));
        fs::DirBuilder::new().mode(0o700).create(&path).unwrap();
        fs::write(path.join(CONFIG), b"original yaml").unwrap();
        fs::write(path.join("sync-state.db"), b"original db").unwrap();
        fs::write(path.join("sync-state.db-wal"), b"committed WAL").unwrap();
        fs::set_permissions(path.join(CONFIG), fs::Permissions::from_mode(0o600)).unwrap();
        let predecessor = File::create_new(path.join("flatpak-test-ref")).unwrap();
        let donor = Donor::open_selected(&path).unwrap();
        (Fixture(path), donor, predecessor)
    }
    const POLICY: &str = "private-test-origin";
    #[test]
    fn interrupted_initial_updates_only_resume_for_their_recorded_writer() {
        let current = super::super::CURRENT_PROFILE_PACKAGE;
        let previous = super::super::PORTAL_PATH_PROFILE_PACKAGE;
        let album_selection = super::super::ALBUM_SELECTION_PROFILE_PACKAGE;
        let older = super::super::D5D06CB0_PROFILE_PACKAGE;
        for (target, other) in [
            (older, PROFILE_PACKAGE),
            (PROFILE_PACKAGE, older),
            (older, album_selection),
            (album_selection, older),
            (album_selection, previous),
            (previous, album_selection),
            (previous, current),
            (current, previous),
        ] {
            let (_fixture, donor, predecessor) = fixture();
            donor.prepare(&target, &predecessor, POLICY).unwrap();
            let marker = donor
                .dir
                .open_private_directory(PARKED_CONFIG.as_ref())
                .unwrap();
            let original = read_receipt(&marker, PREPARED).unwrap();
            let receipt = marker.single_link_identity(PREPARED.as_ref()).unwrap();
            let reference = donor.dir.directory_identity().unwrap();
            assert_eq!(
                donor.pending_target(POLICY).unwrap().unwrap().commit,
                target.commit
            );
            assert!(donor.pending_target("different origin").is_err());
            assert!(donor.prepare(&other, &predecessor, POLICY).is_err());
            assert!(donor.confirm_update(&other, POLICY, reference).is_err());
            assert!(!marker.entry_present(UPDATED.as_ref()).unwrap());
            assert!(donor.park_with(|_| Ok(())).is_err());
            donor.prepare(&target, &predecessor, POLICY).unwrap();
            assert_eq!(
                marker.single_link_identity(PREPARED.as_ref()).unwrap(),
                receipt
            );
            assert_eq!(read_receipt(&marker, PREPARED).unwrap(), original);
            donor.confirm_update(&target, POLICY, reference).unwrap();
            assert!(donor.pending_target(POLICY).unwrap().is_none());
            donor.park_with(|_| Ok(())).unwrap();
            let lease = profile::Guard::acquire(&donor.dir).unwrap();
            assert!(
                lease
                    .verify_successor(other.commit, other.images[1].1)
                    .is_err()
            );
            assert!(
                lease
                    .verify_successor(target.commit, other.images[1].1)
                    .is_err()
            );
            lease
                .verify_successor(target.commit, target.images[1].1)
                .unwrap();
            drop(lease);
            donor.restore().unwrap();
        }
    }

    fn approve_update(donor: &Donor) {
        donor
            .confirm_update(
                &PROFILE_PACKAGE,
                POLICY,
                donor.dir.directory_identity().unwrap(),
            )
            .unwrap();
    }
    #[test]
    fn held_writer_blocks_restore_and_the_original_remains_intact() {
        let (fixture, donor, predecessor) = fixture();
        let identity = donor.dir.single_link_identity(CONFIG.as_ref()).unwrap();
        assert!(!profile::ready(&donor.dir).unwrap());
        donor
            .prepare(&PROFILE_PACKAGE, &predecessor, POLICY)
            .unwrap();
        donor
            .prepare(&PROFILE_PACKAGE, &predecessor, POLICY)
            .unwrap();
        assert!(donor.park_with(|_| Ok(())).is_err());
        let successor = donor.dir.directory_identity().unwrap();
        assert!(
            donor
                .confirm_update(&PROFILE_PACKAGE, "other-origin", successor)
                .is_err()
        );
        assert!(
            donor
                .confirm_update(
                    &PROFILE_PACKAGE,
                    POLICY,
                    safe_fs::FileIdentity::from_file(&predecessor).unwrap()
                )
                .is_err()
        );
        assert!(fixture.0.join(CONFIG).is_file());
        approve_update(&donor);
        assert!(!profile::ready(&donor.dir).unwrap());
        assert!(profile::Guard::acquire(&donor.dir).is_err());
        donor.park_with(|_| Ok(())).unwrap();
        donor.park_with(|_| Ok(())).unwrap();
        assert!(profile::ready(&donor.dir).unwrap());
        let guard = profile::Guard::acquire(&donor.dir).unwrap();
        guard
            .verify_successor(PROFILE_PACKAGE.commit, PROFILE_PACKAGE.images[1].1)
            .unwrap();
        assert!(
            guard
                .verify_successor(SHIPPING, PROFILE_PACKAGE.images[1].1)
                .is_err()
        );
        let other = profile::Guard::acquire(&donor.dir).unwrap();
        approve_update(&donor);
        drop(guard);
        assert!(donor.restore().is_err());
        assert!(fs::read(fixture.0.join(CONFIG)).is_err());
        assert_eq!(
            fs::read(fixture.0.join(PARKED_CONFIG)).unwrap(),
            b"original yaml"
        );
        drop(other);
        donor.restore().unwrap();
        donor.restore().unwrap();
        assert!(!profile::ready(&donor.dir).unwrap());
        assert_eq!(
            donor.dir.single_link_identity(CONFIG.as_ref()).unwrap(),
            identity
        );
        assert_eq!(
            fs::read(fixture.0.join("sync-state.db-wal")).unwrap(),
            b"committed WAL"
        );
    }

    #[test]
    fn a_stop_between_exchange_and_approval_never_admits_a_writer() {
        let (_fixture, donor, predecessor) = fixture();
        donor
            .prepare(&PROFILE_PACKAGE, &predecessor, POLICY)
            .unwrap();
        approve_update(&donor);
        let mut calls = 0;
        assert!(
            donor
                .park_with(|_| {
                    calls += 1;
                    if calls == 1 {
                        Ok(())
                    } else {
                        Err(io::Error::other("process still running"))
                    }
                })
                .is_err()
        );
        assert!(!profile::ready(&donor.dir).unwrap());
        assert!(profile::Guard::acquire(&donor.dir).is_err());
        assert!(donor.dir.open_private_directory(CONFIG.as_ref()).is_ok());
        donor.park_with(|_| Ok(())).unwrap();
        assert!(profile::ready(&donor.dir).unwrap());
    }

    #[test]
    fn yaml_only_handover_binds_absence_and_refuses_orphan_companions() {
        let (fixture, donor, predecessor) = fixture();
        fs::remove_file(fixture.0.join("sync-state.db")).unwrap();
        assert!(
            donor
                .prepare(&PROFILE_PACKAGE, &predecessor, POLICY)
                .is_err()
        );
        fs::remove_file(fixture.0.join("sync-state.db-wal")).unwrap();
        donor
            .prepare(&PROFILE_PACKAGE, &predecessor, POLICY)
            .unwrap();
        approve_update(&donor);
        donor.park_with(|_| Ok(())).unwrap();
        let lease = profile::Guard::acquire(&donor.dir).unwrap();
        fs::write(fixture.0.join("sync-state.db"), b"new external database").unwrap();
        assert!(lease.check(&donor.dir).is_err());
    }

    #[test]
    fn replacing_the_original_before_parking_preserves_both_entries() {
        let (fixture, donor, predecessor) = fixture();
        donor
            .prepare(&PROFILE_PACKAGE, &predecessor, POLICY)
            .unwrap();
        approve_update(&donor);
        fs::rename(fixture.0.join(CONFIG), fixture.0.join("modified-outside")).unwrap();
        fs::write(fixture.0.join(CONFIG), b"original yaml").unwrap();
        assert!(donor.park_with(|_| Ok(())).is_err());
        assert!(!fixture.0.join(CONFIG).is_dir() && fixture.0.join(PARKED_CONFIG).is_dir());
    }

    #[test]
    fn an_existing_reserved_name_is_never_replaced() {
        let (fixture, donor, predecessor) = fixture();
        let parked = fixture.0.join(PARKED_CONFIG);
        fs::write(&parked, b"unrelated user file").unwrap();
        assert!(
            donor
                .prepare(&PROFILE_PACKAGE, &predecessor, POLICY)
                .is_err()
        );
        assert_eq!(fs::read(&parked).unwrap(), b"unrelated user file");
        fs::rename(&parked, fixture.0.join("keep")).unwrap();
        fs::DirBuilder::new().mode(0o700).create(&parked).unwrap();
        fs::write(parked.join("unrelated"), b"keep this directory").unwrap();
        assert!(
            donor
                .prepare(&PROFILE_PACKAGE, &predecessor, POLICY)
                .is_err()
        );
        assert!(donor.restore().is_err());
        assert_eq!(
            fs::read(parked.join("unrelated")).unwrap(),
            b"keep this directory"
        );
        assert_eq!(fs::read(fixture.0.join(CONFIG)).unwrap(), b"original yaml");
    }

    #[test]
    fn prepare_keeps_the_shipping_directory_mode_and_uses_a_private_marker() {
        let (fixture, _, predecessor) = fixture();
        fs::set_permissions(&fixture.0, fs::Permissions::from_mode(0o755)).unwrap();
        let donor = Donor::open_selected(&fixture.0).unwrap();
        donor
            .prepare(&PROFILE_PACKAGE, &predecessor, POLICY)
            .unwrap();
        assert_eq!(fs::metadata(&fixture.0).unwrap().mode() & 0o777, 0o755);
        assert_eq!(
            fs::metadata(fixture.0.join(PARKED_CONFIG)).unwrap().mode() & 0o777,
            0o700
        );
        fs::set_permissions(&fixture.0, fs::Permissions::from_mode(0o770)).unwrap();
        assert!(Donor::open_selected(&fixture.0).is_err());
    }

    #[test]
    fn a_stop_after_revocation_or_after_the_return_exchange_can_be_retried() {
        for exchanged in [false, true] {
            let (fixture, donor, predecessor) = fixture();
            donor
                .prepare(&PROFILE_PACKAGE, &predecessor, POLICY)
                .unwrap();
            approve_update(&donor);
            donor.park_with(|_| Ok(())).unwrap();
            let (marker, lock) = profile::locked_marker(&donor.dir, CONFIG, true).unwrap();
            let record = donor.expected(&marker, PARKED_CONFIG).unwrap();
            publish(&marker, RETURNING, &record).unwrap();
            if exchanged {
                donor
                    .exchange(&marker, CONFIG, PARKED_CONFIG, &record)
                    .unwrap();
            }
            drop(lock);
            assert!(!profile::ready(&donor.dir).unwrap());
            assert!(profile::Guard::acquire(&donor.dir).is_err());
            donor.restore().unwrap();
            assert!(fixture.0.join(CONFIG).is_file());
            assert!(!fixture.0.join(PARKED_CONFIG).exists());
        }
    }

    #[test]
    fn visible_renames_and_receipts_need_a_durable_parent_before_success() {
        let (fixture, donor, predecessor) = fixture();
        donor.fail_parent_sync.set(true);
        assert!(
            donor
                .prepare(&PROFILE_PACKAGE, &predecessor, POLICY)
                .is_err()
        );
        assert!(fixture.0.join(PARKED_CONFIG).join(PREPARED).is_file());
        assert!(
            donor
                .prepare(&PROFILE_PACKAGE, &predecessor, POLICY)
                .is_err()
        );
        donor.fail_parent_sync.set(false);
        donor
            .prepare(&PROFILE_PACKAGE, &predecessor, POLICY)
            .unwrap();
        approve_update(&donor);
        donor.fail_parent_sync.set(true);
        assert!(
            donor
                .confirm_update(
                    &PROFILE_PACKAGE,
                    POLICY,
                    donor.dir.directory_identity().unwrap()
                )
                .is_err()
        );
        // The atomic exchange is already visible when its parent fsync fails.
        assert!(donor.park_with(|_| Ok(())).is_err());
        assert!(fixture.0.join(CONFIG).is_dir());
        assert!(donor.park_with(|_| Ok(())).is_err());
        assert!(!fixture.0.join(CONFIG).join(READY).exists());
        assert!(profile::Guard::acquire(&donor.dir).is_err());
        donor.fail_parent_sync.set(false);
        donor.park_with(|_| Ok(())).unwrap();
        donor.fail_parent_sync.set(true);
        assert!(donor.park_with(|_| Ok(())).is_err());
        assert!(donor.restore().is_err());
        assert!(fixture.0.join(CONFIG).is_dir());
        assert!(!profile::ready(&donor.dir).unwrap());
        donor.fail_parent_sync.set(false);
        donor.restore().unwrap();
        assert!(fixture.0.join(CONFIG).is_file());
        donor.fail_parent_sync.set(true);
        assert!(donor.restore().is_err());
    }

    #[test]
    fn the_first_writer_flushes_a_visible_ready_receipt_under_its_lease() {
        let (fixture, donor, predecessor) = fixture();
        donor
            .prepare(&PROFILE_PACKAGE, &predecessor, POLICY)
            .unwrap();
        approve_update(&donor);
        donor.park_with(|_| Ok(())).unwrap();
        let marker = donor.dir.open_private_directory(CONFIG.as_ref()).unwrap();
        let ready = fixture.0.join(CONFIG).join(READY);
        let tmp = ready.with_extension("tmp");
        fs::rename(&ready, &tmp).unwrap();
        marker.sync_entries().unwrap();
        // Same state as the host stopping immediately after publishing READY.
        fs::rename(&tmp, &ready).unwrap();
        assert!(profile::ready(&donor.dir).unwrap());
        for fail_at in [1, 2, 0] {
            let mut calls = 0;
            let guard = profile::Guard::acquire_with_sync(&donor.dir, |directory| {
                let expected = if calls == 0 { &marker } else { &donor.dir };
                assert!(directory.same_directory(expected)?);
                assert!(profile::locked_marker(&donor.dir, CONFIG, true).is_err());
                calls += 1;
                if calls == fail_at {
                    return Err(io::Error::from_raw_os_error(libc::EIO));
                }
                directory.sync_entries()
            });
            if fail_at == 0 {
                guard.unwrap().check(&donor.dir).unwrap();
                assert_eq!(calls, 2);
            } else {
                assert!(matches!(guard, Err(e) if e.raw_os_error() == Some(libc::EIO)));
                assert_eq!(calls, fail_at);
            }
        }
    }
}
