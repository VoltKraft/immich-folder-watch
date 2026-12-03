//! Explorer notification icon and message pump, owned by one native thread.
use crate::platform::{Command, Control};
use std::{
    cell::Cell,
    collections::VecDeque,
    ffi::OsString,
    os::windows::{
        ffi::OsStringExt,
        io::{AsRawHandle, OwnedHandle},
    },
    path::PathBuf,
    sync::{
        Arc, Mutex,
        atomic::{AtomicBool, AtomicUsize, Ordering},
        mpsc::{SyncSender, TrySendError},
    },
    time::{Duration, Instant},
};
use windows::{
    Win32::{
        Foundation::{
            HANDLE, HINSTANCE, HWND, LPARAM, LRESULT, POINT, WAIT_FAILED, WAIT_OBJECT_0, WPARAM,
        },
        System::{
            LibraryLoader::GetModuleHandleW,
            Threading::{
                OpenProcess, PROCESS_NAME_WIN32, PROCESS_QUERY_LIMITED_INFORMATION,
                QueryFullProcessImageNameW,
            },
        },
        UI::{Shell::*, WindowsAndMessaging::*},
    },
    core::{Error, HSTRING, Owned, PCWSTR, PWSTR, Result, w},
};

const CLASS: PCWSTR = w!("ImmichFolderWatch.Prototype.Tray");
const CALLBACK: u32 = WM_APP + 23;
const ID: u32 = 23;
const BRAND: &[u8] = include_bytes!(
    "../../../../packaging/flatpak/icons/512x512/apps/io.github.voltkraft.immich-folder-watch.png"
);
thread_local! {
    static TASKBAR:Cell<u32>=const {Cell::new(0)};
    static RESTORE:Cell<bool>=const {Cell::new(false)};
    static OPEN:Cell<bool>=const {Cell::new(false)};
    static BALLOON_CLICK:Cell<bool>=const {Cell::new(false)};
    static MENU:Cell<bool>=const {Cell::new(false)};
}

unsafe extern "system" fn procedure(window: HWND, msg: u32, w: WPARAM, l: LPARAM) -> LRESULT {
    if msg != 0 && msg == TASKBAR.get() {
        RESTORE.set(true);
        return LRESULT(0);
    }
    if msg == CALLBACK && (l.0 as u32 >> 16) == ID {
        match l.0 as u32 & 0xffff {
            NIN_BALLOONUSERCLICK => BALLOON_CLICK.set(true),
            v if v == NIN_SELECT || v == NIN_SELECT + 1 || v == WM_LBUTTONDBLCLK => OPEN.set(true),
            WM_CONTEXTMENU => MENU.set(true),
            event @ (NIN_BALLOONSHOW | NIN_BALLOONHIDE | NIN_BALLOONTIMEOUT) => {
                if std::env::var_os("IFW_OBSERVE_NOTIFICATION").as_deref()
                    == Some(std::ffi::OsStr::new("1"))
                {
                    use std::io::Write;
                    let state = match event {
                        NIN_BALLOONSHOW => "shown",
                        NIN_BALLOONHIDE => "hidden",
                        _ => "timed out",
                    };
                    let _ = writeln!(std::io::stderr().lock(), "Explorer notification: {state}");
                }
            }
            _ => (),
        }
        return LRESULT(0);
    }
    // All remaining messages retain normal Win32 behavior, including WM_CANCELMODE.
    unsafe { DefWindowProcW(window, msg, w, l) }
}

pub(super) fn dismiss_menu(window: usize) {
    if window != 0 {
        // A stop event is already set. Release the modal popup on its own thread.
        let _ =
            unsafe { PostMessageW(Some(HWND(window as _)), WM_CANCELMODE, WPARAM(0), LPARAM(0)) };
    }
}

pub(super) fn wake(window: usize) {
    if window != 0 {
        let _ = unsafe { PostMessageW(Some(HWND(window as _)), WM_NULL, WPARAM(0), LPARAM(0)) };
    }
}

fn notify(window: HWND, body: &str, problem: bool) -> bool {
    let mut data = NOTIFYICONDATAW {
        cbSize: size_of::<NOTIFYICONDATAW>() as u32,
        hWnd: window,
        uID: ID,
        uFlags: NIF_INFO,
        dwInfoFlags: if problem { NIIF_WARNING } else { NIIF_INFO } | NIIF_RESPECT_QUIET_TIME,
        ..Default::default()
    };
    for (dest, unit) in data
        .szInfoTitle
        .iter_mut()
        .zip("Immich Folder Watch".encode_utf16())
    {
        *dest = unit;
    }
    for (dest, unit) in data.szInfo.iter_mut().zip(body.encode_utf16()) {
        *dest = unit;
    }
    // The existing Explorer item is identified by its owner's HWND and icon ID.
    let accepted = unsafe { Shell_NotifyIconW(NIM_MODIFY, &data) }.as_bool();
    if !accepted {
        eprintln!("Explorer did not accept a desktop notification.");
    }
    accepted
}

