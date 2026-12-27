//! Resolve presentation text for Documents grants. The draft keeps the original path.
use crate::platform::Control;
use futures_lite::future;
use safe_fs::Directory;
use std::{
    borrow::Cow,
    collections::HashMap,
    ffi::OsStr,
    os::unix::ffi::OsStrExt,
    path::{Component, Path, PathBuf},
    sync::{Arc, OnceLock},
    time::Duration,
};
use zbus::Connection;

const DOCUMENTS: &str = "org.freedesktop.portal.Documents";
const OBJECT: &str = "/org/freedesktop/portal/documents";
const TIMEOUT: Duration = Duration::from_secs(3);

#[derive(Default)]
pub(crate) struct FolderLabels {
    started: bool,
    // Each distinct grant owns one result slot for the lifetime of this draft.
    // A hidden editor needs neither a queue of results nor a frame to drain it.
    labels: HashMap<String, Arc<OnceLock<String>>>,
}

impl FolderLabels {
    pub(crate) fn update<'a>(&mut self, paths: impl Iterator<Item = &'a str>, control: &Control) {
        if self.started {
            return;
        }
        self.started = true;
        let Some(runtime) = std::env::var_os("XDG_RUNTIME_DIR") else {
            return;
        };
        let mount = PathBuf::from(runtime).join("doc");
        self.register(paths, &mount);
        if self.labels.is_empty() {
            return;
        }
        let paths = self
            .labels
            .iter()
            .map(|(path, slot)| (path.clone(), Arc::downgrade(slot)))
            .collect::<Vec<_>>();
        let control = control.clone();
        std::thread::spawn(move || {
            future::block_on(async {
                let Some((bus, owner)) = deadline(documents(&mount)).await else {
                    return;
                };
                for (path, slot) in paths {
                    if slot.strong_count() == 0 {
                        break;
                    }
                    let text = deadline(resolve(&mount, Path::new(&path), &bus, &owner)).await;
                    let Some(slot) = slot.upgrade() else {
                        break;
                    };
                    if let Some(text) = text
                        && slot.set(text).is_ok()
                    {
                        control.notify();
                    }
                }
            });
        });
    }

    fn register<'a>(&mut self, paths: impl Iterator<Item = &'a str>, mount: &Path) {
        for path in paths.filter(|p| grant(Path::new(p), mount).is_some()) {
            self.labels.entry(path.to_owned()).or_default();
        }
    }

    /// A recognized grant stays read-only even when the portal cannot provide a label.
    pub(crate) fn display<'a>(&'a self, path: &'a str) -> Option<&'a str> {
        self.labels
            .get(path)
            .map(|label| label.get().map_or(path, String::as_str))
    }

    /// Format the overview from the current sources, keeping the worker's original diagnostic.
    pub(crate) fn sync_error<'m, 'p>(
        &self,
        message: &'m str,
        paths: impl Iterator<Item = &'p str>,
    ) -> Cow<'m, str> {
        let mut roots: Vec<_> = paths
            .filter_map(|path| {
                let display = self.labels.get(path)?.get()?.as_str();
                let access = path.trim_end_matches(['/', '\\']);
                (display != path && !access.is_empty())
                    .then(|| (access, display.trim_end_matches(['/', '\\'])))
            })
            .collect();
        if roots.is_empty() {
            return message.into();
        }
        roots.sort_by_key(|(access, _)| std::cmp::Reverse(access.len()));

        // Match complete access roots in the original message. A replacement can itself
        // resemble a grant and must never be treated as another match.
        let mut output = String::new();
        let mut copied = 0;
        for (start, _) in message.match_indices('/') {
            if start < copied
                || message[..start].chars().next_back().is_some_and(|c| {
                    !(c.is_whitespace() || matches!(c, '\'' | '"' | '(' | '=' | ':' | '['))
                })
            {
                continue;
            }
            let Some((display, rest)) = roots.iter().find_map(|&(access, display)| {
                let rest = message[start..].strip_prefix(access)?;
                (rest.is_empty() || rest.starts_with(['/', '\\', '\'', '"']))
                    .then_some((display, rest))
            }) else {
                continue;
            };
            output.push_str(&message[copied..start]);
            if display.is_empty() && !rest.starts_with(['/', '\\']) {
                output.push('/');
            } else {
                output.push_str(display);
            }
            copied = message.len() - rest.len();
        }
        if copied == 0 {
            return message.into();
        }
        output.push_str(&message[copied..]);
        output.into()
    }
}

