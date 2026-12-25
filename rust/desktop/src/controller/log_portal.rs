//! Open the saved file-log directory from the Flatpak editor. A request
//! handle alone does not mean the portal handed the directory to a viewer.
use async_io::Timer;
use futures_lite::{StreamExt, future};
use safe_fs::{Directory, FileIdentity};
use std::{
    collections::HashMap,
    fs::File,
    io,
    path::Path,
    sync::mpsc::{Receiver, TryRecvError},
    time::{Duration, Instant},
};
use zbus::{
    Connection, MatchRule, MessageStream, fdo,
    message::Type,
    zvariant::{Fd, OwnedObjectPath, OwnedValue, Value},
};

const SERVICE: &str = "org.freedesktop.portal.Desktop";
const OBJECT: &str = "/org/freedesktop/portal/desktop";
const REQUEST: &str = "org.freedesktop.portal.Request";
type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;

pub(super) fn open(report: &mut serde_json::Value, stopped: &Receiver<()>) {
    if report["viewer"]["target"] != "file" {
        return;
    }
    let directory = report["viewer"]["directory"].as_str().unwrap_or_default();
    let launch = async {
        let path = directory.to_owned();
        let file = blocking::unblock(move || descriptor(Path::new(&path))).await?;
        request(Connection::session().await?, file).await
    };
    if future::block_on(confirmed(launch, stopped, Duration::from_secs(20))).is_err() {
        // Preserve the activity for the editor's existing localized fallback.
        report["viewer"] = serde_json::json!({"target":"activity", "launchFailed":true});
    }
}

fn descriptor(path: &Path) -> io::Result<File> {
    let held = Directory::open_root(path)?;
    // A trailing /. requires a directory, even if the entry was replaced
    // by a FIFO. Only forward an FD matching the still-held ordinary root.
    let file = File::open(path.join("."))?;
    if FileIdentity::from_directory(&file)? != held.directory_identity()? {
        return Err(io::Error::other("Log directory changed"));
    }
    Ok(file)
}

async fn confirmed(
    launch: impl Future<Output = Result<()>>,
    stopped: &Receiver<()>,
    timeout: Duration,
) -> Result<()> {
    let deadline = Instant::now() + timeout;
    // Keep cancellation responsive during bus activation and after OpenFile.
    future::or(
        async {
            while stopped.try_recv() == Err(TryRecvError::Empty) && Instant::now() < deadline {
                Timer::at(deadline.min(Instant::now() + Duration::from_millis(50))).await;
            }
            Err("Log viewer request stopped or timed out".into())
        },
        launch,
    )
    .await
}