pub(super) fn grant_foreground(name: &str) {
    let Ok(exe) = std::env::current_exe().and_then(std::fs::canonicalize) else {
        return;
    };
    // Bind the foreground grant to this executable and a live process handle.
    // Windows may deny it, in which case Open still restores the editor normally.
    unsafe {
        let Ok(window) = FindWindowW(CLASS, &HSTRING::from(name)) else {
            return;
        };
        let mut pid = 0;
        GetWindowThreadProcessId(window, Some(&mut pid));
        let Ok(process) = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, false, pid) else {
            return;
        };
        let process = Owned::new(process);
        let mut path = vec![0u16; 32768];
        let mut len = path.len() as u32;
        if QueryFullProcessImageNameW(
            *process,
            PROCESS_NAME_WIN32,
            PWSTR(path.as_mut_ptr()),
            &mut len,
        )
        .is_err()
        {
            return;
        }
        let found = PathBuf::from(OsString::from_wide(&path[..len as usize]));
        if std::fs::canonicalize(found).ok().as_ref() == Some(&exe) {
            let _ = AllowSetForegroundWindow(pid);
        }
    }
}

struct Receiver {
    hwnd: HWND,
    instance: HINSTANCE,
}
impl Receiver {
    fn new(title: &str) -> Result<Self> {
        // This hidden top-level tool window receives TaskbarCreated broadcasts.
        unsafe {
            let instance = HINSTANCE(GetModuleHandleW(None)?.0);
            let taskbar = RegisterWindowMessageW(w!("TaskbarCreated"));
            if taskbar == 0 {
                return Err(Error::from_thread());
            }
            TASKBAR.set(taskbar);
            let class = WNDCLASSW {
                hInstance: instance,
                lpszClassName: CLASS,
                lpfnWndProc: Some(procedure),
                ..Default::default()
            };
            if RegisterClassW(&class) == 0 {
                return Err(Error::from_thread());
            }
            match CreateWindowExW(
                WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE,
                CLASS,
                &HSTRING::from(title),
                WS_POPUP,
                -20000,
                -20000,
                1,
                1,
                None,
                None,
                Some(instance),
                None,
            ) {
                Ok(hwnd) => Ok(Self { hwnd, instance }),
                Err(e) => {
                    let _ = UnregisterClassW(CLASS, Some(instance));
                    Err(e)
                }
            }
        }
    }
    fn base(&self) -> NOTIFYICONDATAW {
        NOTIFYICONDATAW {
            cbSize: size_of::<NOTIFYICONDATAW>() as u32,
            hWnd: self.hwnd,
            uID: ID,
            ..Default::default()
        }
    }
    fn remove(&self) {
        let _ = unsafe { Shell_NotifyIconW(NIM_DELETE, &self.base()) };
    }
    fn tooltip(&self, text: &str) -> NOTIFYICONDATAW {
        let mut data = self.base();
        data.uFlags = NIF_TIP | NIF_SHOWTIP;
        let mut offset = 0;
        for ch in "Immich Folder Watch\n".chars().chain(text.chars()) {
            let end = offset + ch.len_utf16();
            if end >= data.szTip.len() {
                break;
            }
            ch.encode_utf16(&mut data.szTip[offset..end]);
            offset = end;
        }
        data
    }
    fn register(&self, image: HICON, text: &str) -> bool {
        let mut data = self.tooltip(text);
        data.uFlags |= NIF_MESSAGE | NIF_ICON;
        data.uCallbackMessage = CALLBACK;
        data.hIcon = image;
        // Set version 4 after every successful NIM_ADD. Retire a partial registration.
        unsafe {
            if !Shell_NotifyIconW(NIM_ADD, &data).as_bool() {
                return false;
            }
            let mut version = self.base();
            version.Anonymous.uVersion = NOTIFYICON_VERSION_4;
            if Shell_NotifyIconW(NIM_SETVERSION, &version).as_bool() {
                true
            } else {
                self.remove();
                false
            }
        }
    }
    fn menu(&self, german: bool) -> Result<Option<Command>> {
        unsafe {
            let id = NOTIFYICONIDENTIFIER {
                cbSize: size_of::<NOTIFYICONIDENTIFIER>() as u32,
                hWnd: self.hwnd,
                uID: ID,
                ..Default::default()
            };
            let mut point = POINT::default();
            let cursor = GetCursorPos(&mut point);
            if let Ok(rect) = Shell_NotifyIconGetRect(&id) {
                if cursor.is_err()
                    || !(rect.left..rect.right).contains(&point.x)
                    || !(rect.top..rect.bottom).contains(&point.y)
                {
                    point.x = rect.left.midpoint(rect.right);
                    point.y = rect.top.midpoint(rect.bottom);
                }
            } else {
                cursor?;
            }
            let menu = Owned::new(CreatePopupMenu()?);
            let text = if german {
                ["GUI öffnen", "Neustart", "Beenden"]
            } else {
                ["Open GUI", "Restart", "Quit"]
            };
            for (index, label) in text.into_iter().enumerate() {
                if index > 0 {
                    AppendMenuW(*menu, MF_SEPARATOR, 0, PCWSTR::null())?;
                }
                AppendMenuW(*menu, MF_STRING, index + 1, &HSTRING::from(label))?;
            }
            let _ = SetForegroundWindow(self.hwnd);
            let flags =
                TPM_RETURNCMD | TPM_NONOTIFY | TPM_RIGHTBUTTON | TPM_RIGHTALIGN | TPM_BOTTOMALIGN;
            let selected = TrackPopupMenuEx(*menu, flags.0, point.x, point.y, self.hwnd, None);
            let _ = PostMessageW(Some(self.hwnd), WM_NULL, WPARAM(0), LPARAM(0));
            let cmd = match selected.0 {
                1 => Some(Command::Open),
                2 => Some(Command::RestartWorker),
                3 => Some(Command::Quit),
                _ => None,
            };
            if cmd != Some(Command::Open) {
                let _ = Shell_NotifyIconW(NIM_SETFOCUS, &self.base());
            }
            Ok(cmd)
        }
    }
}
impl Drop for Receiver {
    fn drop(&mut self) {
        self.remove();
        // Only the registering thread destroys the owned window and class.
        unsafe {
            let _ = DestroyWindow(self.hwnd);
            let _ = UnregisterClassW(CLASS, Some(self.instance));
        }
    }
}

