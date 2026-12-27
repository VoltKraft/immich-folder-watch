//! Verify the selected origin's signed app ref in a fresh metadata-only repository.
use super::{FLATPAK, REF, info};
use safe_fs::{Directory, FileIdentity};
use std::{
    ffi::{CString, OsStr, OsString},
    fs,
    io::{self, Read},
    os::unix::ffi::{OsStrExt, OsStringExt},
    path::{Path, PathBuf},
    process::Command,
};

fn ostree(repo: &Path) -> Command {
    let mut repo_arg = OsString::from("--repo=");
    repo_arg.push(repo);
    let mut cmd = Command::new("/usr/bin/ostree");
    cmd.arg(repo_arg).env("LC_ALL", "C");
    cmd
}

fn output(cmd: &mut Command) -> io::Result<Vec<u8>> {
    let out = cmd.output()?;
    if !out.status.success() {
        return Err(io::Error::other(format!(
            "Cannot verify the Flatpak origin: {}",
            String::from_utf8_lossy(&out.stderr).trim_end()
        )));
    }
    Ok(out.stdout)
}

#[derive(PartialEq, Eq)]
pub(super) struct Origin {
    name: String,
    url: String,
    key: Vec<u8>,
    collection: Option<String>,
    repo: PathBuf,
    installation: FileIdentity,
}

impl Origin {
    pub(super) fn selected() -> io::Result<Self> {
        let name = info("--show-origin")?
            .into_string()
            .map_err(|_| io::Error::other("Invalid origin name."))?;
        if !name.starts_with(|c: char| c.is_ascii_alphanumeric())
            || !name
                .bytes()
                .all(|b| b.is_ascii_alphanumeric() || b"._-".contains(&b))
        {
            return Err(io::Error::other("Unsupported Flatpak origin name."));
        }
        let location = PathBuf::from(info("--show-location")?);
        let deployment = location
            .parent()
            .filter(|p| p.ends_with(REF))
            .ok_or_else(|| io::Error::other("Unexpected Flatpak deployment location."))?;
        let repo = deployment
            .ancestors()
            .nth(4)
            .ok_or_else(|| io::Error::other("Missing Flatpak repository."))?
            .join("repo");
        let section = format!("remote \"{name}\"");
        for property in ["gpg-verify", "gpg-verify-summary"] {
            if output(ostree(&repo).args(["config", "get", &format!("{section}.{property}")]))?
                != b"true\n"
            {
                return Err(io::Error::other(
                    "The selected origin must verify the GPG signatures of commits and the repository summary.",
                ));
            }
        }
        let value = output(ostree(&repo).args(["remote", "show-url", &name]))?;
        let url = std::str::from_utf8(&value)
            .ok()
            .and_then(|s| s.strip_suffix('\n'))
            .filter(|s| {
                !s.bytes().any(|b| b.is_ascii_control())
                    && (s.starts_with("https://") || s.starts_with("file:///"))
            })
            .ok_or_else(|| io::Error::other("Expected an HTTPS or local Flatpak origin URL."))?
            .to_owned();
        // A disabled origin is absent from this list. Carry a configured collection into the
        // private pull so OSTree verifies the commit's collection and ref bindings as well.
        let remotes = output(
            Command::new(FLATPAK)
                .args(["remotes", "--user", "--columns=name:full,collection:full"])
                .env("LC_ALL", "C"),
        )?;
        let collection = std::str::from_utf8(&remotes)
            .ok()
            .and_then(|rows| {
                rows.lines()
                    .filter_map(|row| row.split_once('\t'))
                    .find(|(remote, _)| *remote == name)
                    .map(|(_, value)| value)
            })
            .ok_or_else(|| {
                io::Error::other("The installed origin is not enabled for this user.")
            })?;
        let collection =
            (!collection.is_empty() && collection != "-").then(|| collection.to_owned());
        let directory = Directory::open_root(&repo)?;
        let installation = directory.directory_identity()?;
        let mut file =
            directory.open_single_link_file(OsStr::new(&format!("{name}.trustedkeys.gpg")))?;
        let mut key = Vec::new();
        (&mut file)
            .take(4 * 1024 * 1024 + 1)
            .read_to_end(&mut key)?;
        if key.is_empty() || key.len() > 4 * 1024 * 1024 || !file.is_current_single_link()? {
            return Err(io::Error::other(
                "Unexpected public keyring for the installed origin.",
            ));
        }
        Ok(Self {
            name,
            url,
            key,
            collection,
            repo,
            installation,
        })
    }

