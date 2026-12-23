---
node: 1QRK4YAZJB5JVCNSANFVDHMBEZ
hint: procedures/boot.py::check_windows_graphics
author: Coder
---
# Windows VM graphics admission

**Purpose:** Stop a Windows session before play if the first hardware draw is lost. An affected operator can supply the verified driver for the VM alone. Checks approve logic, not implementation.

- [x] Keep default driver discovery unless the operator supplies a local manifest to [windows_vulkan_driver()].
- [x] Verify the manifest and driver before launch. Scope the compatibility settings to the QEMU child, never Windows or the agent.
- [x] Wait for Xwayland before loading EGL. The user service can start before the driver probe finishes.
- [x] Use [guest()] to run a fresh no-clear point check through [check_windows_graphics()]. Check actual pixels and samples, not driver versions.
- [x] Verify the selected driver in QEMU when configured. Reject a failed check before reporting readiness instead of retrying with another driver.

[windows_vulkan_driver()]: ../../../../procedures/boot.py#L235
[guest()]: ../../../../procedures/boot.py#L108
[check_windows_graphics()]: ../../../../procedures/boot.py#L332
