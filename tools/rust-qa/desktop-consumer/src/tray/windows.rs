use super::{Dispatch, Event};
use desktop_tray::windows::NotificationIcon;
use std::{
    cell::{Cell, RefCell},
    ffi::OsString,
    os::windows::ffi::OsStringExt,
    rc::Rc,
    sync::mpsc,
    thread::{self, JoinHandle},
    time::Duration,
};
use windows::{
    Win32::{
        Foundation::{HINSTANCE, HWND, LPARAM, LRESULT, WPARAM},
        System::{
            LibraryLoader::GetModuleHandleW,
            Threading::{
                OpenProcess, PROCESS_NAME_WIN32, PROCESS_QUERY_LIMITED_INFORMATION,
                QueryFullProcessImageNameW,
            },
        },
        UI::{Shell::*, WindowsAndMessaging::*},
    },
    core::{Error, HSTRING, Owned, PWSTR, Result, w},
};

const CLASS: windows::core::PCWSTR = w!("JobNotebook.Tray");
const ID: u16 = 1;
const CALLBACK: u32 = WM_APP + 1;
const ACTIVATE: u32 = WM_APP + 2;
const STOP: u32 = WM_APP + 3;
const TIP: &str = "Job Notebook";

fn title(key: &str) -> HSTRING {
    HSTRING::from(format!("JobNotebook.p{key}"))
}

pub(super) fn activate_existing(key: &str, background: bool) -> std::result::Result<bool, String> {
    unsafe {
        let Ok(hwnd) = FindWindowW(CLASS, &title(key)) else {
            return Ok(false);
        };
        let mut pid = 0;
        GetWindowThreadProcessId(hwnd, Some(&mut pid));
        let process = Owned::new(
            OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, false, pid)
                .map_err(|e| e.to_string())?,
        );
        let mut path = vec![0u16; 32768];
        let mut len = path.len() as u32;
        QueryFullProcessImageNameW(
            *process,
            PROCESS_NAME_WIN32,
            PWSTR(path.as_mut_ptr()),
            &mut len,
        )
        .map_err(|e| e.to_string())?;
        let owner = std::fs::canonicalize(OsString::from_wide(&path[..len as usize]))
            .map_err(|e| e.to_string())?;
        let current = std::env::current_exe()
            .and_then(std::fs::canonicalize)
            .map_err(|e| e.to_string())?;
        if owner != current {
            return Err("Activation receiver belongs to a different executable".into());
        }
        if !background {
            let _ = AllowSetForegroundWindow(pid);
        }
        let mut ack = 0;
        let result = SendMessageTimeoutW(
            hwnd,
            ACTIVATE,
            WPARAM(background as usize),
            LPARAM(0),
            SMTO_ABORTIFHUNG | SMTO_BLOCK,
            3000,
            Some(&mut ack),
        );
        if result.0 == 0 || ack != 1 {
            return Err("Existing notebook did not acknowledge activation".into());
        }
        Ok(true)
    }
}

struct Context {
    dispatch: Dispatch,
    taskbar_created: u32,
    icon: NotificationIcon,
    image: HICON,
    registered: Cell<bool>,
}
thread_local! {
    static CONTEXT: RefCell<Option<Rc<Context>>> = const { RefCell::new(None) };
}

impl Context {
    fn register(&self) -> bool {
        self.icon.register(self.image, TIP.chars())
    }
    fn availability(&self, next: bool) {
        if self.registered.replace(next) != next {
            (self.dispatch)(Event::Available(next));
        }
    }
}

