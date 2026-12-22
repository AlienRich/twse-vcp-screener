# 在 Linux 上穩定安裝桌面版 LINE（Wine 64-bit 完整方案）

這套方案整理自真實 Linux 桌面環境（**Zorin OS 18.2 / Ubuntu 24.04 + Wine 11.0 + LINE 26.6.x**）的實戰與長期穩定運行經驗，提供 **一鍵可攜式安裝腳本** 與 **完整手動逐步教學**，讓你在任何主流 Linux 發行版上都能穩定使用官方 Windows 桌面版 LINE。

> **安全與隔離原則**：所有設定與檔案皆完全隔離在個人家目錄的獨立 Wine 環境（`~/.local/share/wineprefixes/line`）內，**不會修改任何 Linux 系統檔**，也不會將自簽憑證寫入系統信任清單。

---

## 這套方案解決了哪些常見痛點？

近年 LINE PC 版（特別是 **v26.1.x 以上**）在 Linux / Wine 上會遇到 5 個主要問題，本方案已一次全部處理：

| 常見問題 / 錯誤訊息 | 發生原因 | 本方案解法 |
| :--- | :--- | :--- |
| 官網下載的 `LineInst.exe`（約 881 KB）安裝卡住或直接報錯 | 官網主連結為線上引導檔，會先觸發簽章檢查與互動視窗 | 直接從官方清單 `installer.json` 抓取完整版 NSIS 安裝檔並以 `/S` 靜默安裝 |
| `Security verification failed` / `CRYPT32.dll` / `gdiplus.dll` / `Reason: NO_SIGNATURE` | LINE 26.1+ 啟動時會檢查 Windows 系統 DLL 是否具數位簽章，但 Wine 開源 DLL 預設無簽章 | 僅針對專屬 Wine prefix 內的 `system32` / `syswow64` DLL 加上本機自簽相容性簽章（簽完即刪暫存私鑰） |
| 介面、按鈕或聊天訊息出現方框字（`□□`） | Wine 預設缺少繁體中文字型對應 | 自動連結系統 `Noto Sans CJK TC` 並寫入 `FontSubstitutes` 與 `FontLink\SystemLink` |
| 按下左下角「設定」或播放媒體時閃退 | Wine 內建 `msvcp140_2.dll` 未實作 `__std_smf_cyl_bessel_i` | 將 LINE 內附的微軟原生 64-bit `msvcp140*` / `vcruntime140*` 同步至 `system32` 並設定 `native,builtin` |
| `Could not create files in ...\LINE\Data\` 或桌面圖示紅叉、`LINE.lnk` 無效 | 初始目錄未建立、GNOME 桌面 `.desktop` 未標記信任 | 預建 `Data` 目錄、移除無效 `LINE.lnk`、建立信任啟動器，並於每次啟動前花 ~0.07 秒自動離線健檢與自癒 |

---

## 方式一：一鍵自動安裝（推薦）

### 步驟 1：安裝前置套件

依照你的 Linux 發行版執行對應指令：

- **Ubuntu / Debian / Zorin OS / Linux Mint**：
  ```bash
  sudo apt update && sudo apt install -y wine curl openssl python3 fonts-noto-cjk
  ```
  > 註：在 apt 系統上，腳本若偵測不到 `osslsigncode`，會自動以 `apt-get download` 暫時下載免 `sudo` 解壓使用，用完即自動清除。

- **Fedora**：
  ```bash
  sudo dnf install -y wine curl openssl python3 osslsigncode google-noto-sans-cjk-ttc-fonts
  ```

- **Arch Linux / Manjaro**：
  ```bash
  sudo pacman -S --needed wine curl openssl python osslsigncode noto-fonts-cjk
  ```

### 步驟 2：執行一鍵安裝腳本

```bash
bash .agents/skills/install-line-linux/scripts/install-line-linux.sh
```

#### 可選參數
- `--dpi <數值>`：自訂字型與介面縮放倍率（預設 `144` = 150%）
  - `96` = 100%（標準）
  - `120` = 125%
  - `144` = 150%（預設，適合 Full HD / 高解析度螢幕）
  - `168` = 175%
- `--prefix <路徑>`：自訂獨立 Wine prefix 路徑（預設 `~/.local/share/wineprefixes/line`）
- `--no-launch`：安裝完成後先不自動開啟 LINE

範例（以 125% 縮放安裝）：
```bash
bash .agents/skills/install-line-linux/scripts/install-line-linux.sh --dpi 120
```

安裝完成後會自動開啟 LINE 登入視窗，同時在 **應用程式選單（網際網路分類）** 與 **桌面** 建立可雙擊啟動的 **LINE** 圖示。

---

## 方式二：完整手動逐步教學（Step-by-Step）

如果你想了解每個步驟的細節，或在特殊環境下手動執行，可依照以下 8 個步驟操作：

### Step 1：建立獨立 64-bit Wine 環境

避免干擾預設 `~/.wine` 內的其他 Windows 程式，並略過不必要的 Mono / Gecko 安裝彈窗：

```bash
export WINEPREFIX="$HOME/.local/share/wineprefixes/line"
mkdir -p "$WINEPREFIX"
WINEARCH=win64 WINEDLLOVERRIDES="mscoree,mshtml=" wineboot -u
```

### Step 2：連結繁體中文字型與寫入登錄檔

1. 找出系統的 Noto Sans CJK TC 字型並軟連結至 Wine 的 `Fonts` 目錄：
   ```bash
   FONT_FILE="$(fc-match -f '%{file}' 'Noto Sans CJK TC')"
   ln -sf "$FONT_FILE" "$WINEPREFIX/drive_c/windows/Fonts/"
   ```
2. 建立 `line_setup.reg`，設定繁體中文字型對應、150% 高 DPI（`0x90` = 144）與原生 MSVC DLL 載入優先權：
   ```ini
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
   "Lucida Sans Unicode"="NotoSansCJK-Regular.ttc,Noto Sans CJK TC"
   "Microsoft Sans Serif"="NotoSansCJK-Regular.ttc,Noto Sans CJK TC"
   "MS Sans Serif"="NotoSansCJK-Regular.ttc,Noto Sans CJK TC"
   "Tahoma"="NotoSansCJK-Regular.ttc,Noto Sans CJK TC"
   "Segoe UI"="NotoSansCJK-Regular.ttc,Noto Sans CJK TC"
   "Arial"="NotoSansCJK-Regular.ttc,Noto Sans CJK TC"
   "Microsoft JhengHei"="NotoSansCJK-Regular.ttc,Noto Sans CJK TC"
   "Microsoft JhengHei UI"="NotoSansCJK-Regular.ttc,Noto Sans CJK TC"

   [HKEY_CURRENT_USER\Control Panel\Desktop]
   "LogPixels"=dword:00000090

   [HKEY_CURRENT_USER\Software\Wine\DllOverrides]
   "msvcp140"="native,builtin"
   "msvcp140_1"="native,builtin"
   "msvcp140_2"="native,builtin"
   "vcruntime140"="native,builtin"
   "vcruntime140_1"="native,builtin"
   ```
3. 匯入登錄檔：
   ```bash
   WINEPREFIX="$WINEPREFIX" wine regedit line_setup.reg
   ```

### Step 3：下載官方完整版 NSIS 安裝檔並靜默安裝

從 LINE 官方清單查詢最新 64-bit 完整版安裝檔（通常為 `https://desktop.line-scdn.net/win/bin/real/installer/LineInst.exe`，約 70+ MB）並以 `/S` 靜默安裝：

