//! Root-window observation from the reviewed tools/rust-qa/gui/src/windows_appearance.rs adapter.
use crate::appearance::Palette;
use eframe::egui::Color32;
use std::cell::Cell;

use raw_window_handle::{HasWindowHandle, RawWindowHandle};
use windows::Win32::Foundation::{HWND, LPARAM, LRESULT, WPARAM};
use windows::Win32::Graphics::Gdi::{
    COLOR_BTNFACE, COLOR_BTNTEXT, COLOR_GRAYTEXT, COLOR_HIGHLIGHT, COLOR_HIGHLIGHTTEXT,
    COLOR_HOTLIGHT, COLOR_WINDOW, COLOR_WINDOWTEXT, GetSysColor, InvalidateRect,
};
use windows::Win32::System::Threading::GetCurrentThreadId;
use windows::Win32::UI::Accessibility::{HCF_HIGHCONTRASTON, HIGHCONTRASTW};
use windows::Win32::UI::Shell::{DefSubclassProc, RemoveWindowSubclass, SetWindowSubclass};
use windows::Win32::UI::WindowsAndMessaging::{
    GA_ROOT, GetAncestor, GetWindowThreadProcessId, IsIconic, IsWindowVisible, SPI_GETHIGHCONTRAST,
    SYSTEM_PARAMETERS_INFO_UPDATE_FLAGS, SystemParametersInfoW, WM_NCDESTROY, WM_SETTINGCHANGE,
    WM_SYSCOLORCHANGE, WM_THEMECHANGED,
};

fn rgb(colorref: u32) -> Color32 {
    let [r, g, b, _] = colorref.to_le_bytes();
    Color32::from_rgb(r, g, b)
}

// The editor creates one root at a time on this thread. No callback borrows the App.
thread_local! { static PALETTE: Cell<Option<Palette>> = const { Cell::new(None) }; }

fn read() -> windows::core::Result<Option<Palette>> {
    let mut contrast = HIGHCONTRASTW {
        cbSize: size_of::<HIGHCONTRASTW>() as u32,
        ..Default::default()
    };
    // User32 owns the returned scheme pointer. We only consume the contrast flags.
    unsafe {
        SystemParametersInfoW(
            SPI_GETHIGHCONTRAST,
            contrast.cbSize,
            Some((&raw mut contrast).cast()),
            SYSTEM_PARAMETERS_INFO_UPDATE_FLAGS(0),
        )?;
        Ok(contrast
            .dwFlags
            .contains(HCF_HIGHCONTRASTON)
            .then(|| Palette {
                window: rgb(GetSysColor(COLOR_WINDOW)),
                text: rgb(GetSysColor(COLOR_WINDOWTEXT)),
                highlight: rgb(GetSysColor(COLOR_HIGHLIGHT)),
                highlight_text: rgb(GetSysColor(COLOR_HIGHLIGHTTEXT)),
                button: rgb(GetSysColor(COLOR_BTNFACE)),
                button_text: rgb(GetSysColor(COLOR_BTNTEXT)),
                disabled_text: rgb(GetSysColor(COLOR_GRAYTEXT)),
                link: rgb(GetSysColor(COLOR_HOTLIGHT)),
            }))
    }
}

unsafe extern "system" fn on_message(
    hwnd: HWND,
    message: u32,
    wparam: WPARAM,
    lparam: LPARAM,
    id: usize,
    _: usize,
) -> LRESULT {
    match message {
        WM_SETTINGCHANGE | WM_SYSCOLORCHANGE | WM_THEMECHANGED => {
            if let Ok(next) = read()
                && PALETTE.replace(next) != next
                && unsafe { IsWindowVisible(hwnd).as_bool() && !IsIconic(hwnd).as_bool() }
            {
                // The resulting WM_PAINT follows winit's ordinary RedrawRequested path.
                unsafe {
                    let _ = InvalidateRect(Some(hwnd), None, false);
                }
            }
        }
        WM_NCDESTROY => {
            PALETTE.set(None);
            unsafe {
                let _ = RemoveWindowSubclass(hwnd, Some(on_message), id);
            }
        }
        _ => {}
    }
    // Preserve other subclasses and the original winit WndProc for every message.
    unsafe { DefSubclassProc(hwnd, message, wparam, lparam) }
}

pub(super) fn attach(root: &impl HasWindowHandle) -> Result<(), Box<dyn std::error::Error>> {
    PALETTE.set(None);
    let handle = root.window_handle()?;
    let RawWindowHandle::Win32(raw) = handle.as_raw() else {
        return Err("Expected a Windows root".into());
    };
    let hwnd = HWND(raw.hwnd.get() as _);
    let mut pid = 0;
    // The borrowed HWND belongs to this window. Only install on its creating thread.
    unsafe {
        if GetWindowThreadProcessId(hwnd, Some(&mut pid)) != GetCurrentThreadId()
            || pid != std::process::id()
            || GetAncestor(hwnd, GA_ROOT) != hwnd
        {
            return Err("Contrast observation requires the owned root thread".into());
        }
        if !SetWindowSubclass(hwnd, Some(on_message), 1, 0).as_bool() {
            return Err("Could not install the contrast observer on the root window".into());
        }
    }
    PALETTE.set(read()?);
    Ok(())
}

pub(crate) fn current() -> Option<Palette> {
    PALETTE.get()
}