unsafe extern "system" fn procedure(hwnd: HWND, message: u32, w: WPARAM, l: LPARAM) -> LRESULT {
    // Release the TLS borrow before entering Explorer's reentrant popup loop.
    if let Some(ctx) = CONTEXT.with(|slot| slot.borrow().clone()) {
        match message {
            ACTIVATE => {
                if w.0 == 0 {
                    (ctx.dispatch)(Event::Open);
                }
                return LRESULT(1);
            }
            STOP => unsafe { PostQuitMessage(0) },
            m if m == ctx.taskbar_created => {
                ctx.icon.remove();
                ctx.availability(ctx.register());
            }
            WM_TIMER => {
                if ctx.registered.get() {
                    let present =
                        unsafe { Shell_NotifyIconW(NIM_MODIFY, &ctx.icon.base()) }.as_bool();
                    ctx.availability(present);
                } else {
                    ctx.icon.remove();
                    ctx.availability(ctx.register());
                }
            }
            CALLBACK if ((l.0 as u32) >> 16) == u32::from(ID) => match (l.0 as u32) & 0xffff {
                v if v == NIN_SELECT || v == NIN_SELECT + 1 || v == WM_LBUTTONDBLCLK => {
                    (ctx.dispatch)(Event::Open)
                }
                WM_CONTEXTMENU => match ctx.icon.menu(&["Open", "Quit"], 1) {
                    Ok(1) => (ctx.dispatch)(Event::Open),
                    Ok(2) => (ctx.dispatch)(Event::Quit),
                    Ok(_) => (),
                    Err(error) => eprintln!("Notebook tray menu failed: {error}"),
                },
                _ => (),
            },
            _ => return unsafe { DefWindowProcW(hwnd, message, w, l) },
        }
        return LRESULT(0);
    }
    unsafe { DefWindowProcW(hwnd, message, w, l) }
}

struct Receiver {
    hwnd: HWND,
    instance: HINSTANCE,
}
impl Receiver {
    fn new(key: &str) -> Result<Self> {
        unsafe {
            let instance = HINSTANCE(GetModuleHandleW(None)?.0);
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
                &title(key),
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
                Err(error) => {
                    let _ = UnregisterClassW(CLASS, Some(instance));
                    Err(error)
                }
            }
        }
    }

    fn listen(&self, dispatch: Dispatch, ready: &mpsc::SyncSender<usize>) -> Result<()> {
        unsafe {
            let image = LoadIconW(None, IDI_APPLICATION)?;
            let taskbar_created = RegisterWindowMessageW(w!("TaskbarCreated"));
            if taskbar_created == 0 || SetTimer(Some(self.hwnd), 1, 3000, None) == 0 {
                return Err(Error::from_thread());
            }
            let ctx = Rc::new(Context {
                dispatch,
                image,
                taskbar_created,
                icon: NotificationIcon::new(self.hwnd, ID, CALLBACK),
                registered: Cell::new(false),
            });
            let initial = ctx.register();
            ctx.registered.set(initial);
            (ctx.dispatch)(Event::Available(initial));
            CONTEXT.with(|slot| slot.replace(Some(ctx)));
            if ready.send(self.hwnd.0 as usize).is_err() {
                return Ok(());
            }
            loop {
                let mut msg = MSG::default();
                match GetMessageW(&mut msg, None, 0, 0).0 {
                    0 => return Ok(()),
                    -1 => return Err(Error::from_thread()),
                    _ => {
                        let _ = TranslateMessage(&msg);
                        DispatchMessageW(&msg);
                    }
                }
            }
        }
    }
}
impl Drop for Receiver {
    fn drop(&mut self) {
        if let Some(ctx) = CONTEXT.with(|slot| slot.take()) {
            ctx.icon.remove();
        }
        unsafe {
            let _ = KillTimer(Some(self.hwnd), 1);
            let _ = DestroyWindow(self.hwnd);
            let _ = UnregisterClassW(CLASS, Some(self.instance));
        }
    }
}

pub struct Tray {
    hwnd: usize,
    thread: Option<JoinHandle<Result<()>>>,
}
pub(super) fn start(key: &str, dispatch: Dispatch) -> std::result::Result<Tray, String> {
    let (ready, receive) = mpsc::sync_channel(1);
    let key = key.to_owned();
    let thread = thread::Builder::new()
        .name("job-notebook-tray".into())
        .spawn(move || Receiver::new(&key)?.listen(dispatch, &ready))
        .map_err(|e| e.to_string())?;
    match receive.recv() {
        Ok(hwnd) => Ok(Tray {
            hwnd,
            thread: Some(thread),
        }),
        Err(_) => Err(match thread.join() {
            Ok(Err(error)) => error.to_string(),
            _ => "Notebook tray receiver stopped before startup".into(),
        }),
    }
}
impl Drop for Tray {
    fn drop(&mut self) {
        if let Some(thread) = self.thread.take() {
            let hwnd = HWND(self.hwnd as _);
            while !thread.is_finished() {
                unsafe {
                    let _ = PostMessageW(Some(hwnd), WM_CANCELMODE, WPARAM(0), LPARAM(0));
                    let _ = PostMessageW(Some(hwnd), STOP, WPARAM(0), LPARAM(0));
                }
                thread::sleep(Duration::from_millis(20));
            }
            let _ = thread.join();
        }
    }
}
