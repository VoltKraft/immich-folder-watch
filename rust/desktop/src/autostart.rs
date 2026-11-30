//! Per-user launch at sign-in. The setting changes only in response to an explicit request.
use std::path::Path;
pub(crate) fn status(profile: &Path) -> Result<bool, String> {
    platform::status(profile).map_err(|e| e.to_string())
}

pub(crate) fn set(profile: &Path, enabled: bool) -> Result<bool, String> {
    platform::set(profile, enabled).map_err(|e| e.to_string())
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
    pub(super) fn status(profile: &Path) -> Result<bool> {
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

    pub(super) fn set(profile: &Path, enabled: bool) -> Result<bool> {
        let prior = status(profile)?;
        let exe = std::env::current_exe()?;
        let command = vec![
            exe.to_str().ok_or("Desktop executable path is not UTF-8")?,
            "--background",
            "--profile",
            profile.to_str().ok_or("Profile path is not UTF-8")?,
        ];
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
        status(profile)
    }

    async fn request(enabled: bool, command: Vec<&str>) -> Result<bool> {
        const SERVICE: &str = "org.freedesktop.portal.Desktop";
        const OBJECT: &str = "/org/freedesktop/portal/desktop";
        static NEXT: AtomicU64 = AtomicU64::new(1);
        let bus = Connection::session().await?;
        let owner = fdo::DBusProxy::new(&bus)
            .await?
            .get_name_owner(SERVICE.try_into()?)
            .await?;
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
}

#[cfg(windows)]
#[allow(unsafe_code)]
mod platform {
    use std::{
        fs, io,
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

    fn arguments(profile: &Path) -> Result<String> {
        let path = profile
            .to_str()
            .ok_or("Profile path is not valid Unicode")?
            .trim_end_matches('\\');
        if path.contains('"') || path.is_empty() {
            return Err("Invalid autostart profile".into());
        }
        Ok(format!("--autostart --profile \"{path}\""))
    }

    fn read_wide(buf: &[u16]) -> String {
        String::from_utf16_lossy(&buf[..buf.iter().position(|n| *n == 0).unwrap_or(buf.len())])
    }

    fn owned(path: &Path, profile: &Path) -> Result<bool> {
        match fs::symlink_metadata(path) {
            Err(e) if e.kind() == io::ErrorKind::NotFound => return Ok(false),
            Ok(m) if !m.is_file() || m.file_type().is_symlink() => {
                return Err("Startup entry is not a regular shortcut".into());
            }
            Err(e) => return Err(e.into()),
            _ => {}
        }
        // SAFETY: file and buffers remain live throughout the synchronous COM calls.
        unsafe {
            let link: IShellLinkW = CoCreateInstance(&ShellLink, None, CLSCTX_INPROC_SERVER)?;
            let persist: IPersistFile = link.cast()?;
            persist.Load(&HSTRING::from(path.as_os_str()), STGM_READ)?;
            let mut desc = vec![0u16; 1024];
            let mut args = vec![0u16; 32768];
            link.GetDescription(&mut desc)?;
            link.GetArguments(&mut args)?;
            if read_wide(&desc) != DESCRIPTION || read_wide(&args) != arguments(profile)? {
                return Err("A different startup shortcut occupies the prototype name".into());
            }
        }
        Ok(true)
    }

    pub(super) fn status(profile: &Path) -> Result<bool> {
        let _apartment = Apartment::enter()?;
        owned(&shortcut(profile)?, profile)
    }

    pub(super) fn set(profile: &Path, enabled: bool) -> Result<bool> {
        let _apartment = Apartment::enter()?;
        let path = shortcut(profile)?;
        let present = owned(&path, profile)?;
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
                unsafe {
                    let link: IShellLinkW =
                        CoCreateInstance(&ShellLink, None, CLSCTX_INPROC_SERVER)?;
                    link.SetPath(&HSTRING::from(exe.as_os_str()))?;
                    link.SetArguments(&HSTRING::from(arguments(profile)?))?;
                    link.SetDescription(&HSTRING::from(DESCRIPTION))?;
                    if let Some(parent) = exe.parent() {
                        link.SetWorkingDirectory(&HSTRING::from(parent.as_os_str()))?;
                    }
                    let persist: IPersistFile = link.cast()?;
                    let dest = HSTRING::from(staged.as_os_str());
                    persist.Save(PCWSTR(dest.as_ptr()), true)?;
                }
                if !owned(&staged, profile)? {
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
        owned(&path, profile)
    }
}
