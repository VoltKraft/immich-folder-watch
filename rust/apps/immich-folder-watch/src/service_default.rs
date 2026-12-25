//! Windows x64 user-wide admission for the default profile, including its first creation.
//! The marker is outside the profile so creating it never counts as opening that profile.
use safe_fs::{Directory, FileLock, windows_local_data_directory, windows_path_starts_with};
use std::{ffi::OsStr, fs, io, path::Path};

const PROFILE: &str = "immich-folder-watch-prototype";
const RESERVATIONS: &str = "immich-folder-watch-profile-reservations";
pub(crate) const DEFAULT_LOCK: &str = "default.lock";

pub(crate) fn directory(local: &Directory) -> io::Result<Directory> {
    local.ensure_private_directory(OsStr::new(RESERVATIONS))
}

fn covers(path: &Path, local: &Path) -> io::Result<bool> {
    if windows_path_starts_with(path, &local.join(PROFILE))? {
        return Ok(true);
    }
    // Resolve drive aliases and existing 8.3 names. A first-start destination
    // can still be absent, so append its missing components to the resolved parent.
    let path = std::path::absolute(path)?;
    let default = fs::canonicalize(local)?.join(PROFILE);
    for ancestor in path.ancestors() {
        match fs::canonicalize(ancestor) {
            Ok(base) => {
                let suffix = path.strip_prefix(ancestor).map_err(io::Error::other)?;
                return windows_path_starts_with(&base.join(suffix), &default);
            }
            Err(error) if error.kind() == io::ErrorKind::NotFound => (),
            Err(error) => return Err(error),
        }
    }
    Ok(false)
}

/// Reserve only the real service user's default area. Explicit private profiles
/// and redirected test defaults live independently of the service migration.
pub(crate) fn share(path: &Path) -> io::Result<Option<FileLock>> {
    let local = windows_local_data_directory()?;
    share_at(path, &local)
}

/// Bind the chosen profile to its reservation. If the first import committed
/// before acquisition, release the default and use the new selection instead.
pub(crate) fn select<T, E>(
    mut choose: impl FnMut() -> Result<T, E>,
    path: impl Fn(&T) -> &Path,
    mut reserve: impl FnMut(&Path) -> Result<Option<FileLock>, E>,
) -> Result<(T, Option<FileLock>), E> {
    let mut choice = choose()?;
    while let Some(held) = reserve(path(&choice))? {
        let current = choose()?;
        if path(&current) == path(&choice) {
            return Ok((current, Some(held)));
        }
        choice = current;
    }
    Ok((choice, None))
}

fn share_at(path: &Path, local: &Path) -> io::Result<Option<FileLock>> {
    if !covers(path, local)? {
        return Ok(None);
    }
    let local = Directory::open_machine_directory(local)?;
    directory(&local)?
        .try_lock_private_file_shared(OsStr::new(DEFAULT_LOCK))
        .map(Some)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_reserved_default_cannot_start_even_when_its_directory_is_missing() {
        let local =
            std::env::temp_dir().join(format!("ifw-default-admission-{}", std::process::id()));
        fs::create_dir(&local).unwrap();
        let default = local.join(PROFILE);
        {
            let parent = Directory::open_machine_directory(&local).unwrap();
            let reservations = directory(&parent).unwrap();
            let exclusive = reservations
                .try_lock_private_file(OsStr::new(DEFAULT_LOCK))
                .unwrap();
            assert!(!default.exists());
            assert!(
                matches!(share_at(&default, &local), Err(e) if e.kind() == io::ErrorKind::WouldBlock)
            );
            let other = local.join("Independent");
            assert!(share_at(&other, &local).unwrap().is_none());
            assert!(!other.exists());
            drop(exclusive);
            let mut observed = [default.clone(), other.clone()].into_iter();
            let (selected, held) = select(
                || Ok(observed.next().expect("two selections")),
                |p| p.as_path(),
                |path| share_at(path, &local),
            )
            .unwrap();
            assert_eq!(selected, other);
            assert!(held.is_none());
            let open_editor = share_at(&default, &local).unwrap().unwrap();
            assert!(!default.exists());
            fs::create_dir(&default).unwrap();
            let worker = share_at(&local.join(PROFILE.to_uppercase()), &local)
                .unwrap()
                .unwrap();
            assert_eq!(open_editor.identity(), worker.identity());
            drop(worker);
            assert!(
                matches!(reservations.try_lock_private_file(OsStr::new(DEFAULT_LOCK)), Err(e) if e.kind() == io::ErrorKind::WouldBlock)
            );
            drop(open_editor);
            assert!(
                reservations
                    .try_lock_private_file(OsStr::new(DEFAULT_LOCK))
                    .is_ok()
            );
        }
        fs::remove_dir_all(local).unwrap();
    }
}