async fn deadline<T>(work: impl Future<Output = Option<T>>) -> Option<T> {
    future::or(work, async {
        async_io::Timer::after(TIMEOUT).await;
        None
    })
    .await
}

async fn documents(mount: &Path) -> Option<(Connection, String)> {
    let bus = zbus::connection::Builder::session()
        .ok()?
        .method_timeout(TIMEOUT)
        .build()
        .await
        .ok()?;
    let reply = bus
        .call_method(
            Some(DOCUMENTS),
            OBJECT,
            Some(DOCUMENTS),
            "GetMountPoint",
            &(),
        )
        .await
        .ok()?;
    let actual: Vec<u8> = reply.body().deserialize().ok()?;
    if absolute_path(&actual)? != mount {
        return None;
    }
    let owner = reply.header().sender()?.as_str().to_owned();
    Some((bus, owner))
}

fn absolute_path(bytes: &[u8]) -> Option<&Path> {
    let bytes = bytes.strip_suffix(&[0]).unwrap_or(bytes);
    let path = Path::new(OsStr::from_bytes(bytes));
    (path.is_absolute() && !bytes.contains(&0)).then_some(path)
}

fn grant<'p>(path: &'p Path, mount: &Path) -> Option<(&'p str, &'p Path)> {
    if !mount.is_absolute()
        || path
            .as_os_str()
            .as_bytes()
            .split(|c| *c == b'/')
            .any(|part| matches!(part, b"." | b"..") || part.contains(&0))
    {
        return None;
    }
    let mut parts = path.strip_prefix(mount).ok()?.components();
    let Component::Normal(id) = parts.next()? else {
        return None;
    };
    (id != "by-app").then_some((id.to_str()?, parts.as_path()))
}

fn attribute(mount: &Path, relative: &Path) -> Option<String> {
    let mut held = Directory::open_root(mount).ok()?;
    for name in relative {
        held = held.open_directory(name).ok()?;
    }
    let mut bytes = [0; 4096];
    let count = held
        .read_user_attribute(c"user.document-portal.host-path", &mut bytes)
        .ok()?;
    Some(
        absolute_path(&bytes[..count])?
            .to_string_lossy()
            .into_owned(),
    )
}

fn mapped(suffix: &Path, host: &[u8]) -> Option<String> {
    let root = absolute_path(host)?;
    let mut names = suffix.iter();
    if let Some(basename) = names.next()
        && Some(basename) != root.file_name()
    {
        return None;
    }
    Some(if names.as_path().as_os_str().is_empty() {
        root.to_string_lossy().into_owned()
    } else {
        root.join(names.as_path()).to_string_lossy().into_owned()
    })
}

