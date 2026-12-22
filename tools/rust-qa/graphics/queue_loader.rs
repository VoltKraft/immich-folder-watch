//! A device can supply a different entry point after recovery, even for one ICD.
//! Keep the loader's queue dispatchers instead of reusing a previous device's table.
use super::{CStr, Ordering, c_char, c_void, dlopen, dlsym};
use std::sync::OnceLock;
use std::sync::atomic::AtomicPtr;

pub(super) unsafe fn resolve(name: *const c_char, actual: *mut c_void) -> *mut c_void {
    if actual.is_null() {
        return actual;
    }
    // The caller already passed this NUL-terminated name to vkGetDeviceProcAddr.
    let command = unsafe { CStr::from_ptr(name) };
    static FIRST: [AtomicPtr<c_void>; 3] = [const { AtomicPtr::new(std::ptr::null_mut()) }; 3];
    let index = match command.to_bytes() {
        b"vkQueueSubmit" => 0,
        b"vkQueueWaitIdle" => 1,
        b"vkQueuePresentKHR" => 2,
        _ => return actual,
    };
    // Record a changed address for diagnostics only. Never invoke the saved pointer.
    if let Err(first) = FIRST[index].compare_exchange(
        std::ptr::null_mut(),
        actual,
        Ordering::Relaxed,
        Ordering::Relaxed,
    ) && first != actual
    {
        eprintln!(
            "GRAPHICS_DRIVER_DISPATCH_CHANGED {}",
            command.to_string_lossy()
        );
    }
    static QUEUES: [OnceLock<usize>; 3] = [const { OnceLock::new() }; 3];
    *QUEUES[index].get_or_init(|| {
        // The private test namespace supplies this read-only loader. Retain its
        // handle for the lifetime of the observer, like vkGetInstanceProcAddr.
        let handle = unsafe { dlopen(c"/qa-vulkan-system.so.1".as_ptr(), 2) };
        assert!(!handle.is_null());
        let address = unsafe { dlsym(handle, name) };
        assert!(!address.is_null());
        address as usize
    }) as *mut c_void
}
