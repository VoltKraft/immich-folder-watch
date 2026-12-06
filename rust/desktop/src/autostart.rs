//! Per-user launch at sign-in. A portable update may retarget an existing registration.
use crate::controller::SelectedProfile;
mod relocation;
mod retired;
pub(crate) use relocation::relocate;
pub(crate) use retired::{RetiredEntry, inspect_retired, remove_retired};

#[derive(Debug, PartialEq, Eq)]
struct RegisteredTarget {
    executable: std::path::PathBuf,
    needs_command_repair: bool,
}

pub(crate) fn status(profile: &SelectedProfile) -> Result<bool, String> {
    platform::status(&profile.path, profile.import_token()).map_err(|e| e.to_string())
}

pub(crate) fn set(profile: &SelectedProfile, enabled: bool) -> Result<bool, String> {
    platform::set(&profile.path, profile.import_token(), enabled).map_err(|e| e.to_string())
}

#[cfg(target_os = "linux")]
mod platform {
    use futures_lite::StreamExt;
    use std::{
        collections::HashMap,
        fs,
        io::{self, Write},
        path::Path,
        sync::atomic::{AtomicU64, Ordering},
    };
    use zbus::{
        Connection, MatchRule, MessageStream, fdo,
        message::Type,
        zvariant::{OwnedObjectPath, OwnedValue, Value},
    };

    type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;
    const RECEIPT: &[u8] = b"GNOME Background portal confirmed autostart v1\n";

    pub(super) fn config_home() -> Option<std::path::PathBuf> {
        use std::{env, path::PathBuf};
        env::var_os("XDG_CONFIG_HOME")
            .map(PathBuf::from)
            .filter(|p| p.is_absolute())
            .or_else(|| env::var_os("HOME").map(|p| PathBuf::from(p).join(".config")))
            .filter(|p| p.is_absolute())
    }

    pub(super) fn retired_path(_: &Path) -> Result<Option<std::path::PathBuf>> {
        if Path::new("/.flatpak-info").exists() {
            return Ok(None);
        }
        portable::entry_path().map(Some)
    }

    pub(super) fn matches_retired(bytes: &[u8], profile: &Path, token: &str) -> Result<bool> {
        let entries =
            portable::expected_entries(&std::env::current_exe()?, profile, &[Some(token)])?;
        Ok(entries.iter().any(|entry| entry.as_bytes() == bytes))
    }

    pub(super) fn registered_target(
        bytes: &[u8],
        profile: &Path,
        token: Option<&str>,
    ) -> Result<Option<super::RegisteredTarget>> {
        portable::registered_target(bytes, profile, token)
    }

    pub(super) fn check_login_paths(exe: &Path, profile: &Path) -> Result<()> {
        // systemd's generator and GLib unescape these arguments differently.
        // For example, a literal \x61 can select a different directory.
        if [exe, profile].iter().any(|path| {
            path.as_os_str()
                .as_encoded_bytes()
                .iter()
                .any(|byte| matches!(byte, b'\\' | b'$' | b'`'))
        }) {
            return Err("GNOME login startup cannot use a backslash, dollar sign or backtick in the application or profile path.".into());
        }
        Ok(())
    }

    pub(super) fn write_entry(
        path: &Path,
        exe: &Path,
        profile: &Path,
        token: Option<&str>,
    ) -> Result<()> {
        use std::os::unix::fs::OpenOptionsExt;
        let mut file = fs::OpenOptions::new()
            .create_new(true)
            .write(true)
            .mode(0o600)
            .open(path)?;
        file.write_all(portable::contents_for(exe, profile, token)?.as_bytes())?;
        file.sync_all()?;
        Ok(())
    }

    #[cfg(test)]
    pub(super) fn write_test_entry(entry: &Path, profile: &Path, token: Option<&str>, exe: &Path) {
        let contents = portable::contents_for(exe, profile, token).unwrap();
        fs::write(entry, contents).unwrap();
    }