async fn resolve(mount: &Path, path: &Path, bus: &Connection, owner: &str) -> Option<String> {
    let (id, suffix) = grant(path, mount)?;
    let relative = path.strip_prefix(mount).ok()?.to_owned();
    let base = mount.to_owned();
    if let Some(text) = blocking::unblock(move || attribute(&base, &relative)).await {
        return Some(text);
    }
    let reply = bus
        .call_method(
            Some(owner),
            OBJECT,
            Some(DOCUMENTS),
            "GetHostPaths",
            &[id].as_slice(),
        )
        .await
        .ok()?;
    let rows: HashMap<String, Vec<u8>> = reply.body().deserialize().ok()?;
    mapped(suffix, rows.get(id)?)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn each_draft_owns_one_result_per_grant_even_without_another_frame() {
        let mount = Path::new("/private/doc");
        let grant = "/private/doc/id/Photos";
        let mut labels = FolderLabels::default();
        labels.register([grant, "/local/Photos", grant].into_iter(), mount);
        assert_eq!(labels.labels.len(), 1);
        assert_eq!(labels.display("/local/Photos"), None);
        let pending = Arc::downgrade(&labels.labels[grant]);
        let in_flight = pending.upgrade().unwrap();
        labels = FolderLabels::default();
        labels.register([grant].into_iter(), mount);
        in_flight.set("/old/Photos".into()).unwrap();
        drop(in_flight);
        assert!(pending.upgrade().is_none());
        assert_eq!(labels.display(grant), Some(grant));
        labels.labels[grant].set("/new/Photos".into()).unwrap();
        assert_eq!(labels.display(grant), Some("/new/Photos"));
    }

    #[test]
    fn sync_error_uses_complete_current_roots_and_never_rescans_host_text() {
        let parent = "/private/doc/id/Pictures";
        let nested = "/private/doc/id/Pictures/旅行";
        let labels = FolderLabels {
            labels: HashMap::from([
                (
                    parent.into(),
                    Arc::new(OnceLock::from("/mnt/Photos".to_owned())),
                ),
                (
                    nested.into(),
                    Arc::new(OnceLock::from("/private/doc/id/Pictures/Host".to_owned())),
                ),
            ]),
            ..Default::default()
        };
        let error = "Cannot read '/private/doc/id/Pictures/旅行/img.jpg' or \"/private/doc/id/Pictures/旅行Backup/img.jpg\"";
        assert_eq!(
            labels.sync_error(error, [parent, nested].into_iter()),
            "Cannot read '/private/doc/id/Pictures/Host/img.jpg' or \"/mnt/Photos/旅行Backup/img.jpg\""
        );
        for unchanged in [
            "/other/private/doc/id/Pictures/img.jpg",
            "'/private/doc/id/PicturesBackup/img.jpg'",
            "/private/doc/id/Pictures.jpg",
        ] {
            assert_eq!(
                labels.sync_error(unchanged, [parent].into_iter()),
                unchanged
            );
        }
    }

    #[test]
    fn same_sync_error_follows_resolution_and_source_removal() {
        let grant = "/private/doc/id/";
        let error = "path='/private/doc/id' or\u{00a0}/private/doc/id/photo.jpg";
        let mut labels = FolderLabels::default();
        labels.labels.insert(grant.into(), Arc::default());
        assert_eq!(labels.display(grant), Some(grant));
        assert_eq!(labels.sync_error(error, [grant].into_iter()), error);
        labels.labels[grant].set("/".into()).unwrap();
        assert_eq!(labels.display(grant), Some("/"));
        assert_eq!(
            labels.sync_error(error, [grant].into_iter()),
            "path='/' or\u{00a0}/photo.jpg"
        );
        assert_eq!(labels.sync_error(error, std::iter::empty()), error);
    }

    #[test]
    fn only_document_ids_in_the_configured_mount_are_candidates() {
        let mount = Path::new("/private/runtime/doc");
        let path = mount.join("abcd/Album/2026");
        assert_eq!(grant(&path, mount), Some(("abcd", Path::new("Album/2026"))));
        for path in [
            "/private/runtime/documents/abcd/Album",
            "/private/runtime/doc",
            "/private/runtime/doc/by-app/org.example.App/abcd/Album",
            "/private/runtime/doc/../private",
            "/private/runtime/doc/abcd/Album/./child",
            "/private/runtime/doc/abcd/Album/../other",
        ] {
            assert_eq!(grant(Path::new(path), mount), None);
        }
    }

    #[test]
    fn fallback_maps_absolute_host_bytes_and_only_the_matching_export_basename() {
        let host = b"/original/Photos %2F\0";
        assert_eq!(
            mapped(Path::new("Photos %2F/2026"), host).as_deref(),
            Some("/original/Photos %2F/2026")
        );
        assert_eq!(
            mapped(Path::new("Photos %2F"), host).as_deref(),
            Some("/original/Photos %2F")
        );
        assert_eq!(mapped(Path::new("Different/2026"), host), None);
        for invalid in [b"relative".as_slice(), b"/part\0other", b"/two\0\0"] {
            assert_eq!(absolute_path(invalid), None);
        }
    }
}
