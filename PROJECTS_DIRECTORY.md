# 🚀 Antigravity 發佈專案導覽與多端同步中樞手冊 (Projects Hub & Launch Directory)

本文件完整記錄了在多台電腦（公司 ↔ 家裡）之間協同開發時，已發佈的 5 大核心專案資訊、本機目錄對照、啟動發動指令、Git 遠端同步來源，以及 Google Drive 備份位置。

---

## 總覽索引表

| 序號 | 專案發佈名稱（對話名稱） | 本機路徑 (Local Path) | GitHub 遠端倉庫 (Git Remote) | 一鍵發動啟動指令 (Run Command) |
| :---: | :--- | :--- | :--- | :--- |
| **1** | **20261127-已發佈-大飆股DNA-TWSE多週期量化交易篩選** | `~/DataSelect/twse_screener` | `https://github.com/AlienRich/twse-vcp-screener.git` | `python3 main.py` |
| **2** | **20261127-已發佈-大樂透智慧選號** | `/tmp/taiwan-lotto-project` *(建議搬移至 `~/taiwan-lotto-project`)* | `https://github.com/AlienRich/TaiwanLotto-649.git` | `python3 -m http.server 8000` |
| **3** | **20261125-已發佈-TradingView整合與排程發送** | `~/DataSelect` | `https://github.com/AlienRich/ICT-AutoBot.git` | `./start_tradingview.sh` 或 `./sync.sh` |
| **4** | **20261102-已發佈-TaiwanOutRun** | `~/下載/TaiwanRun` | `https://github.com/AlienRich/TaiwanRun.git` | `./start.sh` (開啟 `http://localhost:8080`) |
| **5** | **20261104-已發佈-台股與0050戰情室** | `~/twstock-dashboard` | `https://github.com/AlienRich/TW50-StockDashboard.git` | `./run.sh` (支援桌面捷徑一鍵啟動) |

---

## 各專案詳細說明與發動方式

### 1. 大飆股DNA-TWSE多週期量化交易篩選
* **核心功能**：MSCI + 核心主動基金池 300 日 K 線自動化量化計算，結合 VCP 波動收縮、3條均線、ICT 與大飆股 DNA 演算法，產出精準走勢分析並自動發送結構化 Telegram 告警。
* **發動方式**：
  ```bash
  cd ~/DataSelect/twse_screener
  python3 main.py
  ```
* **Git 同步**：
  ```bash
  git pull origin main
  ```

---

### 2. 大樂透智慧選號 (Taiwan Lotto 6/49 Dynamics Engine)
* **核心功能**：結合 801+ 期真實歷史開獎數據與現代統計力學、經驗貝氏平滑，具備「物理微擾 (1.2%)」與「完美數學唯一解 (0%)」雙模式，並透過 GitHub Actions 於每週二、五晚間定時爬蟲更新。
* **發動方式**：
  ```bash
  cd /tmp/taiwan-lotto-project # 或您日後 clone 的路徑
  python3 -m http.server 8000
  # 瀏覽器開啟 http://localhost:8000
  ```
* **Git 同步**：
  ```bash
  git pull origin main
  ```

---

### 3. TradingView整合與排程發送 (ICT-AutoBot)
* **核心功能**：Antigravity 核心中樞、TradingView 桌面版 MCP 整合、多台電腦背景自動同步排程系統（開機 5 分鐘、16:30、21:30、23:30）、AI 認知與技能庫管理。
* **發動方式**：
  ```bash
  cd ~/DataSelect
  ./start_tradingview.sh    # 啟動 TradingView MCP 服務
  ./sync.sh                # 立即手動執行原子性多端同步
  ./setup_sync_schedule.sh # 安裝/重設 Crontab 背景排程
  ```
* **Git 同步**：
  ```bash
  git pull --rebase origin main
  ```

---

### 4. TaiwanOutRun (台灣瘋狂大賽車)
* **核心功能**：復古街機風 3D 偽 3D 賽車遊戲，整合台灣公路地景、PWA 離線安裝、Web Audio 3D 立體聲與自適應全螢幕。
* **發動方式**：
  ```bash
  cd ~/下載/TaiwanRun
  ./start.sh
  # 自動在 http://localhost:8080 啟動，瀏覽器點開即可開玩
  ```
* **Git 同步**：
  ```bash
  git pull origin main
  ```

---

### 5. 台股與0050戰情室 (TW50-StockDashboard)
* **核心功能**：台股加權指數與元大台灣50 (0050) 即時動態戰情看板，具備自適應環境修復、自動產生桌面 `.desktop` 捷徑。
* **發動方式**：
  ```bash
  cd ~/twstock-dashboard
  ./run.sh
  # 或直接在桌面點擊「台股與0050戰情室」圖示
  ```
* **Git 同步**：
  ```bash
  git pull origin main
  ```

---

## 雲端備份（Google Drive 專區）

所有專案皆已獨立打包成標準 ZIP 檔，並上傳至您的個人 Google Drive：
* **Google Drive 資料夾名稱**：`Antigravity專案發佈備份`
* **資料夾 ID**：`1GqGX4RsQmAsG9B7sRlbMe5MdCkfHcO6f`
* **備份檔案清單**：
  1. `20261127-已發佈-大飆股DNA-TWSE多週期量化交易篩選.zip`
  2. `20261127-已發佈-大樂透智慧選號.zip`
  3. `20261125-已發佈-TradingView整合與排程發送.zip`
  4. `20261102-已發佈-TaiwanOutRun.zip`
  5. `20261104-已發佈-台股與0050戰情室.zip`

換新電腦時，您除了可以直接從 GitHub `git clone` 之外，也可隨時至 Google Drive 下載解壓縮，即刻開箱使用！