    pub(super) fn status(profile: &Path, token: Option<&str>) -> Result<bool> {
        if !Path::new("/.flatpak-info").exists() {
            return portable::status(profile, token);
        }
        let path = profile.join("active/autostart-requested");
        match fs::symlink_metadata(&path) {
            Err(e) if e.kind() == io::ErrorKind::NotFound => Ok(false),
            Ok(m)
                if m.is_file() && m.len() == RECEIPT.len() as u64 && fs::read(path)? == RECEIPT =>
            {
                Ok(true)
            }
            Ok(_) => Err("Unrecognized autostart confirmation in the selected profile".into()),
            Err(e) => Err(e.into()),
        }
    }

    pub(super) fn set(profile: &Path, token: Option<&str>, enabled: bool) -> Result<bool> {
        if !Path::new("/.flatpak-info").exists() {
            return portable::set(profile, token, enabled);
        }
        let prior = status(profile, token)?;
        let exe = std::env::current_exe()?;
        let mut command = vec![
            exe.to_str().ok_or("Desktop executable path is not UTF-8")?,
            "--background",
            "--profile",
            profile.to_str().ok_or("Profile path is not UTF-8")?,
        ];
        if let Some(token) = token {
            command.extend(["--expect-profile", token]);
        }
        let accepted = futures_lite::future::block_on(futures_lite::future::race(
            request(enabled, command),
            async {
                async_io::Timer::after(std::time::Duration::from_secs(120)).await;
                Err("The Background permission request timed out".into())
            },
        ))?;
        if accepted != enabled {
            return Err(
                "The Background portal did not confirm the requested autostart setting".into(),
            );
        }
        let path = profile.join("active/autostart-requested");
        if enabled && !prior {
            use std::os::unix::fs::OpenOptionsExt;
            let mut file = fs::OpenOptions::new()
                .write(true)
                .create_new(true)
                .mode(0o600)
                .open(&path)?;
            file.write_all(RECEIPT)?;
            file.sync_all()?;
        } else if !enabled && prior {
            fs::remove_file(path)?;
        }
        status(profile, token)
    }

    async fn request(enabled: bool, command: Vec<&str>) -> Result<bool> {
        const SERVICE: &str = "org.freedesktop.portal.Desktop";
        const OBJECT: &str = "/org/freedesktop/portal/desktop";
        static NEXT: AtomicU64 = AtomicU64::new(1);
        let bus = Connection::session().await?;
        let daemon = fdo::DBusProxy::new(&bus).await?;
        daemon.start_service_by_name(SERVICE.try_into()?, 0).await?;
        let owner = daemon.get_name_owner(SERVICE.try_into()?).await?;
        let sender = bus
            .unique_name()
            .ok_or("missing session bus identity")?
            .as_str()
            .trim_start_matches(':')
            .replace('.', "_");
        let token = format!(
            "ifw_background_{}_{}",
            std::process::id(),
            NEXT.fetch_add(1, Ordering::Relaxed)
        );
        let request = format!("{OBJECT}/request/{sender}/{token}");
        let rule = MatchRule::builder()
            .msg_type(Type::Signal)
            .sender(owner.as_str())?
            .path(request.as_str())?
            .interface("org.freedesktop.portal.Request")?
            .member("Response")?
            .build();
        let mut replies = MessageStream::for_match_rule(rule, &bus, Some(1)).await?;
        let options = HashMap::from([
            ("handle_token", Value::from(token.as_str())),
            ("autostart", Value::from(enabled)),
            (
                "reason",
                Value::from("Watch folders and synchronize media with Immich"),
            ),
            ("commandline", Value::from(command)),
        ]);
        let message = bus
            .call_method(
                Some(owner.as_str()),
                OBJECT,
                Some("org.freedesktop.portal.Background"),
                "RequestBackground",
                &("", options),
            )
            .await?;
        let returned: OwnedObjectPath = message.body().deserialize()?;
        if returned.as_str() != request {
            return Err("Unexpected Background request handle".into());
        }
        let reply = replies
            .next()
            .await
            .ok_or("The Background portal disconnected")??;
        let (code, mut options): (u32, HashMap<String, OwnedValue>) = reply.body().deserialize()?;
        if code != 0 {
            return Err("The Background permission request was cancelled or denied".into());
        }
        Ok(bool::try_from(options.remove("autostart").ok_or(
            "Background portal omitted the autostart decision",
        )?)?)
    }

