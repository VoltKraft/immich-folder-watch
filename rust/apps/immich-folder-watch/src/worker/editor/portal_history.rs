//! Preserve transfer rows when an installed Flatpak user replaces a Documents
//! grant with the explicitly selected, directly accessible path to that folder.
use super::{
    DecodedConfig, Directory, PrivateProfileWriter, Profile, Result, TEXT, Value,
    decode_with_profile, json,
};
use std::os::unix::ffi::OsStrExt;
use std::path::{Component, Path};

const FORMAT: &str = "ifw-prototype-settings-v3";
const CHANGED: &str =
    "The selected folder changed during Save. Reopen the original folder and try again.";
const AMBIGUOUS: &str =
    "Save the change from the portal to the same folder separately, keeping its transfer settings.";

fn grant_path(mount: &Path, path: &Path) -> bool {
    if !mount.is_absolute()
        || path
            .as_os_str()
            .as_bytes()
            .split(|b| *b == b'/')
            .any(|part| matches!(part, b"." | b".."))
    {
        return false;
    }
    let Ok(relative) = path.strip_prefix(mount) else {
        return false;
    };
    let mut parts = relative.components();
    matches!(parts.next(), Some(Component::Normal(id)) if id != "by-app")
        && matches!(parts.next(), Some(Component::Normal(_)))
}

fn matches_path(bytes: &[u8], selected: &Path) -> Result<bool> {
    let path = bytes.strip_suffix(&[0]).unwrap_or(bytes);
    if !selected.is_absolute() || path.contains(&0) {
        return Ok(false);
    }
    if path == selected.as_os_str().as_bytes() {
        return Ok(true);
    }
    // Path equality folds repeated separators and trailing dots. Do not
    // misclassify another spelling of the same root as an unrelated edit.
    if Path::new(std::ffi::OsStr::from_bytes(path)) == selected {
        return Err("Enter the exact folder path without extra slashes or dots.".into());
    }
    Ok(false)
}

fn refers_to(grant: &Directory, selected: &Path) -> Result<bool> {
    if !grant.is_fuse()? {
        return Ok(false);
    }
    let mut bytes = [0; 4096];
    let len = grant.read_user_attribute(c"user.document-portal.host-path", &mut bytes)?;
    matches_path(&bytes[..len], selected)
}

struct Paths<'a> {
    scope: String,
    old: &'a str,
    new: &'a str,
}

fn paths<'a>(old: &'a DecodedConfig, new: &'a DecodedConfig, index: usize) -> Result<Paths<'a>> {
    let before = &old.settings().watch.sources;
    let after = &new.settings().watch.sources;
    let original = before.get(index).ok_or(AMBIGUOUS)?;
    let selected = after.get(index).ok_or(AMBIGUOUS)?;
    let mut expected = original.clone();
    expected.path.clone_from(&selected.path);
    let scope = old.sync_account_scope()?;
    if scope != new.sync_account_scope()?
        || expected != *selected
        || original.path == selected.path
        || before.len() != after.len()
        || before.iter().zip(after).enumerate().any(|(i, (a, b))| {
            i != index && (a != b || a.path == original.path || a.path == selected.path)
        })
        || !matches!(original.sync_mode(), "uploadAll" | "sync")
        || original.delete_after_upload()
    {
        return Err(AMBIGUOUS.into());
    }
    Ok(Paths {
        scope,
        old: &original.path,
        new: &selected.path,
    })
}

pub(super) struct Approval {
    index: usize,
    grant: Directory,
    direct: Directory,
    history: Value,
}

impl Approval {
    pub(super) fn record(&self, receipt: &mut Value) -> Result<()> {
        receipt["format"] = FORMAT.into();
        receipt["portalHistory"] = json!([
            self.index,
            self.direct.directory_identity()?.to_bytes(),
            self.direct
                .recorded_generation()?
                .ok_or("The filesystem cannot identify this folder reliably after a restart.")?,
            self.history
        ]);
        Ok(())
    }