async fn request(bus: Connection, directory: File) -> Result<()> {
    let daemon = fdo::DBusProxy::new(&bus).await?;
    if !daemon.name_has_owner(SERVICE.try_into()?).await? {
        daemon.start_service_by_name(SERVICE.try_into()?, 0).await?;
    }
    let owner = daemon.get_name_owner(SERVICE.try_into()?).await?;
    let sender = bus
        .unique_name()
        .ok_or("Missing session bus identity")?
        .as_str()
        .trim_start_matches(':')
        .replace('.', "_");
    let token = format!("ifw_logs_{}", std::process::id());
    let path = format!("{OBJECT}/request/{sender}/{token}");
    let rule = MatchRule::builder()
        .msg_type(Type::Signal)
        .sender(owner.as_str())?
        .path(path.as_str())?
        .interface(REQUEST)?
        .member("Response")?
        .build();
    // Subscribe before the call. A fast response can precede its method reply.
    let mut replies = MessageStream::for_match_rule(rule, &bus, Some(1)).await?;
    let options = HashMap::from([("handle_token", Value::from(token.as_str()))]);
    let reply = bus
        .call_method(
            Some(SERVICE),
            OBJECT,
            Some("org.freedesktop.portal.OpenURI"),
            "OpenFile",
            &("", Fd::from(&directory), options),
        )
        .await?;
    let returned: OwnedObjectPath = reply.body().deserialize()?;
    if reply.header().sender() != Some(&owner) || returned.as_str() != path {
        return Err("Unexpected log viewer request".into());
    }
    let response = replies.next().await.ok_or("Log viewer disconnected")??;
    let (status, _): (u32, HashMap<String, OwnedValue>) = response.body().deserialize()?;
    if status != 0 {
        return Err("Log viewer request refused".into());
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;
    use std::{
        io::{BufRead, BufReader},
        process::{Child, Command, Stdio},
        sync::mpsc,
    };
    use zbus::{connection::Builder, zvariant::ObjectPath};

    #[test]
    fn unavailable_file_viewer_retains_session_activity() {
        let (_stop, stopped) = mpsc::channel();
        let activity = json!({"target":"activity"});
        let mut report = json!({"viewer":activity,"activity":["saved transfer"]});
        open(&mut report, &stopped);
        assert_eq!(report["viewer"], activity);
        report["viewer"] = json!({"target":"file","directory":"relative"});
        open(&mut report, &stopped);
        assert_eq!(
            report["viewer"],
            json!({"target":"activity","launchFailed":true})
        );
        assert_eq!(report["activity"], json!(["saved transfer"]));
    }

    #[test]
    fn silent_portal_times_out_and_a_dismissed_query_never_launches() {
        let (stop, stopped) = mpsc::channel();
        let wait = confirmed(std::future::pending(), &stopped, Duration::from_millis(5));
        assert!(future::block_on(wait).is_err());
        stop.send(()).unwrap();
        let cancelled = confirmed(
            async { panic!("opened after dismissal") },
            &stopped,
            Duration::from_secs(20),
        );
        assert!(future::block_on(cancelled).is_err());
    }

    #[test]
    fn only_a_real_directory_is_forwarded_to_the_portal() {
        let dir = std::env::temp_dir().join(format!("ifw logs {}", std::process::id()));
        std::fs::create_dir(&dir).unwrap();
        let link = dir.join("alias");
        std::os::unix::fs::symlink(&dir, &link).unwrap();
        let original = descriptor(&dir).unwrap();
        assert_eq!(
            FileIdentity::from_directory(&original).unwrap(),
            Directory::open_root(&dir)
                .unwrap()
                .directory_identity()
                .unwrap()
        );
        assert!(descriptor(&link).is_err());
        std::fs::remove_file(link).unwrap();
        std::fs::remove_dir(dir).unwrap();
    }

    struct Bus(Child);

    impl Drop for Bus {
        fn drop(&mut self) {
            let _ = self.0.kill();
            let _ = self.0.wait();
        }
    }

    #[test]
    #[ignore = "requires dbus-daemon for a private session bus"]
    fn only_a_matching_successful_response_confirms_the_directory() {
        let mut daemon = Bus(Command::new("dbus-daemon")
            .args(["--session", "--nofork", "--print-address=1"])
            .stdout(Stdio::piped())
            .spawn()
            .unwrap());
        let mut address = String::new();
        BufReader::new(daemon.0.stdout.take().unwrap())
            .read_line(&mut address)
            .unwrap();
        let address = address.trim();
        let (_stop, stopped) = mpsc::channel();
        let directory = std::env::temp_dir().join(format!("ifw log trial {}", std::process::id()));
        std::fs::create_dir(&directory).unwrap();
        let check = async {
            let server = Builder::address(address)?.build().await?;
            // Claiming the bus name also delivers replies and signals. Only
            // method calls belong to the mock portal's request queue.
            let calls = MatchRule::builder().msg_type(Type::MethodCall).build();
            let mut messages = MessageStream::for_match_rule(calls, &server, None).await?;
            server.request_name(SERVICE).await?;
            for (status, correct_handle) in [(0_u32, true), (1, true), (2, true), (0, false)] {
                let client = Builder::address(address)?.build().await?;
                let folder = descriptor(&directory)?;
                let expected = FileIdentity::from_directory(&folder)?;
                let answer = async {
                    let call = messages.next().await.unwrap().unwrap();
                    let header = call.header();
                    assert_eq!(header.member().unwrap().as_str(), "OpenFile");
                    assert_eq!(
                        header.interface().unwrap().as_str(),
                        "org.freedesktop.portal.OpenURI"
                    );
                    let body = call.body();
                    let (_, fd, options): (String, Fd<'_>, HashMap<String, OwnedValue>) =
                        body.deserialize().unwrap();
                    let passed = File::from(std::os::fd::OwnedFd::try_from(fd).unwrap());
                    assert_eq!(FileIdentity::from_directory(&passed).unwrap(), expected);
                    let sender = header.sender().unwrap().as_str();
                    let token = <&str>::try_from(&options["handle_token"]).unwrap();
                    let id = sender.trim_start_matches(':').replace('.', "_");
                    let path = format!("{OBJECT}/request/{id}/{token}");
                    let response = async |path: &str, status: u32| {
                        let fields: HashMap<String, OwnedValue> = HashMap::new();
                        server
                            .emit_signal(Some(sender), path, REQUEST, "Response", &(status, fields))
                            .await
                            .unwrap();
                    };
                    response(format!("{path}_unrelated").as_str(), 0).await;
                    let reply = ObjectPath::try_from(if correct_handle {
                        path.as_str()
                    } else {
                        OBJECT
                    })
                    .unwrap();
                    if status == 0 {
                        response(path.as_str(), status).await;
                    }
                    server.reply(&header, &reply).await.unwrap();
                    if status != 0 {
                        response(path.as_str(), status).await;
                    }
                };
                let (result, ()) = future::zip(request(client, folder), answer).await;
                assert_eq!(result.is_ok(), status == 0 && correct_handle, "{result:?}");
            }
            Ok(())
        };
        let result = future::block_on(confirmed(check, &stopped, Duration::from_secs(10)));
        std::fs::remove_dir(directory).unwrap();
        result.unwrap();
    }
}