    // The unpacked application has no installed portal identity. GNOME reads
    // this per-user XDG entry at login. A sandboxed install uses the portal.
    mod portable {
        use super::{Path, Result, fs, io};
        use crate::autostart::RegisteredTarget;
        use std::{
            env,
            io::Write,
            os::unix::fs::OpenOptionsExt,
            path::PathBuf,
            sync::atomic::{AtomicU64, Ordering},
        };

        const EDITOR: &str = "immich-folder-watch";
        const ENV_CD: &str = "/usr/bin/env -C ";

        pub(super) fn entry_path() -> Result<PathBuf> {
            let config = super::config_home().ok_or("No per-user GNOME configuration directory")?;
            Ok(config.join("autostart/immich-folder-watch-prototype.desktop"))
        }

        fn argument(path: &Path) -> Result<String> {
            let value = path.to_str().ok_or("Startup paths must be valid UTF-8")?;
            if value.chars().any(char::is_control) {
                return Err("A startup path contains a control character".into());
            }
            let mut quoted = String::from("\"");
            for ch in value.chars() {
                if matches!(ch, '"' | '\\' | '$' | '`') {
                    quoted.push('\\');
                }
                if ch == '%' {
                    quoted.push('%');
                }
                quoted.push(ch);
            }
            quoted.push('"');
            // Exec quoting is decoded after the desktop-entry string escapes.
            Ok(quoted.replace('\\', "\\\\"))
        }

        // GLib and the systemd generator locate the first Exec word before
        // expanding %% and systemd restricts quoting in the executable name.
        // Pass a special package directory as data to a fixed executable.
        fn needs_directory_argument(exe: &Path) -> bool {
            exe.is_absolute()
                && exe.file_name() == Some(EDITOR.as_ref())
                && exe
                    .as_os_str()
                    .as_encoded_bytes()
                    .iter()
                    .any(|b| matches!(b, b'%' | b'=' | b'\'' | b'"' | b'\\' | b'$' | b'`'))
        }

        pub(super) fn contents_for(
            exe: &Path,
            profile: &Path,
            token: Option<&str>,
        ) -> Result<String> {
            let program = if needs_directory_argument(exe) {
                let directory = exe.parent().ok_or("Missing startup executable directory")?;
                format!("{ENV_CD}{} ./{EDITOR}", argument(directory)?)
            } else {
                argument(exe)?
            };
            contents(&program, profile, token)
        }

        fn contents(program: &str, profile: &Path, token: Option<&str>) -> Result<String> {
            let profile = argument(profile)?;
            let binding = token
                .map(|token| format!(" --expect-profile {token}"))
                .unwrap_or_default();
            Ok(format!(
                "[Desktop Entry]\nType=Application\nName=Immich Folder Watch (Rust prototype)\nExec={program} --background --profile {profile}{binding}\nTerminal=false\n"
            ))
        }

        fn quoted_path(argument: &str) -> Option<PathBuf> {
            let mut chars = argument.strip_prefix('"')?.chars();
            let mut value = String::new();
            loop {
                match chars.next() {
                    Some('"') => break,
                    Some('%') if chars.next() == Some('%') => value.push('%'),
                    Some('\\') if chars.next() == Some('\\') => match chars.next() {
                        Some(c @ ('"' | '$' | '`')) => value.push(c),
                        Some('\\') if chars.next() == Some('\\') => value.push('\\'),
                        _ => return None,
                    },
                    Some('%' | '\\') | None => return None,
                    Some(c) => value.push(c),
                }
            }
            let path = PathBuf::from(value);
            path.is_absolute().then_some(path)
        }