struct Image(HICON, bool);
impl Image {
    fn new() -> Result<Self> {
        unsafe {
            match CreateIconFromResourceEx(BRAND, true, 0x30000, 32, 32, LR_DEFAULTCOLOR) {
                Ok(icon) => Ok(Self(icon, true)),
                Err(_) => Ok(Self(LoadIconW(None, IDI_APPLICATION)?, false)),
            }
        }
    }
}
impl Drop for Image {
    fn drop(&mut self) {
        if self.1 {
            unsafe {
                let _ = DestroyIcon(self.0);
            }
        }
    }
}

pub(super) struct Owner {
    pub(super) stop: Arc<OwnedHandle>,
    pub(super) open: OwnedHandle,
    pub(super) available: Arc<AtomicBool>,
    pub(super) window: Arc<AtomicUsize>,
    pub(super) german: Arc<AtomicBool>,
    pub(super) tooltip: Arc<Mutex<String>>,
    pub(super) notices: Arc<Mutex<crate::notifications::Outbox>>,
    pub(super) control: Control,
}
impl Owner {
    fn post_notices(&self, window: Option<HWND>) {
        // Explorer can take time to answer. Release the queue before invoking
        // it, and keep the caller's UI thread independent of its reply.
        let mut pending =
            std::mem::take(&mut *self.notices.lock().expect("pending desktop notices"));
        while let Some(post) = pending.pop() {
            let accepted = window.is_some_and(|window| {
                notify(
                    window,
                    post.notice.text(post.german),
                    post.notice != crate::notifications::Notice::Completed,
                )
            });
            self.control.finish_notification(post, accepted);
        }
    }