    pub(super) fn installation(&self) -> FileIdentity {
        self.installation
    }

    pub(super) fn check_current(&self) -> io::Result<()> {
        if self != &Self::selected()? {
            return Err(io::Error::other(
                "The installed origin or its trust settings changed during the update.",
            ));
        }
        Ok(())
    }

    pub(super) fn profile_binding(&self) -> io::Result<String> {
        // Keep the repository URL and public keyring out of the donor profile.
        // Include all policy fields whose change would invalidate check_current.
        let fields = serde_json::to_vec(&(
            &self.name,
            &self.url,
            &self.collection,
            self.repo.as_os_str().as_bytes(),
            super::digest(self.key.as_slice())?,
        ))?;
        Ok(format!("origin:{}", super::digest(fields.as_slice())?))
    }

    pub(super) fn verify_ref(&self, expected: &str) -> io::Result<()> {
        if self.signed_ref()? != expected {
            return Err(io::Error::other(
                "The signed origin does not advertise the approved successor for this app ref.",
            ));
        }
        Ok(())
    }

    pub(super) fn signed_ref(&self) -> io::Result<String> {
        // An existing object or cached summary in the installation does not establish
        // which commit the configured origin currently signs for this app and branch.
        self.pull_signed_ref(REF)
    }

    pub(super) fn verify_historical(&self, commit: &str) -> io::Result<()> {
        if self.pull_signed_ref(&format!("{REF}@{commit}"))? != commit {
            return Err(io::Error::other(
                "The origin did not verify the installed predecessor.",
            ));
        }
        Ok(())
    }

    fn pull_signed_ref(&self, revision: &str) -> io::Result<String> {
        let tmp = Scratch::new()?;
        let repo = tmp.0.join("repo");
        let key = tmp.0.join("origin.gpg");
        fs::write(&key, &self.key)?;
        output(ostree(&repo).args(["init", "--mode=bare-user-only"]))?;
        let mut import = OsString::from("--gpg-import=");
        import.push(key);
        let mut add = ostree(&repo);
        add.args([
            "remote",
            "add",
            "--set=gpg-verify=true",
            "--set=gpg-verify-summary=true",
        ])
        .arg(import);
        if let Some(collection) = &self.collection {
            add.arg(format!("--collection-id={collection}"));
        }
        output(add.args(["selected", &self.url]))?;
        output(ostree(&repo).args([
            "pull",
            "--untrusted",
            "--commit-metadata-only",
            "--disable-static-deltas",
            "selected",
            revision,
        ]))?;
        let commit = output(ostree(&repo).args(["rev-parse", &format!("selected:{REF}")]))?;
        let commit = std::str::from_utf8(&commit)
            .ok()
            .and_then(|s| s.strip_suffix('\n'))
            .filter(|s| {
                s.len() == 64
                    && s.bytes()
                        .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
            })
            .ok_or_else(|| io::Error::other("The signed origin returned an invalid commit."))?;
        self.check_current()?;
        Ok(commit.to_owned())
    }
}

struct Scratch(PathBuf);
impl Scratch {
    fn new() -> io::Result<Self> {
        let path = std::env::temp_dir().join("ifw-origin-XXXXXX");
        let mut bytes = CString::new(path.as_os_str().as_bytes())?.into_bytes_with_nul();
        // SAFETY: mkdtemp fills the six trailing X bytes and creates the directory with mode 0700.
        if unsafe { libc::mkdtemp(bytes.as_mut_ptr().cast()) }.is_null() {
            return Err(io::Error::last_os_error());
        }
        bytes.pop();
        Ok(Self(PathBuf::from(OsString::from_vec(bytes))))
    }
}
impl Drop for Scratch {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}
