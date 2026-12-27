//! A selected OS directory becomes an editable path. The worker admits the saved source separately.
use raw_window_handle::{HasWindowHandle, RawWindowHandle};
use std::sync::mpsc::{self, Receiver};

#[cfg(target_os = "linux")]
pub(crate) mod document_labels;

pub type Selection = Result<Option<String>, String>;

pub fn start(
    frame: &impl HasWindowHandle,
    repaint: impl FnOnce() + Send + 'static,
) -> Receiver<Selection> {
    let (send, receive) = mpsc::channel();
    let handle = frame.window_handle().ok().map(|h| h.as_raw());
    #[cfg(windows)]
    let parent = match handle {
        Some(RawWindowHandle::Win32(win)) => Some(win.hwnd.get()),
        _ => None,
    };
    #[cfg(target_os = "linux")]
    let parent = match handle {
        Some(RawWindowHandle::Xlib(x)) => format!("x11:{:x}", x.window),
        Some(RawWindowHandle::Xcb(x)) => format!("x11:{:x}", x.window),
        _ => String::new(),
    };
    std::thread::spawn(move || {
        let _ = send.send(platform::select(parent));
        repaint();
    });
    receive
}

#[cfg(target_os = "linux")]
mod platform {
    use super::Selection;
    use futures_lite::StreamExt;
    use std::collections::HashMap;
    use zbus::{
        Connection, MatchRule, MessageStream, fdo,
        message::Type,
        zvariant::{OwnedObjectPath, OwnedValue, Value},
    };

    pub(super) fn select(parent: String) -> Selection {
        futures_lite::future::block_on(choose(&parent)).map_err(|e| e.to_string())
    }

    async fn choose(parent: &str) -> Result<Option<String>, Box<dyn std::error::Error>> {
        const SERVICE: &str = "org.freedesktop.portal.Desktop";
        const OBJECT: &str = "/org/freedesktop/portal/desktop";
        let bus = Connection::session().await?;
        let service = fdo::DBusProxy::new(&bus)
            .await?
            .get_name_owner(SERVICE.try_into()?)
            .await?;
        let token = format!("ifw_{}", std::process::id());
        let sender = bus
            .unique_name()
            .ok_or("Missing session bus identity")?
            .as_str()
            .trim_start_matches(':')
            .replace('.', "_");
        let request = format!("{OBJECT}/request/{sender}/{token}");
        let rule = MatchRule::builder()
            .msg_type(Type::Signal)
            .sender(service.as_str())?
            .path(request.as_str())?
            .interface("org.freedesktop.portal.Request")?
            .member("Response")?
            .build();
        let mut replies = MessageStream::for_match_rule(rule, &bus, Some(1)).await?;
        let options = HashMap::from([
            ("directory", Value::from(true)),
            ("multiple", Value::from(false)),
            ("handle_token", Value::from(token.as_str())),
        ]);
        let reply = bus
            .call_method(
                Some(service.as_str()),
                OBJECT,
                Some("org.freedesktop.portal.FileChooser"),
                "OpenFile",
                &(parent, "Choose watched folder", options),
            )
            .await?;
        let path: OwnedObjectPath = reply.body().deserialize()?;
        if path.as_str() != request {
            return Err("Unexpected portal request handle".into());
        }
        let reply = replies
            .next()
            .await
            .ok_or("The folder chooser was disconnected")??;
        let (code, mut results): (u32, HashMap<String, OwnedValue>) = reply.body().deserialize()?;
        if code == 1 {
            return Ok(None);
        }
        if code != 0 {
            return Err("Folder selection failed".into());
        }
        let uris = Vec::<String>::try_from(
            results
                .remove("uris")
                .ok_or("Folder chooser returned no directory")?,
        )?;
        let [uri] = uris.as_slice() else {
            return Err("Select one directory".into());
        };
        let path = uri
            .strip_prefix("file://localhost/")
            .or_else(|| uri.strip_prefix("file:///"))
            .ok_or("Choose a local folder")?;
        let mut components = Vec::new();
        for encoded in path.split('/') {
            let part = percent_encoding::percent_decode_str(encoded).decode_utf8()?;
            if part.contains(['/', '\0']) || matches!(part.as_ref(), "." | "..") {
                return Err("Unexpected component in folder URI".into());
            }
            components.push(part);
        }
        Ok(Some(format!("/{}", components.join("/"))))
    }
}

#[cfg(windows)]
#[allow(unsafe_code)]
mod platform {
    use super::Selection;
    use windows::{
        Win32::{
            Foundation::{ERROR_CANCELLED, HWND},
            System::Com::{
                CLSCTX_INPROC_SERVER, COINIT_APARTMENTTHREADED, CoCreateInstance, CoInitializeEx,
                CoTaskMemFree, CoUninitialize,
            },
            UI::Shell::{
                FOS_FORCEFILESYSTEM, FOS_PATHMUSTEXIST, FOS_PICKFOLDERS, FileOpenDialog,
                IFileOpenDialog, SIGDN_FILESYSPATH,
            },
        },
        core::HRESULT,
    };

    pub(super) fn select(parent: Option<isize>) -> Selection {
        // This new thread owns its STA from initialization until all dialog interfaces are dropped.
        unsafe { CoInitializeEx(None, COINIT_APARTMENTTHREADED).ok() }
            .map_err(|e| e.to_string())?;
        let outcome = choose(parent);
        unsafe { CoUninitialize() };
        match outcome {
            Ok(path) => Ok(Some(path)),
            Err(e) if e.code() == HRESULT::from_win32(ERROR_CANCELLED.0) => Ok(None),
            Err(e) => Err(e.to_string()),
        }
    }

    fn choose(parent: Option<isize>) -> windows::core::Result<String> {
        // The COM interfaces remain on this STA. The OS owns the window handle and the dialog
        // returns a null-terminated COM task allocation that is released after the string copy.
        unsafe {
            let dialog: IFileOpenDialog =
                CoCreateInstance(&FileOpenDialog, None, CLSCTX_INPROC_SERVER)?;
            dialog.SetOptions(
                dialog.GetOptions()? | FOS_PICKFOLDERS | FOS_FORCEFILESYSTEM | FOS_PATHMUSTEXIST,
            )?;
            dialog.Show(parent.map(|value| HWND(value as *mut _)))?;
            let path = dialog.GetResult()?.GetDisplayName(SIGDN_FILESYSPATH)?;
            let result = path.to_string();
            CoTaskMemFree(Some(path.0.cast()));
            Ok(result?)
        }
    }
}