    pub(super) fn verify(&self, old: &[u8], new: &[u8]) -> Result<()> {
        let before = decode_with_profile(old, TEXT)?;
        let after = decode_with_profile(new, TEXT)?;
        let change = paths(&before, &after, self.index)?;
        if !self
            .grant
            .same_directory(&Directory::open_root(Path::new(change.old))?)?
            || !self
                .direct
                .same_directory(&Directory::open_root(Path::new(change.new))?)?
            || !refers_to(&self.grant, Path::new(change.new))?
        {
            return Err(CHANGED.into());
        }
        Ok(())
    }
}

pub(super) fn prepare(
    profile: &Profile,
    writer: &PrivateProfileWriter,
    old: &[u8],
    new: &[u8],
) -> Result<Option<Approval>> {
    if !Path::new("/.flatpak-info").try_exists()? {
        return Ok(None);
    }
    let Some(runtime) = std::env::var_os("XDG_RUNTIME_DIR") else {
        return Ok(None);
    };
    let mount = Path::new(&runtime).join("doc");
    let before = decode_with_profile(old, TEXT)?;
    let after = decode_with_profile(new, TEXT)?;
    let old_sources = &before.settings().watch.sources;
    let new_sources = &after.settings().watch.sources;
    for (index, a) in old_sources.iter().enumerate() {
        let old_path = Path::new(&a.path);
        if !grant_path(&mount, old_path) || new_sources.iter().any(|b| b.path == a.path) {
            continue;
        }
        // Check the whole draft. Reordering two sources must not bypass the
        // single-change rule. A path from the attribute never selects a file.
        for b in new_sources {
            let target = Path::new(&b.path);
            if !target.is_absolute()
                || target.starts_with(&mount)
                || old_path.file_name() != target.file_name()
            {
                continue;
            }
            let grant = Directory::open_root(old_path)
                .map_err(|_| "Reopen the original portal folder before changing this path.")?;
            if !refers_to(&grant, target)? {
                continue;
            }
            let Ok(scope) = before.sync_account_scope() else {
                continue;
            };
            if after.sync_account_scope().ok().as_ref() != Some(&scope) {
                continue;
            }
            // An uploadNew arrival can be waiting in the journal even when
            // this profile has no database or has never transferred a file.
            let change = paths(&before, &after, index)?;
            if change.new != b.path {
                return Err(AMBIGUOUS.into());
            }
            let direct = Directory::open_root(target)?;
            if direct.is_fuse()? {
                return Err("The selected folder still uses a virtual filesystem.".into());
            }
            check_profile(profile, &scope)?;
            if let Some(history) = writer.plan_source_rebind(&scope, &a.path, &b.path)? {
                return Ok(Some(Approval {
                    index,
                    grant,
                    direct,
                    history,
                }));
            }
            return Ok(None);
        }
    }
    Ok(None)
}

fn check_profile(profile: &Profile, scope: &str) -> Result<()> {
    if profile.imported() {
        return Err("Changing the portal path of an imported profile is not supported.".into());
    }
    immich_folder_watch::upload_worker::check_rebind_journals(
        &profile.root_directory,
        profile.live.parent().ok_or(CHANGED)?,
        &profile.id,
        scope,
    )?;
    Ok(())
}

type Sealed = (usize, [u8; 24], [u8; 32], Value);

/// The marker and its independent backup bind the grant decision to the exact
/// configuration pair. A crash may leave either database state on disk.
pub(super) fn restore(data: &Value, expected: &mut Value) -> Result<()> {
    if data["format"] == FORMAT {
        let sealed: Sealed = serde_json::from_value(data["portalHistory"].clone())?;
        expected["format"] = FORMAT.into();
        expected["portalHistory"] = json!(sealed);
    }
    Ok(())
}

