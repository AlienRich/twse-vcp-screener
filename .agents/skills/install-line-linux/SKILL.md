---
name: install-line-linux
description: >-
  Install, configure, and repair the official Windows desktop version of LINE on Linux via an isolated 64-bit Wine prefix.
  Handles full NSIS silent installation, Traditional Chinese font mapping (Noto Sans CJK TC), Wine DLL compatibility signing
  (fixing NO_SIGNATURE errors on LINE 26.1+), native MSVC DLL overrides (fixing Settings crash), High-DPI scaling, trusted
  desktop launchers, and automatic pre-launch self-check/repair.
---

# Install & Maintain Desktop LINE on Linux (Wine)

Use this skill when the user wants to install, migrate, repair, or adjust the Windows desktop version of **LINE** on a Linux machine (Zorin OS, Ubuntu, Debian, Linux Mint, Fedora, Arch, etc.).

## Quick Start (One-Click Portable Installer)

Run the bundled portable script on any Linux desktop:

```bash
bash .agents/skills/install-line-linux/scripts/install-line-linux.sh
```

Optional flags:
- `--dpi 144` — Set Wine DPI (`96`=100%, `120`=125%, `144`=150% [default], `168`=175%)
- `--prefix <dir>` — Custom Wine prefix path (default: `$HOME/.local/share/wineprefixes/line`)
- `--no-launch` — Finish installation without auto-launching LINE

## Prerequisites on a Brand-New Linux Machine

Before running the script on a fresh Linux installation, verify that `wine`, `curl`, `openssl`, `python3`, and a CJK font (`Noto Sans CJK`) are installed:

- **Ubuntu / Debian / Zorin OS / Linux Mint**:
  ```bash
  sudo apt update && sudo apt install -y wine curl openssl python3 fonts-noto-cjk
  ```
  *(Note: `osslsigncode` is fetched automatically without `sudo` on apt-based systems if not installed.)*
- **Fedora**:
  ```bash
  sudo dnf install -y wine curl openssl python3 osslsigncode google-noto-sans-cjk-ttc-fonts
  ```
- **Arch Linux**:
  ```bash
  sudo pacman -S --needed wine curl openssl python osslsigncode noto-fonts-cjk
  ```

## What the Installer Configures

1. **Isolated 64-bit Wine Prefix** (`$HOME/.local/share/wineprefixes/line`): Keeps LINE completely separated from `~/.wine` and other Windows apps.
2. **Official Full NSIS Installer**: Resolves the full offline installer URL from `https://desktop.line-scdn.net/win/bin/real/installer/installer.json` and installs silently (`/S`), avoiding the 881 KB bootstrap stub's GUI hang and signature block.
3. **Traditional Chinese Font Mapping**: Dynamically locates `Noto Sans CJK` via `fc-match`, symlinks into Wine's `Fonts/` directory, and registers `FontSubstitutes` + `FontLink\SystemLink` so UI and chat text never show `□□` boxes.
4. **DLL Compatibility Signing (`NO_SIGNATURE` fix)**: LINE 26.1+ checks Windows system DLLs (e.g., `CRYPT32.dll`, `gdiplus.dll`) for Authenticode signatures. The installer signs PE `.dll` files inside the isolated Wine prefix (`system32` and `syswow64`) using a temporary local self-signed certificate and deletes the temporary private key immediately afterward.
5. **Native MSVC DLL Override (Settings Crash Fix)**: Copies LINE's bundled Microsoft-signed 64-bit `msvcp140*.dll` and `vcruntime140*.dll` into `drive_c/windows/system32/` and configures `native,builtin` overrides to prevent crashes from Wine's unimplemented `msvcp140_2.dll.__std_smf_cyl_bessel_i`.
6. **High-DPI Scaling**: Configures `HKCU\Control Panel\Desktop\LogPixels` (default `144` = 150%).
7. **Auto-Checking Launcher & Repair Tool**:
   - `~/.local/bin/line-desktop`: Runs `~/.local/bin/line-repair --auto` (< 0.1s offline check) before launching `LINE.exe`.
   - `~/.local/bin/line-repair`: Supports `--check`, `--auto`, default repair, and `--force` to automatically fix missing `Data/` directory (`Could not create files`), missing font links, overwritten MSVC DLLs, or unsigned DLLs after Wine updates.
   - Creates clean `.desktop` entries in `~/.local/share/applications/wine/Programs/LINE/LINE.desktop` and the user's Desktop folder (marked trusted via `gio set ... metadata::trusted true` on GNOME/Zorin, removing unused `LINE.lnk`).

## Troubleshooting

- **Check health**: `~/.local/bin/line-repair --check`
- **Auto-repair**: `~/.local/bin/line-repair`
- **Force re-sign all DLLs**: `~/.local/bin/line-repair --force`
- **Adjust DPI later**: `WINEPREFIX=~/.local/share/wineprefixes/line winecfg` → **Graphics** tab → **Screen resolution (DPI)**
- **Inspect runtime crash logs**: Check `/tmp/line_debug.log` after launching via `~/.local/bin/line-desktop`
