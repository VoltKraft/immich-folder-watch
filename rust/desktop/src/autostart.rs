//! Per-user launch at sign-in. A portable update may retarget an existing registration.
use crate::controller::SelectedProfile;
#[cfg(target_os = "linux")]
pub(crate) mod portal;
mod relocation;
mod retired;
pub(crate) use relocation::relocate;
pub(crate) use retired::{RetiredEntry, inspect_retired, remove_retired};

#[derive(Debug, PartialEq, Eq)]
struct RegisteredTarget {
    executable: std::path::PathBuf,
    needs_command_repair: bool,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) enum Status {
    Known(bool),
    #[cfg(target_os = "linux")]
    Unconfirmed,
}

pub(crate) fn status(profile: &SelectedProfile) -> Result<Status, String> {
    #[cfg(target_os = "linux")]
    if portal::installed() {
        return portal::status(profile).map_err(|e| e.to_string());
    }
    platform::status(&profile.path, profile.import_token())
        .map(Status::Known)
        .map_err(|e| e.to_string())
}

pub(crate) fn set(
    profile: &SelectedProfile,
    enabled: bool,
    #[cfg(target_os = "linux")] monitor: &mut Option<portal::Monitor>,
) -> Result<Status, String> {
    #[cfg(target_os = "linux")]
    if portal::installed() {
        return portal::set(profile, enabled, monitor).map_err(|e| e.to_string());
    }
    platform::set(&profile.path, profile.import_token(), enabled)
        .map(Status::Known)
        .map_err(|e| e.to_string())
}