        /// Re-render the complete entry, including profile and binding. A
        /// historically direct command remains recognizable after an upgrade.
        pub(super) fn registered_target(
            bytes: &[u8],
            profile: &Path,
            token: Option<&str>,
        ) -> Result<Option<RegisteredTarget>> {
            let Ok(text) = std::str::from_utf8(bytes) else {
                return Ok(None);
            };
            let Some((_, exec)) = text.split_once("\nExec=") else {
                return Ok(None);
            };
            let directory = exec.strip_prefix(ENV_CD);
            let Some(path) = quoted_path(directory.unwrap_or(exec)) else {
                return Ok(None);
            };
            let target = if directory.is_some() {
                path.join(EDITOR)
            } else {
                path
            };
            let needs_command_repair = directory.is_none() && needs_directory_argument(&target);
            for binding in [token, None] {
                let expected = if needs_command_repair {
                    contents(&argument(&target)?, profile, binding)?
                } else {
                    contents_for(&target, profile, binding)?
                };
                if text == expected {
                    return Ok(Some(RegisteredTarget {
                        executable: target,
                        needs_command_repair,
                    }));
                }
            }
            Ok(None)
        }

        // The first representation is the one written on an explicit enable.
        pub(super) fn expected_entries(
            exe: &Path,
            profile: &Path,
            bindings: &[Option<&str>],
        ) -> Result<Vec<String>> {
            let mut entries = Vec::new();
            for &binding in bindings {
                entries.push(contents_for(exe, profile, binding)?);
                if needs_directory_argument(exe) {
                    entries.push(contents(&argument(exe)?, profile, binding)?);
                }
            }
            Ok(entries)
        }

        fn matches(path: &Path, entries: &[String]) -> Result<bool> {
            match fs::symlink_metadata(path) {
                Err(e) if e.kind() == io::ErrorKind::NotFound => Ok(false),
                Ok(m) => {
                    if m.is_file() && entries.iter().any(|entry| m.len() == entry.len() as u64) {
                        let bytes = fs::read(path)?;
                        if entries.iter().any(|entry| bytes == entry.as_bytes()) {
                            return Ok(true);
                        }
                    }
                    Err(
                        "The existing GNOME startup entry belongs to another executable or profile"
                            .into(),
                    )
                }
                Err(e) => Err(e.into()),
            }
        }

        pub(super) fn status(profile: &Path, token: Option<&str>) -> Result<bool> {
            matches(
                &entry_path()?,
                &expected_entries(&env::current_exe()?, profile, &[token, None])?,
            )
        }

        pub(super) fn set(profile: &Path, token: Option<&str>, enabled: bool) -> Result<bool> {
            set_entry(
                &entry_path()?,
                &env::current_exe()?,
                profile,
                token,
                enabled,
            )
        }

        fn set_entry(
            path: &Path,
            exe: &Path,
            profile: &Path,
            token: Option<&str>,
            enabled: bool,
        ) -> Result<bool> {
            let entries = expected_entries(exe, profile, &[token, None])?;
            let present = matches(path, &entries)?;
            if enabled {
                super::check_login_paths(exe, profile)?;
            }
            if present == enabled {
                return Ok(enabled);
            }
            let parent = path.parent().ok_or("Missing startup directory")?;
            if enabled {
                fs::create_dir_all(parent)?;
                static NEXT: AtomicU64 = AtomicU64::new(1);
                let staged = parent.join(format!(
                    ".ifw-{}-{}.tmp",
                    std::process::id(),
                    NEXT.fetch_add(1, Ordering::Relaxed)
                ));
                let mut file = fs::OpenOptions::new()
                    .create_new(true)
                    .write(true)
                    .mode(0o600)
                    .open(&staged)?;
                let publish = (|| -> io::Result<()> {
                    file.write_all(entries[0].as_bytes())?;
                    file.sync_all()?;
                    fs::hard_link(&staged, path)
                })();
                fs::remove_file(staged)?;
                publish?;
            } else {
                fs::remove_file(path)?;
            }
            fs::File::open(parent)?.sync_all()?;
            matches(path, &entries)
        }

        #[cfg(test)]
        mod tests {
            use super::*;