pub(super) fn apply(
    profile: &Profile,
    writer: &PrivateProfileWriter,
    old: &[u8],
    new: &[u8],
    receipt: &Value,
) -> Result<()> {
    if receipt["format"] == FORMAT {
        let (index, identity, generation, plan): Sealed =
            serde_json::from_value(receipt["portalHistory"].clone())?;
        let before = decode_with_profile(old, TEXT)?;
        let after = decode_with_profile(new, TEXT)?;
        let change = paths(&before, &after, index)?;
        let target = Directory::open_root(Path::new(change.new))?;
        if target.directory_identity()?.to_bytes() != identity
            || target.recorded_generation()? != Some(generation)
            || target.is_fuse()?
        {
            return Err(CHANGED.into());
        }
        check_profile(profile, &change.scope)?;
        writer.apply_source_rebind(&change.scope, change.old, change.new, &plan)?;
        // A large database can take time to relabel. Keep the receipt if
        // the name changed meanwhile, even when SQLite already committed.
        if !target.same_directory(&Directory::open_root(Path::new(change.new))?)? {
            return Err(CHANGED.into());
        }
    }
    Ok(())
}

pub(super) fn recorded(data: &Value) -> bool {
    data["format"] == FORMAT
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_a_document_grant_can_supply_the_previous_path() {
        let mount = Path::new("/run/user/5/doc");
        for bad in [
            "/run/user/5/docs/id/A",
            "/run/user/4/doc/id/A",
            "/run/user/5/doc/id",
            "/run/user/5/doc/by-app/org.test/id/A",
            "/run/user/5/doc/id/./A",
            "/run/user/5/doc/id/../A",
        ] {
            assert!(!grant_path(mount, Path::new(bad)));
        }
        assert!(grant_path(mount, Path::new("/run/user/5/doc/id/A/旅行")));
    }

    #[test]
    fn require_exact_host_bytes_including_the_final_component() {
        let selected = Path::new("/home/test/A");
        assert!(matches_path(b"/home/test/A", selected).unwrap());
        assert!(matches_path(b"/home/test/A\0", selected).unwrap());
        for other in [
            &b"/home/test/a"[..],
            b"/home/test/A\0\0",
            b"/tmp/A",
            b"/home/test/A2",
        ] {
            assert!(!matches_path(other, selected).unwrap());
        }
        assert!(!matches_path(b"/tmp/\xff", Path::new("/tmp/�")).unwrap());
        for alias in ["/home/test/A/", "/home/test/A/.", "/home//test/A"] {
            assert!(matches_path(b"/home/test/A", Path::new(alias)).is_err());
        }
    }

    #[test]
    fn only_rebind_one_unchanged_source_in_the_same_account() {
        let config = |path: &str, mode: &str, key: &str, other: &str| {
            let bytes = format!(
                "immich: {{serverApiUrl: 'https://test.invalid/api', apiKey: '{key}'}}\nwatch:\n  sources:\n    - {{path: '{path}', syncMode: {mode}, albumName: Pictures}}\n    - {{path: '{other}', syncMode: uploadAll}}\n"
            );
            decode_with_profile(bytes.as_bytes(), TEXT).unwrap()
        };
        let grant = "/run/user/5/doc/abc/Pics";
        let direct = "/home/a/Pics";
        assert!(
            paths(
                &config(grant, "uploadNew", "first", "/test"),
                &config(direct, "uploadNew", "first", "/test"),
                0
            )
            .is_err()
        );
        for mode in ["sync", "uploadAll"] {
            let old = config(grant, mode, "first", "/test");
            let new = config(direct, mode, "first", "/test");
            let change = paths(&old, &new, 0).unwrap();
            assert_eq!((change.old, change.new), (grant, direct));
            for collision in [grant, direct, "/another"] {
                assert!(paths(&old, &config(direct, mode, "first", collision), 0).is_err());
            }
            assert!(paths(&old, &config(direct, mode, "second", "/test"), 0).is_err());
            assert!(paths(&old, &config(direct, "uploadNew", "first", "/test"), 0).is_err());
            assert!(paths(&old, &new, 1).is_err());
            assert!(paths(&old, &new, 2).is_err());
        }
    }
}
