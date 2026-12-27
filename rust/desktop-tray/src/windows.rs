//! Explorer version 4 notification icons on a caller-owned receiver window.
use windows::{
    Win32::{
        Foundation::{HWND, LPARAM, POINT, WPARAM},
        UI::{Shell::*, WindowsAndMessaging::*},
    },
    core::{HSTRING, Owned, PCWSTR, Result},
};

/// Identifies an icon using its receiver and the ID encoded in Shell callbacks.
/// The owning thread supplies the receiver, dispatches its messages, and removes
/// the icon before destroying that window.
#[derive(Clone, Copy)]
pub struct NotificationIcon {
    hwnd: HWND,
    id: u32,
    callback: u32,
}
impl NotificationIcon {
    pub fn new(hwnd: HWND, id: u16, callback: u32) -> Self {
        Self {
            hwnd,
            id: u32::from(id),
            callback,
        }
    }
    /// Identity of this icon for Shell operations.
    pub fn base(&self) -> NOTIFYICONDATAW {
        NOTIFYICONDATAW {
            cbSize: size_of::<NOTIFYICONDATAW>() as u32,
            hWnd: self.hwnd,
            uID: self.id,
            ..Default::default()
        }
    }
    /// Remove this icon when its receiver closes or Explorer restarts.
    pub fn remove(&self) {
        let _ = unsafe { Shell_NotifyIconW(NIM_DELETE, &self.base()) };
    }
    /// Encode a tooltip, keeping UTF-16 surrogate pairs intact at the Shell limit.
    pub fn tooltip(&self, text: impl Iterator<Item = char>) -> NOTIFYICONDATAW {
        let mut data = self.base();
        data.uFlags = NIF_TIP | NIF_SHOWTIP;
        let mut offset = 0;
        for ch in text {
            let end = offset + ch.len_utf16();
            if end >= data.szTip.len() {
                break;
            }
            ch.encode_utf16(&mut data.szTip[offset..end]);
            offset = end;
        }
        data
    }
    /// Add and negotiate the version 4 callback contract. The caller retains the image.
    pub fn register(&self, image: HICON, text: impl Iterator<Item = char>) -> bool {
        let mut data = self.tooltip(text);
        data.uFlags |= NIF_MESSAGE | NIF_ICON;
        data.uCallbackMessage = self.callback;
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
    /// Display a tray popup. One-based action IDs follow the supplied label order.
    /// A zero result means dismissal. The action opening a window owns focus afterwards.
    pub fn menu(&self, labels: &[&str], open_id: i32) -> Result<i32> {
        unsafe {
            let id = NOTIFYICONIDENTIFIER {
                cbSize: size_of::<NOTIFYICONIDENTIFIER>() as u32,
                hWnd: self.hwnd,
                uID: self.id,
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
            for (index, &label) in labels.iter().enumerate() {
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
            if selected.0 != open_id {
                let _ = Shell_NotifyIconW(NIM_SETFOCUS, &self.base());
            }
            Ok(selected.0)
        }
    }
}