```bash
curl -fL -o /tmp/LineInstFull.exe https://desktop.line-scdn.net/win/bin/real/installer/LineInst.exe
WINEPREFIX="$WINEPREFIX" LANG=zh_TW.UTF-8 wine /tmp/LineInstFull.exe /S
rm -f /tmp/LineInstFull.exe
```

### Step 4：建立 `Data` 目錄並同步原生 MSVC DLL（修復閃退）

1. 預建 `Data` 目錄（避免 `Could not create files` 錯誤）：
   ```bash
   LINE_DIR="$WINEPREFIX/drive_c/users/$USER/AppData/Local/LINE"
   mkdir -p "$LINE_DIR/Data"
   ```
2. 複製 LINE 內附的微軟原生 64-bit `msvcp140*` 與 `vcruntime140*` 到 `system32`（解決點擊「設定」閃退）：
   ```bash
   VER_DIR="$(dirname "$(ls -1d "$LINE_DIR/bin"/*/LINE.exe | sort -V | tail -n 1)")"
   cp "$VER_DIR"/msvcp140*.dll "$VER_DIR"/vcruntime140*.dll "$WINEPREFIX/drive_c/windows/system32/"
   ```

### Step 5：為專屬 Wine 環境的系統 DLL 加上相容性簽章（修復 `NO_SIGNATURE`）