    pub(super) fn serve_without_tray(&self, ready: SyncSender<()>) {
        self.window.store(0, Ordering::Release);
        let was = self.available.swap(false, Ordering::AcqRel);
        self.post_notices(None);
        let _ = ready.try_send(());
        let waits = [
            HANDLE(self.stop.as_raw_handle()),
            HANDLE(self.open.as_raw_handle()),
        ];
        let mut pending = VecDeque::new();
        if was {
            pending.push_back(Command::TrayStatusChanged);
        }
        loop {
            while let Some(command) = pending.front().copied() {
                match self.control.send(command) {
                    Ok(()) => {
                        pending.pop_front();
                    }
                    Err(TrySendError::Disconnected(_)) => return,
                    Err(TrySendError::Full(_)) => break,
                }
            }
            let timeout = if pending.is_empty() { u32::MAX } else { 20 };
            // Without the Shell receiver the same primary still serves the Open event.
            let event = unsafe {
                windows::Win32::System::Threading::WaitForMultipleObjects(&waits, false, timeout)
            };
            if event == WAIT_OBJECT_0 || event == WAIT_FAILED {
                return;
            }
            if event.0 == WAIT_OBJECT_0.0 + 1 {
                enqueue(&mut pending, Command::Open);
            }
        }
    }
    pub(super) fn run(&self, title: &str, ready: SyncSender<()>) -> Result<()> {
        let image = Image::new()?;
        let receiver = Receiver::new(title)?;
        self.window
            .store(receiver.hwnd.0 as usize, Ordering::Release);
        let waits = [
            HANDLE(self.stop.as_raw_handle()),
            HANDLE(self.open.as_raw_handle()),
        ];
        let mut applied = self.tooltip.lock().expect("tray tooltip").clone();
        let mut registered = receiver.register(image.0, &applied);
        self.available.store(registered, Ordering::Release);
        let _ = ready.send(());
        let mut pending = VecDeque::new();
        let mut last_registration = Instant::now();
        loop {
            while let Some(command) = pending.front().copied() {
                match self.control.send(command) {
                    Ok(()) => {
                        pending.pop_front();
                    }
                    Err(TrySendError::Disconnected(_)) => return Ok(()),
                    Err(TrySendError::Full(_)) => break,
                }
            }
            let timeout = if !pending.is_empty() {
                20
            } else if registered {
                5_000
            } else {
                1_000
            };
            // Wait on the two live event handles AND the native receiver's queue.
            let event = unsafe {
                MsgWaitForMultipleObjectsEx(Some(&waits), timeout, QS_ALLINPUT, MWMO_INPUTAVAILABLE)
            };
            if event == WAIT_OBJECT_0 {
                break;
            }
            if event == WAIT_FAILED {
                return Err(Error::from_thread());
            }
            if event.0 == WAIT_OBJECT_0.0 + 1 {
                enqueue(&mut pending, Command::Open);
            }
            let mut msg = MSG::default();
            for _ in 0..64 {
                if !unsafe { PeekMessageW(&mut msg, None, 0, 0, PM_REMOVE) }.as_bool() {
                    break;
                }
                unsafe {
                    let _ = TranslateMessage(&msg);
                    DispatchMessageW(&msg);
                }
            }
            if OPEN.replace(false) {
                enqueue(&mut pending, Command::Open);
            }
            if BALLOON_CLICK.replace(false) {
                enqueue(&mut pending, Command::OpenBalloon);
            }
            if MENU.replace(false) {
                match receiver.menu(self.german.load(Ordering::Acquire)) {
                    Ok(Some(command)) => enqueue(&mut pending, command),
                    Ok(None) => (),
                    Err(error) => eprintln!("Windows tray menu failed: {error}"),
                }
            }
            self.post_notices(registered.then_some(receiver.hwnd));
            let was = registered;
            let updated = {
                let desired = self.tooltip.lock().expect("tray tooltip");
                let changed = applied != *desired;
                if changed {
                    applied.clone_from(&desired);
                }
                changed
            };
            if RESTORE.replace(false) {
                receiver.remove();
                registered = receiver.register(image.0, &applied);
                last_registration = Instant::now();
            } else if registered && updated {
                registered =
                    unsafe { Shell_NotifyIconW(NIM_MODIFY, &receiver.tooltip(&applied)) }.as_bool();
            } else if last_registration.elapsed()
                >= Duration::from_secs(if registered { 5 } else { 1 })
            {
                last_registration = Instant::now();
                if registered {
                    // NIM_MODIFY detects a vanished Explorer host even if it crashed
                    // before sending its replacement's TaskbarCreated notification.
                    registered =
                        unsafe { Shell_NotifyIconW(NIM_MODIFY, &receiver.base()) }.as_bool();
                } else {
                    receiver.remove();
                    registered = receiver.register(image.0, &applied);
                }
            }
            if was != registered {
                self.available.store(registered, Ordering::Release);
                enqueue(&mut pending, Command::TrayStatusChanged);
            }
        }
        Ok(())
    }
}
impl Drop for Owner {
    fn drop(&mut self) {
        self.window.store(0, Ordering::Release);
        self.post_notices(None);
        if self.available.swap(false, Ordering::AcqRel) {
            let _ = self.control.send(Command::TrayStatusChanged);
        }
    }
}
fn enqueue(pending: &mut VecDeque<Command>, command: Command) {
    if !pending.contains(&command) {
        pending.push_back(command);
    }
}