            #[test]
            fn retired_imports_require_the_exact_executable_and_binding_in_both_entry_formats() {
                let exe = Path::new("/Größe 50%=2/immich-folder-watch");
                let profile = Path::new("/custom profile");
                let token = "a".repeat(64);
                let other_token = "b".repeat(64);
                for program in [
                    argument(exe).unwrap(),
                    "/usr/bin/env -C \"/Größe 50%%=2\" ./immich-folder-watch".to_owned(),
                ] {
                    let bound = contents(&program, profile, Some(&token)).unwrap();
                    let unbound = contents(&program, profile, None).unwrap();
                    let retired = expected_entries(exe, profile, &[Some(&token)]).unwrap();
                    assert!(retired.contains(&bound));
                    assert!(!retired.contains(&unbound));
                    assert!(
                        !expected_entries(exe, profile, &[Some(&other_token)])
                            .unwrap()
                            .contains(&bound)
                    );
                    assert!(
                        !expected_entries(
                            Path::new("/another/immich-folder-watch"),
                            profile,
                            &[Some(&token)]
                        )
                        .unwrap()
                        .contains(&bound)
                    );
                    assert!(
                        expected_entries(exe, profile, &[Some(&token), None])
                            .unwrap()
                            .contains(&unbound)
                    );
                }
            }

            #[test]
            fn refuse_ambiguous_new_login_paths_and_allow_disabling_the_matching_older_entry() {
                let directory =
                    env::temp_dir().join(format!("ifw-login-paths-{}", std::process::id()));
                fs::create_dir(&directory).unwrap();
                let login = directory.join("startup.desktop");
                let token = "a".repeat(64);
                for part in ["photos\\x61", "photos$HOME", "photos`date`"] {
                    let ordinary = directory.join(EDITOR);
                    let unusual = directory.join(part).join(EDITOR);
                    let profile = directory.join("profile");
                    let unusual_profile = directory.join(part);
                    for (exe, profile) in [(&unusual, &profile), (&ordinary, &unusual_profile)] {
                        let set = |enabled| set_entry(&login, exe, profile, Some(&token), enabled);
                        let entries =
                            expected_entries(exe, profile, &[Some(&token), None]).unwrap();
                        assert!(
                            set(true)
                                .unwrap_err()
                                .to_string()
                                .contains("backslash, dollar sign or backtick")
                        );
                        assert!(!matches(&login, &entries).unwrap());
                        assert_eq!(fs::read_dir(&directory).unwrap().count(), 0);
                        for old in &entries {
                            fs::write(&login, old).unwrap();
                            assert!(matches(&login, &entries).unwrap());
                            assert!(set(true).is_err());
                            assert_eq!(fs::read_to_string(&login).unwrap(), *old);
                            assert!(!set(false).unwrap());
                            assert!(!login.exists());
                        }
                    }
                }
                fs::remove_dir(directory).unwrap();
            }

            #[test]
            fn ordinary_direct_commands_and_renamed_executables_keep_their_login_format() {
                let profile = Path::new("/profile with 50%");
                for exe in [
                    Path::new("/Bilder Juli/immich-folder-watch"),
                    Path::new("/50%/renamed"),
                ] {
                    assert_eq!(
                        contents_for(exe, profile, None).unwrap(),
                        contents(&argument(exe).unwrap(), profile, None).unwrap()
                    );
                }
            }
        }
    }
}

#[cfg(windows)]
#[allow(unsafe_code)]
mod platform {
    use std::{
        fs,
        os::windows::ffi::{OsStrExt, OsStringExt},
        path::{Path, PathBuf},
    };
    use windows::{
        Win32::{
            System::Com::*,
            UI::Shell::{
                FOLDERID_Startup, IShellLinkW, KF_FLAG_DEFAULT, SHGetKnownFolderPath, ShellLink,
            },
        },
        core::{HSTRING, Interface, PCWSTR},
    };

    type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;
    const DESCRIPTION: &str = "Immich Folder Watch Rust prototype autostart";

