# Kiln on Incudela — Real-Hardware UEFI Bring-Up Checklist

This checklist covers every hardware interface assumption between Incudela + Kiln (verified in QEMU/OVMF) and bare-metal x86-64 UEFI machines.

## 1. UEFI GOP Framebuffer (Pixel Format, Stride, Resolution)
- [ ] **Pixel format (`EFI_GRAPHICS_PIXEL_FORMAT`):**
  - Incudela's `gfx.cudi` assumes 32-bit `BGRX` (`PixelBlueGreenRedReserved8BitPerColor`, format `1`).
  - On real UEFI firmware, verify `Mode->Info->PixelFormat`:
    - Format `1` (`BGRX`): direct copy (`0x00RRGGBB`).
    - Format `0` (`RGBX`): swap R and B channels in `gfx_present()`.
    - Format `2` (`BitMask`): read `PixelInformation` masks and shift accordingly.
- [ ] **PixelsPerScanLine (stride != width):**
  - Real GPUs (Intel UHD/Iris, AMD Radeon, NVIDIA GOP) often pad `PixelsPerScanLine` to a 64- or 256-pixel multiple (e.g. `1366x768` with stride `1408`, or `1920x1080` with stride `2048`).
  - Verify `fb_pitch = PixelsPerScanLine * 4` is used for every row advance in `gfx_present()` and `fb_putc()`, never `fb_w * 4`.
- [ ] **Native GOP mode selection & window clamping:**
  - Query `GOP->QueryMode()` in `examples/efi/` before `ExitBootServices()` and pick the largest mode <= `1920x1200` (preferring `1600x900`, `1600x1200`, or `1920x1080`).
  - Verify `sys_win_resize()` clamps Kiln's window to `min(gfx_w, APP_MAXW) x min(gfx_h - taskbar, APP_MAXH)` so the window never clips on `1366x768` or `1280x800` laptop panels.
- [ ] **Write-Combining (WC) PAT attribute:**
  - Map the GOP framebuffer physical range with x86 PAT Write-Combining instead of Uncacheable (UC); UC framebuffer writes on bare metal can stall `gfx_present()` by 10-50x.

## 2. NVMe Storage (PCIe BAR0, MSI-X / Pin IRQ, Namespace Alignment)
- [ ] **PCIe class/subclass discovery:**
  - Confirm `nvme.cudi` enumerates PCI class `0x01`, subclass `0x08`, prog-IF `0x02` across all PCI buses/bridges (not only bus 0), and enables PCI Command bits `Bus Master (0x04)` + `Memory Space (0x02)`.
- [ ] **4 KB vs 512 B LBA sector size:**
  - Read `Identify Namespace (CNS=0)` `FLBAS` / `LBAF[i].LBADS` (`9` = 512 B, `12` = 4096 B). Do not hardcode 512 B offsets.
- [ ] **Admin/IO queue alignment & cache coherency:**
  - Ensure ASQ, ACQ, SQ, CQ, and PRP1/PRP2 DMA buffers are 4 KB page-aligned physical addresses and issue `mfence` before ringing doorbells.
- [ ] **Interrupts & polling fallback:**
  - Real NVMe controllers may require MSI/MSI-X (no legacy INTx pin). Keep a bounded CQ-phase-bit polling fallback and honor `NVME_CAP.TO` (500 ms units) during controller reset (`CC.EN 0 -> CSTS.RDY 0 -> CC.EN 1 -> CSTS.RDY 1`).
- [ ] **Dedicated partition / non-destructive safety:**
  - Never raw-write LBA 0 on a machine with an existing OS; point Kiln's journal/export store at a dedicated GPT partition UUID or a dedicated secondary NVMe drive.

## 3. USB HID Input (xHCI Keyboard & Mouse)
- [ ] **No PS/2 i8042 on modern laptops/desktops:**
  - QEMU exposes emulated PS/2 keyboard + mouse (`0x60/0x64`); real UEFI machines almost exclusively use USB xHCI (`PCI 0x0C:0x03:0x30`) or I2C-HID touchpads.
- [ ] **xHCI BIOS-to-OS handoff:**
  - Perform the xHCI Extended Capabilities `USBLEGSUP` ownership handoff (`OS Owned = 1`, wait for `BIOS Owned = 0`) before resetting the xHCI controller.
- [ ] **HID Boot Protocol -> Kiln event bridge:**
  - Implement USB HID Boot Protocol keyboard (8-byte report -> scancode set 1) and Boot Protocol mouse (3/4-byte relative `dx, dy, buttons, wheel` -> `wm_mouse()`), feeding the same input ring buffer used by PS/2.
- [ ] **Bring-up tip:** Start on a desktop with a wired USB keyboard + mouse on a root-hub USB 2.0/3.0 port (avoiding Thunderbolt docks during initial bring-up).

## 4. Clocks, APIC & TSC Calibration
- [ ] **Invariant TSC check:**
  - Verify `CPUID.80000007H:EDX[8] == 1` (Invariant TSC) so `rdtsc()` frame timings and animation pacing do not drift across P-states / Turbo Boost.
- [ ] **TSC frequency calibration:**
  - Prefer `CPUID.15H` (crystal clock * num / den) or `CPUID.16H` (base MHz) when non-zero; fall back to HPET or ACPI PM Timer (3.579545 MHz) if PIT channel 2 is absent on modern chipsets.
- [ ] **x2APIC vs xAPIC & SMP AP startup:**
  - Check `IA32_APIC_BASE[10]` (x2APIC enabled by firmware) before MMIO-mapping `0xFEE00000`.
  - Verify MADT (`APIC` ACPI table) enumerates enabled logical CPUs and that the AP trampoline physical page (< 1 MB) is marked usable in the UEFI memory map.

## 5. Serial / Debug Output on Bare Metal
- [ ] Consumer PCs rarely expose a legacy `0x3F8` COM1 UART. Confirm `serial_putc()`'s bounded 10 ms THRE timeout drops bytes cleanly without stalling boot when `inb(0x3FD) == 0xFF`, and rely on the GOP framebuffer console (`fb_putc`) + Kiln status bar.

## 6. Bare-Metal Verification Sequence
1. Boot `incudelax64.efi` from a FAT32 USB stick (Secure Boot disabled).
2. Confirm GOP console prints calibrated `tsc_per_ms`, `ncpu_online`, and `gfx WxH`.
3. Confirm Kiln opens centered, responds to keyboard/mouse, and passes startup `selfcheck PASS` + `centre test PASS`.
4. Test `F9` resize cycle, `F5` save + cold power-cycle restore, and `E` export (`kiln.obj`, `kiln.stl`, `kiln.glb`).