1. 使用 `openssl` 產生暫時本機自簽憑證（完畢後立即刪除）：
   ```bash
   openssl req -x509 -newkey rsa:2048 -nodes -days 3650 \
     -keyout /tmp/compat.key -out /tmp/compat.crt \
     -subj "/CN=Microsoft Windows/O=Microsoft Corporation" \
     -addext "extendedKeyUsage=codeSigning"
   ```
2. 使用 `osslsigncode` 對 `$WINEPREFIX/drive_c/windows/system32` 與 `syswow64` 內的所有 PE `.dll` 進行簽署（寫入暫存檔後再以 `mv` 覆蓋，確保絕不更動 `/usr/lib` 系統檔），並於完成後重新同步 Step 4 的原生 MSVC DLL 與刪除 `/tmp/compat.key`、`/tmp/compat.crt`。

> 建議直接使用本技能內附的 `scripts/install-line-linux.sh`，已內建多執行緒加速（8 執行緒，約 15 秒完成 1,200 個 DLL）與安全原子替換。

### Step 6：建立啟動腳本（`~/.local/bin/line-desktop`）

建議直接執行 `LINE/bin/current/LINE.exe`（或最新版本資料夾內的 `LINE.exe`），並固定環境變數：

```bash
export WINEPREFIX="$HOME/.local/share/wineprefixes/line"
export LANG="zh_TW.UTF-8"
export WINEDLLOVERRIDES="msvcp140,msvcp140_1,msvcp140_2,vcruntime140,vcruntime140_1=n,b"
```

### Step 7：建立啟動前自動健檢與自癒機制（`~/.local/bin/line-repair`）

一鍵腳本會同時安裝 `~/.local/bin/line-repair` 並掛載到 `line-desktop` 啟動前執行：
- **平常正常啟動**：純離線讀取 PE Certificate Table 與 `.line_signed_stamp` 時間戳記，耗時僅 **~0.07 秒**，完全無感。
- **系統更新 Wine 或檔案異常時**：自動跳出桌面通知（`notify-send`），自動修復 `Data` 目錄、字型連結、原生 MSVC DLL 與系統 DLL 簽章，修復完畢自動啟動 LINE。

### Step 8：建立桌面與應用程式選單捷徑

- 將 `.desktop` 放置於 `~/.local/share/applications/wine/Programs/LINE/LINE.desktop` 並執行 `update-desktop-database ~/.local/share/applications`。
- 複製一份到桌面目錄（`xdg-user-dir DESKTOP`），刪除 Windows 產生的 `LINE.lnk`，加上可執行權限並標記 GNOME 信任（消除紅叉）：
  ```bash
  chmod +x "$(xdg-user-dir DESKTOP)/LINE.desktop"
  gio set "$(xdg-user-dir DESKTOP)/LINE.desktop" metadata::trusted true
  ```

---

## 日常維護與故障排除（FAQ）

### 1. 手動檢查或強制修復
```bash
# 只檢查狀態（不修改檔案，耗時 < 0.1 秒）
~/.local/bin/line-repair --check

# 自動檢查並修復異常
~/.local/bin/line-repair

# 強制全部重新簽署系統 DLL（例如跳出其他 DLL 的 NO_SIGNATURE 時）
~/.local/bin/line-repair --force
```

### 2. 日後想微調字型或視窗大小
- **方法 A（透過 Wine 調整 DPI，推薦）**：
  ```bash
  WINEPREFIX=~/.local/share/wineprefixes/line winecfg
  ```
  切換到 **顯示（Graphics）** 分頁 → 調整 **螢幕解析度 (DPI)**（`96`=100%、`120`=125%、`144`=150%、`168`=175%），按確定後重開 LINE。
- **方法 B（臨時測試 Qt 縮放倍率）**：
  ```bash
  LINE_SCALE=1.2 ~/.local/bin/line-desktop
  ```
- **方法 C**：在 LINE 內點左下角 **設定 → 聊天 → 字型大小** 直接調整。

### 3. 查看執行錯誤紀錄
若遇到任何閃退或異常，可查看最近一次啟動的紀錄檔：
```bash
tail -n 60 /tmp/line_debug.log
```

### 4. 完整移除（反安裝）
因為所有資料都獨立隔離，只要刪除以下路徑即可完全清乾淨、不留殘檔：
```bash
rm -rf ~/.local/share/wineprefixes/line \
       ~/.local/bin/line-desktop \
       ~/.local/bin/line-repair \
       ~/.local/share/applications/wine/Programs/LINE \
       "$(xdg-user-dir DESKTOP)/LINE.desktop"
update-desktop-database ~/.local/share/applications 2>/dev/null || true
```
