#!/usr/bin/env bash
# ==============================================================================
# Portable Desktop LINE Installer for Linux (Wine 64-bit)
# Features:
#   - Isolated 64-bit Wine prefix (default: ~/.local/share/wineprefixes/line)
#   - Official full NSIS silent install (from LINE's installer.json manifest)
#   - Automatic Traditional Chinese font mapping (Noto Sans CJK)
#   - Wine system DLL compatibility signing (fixes LINE 26.1+ NO_SIGNATURE)
#   - Native MSVC DLL sync + overrides (fixes Settings crash)
#   - Configurable High-DPI scaling (default: 144 = 150%)
#   - Pre-launch offline self-check & auto-repair (~0.07s)
#   - Trusted desktop & application menu launchers
# ==============================================================================
set -euo pipefail

PREFIX="$HOME/.local/share/wineprefixes/line"
DPI=144
LAUNCH_AFTER=1

while [ $# -gt 0 ]; do
  case "$1" in
    --dpi)
      DPI="${2:?Missing DPI value}"
      shift 2
      ;;
    --prefix)
      PREFIX="${2:?Missing prefix path}"
      shift 2
      ;;
    --no-launch)
      LAUNCH_AFTER=0
      shift
      ;;
    -h|--help)
      echo "Usage: $0 [--dpi 96|120|144|168] [--prefix PATH] [--no-launch]"
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      exit 1
      ;;
  esac
done

echo "=== LINE Desktop for Linux (Wine) Installer ==="
echo "Wine Prefix : $PREFIX"
echo "Target DPI  : $DPI"

# 1. Check required commands
MISSING=()
for cmd in wine curl openssl python3; do
  command -v "$cmd" >/dev/null 2>&1 || MISSING+=("$cmd")