    struct Apartment(bool);
    impl Apartment {
        fn enter() -> Result<Self> {
            // SAFETY: COM initialization is paired on this same thread. A caller
            // already using another apartment model retains its original ownership.
            let hr = unsafe { CoInitializeEx(None, COINIT_APARTMENTTHREADED) };
            if hr.0 == 0x80010106u32 as i32 {
                return Ok(Self(false));
            } // RPC_E_CHANGED_MODE
            hr.ok()?;
            Ok(Self(true))
        }
    }
    impl Drop for Apartment {
        fn drop(&mut self) {
            if self.0 {
                unsafe { CoUninitialize() };
            }
        }
    }

    fn shortcut(profile: &Path) -> Result<PathBuf> {
        // The Startup known folder follows the user's configured location.
        let text = unsafe { SHGetKnownFolderPath(&FOLDERID_Startup, KF_FLAG_DEFAULT, None)? };
        let directory = unsafe { std::ffi::OsString::from_wide(text.as_wide()) };
        unsafe { CoTaskMemFree(Some(text.0.cast())) };
        // The suffix distinguishes profiles. Contents are verified independently before deletion.
        let suffix = profile
            .as_os_str()
            .encode_wide()
            .fold(0xcbf29ce484222325u64, |v, c| {
                (v ^ u64::from(c)).wrapping_mul(0x100000001b3)
            });
        Ok(PathBuf::from(directory)
            .join(format!("Immich Folder Watch Prototype {suffix:016x}.lnk")))
    }

    fn arguments(profile: &Path, token: Option<&str>) -> Result<String> {
        let path = profile
            .to_str()
            .ok_or("Profile path is not valid Unicode")?
            .trim_end_matches('\\');
        if path.contains('"') || path.is_empty() {
            return Err("Invalid autostart profile".into());
        }
        let binding = token
            .map(|token| format!(" --expect-profile {token}"))
            .unwrap_or_default();
        Ok(format!("--autostart --profile \"{path}\"{binding}"))
    }

    fn read_wide(buf: &[u16]) -> String {
        String::from_utf16_lossy(&buf[..buf.iter().position(|n| *n == 0).unwrap_or(buf.len())])
    }

    pub(super) fn retired_path(profile: &Path) -> Result<Option<PathBuf>> {
        let _apartment = Apartment::enter()?;
        shortcut(profile).map(Some)
    }

    fn link_fields(bytes: &[u8]) -> Result<(PathBuf, String, String, PathBuf)> {
        use windows::Win32::UI::Shell::{SHCreateMemStream, SLGP_RAWPATH};
        let _apartment = Apartment::enter()?;
        // Read the stored path without asking the shell to resolve or repair it.
        unsafe {
            let link: IShellLinkW = CoCreateInstance(&ShellLink, None, CLSCTX_INPROC_SERVER)?;
            let persist: IPersistStream = link.cast()?;
            let stream =
                SHCreateMemStream(Some(bytes)).ok_or("Could not read the startup shortcut")?;
            persist.Load(&stream)?;
            let mut description = vec![0u16; 1024];
            let mut args = vec![0u16; 32768];
            let mut program = vec![0u16; 32768];
            let mut working = vec![0u16; 32768];
            link.GetDescription(&mut description)?;
            link.GetArguments(&mut args)?;
            link.GetPath(&mut program, std::ptr::null_mut(), SLGP_RAWPATH.0 as u32)?;
            link.GetWorkingDirectory(&mut working)?;
            let path = |buf: &[u16]| -> Result<PathBuf> {
                let end = buf
                    .iter()
                    .position(|c| *c == 0)
                    .ok_or("Invalid startup path")?;
                Ok(std::ffi::OsString::from_wide(&buf[..end]).into())
            };
            Ok((
                path(&program)?,
                read_wide(&description),
                read_wide(&args),
                path(&working)?,
            ))
        }
    }

    pub(super) fn matches_retired(bytes: &[u8], profile: &Path, token: &str) -> Result<bool> {
        let (target, desc, args, _) = link_fields(bytes)?;
        Ok(desc == DESCRIPTION
            && args == arguments(profile, Some(token))?
            && target == std::env::current_exe()?)
    }

