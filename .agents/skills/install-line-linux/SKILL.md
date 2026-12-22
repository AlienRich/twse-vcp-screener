---
name: install-line-linux
description: >-
  Install, configure, and repair the official Windows desktop version of LINE on Linux via an isolated 64-bit Wine prefix.
  Handles full NSIS silent installation, Traditional Chinese font mapping (Noto Sans CJK TC), Wine DLL compatibility signing
  (fixing NO_SIGNATURE errors on LINE 26.1+), native MSVC DLL overrides (fixing Settings crash), High-DPI scaling, trusted
  desktop launchers, and automatic pre-launch self-check/repair.
---

# Install & Maintain Desktop LINE on Linux (Wine)

Use this skill when the user wants to install, migrate, repair, or adjust the official Windows desktop version of **LINE** on Linux (Zorin OS, Ubuntu, Debian, Linux Mint, Fedora, Arch, etc.).

For a full human-readable Chinese guide with manual step-by-step instructions and FAQ, see [README.md](./README.md).

## Standard Agent Workflow

### 1. Check Environment & Prerequisites

Verify that the host has `wine`, `curl`, `openssl`, `python3`, and a CJK font (`Noto Sans CJK`):

```bash
which wine curl openssl python3 && fc-match 'Noto Sans CJK TC'
```

If any dependency is missing, install it first:
- **Ubuntu / Debian / Zorin OS / Linux Mint**:
  ```bash
  sudo apt update && sudo apt install -y wine curl openssl python3 fonts-noto-cjk
  ```
  *(On apt-based distros, `osslsigncode` is fetched automatically without `sudo` when needed.)*
- **Fedora**:
  ```bash
  sudo dnf install -y wine curl openssl python3 osslsigncode google-noto-sans-cjk-ttc-fonts
  ```
- **Arch Linux / Manjaro**:
  ```bash
  sudo pacman -S --needed wine curl openssl python osslsigncode noto-fonts-cjk
  ```

### 2. Run the Portable One-Click Installer

```bash
bash .agents/skills/install-line-linux/scripts/install-line-linux.sh
```

Optional flags:
- `--dpi 144` — Set Wine DPI (`96`=100%, `120`=125%, `144`=150% [default], `168`=175%)
- `--prefix <dir>` — Custom isolated Wine prefix path (default: `$HOME/.local/share/wineprefixes/line`)
- `--no-launch` — Finish installation without auto-launching LINE

### 3. Verify Installation

Confirm all health checks pass in < 0.1s offline:

```bash
~/.local/bin/line-repair --check
```

Expected output:
- `[OK] Data 目錄正常且可寫入。`
- `[OK] 繁體中文字型連結正常。`
- `[OK] 原生 MSVC DLL 正常。`
- `[OK] 核心系統 DLL 簽章正常。`

## What the Installer Configures

1. **Isolated 64-bit Wine Prefix** (`$HOME/.local/share/wineprefixes/line`): Completely separated from `~/.wine` and host system files.
2. **Official Full NSIS Silent Install**: Resolves the full offline installer from `https://desktop.line-scdn.net/win/bin/real/installer/installer.json` and installs with `/S`, avoiding the 881 KB bootstrap stub's GUI hang and signature block.
3. **Traditional Chinese Font Mapping**: Dynamically locates `Noto Sans CJK` via `fc-match`, symlinks into Wine's `Fonts/`, and registers `FontSubstitutes` + `FontLink\SystemLink` to prevent `□□` boxes.
4. **DLL Compatibility Signing (`NO_SIGNATURE` fix)**: Signs PE `.dll` files inside the isolated prefix's `system32` and `syswow64` using a temporary local self-signed compatibility certificate (atomic replace so `/usr/lib` is never touched; temporary private key deleted immediately).
5. **Native MSVC DLL Override (Settings Crash Fix)**: Copies LINE's bundled Microsoft-signed 64-bit `msvcp140*.dll` and `vcruntime140*.dll` into `drive_c/windows/system32/` and sets `native,builtin` overrides to fix Wine's unimplemented `msvcp140_2.dll.__std_smf_cyl_bessel_i` crash.
6. **High-DPI Scaling**: Configures `HKCU\Control Panel\Desktop\LogPixels` (default `144` = 150%).
7. **Pre-Launch Auto-Check & Trusted Shortcuts**:
   - `~/.local/bin/line-desktop`: Runs `~/.local/bin/line-repair --auto` (< 0.1s offline PE signature & timestamp check) before launching `LINE.exe`.
   - `~/.local/bin/line-repair`: Auto-repairs `Data/` permissions (`Could not create files`), font links, native MSVC DLLs, and unsigned DLLs after Wine upgrades, with `notify-send` desktop notifications.
   - Installs clean `.desktop` entries in `~/.local/share/applications/wine/Programs/LINE/LINE.desktop` and the user's Desktop folder (`gio set ... metadata::trusted true` on GNOME/Zorin; removes unused `LINE.lnk`).

## Troubleshooting & Maintenance

- **Health check**: `~/.local/bin/line-repair --check`
- **Auto-repair**: `~/.local/bin/line-repair`
- **Force re-sign all DLLs**: `~/.local/bin/line-repair --force`
- **Adjust DPI later**: `WINEPREFIX=~/.local/share/wineprefixes/line winecfg` → **Graphics** → **Screen resolution (DPI)**
- **Runtime crash logs**: `tail -n 60 /tmp/line_debug.log`
- **Clean uninstall**:
  ```bash
  rm -rf ~/.local/share/wineprefixes/line ~/.local/bin/line-desktop ~/.local/bin/line-repair \
         ~/.local/share/applications/wine/Programs/LINE "$(xdg-user-dir DESKTOP)/LINE.desktop"
  update-desktop-database ~/.local/share/applications 2>/dev/null || true
  ```
