//! Native tray registration and menu protocols shared by desktop applications.
//! Applications supply their own identity, artwork, command dispatch and labels.

#![deny(unsafe_op_in_unsafe_fn)]

#[cfg(target_os = "linux")]
pub mod linux;
#[cfg(windows)]
pub mod windows;
