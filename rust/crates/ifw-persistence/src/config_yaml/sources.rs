use super::RuntimeConfig;
use std::{fmt, path::Path};

/// A local watch-source diagnostic, in the order shown by the shipping validator.
#[derive(Debug, Eq, PartialEq)]
pub enum WatchSourceError<'a> {
    NoSources,
    MissingPath(usize),
    MissingDirectory { index: usize, path: &'a str },
    NoExtensions(usize),
}

impl fmt::Display for WatchSourceError<'_> {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::NoSources => f.write_str("watch.sources must contain at least one source."),
            Self::MissingPath(i) => write!(f, "watch.sources[{i}].path is required."),
            Self::MissingDirectory { index, path } => {
                write!(f, "watch.sources[{index}].path does not exist: {path}")
            }
            Self::NoExtensions(i) => write!(
                f,
                "watch.sources[{i}].extensions must contain at least one file extension."
            ),
        }
    }
}

impl RuntimeConfig {
    /// Check the normalized watch sources, including their inherited extensions.
    /// The caller supplies directory existence from the host or portal. This
    /// diagnostic check grants no authority to open files for synchronization.
    pub fn watch_source_errors(
        &self,
        mut directory_exists: impl FnMut(&Path) -> bool,
    ) -> Vec<WatchSourceError<'_>> {
        let sources = &self.settings.watch.sources;
        if sources.is_empty() {
            return vec![WatchSourceError::NoSources];
        }
        let mut errors = Vec::new();
        for (index, source) in sources.iter().enumerate() {
            if source.path.is_empty() {
                errors.push(WatchSourceError::MissingPath(index));
            } else if !directory_exists(Path::new(&source.path)) {
                errors.push(WatchSourceError::MissingDirectory {
                    index,
                    path: &source.path,
                });
            }
            if source.extensions().is_empty() {
                errors.push(WatchSourceError::NoExtensions(index));
            }
        }
        errors
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::config_yaml::{LegacyTextProfile, decode_with_profile};

    fn runtime(yaml: &[u8]) -> RuntimeConfig {
        decode_with_profile(yaml, LegacyTextProfile::IcuUnicode15_1)
            .unwrap()
            .into_editable()
            .unwrap()
            .runtime_settings(&std::env::temp_dir())
            .unwrap()
    }

    #[test]
    fn absent_and_null_sources_do_not_probe_the_filesystem() {
        for yaml in [b"watch: {}".as_slice(), b"watch: {sources: [null]}"] {
            assert_eq!(
                runtime(yaml).watch_source_errors(|_| panic!("no source to probe")),
                [WatchSourceError::NoSources]
            );
        }
    }

    #[test]
    fn each_source_reports_its_path_before_its_extensions() {
        let config = runtime(b"watch: {sources: [{path: '   '}, {path: missing}, {path: present, extensions: [JPG]}]}");
        let mut visited = Vec::new();
        let errors = config.watch_source_errors(|path| {
            visited.push(path.to_owned());
            path.ends_with("present")
        });
        let paths = &config.settings.watch.sources;
        assert_eq!(
            visited,
            [Path::new(&paths[1].path), Path::new(&paths[2].path)]
        );
        assert_eq!(
            errors,
            [
                WatchSourceError::MissingPath(0),
                WatchSourceError::NoExtensions(0),
                WatchSourceError::MissingDirectory {
                    index: 1,
                    path: &paths[1].path
                },
                WatchSourceError::NoExtensions(1),
            ]
        );
    }

    #[test]
    fn normalized_inherited_extensions_satisfy_the_source_requirement() {
        let config =
            runtime(b"watch: {extensions: [JPG], sources: [{path: existing, extensions: [' ']}]}");
        assert!(
            config
                .watch_source_errors(|path| path.ends_with("existing"))
                .is_empty()
        );
    }
}