#[cfg(all(windows, target_arch = "x86_64"))]
pub(crate) fn enable_migrated_login(profile: &SelectedProfile) -> Result<(), String> {
    platform::enable_migrated_login(&profile.path, profile.import_token())
        .map_err(|e| e.to_string())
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
        portable::status(profile, token)
    }

    pub(super) fn set(profile: &Path, token: Option<&str>, enabled: bool) -> Result<bool> {
        portable::set(profile, token, enabled)
    }

    pub(super) fn submit(enabled: bool) -> Result<Option<bool>> {
        let exe = std::env::current_exe()?;
        let command = vec![
            exe.to_str().ok_or("Desktop executable path is not UTF-8")?,
            "--portal-login",
        ];
        futures_lite::future::block_on(futures_lite::future::race(
            request(enabled, command),
            async {
                async_io::Timer::after(std::time::Duration::from_secs(120)).await;
                Err("The Background permission request timed out".into())
            },
        ))
    }

    async fn request(enabled: bool, command: Vec<&str>) -> Result<Option<bool>> {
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
        if code == 1 {
            return Ok(None);
        }
        if code != 0 {
            return Err("The Background permission request failed".into());
        }
        Ok(Some(bool::try_from(options.remove("autostart").ok_or(
            "Background portal omitted the autostart decision",
        )?)?))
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
            Ok(quote(path_text(path)?))
        }

        fn path_text(path: &Path) -> Result<&str> {
            let value = path.to_str().ok_or("Startup paths must be valid UTF-8")?;
            if !path.is_absolute() || value.chars().any(char::is_control) {
                return Err(
                    "A startup path must be absolute and contain no control characters".into(),
                );
            }
            Ok(value)
        }

        fn quote(value: &str) -> String {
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
            quoted.replace('\\', "\\\\")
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
            if encoded_command::needed(exe, profile) {
                return Ok(entry(&encoded_command::command(exe, profile)?, token));
            }
            legacy_contents(exe, profile, token)
        }

        fn legacy_contents(exe: &Path, profile: &Path, token: Option<&str>) -> Result<String> {
            let program = if needs_directory_argument(exe) {
                let directory = exe.parent().ok_or("Missing startup executable directory")?;
                format!("{ENV_CD}{} ./{EDITOR}", argument(directory)?)
            } else {
                argument(exe)?
            };
            contents(&program, profile, token)
        }

        fn contents(program: &str, profile: &Path, token: Option<&str>) -> Result<String> {
            Ok(entry(
                &format!("{program} --background --profile {}", argument(profile)?),
                token,
            ))
        }

        fn entry(command: &str, token: Option<&str>) -> String {
            let binding = token
                .map(|token| format!(" --expect-profile {token}"))
                .unwrap_or_default();
            format!(
                "[Desktop Entry]\nType=Application\nName=Immich Folder Watch (Rust prototype)\nExec={command}{binding}\nTerminal=false\n"
            )
        }

        mod encoded_command {
            use super::{Path, PathBuf, Result, path_text, quote};
            use std::fmt::Write;

            // Both native launchers pass hex digits unchanged. Keep every filename
            // outside shell source, including names with quotes or substitutions.
            const DECODE_AND_EXEC: &str = r#"program=$(echo "$0" | /usr/bin/basenc --base16 -d) && profile=$(echo "$1" | /usr/bin/basenc --base16 -d) && shift && exec "$program" --background --profile "$profile" "$@""#;

            pub(super) fn needed(exe: &Path, profile: &Path) -> bool {
                [exe, profile].iter().any(|path| {
                    path.as_os_str()
                        .as_encoded_bytes()
                        .iter()
                        .any(|byte| matches!(byte, b'\\' | b'$' | b'`'))
                })
            }

            fn prefix() -> String {
                // systemd may pass an extra backslash before a dollar, whereas
                // GLib strips it. A quoted dollar by itself has the same value
                // in either case. eval receives ONLY the resulting fixed script.
                let script = format!("eval '{}'", DECODE_AND_EXEC.replace('$', r#"'"$"'"#));
                format!("/bin/sh -c {} ", quote(&script))
            }

            fn hex_path(path: &Path) -> Result<String> {
                let bytes = path_text(path)?.as_bytes();
                let mut encoded = String::with_capacity(bytes.len() * 2);
                for byte in bytes {
                    write!(&mut encoded, "{byte:02X}")?;
                }
                Ok(encoded)
            }

            pub(super) fn command(exe: &Path, profile: &Path) -> Result<String> {
                Ok(format!(
                    "{}{} {}",
                    prefix(),
                    hex_path(exe)?,
                    hex_path(profile)?
                ))
            }

            pub(super) fn target(exec: &str) -> Option<PathBuf> {
                let hex = exec.strip_prefix(&prefix())?.split_once(' ')?.0;
                if !hex.is_ascii() || !hex.len().is_multiple_of(2) {
                    return None;
                }
                let bytes = (0..hex.len())
                    .step_by(2)
                    .map(|i| u8::from_str_radix(&hex[i..i + 2], 16).ok())
                    .collect::<Option<Vec<_>>>()?;
                let path = PathBuf::from(String::from_utf8(bytes).ok()?);
                path_text(&path).ok()?;
                Some(path)
            }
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
            let target = if exec.starts_with("/bin/sh -c ") {
                encoded_command::target(exec)
            } else if let Some(directory) = exec.strip_prefix(ENV_CD) {
                quoted_path(directory).map(|p| p.join(EDITOR))
            } else {
                quoted_path(exec)
            };
            let Some(target) = target else {
                return Ok(None);
            };
            for binding in [token, None] {
                let entries = expected_entries(&target, profile, &[binding])?;
                if let Some(index) = entries.iter().position(|entry| entry == text) {
                    return Ok(Some(RegisteredTarget {
                        executable: target,
                        needs_command_repair: index != 0,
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
                if encoded_command::needed(exe, profile) {
                    entries.push(legacy_contents(exe, profile, binding)?);
                }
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
            fn encode_literal_login_paths_and_recognize_the_older_registrations() {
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
                        assert!(set(true).unwrap());
                        let canonical = fs::read_to_string(&login).unwrap();
                        assert!(canonical.starts_with("[Desktop Entry]"));
                        assert!(canonical.contains("\nExec=/bin/sh -c "));
                        assert!(!canonical.contains(part));
                        assert!(!set(false).unwrap());
                        for old in &entries {
                            fs::write(&login, old).unwrap();
                            assert!(matches(&login, &entries).unwrap());
                            let target = registered_target(old.as_bytes(), profile, Some(&token))
                                .unwrap()
                                .unwrap();
                            assert_eq!(&target.executable, exe);
                            assert_eq!(
                                target.needs_command_repair,
                                !old.contains("\nExec=/bin/sh -c ")
                            );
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

    #[cfg(target_arch = "x86_64")]
    pub(super) fn enable_migrated_login(profile: &Path, token: Option<&str>) -> Result<()> {
        if !set(profile, token, true)? {
            return Err("Could not enable login for the migrated profile.".into());
        }
        if let Some(token) = token {
            // Portable updates also accept earlier unbound commands. A completed
            // service import acknowledges only its exact executable and generation.
            let entry = super::retired::RetiredEntry::observe(shortcut(profile)?)?
                .ok_or("Missing startup shortcut.")?;
            let (target, desc, args, working) = link_fields(&entry.bytes)?;
            if desc != DESCRIPTION
                || args != arguments(profile, Some(token))?
                || target != std::env::current_exe()?
                || target.parent() != Some(working.as_path())
            {
                return Err("A different startup shortcut occupies the prototype name.".into());
            }
        }
        Ok(())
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
