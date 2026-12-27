//! Private x86-64 Linux Vulkan observer. Refuse only the first editor device.
use super::{Ordering, Resolve, c_char, c_void, emit, store};
use std::ffi::CStr;
use std::sync::atomic::{AtomicPtr, AtomicU32};

#[cfg(not(all(target_os = "linux", target_arch = "x86_64")))]
compile_error!("The private Vulkan observer requires Linux x86-64");

type Create = unsafe extern "system" fn(
    *mut c_void,
    *const c_void,
    *const c_void,
    *mut *mut c_void,
) -> i32;
type Properties = unsafe extern "system" fn(*mut c_void, *mut c_void);
static CREATE: AtomicPtr<c_void> = AtomicPtr::new(std::ptr::null_mut());
static PROPERTIES: AtomicPtr<c_void> = AtomicPtr::new(std::ptr::null_mut());
static ATTEMPTS: AtomicU32 = AtomicU32::new(0);

pub(super) unsafe fn resolve_create(
    instance: *mut c_void,
    resolve: Resolve,
    name: *const c_char,
    actual: *mut c_void,
) -> Option<*mut c_void> {
    // The pinned ash loader supplies the live VkInstance and a NUL-terminated name.
    if actual.is_null() || unsafe { CStr::from_ptr(name) } != c"vkCreateDevice" {
        return None;
    }
    let properties = unsafe { resolve(instance, c"vkGetPhysicalDeviceProperties".as_ptr()) };
    assert!(!properties.is_null());
    store(&PROPERTIES, properties);
    store(&CREATE, actual);
    Some(create as *mut c_void)
}

unsafe extern "system" fn create(
    physical: *mut c_void,
    info: *const c_void,
    allocator: *const c_void,
    out: *mut *mut c_void,
) -> i32 {
    // The caller supplies a live VkPhysicalDevice. For this single Mesa ICD the
    // loader addresses are stable and stored before the proxy is returned.
    let properties: Properties = unsafe { std::mem::transmute(PROPERTIES.load(Ordering::SeqCst)) };
    // VkPhysicalDeviceProperties (824 bytes, alignment 8 on this ABI) starts
    // with 4 uint32_t values, VkPhysicalDeviceType and char deviceName[256].
    // Reserve extra aligned space and inspect only those fixed prefix fields.
    #[repr(align(8))]
    struct Buffer([u8; 1024]);
    let mut buffer = Buffer([0; 1024]);
    unsafe { properties(physical, buffer.0.as_mut_ptr().cast()) };
    assert_eq!(u32::from_ne_bytes(buffer.0[16..20].try_into().unwrap()), 4);
    assert!(buffer.0[20..28] == *b"llvmpipe");
    assert_eq!(std::env::var("IFW_QA_ISOLATED").as_deref(), Ok("1"));
    assert_eq!(
        std::env::var("DBUS_SESSION_BUS_ADDRESS").as_deref(),
        Ok("unix:path=/tmp/session-bus")
    );
    assert!(!std::path::Path::new("/dev/dri").exists());
    assert!(matches!(
        std::env::var("VK_DRIVER_FILES").as_deref(),
        Ok("/usr/share/vulkan/icd.d/lvp_icd.x86_64.json" | "/usr/share/vulkan/icd.d/lvp_icd.json")
    ));
    let mode = std::env::var("IFW_QA_FIRST_DEVICE").unwrap();
    assert!(matches!(mode.as_str(), "baseline" | "refuse" | "unavailable"));
    let attempt = ATTEMPTS.fetch_add(1, Ordering::SeqCst);
    emit(b'C');
    if mode == "unavailable" || (attempt == 0 && mode == "refuse") {
        // Vulkan provides a writable pointer to a VkDevice. No driver device
        // exists for this attempt and the caller receives a failed creation.
        unsafe { out.write(std::ptr::null_mut()) };
        emit(b'X');
        return -3; // VK_ERROR_INITIALIZATION_FAILED
    }
    let forward: Create = unsafe { std::mem::transmute(CREATE.load(Ordering::SeqCst)) };
    let result = unsafe { forward(physical, info, allocator, out) };
    emit(if result == 0 { b'S' } else { b'E' });
    result
}
