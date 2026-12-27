// Private Linux ABI trial for the two GNU desktop targets.
// Layout from the user-space ioctl interface, low byte first.
// This file replaces the whole platform-dependent number builder.
#[cfg(not(all(
    target_os = "linux",
    target_env = "gnu",
    target_pointer_width = "64",
    target_endian = "little",
    any(target_arch = "aarch64", target_arch = "x86_64")
)))]
compile_error!("Unreviewed Linux ioctl layout");

const fn request_word(group: u32, operation: u32, bytes: usize, access: u8) -> Ioctl {
    core::debug_assert!(bytes < 16384 && (group | operation) < 256);
    let [low, high] = (bytes as u16).to_le_bytes();
    u32::from_le_bytes([operation as u8, group as u8, low, high | access]) as Ioctl
}

pub const fn _IO(group: u32, operation: u32) -> Ioctl {
    request_word(group, operation, 0, 0)
}

pub const fn _IOW<T>(group: u32, operation: u32) -> Ioctl {
    request_word(group, operation, size_of::<T>(), 0x40)
}

pub const fn _IOR<T>(group: u32, operation: u32) -> Ioctl {
    request_word(group, operation, size_of::<T>(), 0x80)
}

pub const fn _IOWR<T>(group: u32, operation: u32) -> Ioctl {
    request_word(group, operation, size_of::<T>(), 0xc0)
}