done
if [ ${#MISSING[@]} -gt 0 ]; then
  echo "[ERROR] Missing required tools: ${MISSING[*]}" >&2
  echo "Install them first, e.g.:" >&2
  echo "  Ubuntu/Debian/Zorin : sudo apt update && sudo apt install -y wine curl openssl python3 fonts-noto-cjk" >&2
  echo "  Fedora              : sudo dnf install -y wine curl openssl python3 osslsigncode google-noto-sans-cjk-ttc-fonts" >&2
  echo "  Arch Linux          : sudo pacman -S --needed wine curl openssl python osslsigncode noto-fonts-cjk" >&2
  exit 1
fi

TMP_DIR="$(mktemp -d /tmp/line-install.XXXXXX)"
trap 'rm -rf "$TMP_DIR"' EXIT

# 2. Initialize isolated 64-bit Wine prefix
echo "[1/7] Initializing isolated 64-bit Wine prefix..."
mkdir -p "$PREFIX"
WINEPREFIX="$PREFIX" WINEARCH=win64 WINEDLLOVERRIDES="mscoree,mshtml=" wineboot -u >/dev/null 2>&1 || true

# 3. Locate and link Traditional Chinese CJK font
echo "[2/7] Configuring Traditional Chinese font mapping..."
FONT_REG_FILE=""
if command -v fc-match >/dev/null 2>&1; then
  FONT_REG_FILE="$(fc-match -f '%{file}' 'Noto Sans CJK TC' 2>/dev/null || true)"
fi
if [ -z "$FONT_REG_FILE" ] || [ ! -f "$FONT_REG_FILE" ]; then
  FONT_REG_FILE="$(find /usr/share/fonts -iname 'NotoSansCJK*Regular*.ttc' -o -iname 'NotoSansCJK*.ttc' 2>/dev/null | head -n 1 || true)"
fi

FONT_BASENAME="NotoSansCJK-Regular.ttc"
if [ -n "$FONT_REG_FILE" ] && [ -f "$FONT_REG_FILE" ]; then
  mkdir -p "$PREFIX/drive_c/windows/Fonts"
  FONT_BASENAME="$(basename "$FONT_REG_FILE")"
  ln -sf "$FONT_REG_FILE" "$PREFIX/drive_c/windows/Fonts/$FONT_BASENAME"
  FONT_BOLD_FILE="$(dirname "$FONT_REG_FILE")/NotoSansCJK-Bold.ttc"
  [ -f "$FONT_BOLD_FILE" ] && ln -sf "$FONT_BOLD_FILE" "$PREFIX/drive_c/windows/Fonts/"
  echo "      Linked font: $FONT_REG_FILE"
else
  echo "      [WARN] Noto Sans CJK font not found; install 'fonts-noto-cjk' if Chinese text shows boxes."
fi

DPI_HEX="$(printf '%08x' "$DPI")"
cat > "$TMP_DIR/line_setup.reg" <<EOF
Windows Registry Editor Version 5.00

[HKEY_LOCAL_MACHINE\Software\Microsoft\Windows NT\CurrentVersion\FontSubstitutes]
"MS Shell Dlg"="Noto Sans CJK TC"
"MS Shell Dlg 2"="Noto Sans CJK TC"
"Microsoft JhengHei"="Noto Sans CJK TC"
"Microsoft JhengHei UI"="Noto Sans CJK TC"
"PMingLiU"="Noto Sans CJK TC"
"MingLiU"="Noto Sans CJK TC"
"SimSun"="Noto Sans CJK TC"
"Tahoma"="Noto Sans CJK TC"

[HKEY_LOCAL_MACHINE\Software\Microsoft\Windows NT\CurrentVersion\FontLink\SystemLink]
"Lucida Sans Unicode"="${FONT_BASENAME},Noto Sans CJK TC"
"Microsoft Sans Serif"="${FONT_BASENAME},Noto Sans CJK TC"
"MS Sans Serif"="${FONT_BASENAME},Noto Sans CJK TC"
"Tahoma"="${FONT_BASENAME},Noto Sans CJK TC"
"Segoe UI"="${FONT_BASENAME},Noto Sans CJK TC"
"Arial"="${FONT_BASENAME},Noto Sans CJK TC"
"Microsoft JhengHei"="${FONT_BASENAME},Noto Sans CJK TC"
"Microsoft JhengHei UI"="${FONT_BASENAME},Noto Sans CJK TC"

[HKEY_CURRENT_USER\Control Panel\Desktop]
"LogPixels"=dword:${DPI_HEX}

[HKEY_CURRENT_USER\Software\Wine\DllOverrides]
"msvcp140"="native,builtin"
"msvcp140_1"="native,builtin"
"msvcp140_2"="native,builtin"
"vcruntime140"="native,builtin"
"vcruntime140_1"="native,builtin"
EOF

WINEPREFIX="$PREFIX" wine regedit "$TMP_DIR/line_setup.reg" >/dev/null 2>&1 || true

# 4. Download & silently install full official LINE NSIS installer
echo "[3/7] Downloading full official LINE installer..."
FULL_URL="$(curl -fsSL https://desktop.line-scdn.net/win/bin/real/installer/installer.json 2>/dev/null | python3 -c '
import json, sys
try:
    data = json.load(sys.stdin)
    for item in data.get("infos", []):
        if "systemType" not in item and item.get("url"):
            print(item["url"])
            break
except Exception:
    pass
' || true)"
FULL_URL="${FULL_URL:-https://desktop.line-scdn.net/win/bin/real/installer/LineInst.exe}"
echo "      URL: $FULL_URL"
curl -fL --progress-bar -o "$TMP_DIR/LineInstFull.exe" "$FULL_URL"

echo "[4/7] Running silent LINE installer (/S)..."
WINEPREFIX="$PREFIX" LANG=zh_TW.UTF-8 wine "$TMP_DIR/LineInstFull.exe" /S >/dev/null 2>&1 || true

# Resolve Wine user folder dynamically
WINE_USER="$USER"
if [ ! -d "$PREFIX/drive_c/users/$WINE_USER/AppData/Local/LINE" ]; then
  FOUND_USER="$(find "$PREFIX/drive_c/users" -maxdepth 4 -type d -name LINE 2>/dev/null | head -n 1 | awk -F'/drive_c/users/' '{print $2}' | cut -d'/' -f1 || true)"
  [ -n "$FOUND_USER" ] && WINE_USER="$FOUND_USER"
fi

LINE_DIR="$PREFIX/drive_c/users/$WINE_USER/AppData/Local/LINE"
mkdir -p "$LINE_DIR/Data"

# 5. Install portable ~/.local/bin/line-repair
echo "[5/7] Installing auto-check & repair script (~/.local/bin/line-repair)..."
mkdir -p "$HOME/.local/bin"

cat > "$HOME/.local/bin/line-repair" <<EOF
#!/usr/bin/env bash
set -euo pipefail

PREFIX="${PREFIX}"
WINE_USER="${WINE_USER}"
LINE_DIR="\$PREFIX/drive_c/users/\$WINE_USER/AppData/Local/LINE"
DATA_DIR="\$LINE_DIR/Data"
FONTS_DIR="\$PREFIX/drive_c/windows/Fonts"
STAMP_FILE="\$PREFIX/.line_signed_stamp"
MODE="\${1:-repair}"

notify_user() {
  if command -v notify-send >/dev/null 2>&1; then
    notify-send -a "LINE" -i "3076_LineLauncher.0" "LINE 啟動自我檢查" "\$1" 2>/dev/null || true
  fi
}

log_msg() {
  if [ "\$MODE" != "--auto" ]; then
    echo "\$1"
  fi
}

find_line_ver_dir() {
  if [ -f "\$LINE_DIR/bin/current/LINE.exe" ]; then
    echo "\$LINE_DIR/bin/current"
  else
    local latest
    latest="\$(ls -1d "\$LINE_DIR/bin"/*/LINE.exe 2>/dev/null | sort -V | tail -n 1 || true)"
    [ -n "\$latest" ] && dirname "\$latest" || true
  fi
}

log_msg "=== LINE (Wine) 自我檢查與修復工具 ==="
log_msg "Wine Prefix: \$PREFIX"

# 1. Check/fix Data directory
if [ ! -d "\$DATA_DIR" ] || [ ! -w "\$DATA_DIR" ]; then
  log_msg "[!] Data 目錄異常或不存在：\$DATA_DIR"
  if [ "\$MODE" != "--check" ]; then
    mkdir -p "\$DATA_DIR"
    chmod u+rwx "\$DATA_DIR"
    log_msg "[OK] 已建立/修復 Data 目錄權限。"
  fi
else
  log_msg "[OK] Data 目錄正常且可寫入。"
fi

# 2. Check/fix CJK font symlink
if ! ls "\$FONTS_DIR"/NotoSansCJK* >/dev/null 2>&1; then
  log_msg "[!] 缺少繁體中文字型連結。"
  if [ "\$MODE" != "--check" ]; then
    SYS_FONT="\$(fc-match -f '%{file}' 'Noto Sans CJK TC' 2>/dev/null || true)"
    if [ -n "\$SYS_FONT" ] && [ -f "\$SYS_FONT" ]; then
      mkdir -p "\$FONTS_DIR"
      ln -sf "\$SYS_FONT" "\$FONTS_DIR/"
      log_msg "[OK] 已補齊 Noto Sans CJK TC 字型連結。"
    fi
  fi
else
  log_msg "[OK] 繁體中文字型連結正常。"
fi

# 3. Check/fix native MSVC DLLs
LINE_VER_DIR="\$(find_line_ver_dir)"
if [ -n "\$LINE_VER_DIR" ] && [ -f "\$LINE_VER_DIR/msvcp140_2.dll" ]; then
  if ! cmp -s "\$LINE_VER_DIR/msvcp140_2.dll" "\$PREFIX/drive_c/windows/system32/msvcp140_2.dll" 2>/dev/null; then
    log_msg "[!] system32/msvcp140_2.dll 與 LINE 原生版本不一致。"
    if [ "\$MODE" != "--check" ]; then
      cp "\$LINE_VER_DIR"/msvcp140*.dll "\$LINE_VER_DIR"/vcruntime140*.dll "\$PREFIX/drive_c/windows/system32/" 2>/dev/null || true
      log_msg "[OK] 已同步 LINE 原生 MSVC DLL 至 system32。"
    fi
  else
    log_msg "[OK] 原生 MSVC DLL 正常。"
  fi
fi

# 4. Fast offline PE signature check (< 0.05s)
check_signatures_fast() {
  PREFIX_DIR="\$PREFIX" STAMP_PATH="\$STAMP_FILE" python3 - <<'PY'
import os, struct, sys
from pathlib import Path

prefix = Path(os.environ["PREFIX_DIR"])
stamp = Path(os.environ["STAMP_PATH"])

def has_pe_sig(path: Path) -> bool:
    if not path.is_file():
        return False
    try:
        data = path.read_bytes()
        if len(data) < 0x100 or data[:2] != b"MZ":
            return False
        pe_off = struct.unpack_from("<I", data, 0x3C)[0]
        if data[pe_off:pe_off+4] != b"PE\x00\x00":
            return False
        opt_off = pe_off + 24
        magic = struct.unpack_from("<H", data, opt_off)[0]
        if magic == 0x10B:
            sec_dir_off = opt_off + 96 + 4 * 8
        elif magic == 0x20B:
            sec_dir_off = opt_off + 112 + 4 * 8
        else:
            return False
        cert_off, cert_size = struct.unpack_from("<II", data, sec_dir_off)
        if cert_off == 0 or cert_size == 0 or cert_off + cert_size > len(data):
            return False
        cert_blob = data[cert_off:cert_off+cert_size]
        return b"Microsoft Windows" in cert_blob or b"Microsoft Corporation" in cert_blob
    except OSError:
        return False

critical = [
    prefix / "drive_c/windows/system32/crypt32.dll",
    prefix / "drive_c/windows/syswow64/gdiplus.dll",
    prefix / "drive_c/windows/system32/winhttp.dll",
    prefix / "drive_c/windows/system32/version.dll",
]
for p in critical:
    if not has_pe_sig(p):
        print(f"MISSING_SIG:{p}")
        sys.exit(1)

if stamp.is_file():
    stamp_mtime = stamp.stat().st_mtime
    for sub in ("system32", "syswow64"):
        d = prefix / "drive_c/windows" / sub
        if d.is_dir():
            for entry in d.iterdir():
                if entry.suffix.lower() == ".dll" and entry.is_file():
                    if entry.stat().st_mtime > stamp_mtime + 2:
                        if not has_pe_sig(entry):
                            print(f"UPDATED_UNSIGNED:{entry}")
                            sys.exit(1)
sys.exit(0)
PY
}

NEED_RESIGN=0
if [ "\$MODE" = "--force" ]; then
  NEED_RESIGN=1
else
  if ! SIG_OUT="\$(check_signatures_fast 2>&1)"; then
    log_msg "[!] 偵測到 DLL 簽章失效或更新：\$SIG_OUT"
    NEED_RESIGN=1
  else
    log_msg "[OK] 核心系統 DLL 簽章正常。"
  fi
fi

if [ "\$NEED_RESIGN" -eq 1 ]; then
  if [ "\$MODE" = "--check" ]; then
    echo "-> 偵測到簽章異常，請執行 ~/.local/bin/line-repair 進行自動修復。"
    exit 1
  fi

  notify_user "偵測到系統 DLL 簽章異常，正在自動修復（約 15 秒），完成後將自動開啟 LINE..."
  log_msg "[*] 正在重新簽署 Wine 系統 DLL（約需 15 秒）..."

  TMP_WORK="\$(mktemp -d /tmp/line-repair.XXXXXX)"
  trap 'rm -rf "\$TMP_WORK"' EXIT

  if command -v osslsigncode >/dev/null 2>&1; then
    OSSLSIGNCODE="\$(command -v osslsigncode)"
  elif command -v apt-get >/dev/null 2>&1 && command -v dpkg-deb >/dev/null 2>&1; then
    (cd "\$TMP_WORK" && apt-get download osslsigncode >/dev/null 2>&1 && dpkg-deb -x osslsigncode_*.deb "\$TMP_WORK/root")
    OSSLSIGNCODE="\$TMP_WORK/root/usr/bin/osslsigncode"
  else
    echo "[ERROR] osslsigncode is required. Please install it via your package manager." >&2
    exit 1
  fi

  OSSLSIGNCODE_BIN="\$OSSLSIGNCODE" PREFIX_DIR="\$PREFIX" CERT_DIR="\$TMP_WORK/cert" python3 - <<'PY'
import os, subprocess, tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

prefix = Path(os.environ["PREFIX_DIR"])
ossl = os.environ["OSSLSIGNCODE_BIN"]
cert_dir = Path(os.environ["CERT_DIR"])
cert_dir.mkdir(parents=True, exist_ok=True)
key_path = cert_dir / "compat.key"
crt_path = cert_dir / "compat.crt"

subprocess.run([
    "openssl", "req", "-x509", "-newkey", "rsa:2048",
    "-keyout", str(key_path), "-out", str(crt_path),
    "-days", "3650", "-nodes",
    "-subj", "/CN=Microsoft Windows/O=Microsoft Corporation",
    "-addext", "extendedKeyUsage=codeSigning",
], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

dlls = []
for sub in ("system32", "syswow64"):
    d = prefix / "drive_c" / "windows" / sub
    if d.is_dir():
        dlls.extend(p for p in d.iterdir() if p.is_file() and p.suffix.lower() == ".dll")

def sign_one(p: Path) -> bool:
    try:
        with open(p, "rb") as f:
            if f.read(2) != b"MZ":
                return False
    except OSError:
        return False
    fd, tmp = tempfile.mkstemp(prefix=".sign_", suffix=".dll", dir=str(p.parent))
    os.close(fd)
    os.unlink(tmp)
    stripped = tmp + ".strip"
    try:
        rm = subprocess.run([ossl, "remove-signature", "-in", str(p), "-out", stripped],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        src = stripped if (rm.returncode == 0 and os.path.exists(stripped)) else str(p)
        res = subprocess.run([ossl, "sign", "-certs", str(crt_path), "-key", str(key_path),
                              "-h", "sha256", "-n", "Microsoft Windows", "-in", src, "-out", tmp],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if os.path.exists(stripped):
            os.unlink(stripped)
        if res.returncode == 0 and os.path.exists(tmp):
            os.chmod(tmp, 0o755)
            os.replace(tmp, p)
            return True
        if os.path.exists(tmp):
            os.unlink(tmp)
        return False
    except Exception:
        for fpath in (tmp, stripped):
            if os.path.exists(fpath):
                os.unlink(fpath)
        return False

ok = 0
with ThreadPoolExecutor(max_workers=8) as ex:
    for fut in as_completed([ex.submit(sign_one, p) for p in dlls]):
        if fut.result():
            ok += 1
print(f"[OK] DLL 重新簽署完成：成功 {ok} / 總計 {len(dlls)}")
PY

  if [ -n "\$LINE_VER_DIR" ] && [ -f "\$LINE_VER_DIR/msvcp140_2.dll" ]; then
    cp "\$LINE_VER_DIR"/msvcp140*.dll "\$LINE_VER_DIR"/vcruntime140*.dll "\$PREFIX/drive_c/windows/system32/" 2>/dev/null || true
  fi

  touch "\$STAMP_FILE"
  notify_user "LINE 相容性修復完成，正在啟動！"
else
  [ -f "\$STAMP_FILE" ] || touch "\$STAMP_FILE"
fi

log_msg "=== 完成！現在可從桌面或選單開啟 LINE ==="
EOF
chmod +x "$HOME/.local/bin/line-repair"

# 6. Run initial DLL signing & native MSVC sync
echo "[6/7] Signing Wine system DLLs & syncing native MSVC libraries..."
"$HOME/.local/bin/line-repair" --force

# 7. Install ~/.local/bin/line-desktop and desktop/menu shortcuts
echo "[7/7] Creating launcher script and desktop shortcuts..."
cat > "$HOME/.local/bin/line-desktop" <<EOF
#!/usr/bin/env bash
set -euo pipefail

export WINEPREFIX="${PREFIX}"
export LANG="zh_TW.UTF-8"
export WINEDLLOVERRIDES="msvcp140,msvcp140_1,msvcp140_2,vcruntime140,vcruntime140_1=n,b"
if [ -n "\${LINE_SCALE:-}" ]; then
    export QT_SCALE_FACTOR="\$LINE_SCALE"
fi

if [ -x "\$HOME/.local/bin/line-repair" ]; then
    "\$HOME/.local/bin/line-repair" --auto || true
fi

LINE_BIN_DIR="\$WINEPREFIX/drive_c/users/${WINE_USER}/AppData/Local/LINE/bin"
if [ -f "\$LINE_BIN_DIR/current/LINE.exe" ]; then
    TARGET_EXE="\$LINE_BIN_DIR/current/LINE.exe"
else
    TARGET_EXE="\$(ls -1d "\$LINE_BIN_DIR"/*/LINE.exe 2>/dev/null | sort -V | tail -n 1 || true)"
fi

if [ -n "\$TARGET_EXE" ] && [ -f "\$TARGET_EXE" ]; then
    cd "\$(dirname "\$TARGET_EXE")"
    exec wine "\$TARGET_EXE" "\$@" 2>/tmp/line_debug.log
else
    cd "\$LINE_BIN_DIR"
    exec wine "\$LINE_BIN_DIR/LineLauncher.exe" "\$@" 2>/tmp/line_debug.log
fi
EOF
chmod +x "$HOME/.local/bin/line-desktop"

ICON_NAME="$(find "$HOME/.local/share/icons" -iname '*LineLauncher*.png' 2>/dev/null | head -n 1 | xargs -r basename -s .png || true)"
ICON_NAME="${ICON_NAME:-3076_LineLauncher.0}"

APP_DESKTOP="$HOME/.local/share/applications/wine/Programs/LINE/LINE.desktop"
mkdir -p "$(dirname "$APP_DESKTOP")"
cat > "$APP_DESKTOP" <<EOF
[Desktop Entry]
Name=LINE
Comment=LINE Desktop Messenger
Exec=${HOME}/.local/bin/line-desktop
Type=Application
StartupNotify=true
Icon=${ICON_NAME}
Categories=Network;InstantMessaging;Chat;
StartupWMClass=line.exe
EOF
chmod +x "$APP_DESKTOP"
rm -f "$HOME/.local/share/applications/wine/LINE.desktop"
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true

DESKTOP_DIR="$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")"
if [ -d "$DESKTOP_DIR" ]; then
  rm -f "$DESKTOP_DIR/LINE.lnk"
  cp "$APP_DESKTOP" "$DESKTOP_DIR/LINE.desktop"
  chmod +x "$DESKTOP_DIR/LINE.desktop"
  command -v gio >/dev/null 2>&1 && gio set "$DESKTOP_DIR/LINE.desktop" metadata::trusted true 2>/dev/null || true
fi

echo "=== Installation complete! ==="
echo "Launcher : $HOME/.local/bin/line-desktop"
echo "Repair   : $HOME/.local/bin/line-repair"

if [ "$LAUNCH_AFTER" -eq 1 ]; then
  echo "Starting LINE..."
  nohup "$HOME/.local/bin/line-desktop" >/dev/null 2>&1 &
fi
