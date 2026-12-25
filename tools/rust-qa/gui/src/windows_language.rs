//! Read the electing user's Windows UI language and shipping configuration before creating the UI.
use ifw_yaml_assessment::startup_language::{Language, load_from, load_opened};
use std::ffi::OsString;
use std::io;
use std::os::windows::ffi::OsStringExt;
use std::path::PathBuf;
use windows::Win32::Globalization::{
    GetLocaleInfoEx, GetUserPreferredUILanguages, LOCALE_NAME_SYSTEM_DEFAULT,
    LOCALE_SISO639LANGNAME, MUI_LANGUAGE_NAME,
};
use windows::Win32::System::Com::CoTaskMemFree;
use windows::Win32::UI::Shell::{
    FOLDERID_LocalAppData, FOLDERID_Profile, KF_FLAG_DEFAULT, SHGetKnownFolderPath,
};
use windows::core::{GUID, PCWSTR, PWSTR};

pub(super) const APP_DIR: &str = "Immich Folder Watch";
pub(super) const CONFIG: &str = "config.yaml";

fn iso_language(locale: PCWSTR) -> Option<Language> {
    let mut iso = [0u16; 16];
    // The locale is an OS-provided, terminated name or one of the two default pseudo-names.
    let count = unsafe { GetLocaleInfoEx(locale, LOCALE_SISO639LANGNAME, Some(&mut iso)) };
    let value = iso
        .get(..usize::try_from(count).ok()?)?
        .strip_suffix(&[0])?;
    let language = String::from_utf16(value).ok()?;
    Some(if language.eq_ignore_ascii_case("de") {
        Language::German
    } else {
        Language::English
    })
}

fn preferred_language() -> Option<Language> {
    let mut count = 0;
    let mut length = 0;
    // As in .NET, size the user's ordered MULTI_SZ and use its first UI language.
    unsafe { GetUserPreferredUILanguages(MUI_LANGUAGE_NAME, &mut count, None, &mut length) }
        .ok()?;
    if length == 0 {
        return None;
    }
    let mut names = vec![0u16; length as usize];
    unsafe {
        GetUserPreferredUILanguages(
            MUI_LANGUAGE_NAME,
            &mut count,
            Some(PWSTR(names.as_mut_ptr())),
            &mut length,
        )
    }
    .ok()?;
    let returned = names.get(..length as usize)?;
    if count == 0 || returned.iter().position(|&unit| unit == 0)? == 0 {
        return None;
    }
    iso_language(PCWSTR(returned.as_ptr()))
}

fn system_language() -> Language {
    preferred_language()
        .or_else(|| iso_language(PCWSTR::null()))
        .or_else(|| iso_language(LOCALE_NAME_SYSTEM_DEFAULT))
        .unwrap_or(Language::English)
}

fn known_folder(id: &GUID) -> io::Result<PathBuf> {
    // The Shell allocates the terminated UTF-16 string. Preserve the native path and release it once.
    let path = unsafe {
        let raw = SHGetKnownFolderPath(id, KF_FLAG_DEFAULT, None)?;
        let path = PathBuf::from(OsString::from_wide(raw.as_wide()));
        CoTaskMemFree(Some(raw.as_ptr().cast()));
        path
    };
    Ok(path)
}

fn special_folder(shell: io::Result<PathBuf>, environment: Option<OsString>) -> Option<PathBuf> {
    // Environment.GetFolderPath uses its matching process variable only if the Shell call failed.
    shell
        .ok()
        .or_else(|| environment.map(PathBuf::from))
        .filter(|path| !path.as_os_str().to_string_lossy().trim().is_empty())
}

fn settings_path(
    local: Option<PathBuf>,
    profile: impl FnOnce() -> Option<PathBuf>,
) -> io::Result<PathBuf> {
    let local = local.or_else(|| profile().map(|path| path.join("AppData").join("Local")));
    let root = local
        .filter(|path| path.is_absolute())
        .ok_or_else(|| io::Error::other("No absolute per-user configuration directory"))?;
    Ok(root.join(APP_DIR).join(CONFIG))
}

fn account_config() -> io::Result<PathBuf> {
    // The assessment can read the account's real known folder only on its disposable native host.
    crate::fixture_temp().ok_or_else(|| {
        io::Error::new(
            io::ErrorKind::PermissionDenied,
            "Expected a disposable Windows test host",
        )
    })?;
    let local = special_folder(
        known_folder(&FOLDERID_LocalAppData),
        std::env::var_os("LOCALAPPDATA"),
    );
    settings_path(local, || {
        special_folder(
            known_folder(&FOLDERID_Profile),
            std::env::var_os("USERPROFILE"),
        )
    })
}

/// Resolve one startup value for both the editor and the native Shell menu.
pub fn startup_german() -> bool {
    let system = system_language();
    let startup = match std::env::var_os("IFW_QA_LANGUAGE_PROFILE") {
        Some(root) => load_opened(
            system,
            crate::windows_language_profile::open(PathBuf::from(root)),
        ),
        None => load_from(system, account_config()),
    };
    startup.language == Language::German
}

#[cfg(test)]
mod tests {
    use super::*;
    use windows::core::w;

    #[test]
    fn regional_ui_cultures_use_their_iso_language() {
        assert_eq!(iso_language(w!("de-AT")), Some(Language::German));
        assert_eq!(iso_language(w!("de-CH")), Some(Language::German));
        assert_eq!(iso_language(w!("fr-CH")), Some(Language::English));
        assert_eq!(iso_language(w!("en-US")), Some(Language::English));
    }

    #[test]
    fn settings_follow_the_shell_then_its_environment_fallback() {
        let local = PathBuf::from(r"C:\Account\Local");
        let alternate = PathBuf::from(r"C:\Case\Local");
        let missing = || Err(io::ErrorKind::NotFound.into());
        assert_eq!(
            special_folder(Ok(local.clone()), Some(alternate.clone().into())),
            Some(local)
        );
        assert_eq!(
            special_folder(missing(), Some(alternate.clone().into())),
            Some(alternate)
        );
        let blank = special_folder(missing(), Some("  ".into()));
        assert_eq!(
            settings_path(blank, || Some(PathBuf::from(r"C:\Account"))).unwrap(),
            PathBuf::from(r"C:\Account\AppData\Local\Immich Folder Watch\config.yaml")
        );
        assert!(settings_path(Some(PathBuf::from("relative")), || None).is_err());
    }
}
