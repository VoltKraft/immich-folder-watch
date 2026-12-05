//! Bind installed Flatpak and desktop lifecycle observations to the product socket lease.
#[path = "../../../../rust/apps/immich-folder-watch/src/linux_legacy.rs"]
mod endpoint;
use std::fs;
use std::io;
use std::os::unix::fs::MetadataExt;
use std::path::PathBuf;
pub(super) const APP: &str = "io.github.voltkraft.immich-folder-watch";

pub(super) fn installed_runtime() -> io::Result<Option<Runtime>> {
    let declared = std::env::var_os("FLATPAK_ID");
    let metadata = match fs::read_to_string("/.flatpak-info") {
        Ok(metadata) => metadata,
        Err(error) if error.kind() == io::ErrorKind::NotFound && declared.is_none() => {
            return Ok(None);
        }
        Err(error) => return Err(error),
    };
    let app = application_name(&metadata)?;
    if declared
        .as_deref()
        .is_some_and(|name| name != std::ffi::OsStr::new(app))
    {
        return Err(io::Error::other(
            "Inconsistent installed application identity",
        ));
    }
    if app != APP {
        return Ok(None);
    }
    let uid = fs::metadata("/proc/self")?.uid();
    let runtime = PathBuf::from(format!("/run/user/{uid}"));
    if std::env::var_os("XDG_RUNTIME_DIR").as_deref() != Some(runtime.as_os_str()) {
        return Err(io::Error::other("Unexpected installed runtime directory"));
    }
    endpoint::LegacyRuntime::open(&runtime)
        .map(Runtime)
        .map(Some)
}

fn application_name(metadata: &str) -> io::Result<&str> {
    let mut application = false;
    let mut name = None;
    for line in metadata.lines().map(str::trim) {
        if line.starts_with('[') {
            application = line == "[Application]";
            continue;
        }
        let Some(value) = line.strip_prefix("name=").filter(|_| application) else {
            continue;
        };
        if value.is_empty() || name.replace(value).is_some() {
            return Err(io::Error::other("Invalid installed application name"));
        }
    }
    name.ok_or_else(|| io::Error::other("Missing installed application name"))
}

pub(super) struct Runtime(endpoint::LegacyRuntime);

impl Runtime {
    pub(super) fn claim(self) -> io::Result<Guard> {
        self.0.claim().map(|lease| Guard(Some(lease)))
    }
}

pub(super) struct Guard(Option<endpoint::LegacyEndpoint>);

impl Drop for Guard {
    fn drop(&mut self) {
        if let Some(lease) = self.0.take() {
            match lease.release() {
                Ok(count) => println!("LEGACY_SOCKET_ACCEPTED {count}"),
                Err(error) => eprintln!("Installed socket cleanup: {error}"),
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::Read;
    use std::os::unix::net::UnixStream;
    use std::sync::Arc;
    use std::time::Duration;
    const ENDPOINT: &str = "immich-folder-watch.sock";
    use std::os::unix::fs::DirBuilderExt;

    struct Private(PathBuf);

    impl Private {
        fn new(label: &str) -> io::Result<Self> {
            let path =
                std::env::temp_dir().join(format!("ifw-legacy-{}-{label}", std::process::id()));
            fs::DirBuilder::new().mode(0o700).create(&path)?;
            Ok(Self(path))
        }

        fn runtime(&self) -> io::Result<Runtime> {
            endpoint::LegacyRuntime::open(&self.0).map(Runtime)
        }
    }

    impl Drop for Private {
        fn drop(&mut self) {
            let _ = fs::remove_dir_all(&self.0);
        }
    }

    #[test]
    fn application_identity_uses_the_application_section() {
        assert_eq!(application_name("[Application]\nruntime=runtime/example\nname=org.example.Test\n[Instance]\nname=other").unwrap(), "org.example.Test");
        assert!(application_name("[Instance]\nname=other").is_err());
        assert!(application_name("[Application]\nname=one\nname=two").is_err());
    }

    #[test]
    fn private_bus_disconnect_preserves_the_shipping_endpoint_until_supervisor_shutdown()
    -> Result<(), Box<dyn std::error::Error>> {
        use crate::Control;
        use crate::linux::{Primary, menu, watcher::Watcher};
        use std::io::{BufRead, BufReader};
        use std::process::{Child, Command, Stdio};
        struct Bus(Child);
        impl Drop for Bus {
            fn drop(&mut self) {
                let _ = self.0.kill();
                let _ = self.0.wait();
            }
        }
        let dir = Private::new("bus-loss")?;
        let address = format!("unix:path={}", dir.0.join("private-bus").display());
        let config = dir.0.join("session.conf");
        fs::write(
            &config,
            format!(
                "<busconfig><type>session</type><listen>{address}</listen><policy context='default'><allow user='*'/><allow send_destination='*'/><allow receive_sender='*'/></policy></busconfig>"
            ),
        )?;
        let mut bus = Bus(Command::new("dbus-daemon")
            .arg("--nofork")
            .arg("--print-address=1")
            .arg(format!("--config-file={}", config.display()))
            .stdout(Stdio::piped())
            .spawn()?);
        let mut announced = String::new();
        BufReader::new(bus.0.stdout.take().unwrap()).read_line(&mut announced)?;
        assert!(announced.trim().starts_with(&format!("{address},guid=")));
        let connection = futures_lite::future::block_on(
            zbus::connection::Builder::address(announced.trim())?.build(),
        )?;
        let guard = dir.runtime()?.claim()?;
        let (sender, _commands) = std::sync::mpsc::sync_channel(1);
        let control = Control {
            sender,
            window: Default::default(),
            graphics_attention: Default::default(),
            appearance: Default::default(),
        };
        let watcher = futures_lite::future::block_on(Watcher::start(
            &connection,
            control,
            crate::linux::INSTALLED_NAME,
        ));
        let labels = Arc::new(std::sync::Mutex::new(menu::Labels::new(true)));
        let publisher = menu::Publisher::new(connection.clone(), labels);
        let primary = Primary {
            connection,
            installed_socket: Some(guard),
            publisher,
            startup_german: true,
            watcher,
        };
        // Retaining a language control across bus loss must allow the primary to drain.
        let language = primary.tray_language();
        language.set_german(false);
        bus.0.kill()?;
        bus.0.wait()?;
        futures_lite::future::block_on(primary.closed());
        let leaf = dir.0.join(ENDPOINT);
        let mut probe = UnixStream::connect(&leaf)?;
        probe.set_read_timeout(Some(Duration::from_secs(2)))?;
        assert_eq!(probe.read(&mut [0])?, 0);
        futures_lite::future::block_on(primary.graceful_shutdown());
        language.set_german(true);
        assert!(!leaf.try_exists()?);
        fs::remove_file(config)?;
        // The deliberately terminated daemon may leave its private bus socket.
        if dir.0.join("private-bus").try_exists()? {
            fs::remove_file(dir.0.join("private-bus"))?;
        }
        Ok(())
    }
}