    pub(super) fn registered_target(
        bytes: &[u8],
        profile: &Path,
        token: Option<&str>,
    ) -> Result<Option<super::RegisteredTarget>> {
        let (target, desc, args, working) = link_fields(bytes)?;
        Ok((desc == DESCRIPTION
            && target.is_absolute()
            && target.parent() == Some(working.as_path())
            && (args == arguments(profile, token)? || args == arguments(profile, None)?))
        .then_some(super::RegisteredTarget {
            executable: target,
            needs_command_repair: false,
        }))
    }

    pub(super) fn write_entry(
        path: &Path,
        exe: &Path,
        profile: &Path,
        token: Option<&str>,
    ) -> Result<()> {
        let _apartment = Apartment::enter()?;
        write_shortcut(path, exe, &arguments(profile, token)?)?;
        Ok(fs::OpenOptions::new().write(true).open(path)?.sync_all()?)
    }

    fn write_shortcut(path: &Path, exe: &Path, args: &str) -> Result<()> {
        // SAFETY: all strings remain live through their synchronous COM calls.
        unsafe {
            let link: IShellLinkW = CoCreateInstance(&ShellLink, None, CLSCTX_INPROC_SERVER)?;
            link.SetPath(&HSTRING::from(exe.as_os_str()))?;
            link.SetArguments(&HSTRING::from(args))?;
            link.SetDescription(&HSTRING::from(DESCRIPTION))?;
            if let Some(parent) = exe.parent() {
                link.SetWorkingDirectory(&HSTRING::from(parent.as_os_str()))?;
            }
            let persist: IPersistFile = link.cast()?;
            let dest = HSTRING::from(path.as_os_str());
            persist.Save(PCWSTR(dest.as_ptr()), true)?;
        }
        Ok(())
    }

    #[cfg(test)]
    pub(super) fn write_test_entry(entry: &Path, profile: &Path, token: Option<&str>, exe: &Path) {
        let _apartment = Apartment::enter().unwrap();
        write_shortcut(entry, exe, &arguments(profile, token).unwrap()).unwrap();
    }

    fn owned(path: &Path, profile: &Path, token: Option<&str>) -> Result<bool> {
        let Some(entry) = super::retired::RetiredEntry::observe(path.to_owned())? else {
            return Ok(false);
        };
        let target = registered_target(&entry.bytes, profile, token)?;
        if target.map(|entry| entry.executable) != Some(std::env::current_exe()?) {
            return Err("A different startup shortcut occupies the prototype name".into());
        }
        Ok(true)
    }

    pub(super) fn status(profile: &Path, token: Option<&str>) -> Result<bool> {
        let _apartment = Apartment::enter()?;
        owned(&shortcut(profile)?, profile, token)
    }

    pub(super) fn set(profile: &Path, token: Option<&str>, enabled: bool) -> Result<bool> {
        let _apartment = Apartment::enter()?;
        let path = shortcut(profile)?;
        let present = owned(&path, profile, token)?;
        if enabled && !present {
            let exe = std::env::current_exe()?;
            // Construct the link outside its login name. An unsuccessful COM
            // save cannot reserve an empty or incomplete autostart entry.
            static NEXT: std::sync::atomic::AtomicU64 = std::sync::atomic::AtomicU64::new(1);
            let staged = path.with_extension(format!(
                "{}-{}.tmp",
                std::process::id(),
                NEXT.fetch_add(1, std::sync::atomic::Ordering::Relaxed)
            ));
            fs::File::create_new(&staged)?;
            let result = (|| -> Result<()> {
                write_shortcut(&staged, &exe, &arguments(profile, token)?)?;
                if !owned(&staged, profile, token)? {
                    return Err("The new startup shortcut could not be verified".into());
                }
                fs::hard_link(&staged, &path)?;
                Ok(())
            })();
            let cleanup = fs::remove_file(&staged);
            result?;
            cleanup?;
        } else if present && !enabled {
            fs::remove_file(&path)?;
        }
        owned(&path, profile, token)
    }
}
