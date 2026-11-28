//! Resolve the saved editor and tray language against the original system UI language.
use crate::{codec, encoding};
#[cfg(target_os = "linux")]
use std::env;
use std::fs::{File, OpenOptions};
use std::io;
#[cfg(target_os = "linux")]
use std::os::unix::fs::OpenOptionsExt;
#[cfg(windows)]
use std::os::windows::fs::OpenOptionsExt;
use std::path::{Path, PathBuf};

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Language {
    English,
    German,
}

#[cfg(target_os = "linux")]
impl Language {
    fn system() -> Self {
        // The Unix .NET runtime treats a present, empty LC_ALL or LC_MESSAGES
        // as the invariant UI culture, even when a later variable is German.
        let locale = ["LC_ALL", "LC_MESSAGES", "LANG"]
            .into_iter()
            .find_map(env::var_os);
        let name = locale
            .as_deref()
            .and_then(|value| value.to_str())
            .unwrap_or("");
        let language = name.split(['_', '-', '.', '@']).next().unwrap_or("");
        if language.eq_ignore_ascii_case("de") || language.eq_ignore_ascii_case("deu") {
            Self::German
        } else {
            Self::English
        }
    }
}

/// A missing, blank or unrecognized preference follows the process's startup UI culture.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Preference {
    System,
    Explicit(Language),
}

impl Preference {
    /// Resolve a new selection against the original process UI language.
    pub fn resolve(self, system: Language) -> Language {
        match self {
            Self::System => system,
            Self::Explicit(language) => language,
        }
    }
}

/// The source remains available to distinguish missing configuration from a read or parser error.
#[derive(Debug, PartialEq, Eq)]
pub struct StartupLanguage {
    pub system: Language,
    pub language: Language,
    pub preference: Result<Option<Preference>, codec::Failure>,
}

/// Resolve the same XDG user configuration path as the Linux app without creating directories.
#[cfg(target_os = "linux")]
pub fn config_path() -> io::Result<PathBuf> {
    let configured =
        env::var_os("XDG_CONFIG_HOME").filter(|path| !path.to_string_lossy().trim().is_empty());
    let directory = match configured {
        Some(path) => PathBuf::from(path),
        None => env::home_dir()
            .ok_or_else(|| io::Error::new(io::ErrorKind::NotFound, "no user home"))?
            .join(".config"),
    };
    Ok(directory.join("immich-folder-watch/config.yaml"))
}

fn read_file(file: File) -> Result<Preference, codec::Failure> {
    if !file
        .metadata()
        .map_err(|e| codec::Failure::InputIo(e.kind()))?
        .is_file()
    {
        return Err(codec::Failure::InputIo(io::ErrorKind::InvalidInput));
    }
    let decoded = encoding::read(file, codec::MAX_FILE_BYTES, codec::MAX_TEXT_BYTES)?;
    let raw = codec::parse(&decoded.text, codec::options(), codec::MAX_TEXT_BYTES)?;
    let value = raw.startup_language().unwrap_or_default();
    let code = value.trim();
    Ok(if code.eq_ignore_ascii_case("en") {
        Preference::Explicit(Language::English)
    } else if code.eq_ignore_ascii_case("de") {
        Preference::Explicit(Language::German)
    } else {
        Preference::System
    })
}

fn open_settings(path: &Path) -> io::Result<Option<File>> {
    let mut options = OpenOptions::new();
    options.read(true);
    #[cfg(windows)]
    options.share_mode(1); // File.ReadAllText uses FileShare.Read.
    // A FIFO at the settings path must not hang the desktop startup. Only read the
    // held descriptor after checking that it names a regular file.
    #[cfg(target_os = "linux")]
    {
        const O_NONBLOCK: i32 = 0x800; // Linux x86_64 and aarch64.
        const O_NOCTTY: i32 = 0x100;
        options.custom_flags(O_NONBLOCK | O_NOCTTY);
    }
    match options.open(path) {
        Ok(file) => Ok(Some(file)),
        Err(error) if error.kind() == io::ErrorKind::NotFound => Ok(None),
        Err(error) => Err(error),
    }
}

/// Read the platform's configuration path with the full shipping-format reader.
/// Path, I/O and parse failures fall back to the supplied startup snapshot.
pub fn load_from(system: Language, path: io::Result<PathBuf>) -> StartupLanguage {
    load_opened(system, path.and_then(|path| open_settings(&path)))
}

/// Consume an already-opened configuration file, retaining the distinction between
/// an absent file, a failed lookup and a rejected document.
pub fn load_opened(system: Language, file: io::Result<Option<File>>) -> StartupLanguage {
    let preference = file
        .map_err(|error| codec::Failure::InputIo(error.kind()))
        .and_then(|file| file.map(read_file).transpose());
    let language = match &preference {
        Ok(Some(setting)) => setting.resolve(system),
        _ => system,
    };
    StartupLanguage {
        system,
        language,
        preference,
    }
}

/// Snapshot the Linux process's UI language and read its XDG configuration.
#[cfg(target_os = "linux")]
pub fn load() -> StartupLanguage {
    load_from(Language::system(), config_path())
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::fs;
    use std::time::{SystemTime, UNIX_EPOCH};

    #[test]
    fn supplied_system_and_path_use_the_complete_typed_document() {
        let nonce = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        let root =
            std::env::temp_dir().join(format!("ifw-language-{}-{nonce}", std::process::id()));
        fs::create_dir(&root).unwrap();
        let path = root.join("config.yaml");
        let read = |system| load_from(system, Ok(path.clone()));
        let missing = read(Language::German);
        fs::write(
            &path,
            "logging: {target: &code DE}\nlocalization: {language: *code}\n",
        )
        .unwrap();
        let german = read(Language::English);
        fs::write(&path, "localization: {language: ' En '}\n").unwrap();
        let english = read(Language::German);
        #[cfg(windows)]
        let locked = {
            let _writer = OpenOptions::new()
                .write(true)
                .share_mode(3)
                .open(&path)
                .unwrap();
            read(Language::German)
        };
        fs::write(
            &path,
            "localization: {language: de}\nretry: {maxAttempts: invalid}\n",
        )
        .unwrap();
        let rejected = read(Language::English);
        fs::remove_file(path).unwrap();
        fs::remove_dir(root).unwrap();

        assert_eq!(missing.preference, Ok(None));
        assert_eq!(missing.language, Language::German);
        assert_eq!(
            german.preference,
            Ok(Some(Preference::Explicit(Language::German)))
        );
        assert_eq!(german.language, Language::German);
        assert_eq!(english.language, Language::English);
        #[cfg(windows)]
        {
            assert!(matches!(locked.preference, Err(codec::Failure::InputIo(_))));
            assert_eq!(locked.language, Language::German);
        }
        assert!(rejected.preference.is_err());
        assert_eq!(rejected.language, Language::English);
    }
}
