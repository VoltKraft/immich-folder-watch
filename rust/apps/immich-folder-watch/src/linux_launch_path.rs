//! Look up the current process's legacy launch path using the released XDG selection.
use super::linux_legacy::LegacyRuntime;
use std::{
    io,
    path::{Path, PathBuf},
};

fn location(read: impl Fn(&str) -> io::Result<Option<String>>) -> io::Result<PathBuf> {
    let value = |name| Ok::<_, io::Error>(read(name)?.filter(|p| !p.trim().is_empty()));
    if let Some(path) = value("XDG_RUNTIME_DIR")? {
        return Ok(PathBuf::from(path));
    }
    let config = if let Some(path) = value("XDG_CONFIG_HOME")? {
        PathBuf::from(path)
    } else {
        let home = value("HOME")?.ok_or_else(|| {
            io::Error::other("The shipping configuration root has not been established")
        })?;
        Path::new(&home).join(".config")
    };
    Ok(config.join("immich-folder-watch/runtime"))
}

fn setting(name: &str) -> io::Result<Option<String>> {
    match std::env::var(name) {
        Ok(value) => Ok(Some(value)),
        Err(std::env::VarError::NotPresent) => Ok(None),
        Err(std::env::VarError::NotUnicode(_)) => {
            Err(io::Error::other("A runtime path is not valid UTF-8"))
        }
    }
}

impl LegacyRuntime {
    /// Select the released XDG runtime path or the configuration-directory
    /// fallback. An absent directory or unknown home requires host resolution.
    pub fn for_current_process() -> io::Result<LegacyRuntime> {
        let path = location(setting)?;
        LegacyRuntime::open(&path)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn released_lookup_uses_xdg_runtime_and_falls_back_to_the_configuration_root() {
        fn selected(
            runtime: Option<&str>,
            config: Option<&str>,
            home: Option<&str>,
        ) -> io::Result<PathBuf> {
            location(|name| {
                Ok(match name {
                    "XDG_RUNTIME_DIR" => runtime,
                    "XDG_CONFIG_HOME" => config,
                    "HOME" => home,
                    _ => unreachable!(),
                }
                .map(str::to_owned))
            })
        }
        assert_eq!(
            selected(Some("/runtime"), Some("/config"), None).unwrap(),
            Path::new("/runtime")
        );
        assert_eq!(
            selected(Some("  "), Some("/config"), None).unwrap(),
            Path::new("/config/immich-folder-watch/runtime")
        );
        assert_eq!(
            selected(None, Some(""), Some("/home/private")).unwrap(),
            Path::new("/home/private/.config/immich-folder-watch/runtime")
        );
        assert!(selected(None, None, None).is_err());
    }
}
