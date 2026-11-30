# 🚀 Antigravity 發佈專案導覽、公開網址與雲端同步中樞手冊 (Projects Hub & Deployment Directory)

本文件完整記錄了在多台電腦（公司 ↔ 家裡）之間協同開發時，已發佈的 5 大核心專案資訊、公開線上網址、第三方雲端託管平台（如 Render / GitHub Pages / Netlify）、本機統一規格目錄名稱、自動同步連動機制，以及一鍵發動指令。

---

## 總覽索引表

| 序號 | 專案發佈名稱（目錄名稱） | 本機統一目錄路徑 (Local Path) | 公開線上網址 (Public URL) | 雲端託管平台與自動部署機制 | GitHub 儲存庫 (Git Remote) | 本地發動指令 (Local Run) |
| :---: | :--- | :--- | :--- | :--- | :--- | :--- |
| **1** | **20261127-已發佈-大飆股DNA-TWSE多週期量化交易篩選** | `~/workspace/20261127-已發佈-大飆股DNA-TWSE多週期量化交易篩選` | ❌ **無公開網址**<br>*(盤後量化運算，結果以 Telegram 推播)* | **純本機 / 背景運算 + Telegram 推播**<br>每日盤後自動執行 VCP 與均線運算，產出圖表並推播結果至手機 | `https://github.com/AlienRich/twse-vcp-screener.git` | `python3 main.py` |
| **2** | **20261127-已發佈-大樂透智慧選號** | `~/workspace/20261127-已發佈-大樂透智慧選號` | 🌐 **[https://alienrich.github.io/TaiwanLotto-649/](https://alienrich.github.io/TaiwanLotto-649/)** | **GitHub Pages + Actions**<br>每週二、五晚間 21:00 雲端定時爬蟲，自動 commit 回 GitHub 即時刷新網頁 | `https://github.com/AlienRich/TaiwanLotto-649.git` | `python3 -m http.server 8000` |
| **3** | **20261125-已發佈-TradingView整合與排程發送** | `~/workspace/20261125-已發佈-TradingView整合與排程發送`<br>*(亦同 `~/DataSelect`)* | 📱 **Telegram 推播**<br>*(後端運算中樞)* | **cron-job.org + GitHub Actions**<br>定時觸發 Webhook，雲端產生 ICT 2022 報告並發送至 Telegram | `https://github.com/AlienRich/ICT-AutoBot.git` | `./start_tradingview.sh`<br>`./sync.sh` |
| **4** | **20261102-已發佈-TaiwanOutRun** | `~/workspace/20261102-已發佈-TaiwanOutRun` | 🌐 **[https://alienrich.github.io/TaiwanRun/](https://alienrich.github.io/TaiwanRun/)**<br>備援：`taiwan-run.netlify.app` | **GitHub Pages / Netlify**<br>靜態 PWA 網頁，代碼一 push 到 GitHub，Pages / Netlify 立即自動構建上線 | `https://github.com/AlienRich/TaiwanRun.git` | `./start.sh` (開啟 `http://localhost:8080`) |
| **5** | **20261104-已發佈-台股與0050戰情室** | `~/workspace/20261104-已發佈-台股與0050戰情室` | 🌐 **[https://tw50-stockdashboard.onrender.com/](https://tw50-stockdashboard.onrender.com/)** | **Render.com Web Service**<br>綁定 GitHub，每次 `git push` 到 main，Render 自動偵測、重構並熱重啟 | `https://github.com/AlienRich/TW50-StockDashboard.git` | `./run.sh` |

---

## 本機目錄結構規範（已全面統一歸檔）

為便於您在不同電腦間辨識，所有已發佈專案均在 `~/workspace/` 下以對應的發佈名稱建立了專屬目錄：

```text
/home/aasun731/workspace/
├── 20261102-已發佈-TaiwanOutRun/
├── 20261104-已發佈-台股與0050戰情室/
├── 20261125-已發佈-TradingView整合與排程發送/
├── 20261127-已發佈-大樂透智慧選號/
└── 20261127-已發佈-大飆股DNA-TWSE多週期量化交易篩選/
```

---

## 各專案詳細說明與雲端連動機制

### 1. 大飆股DNA-TWSE多週期量化交易篩選 (twse-vcp-screener)
* **狀態**：❌ **無公開網址**（屬於內部/私人量化篩選工具）。
* **運作機制**：
  * 主要負責盤後抓取 300 日 K 線，運算 VCP 波動收縮、均線與大飆股 DNA 演算法。
  * 產出之圖表與分析結果直接透過 Telegram 機器人推播至手機，無對外架設公開 Web 站點。
* **發動方式**：
  ```bash
  cd ~/workspace/20261127-已發佈-大飆股DNA-TWSE多週期量化交易篩選
  python3 main.py
  ```

---

### 2. 台股與0050戰情室 (TW50-StockDashboard)
* **公開線上網址**：`https://tw50-stockdashboard.onrender.com/`
* **託管平台**：**Render (Web Service)**
* **雲端連動與同步原理**：
  1. 本專案結合 Python 後端（FastAPI/Uvicorn 輕量代理）與前端 SSE 即時跳動。
  2. 專案在 Render.com 上建立了與 GitHub `TW50-StockDashboard` 倉庫的 Webhook 關聯。
  3. **自動同步更新**：當您在本地修改代碼並執行 `git push origin main` 時，GitHub 會自動發送部署通知給 Render，Render 自動拉取最新 commit、安裝依賴、並自動熱重啟服務。

---

### 3. 大樂透智慧選號 (Taiwan Lotto 6/49 Dynamics Engine)
* **公開線上網址**：`https://alienrich.github.io/TaiwanLotto-649/`
* **託管平台**：**GitHub Pages + GitHub Actions**
* **雲端連動與同步原理**：
  1. 前端為符合 Google Modern Web Guidance 規範的靜態互動頁面（原生 `<dialog>`、無障礙設計、雙數理引擎）。
  2. 透過 `.github/workflows/sync_lotto.yml`，在每週二、五晚間開獎後（台灣時間 21:00），GitHub Actions 自動啟動爬蟲抓取台彩最新期數與號碼，自動 commit 推回儲存庫。
  3. GitHub Pages 偵測到 commit 後自動更新線上內容。

---

### 4. TaiwanOutRun (台灣瘋狂大賽車)
* **公開線上網址**：`https://alienrich.github.io/TaiwanRun/` （備援：`taiwan-run.netlify.app`）
* **託管平台**：**GitHub Pages / Netlify**
* **雲端連動與同步原理**：
  1. 純前端 HTML5 Canvas 偽 3D 街機遊戲，支援 PWA 離線遊玩與 Web Audio 立體聲音場。
  2. 任何推送到 `main` 分支的代碼變更都會直接生效於線上。

---

### 5. TradingView整合與排程發送 (ICT-AutoBot)
* **主要輸出管道**：Telegram 自動化推播頻道 + GitHub Actions
* **運作與排程方式**：
  1. 本機排程：已設定每天 16:30、21:30、23:30 及開機 5 分鐘由 `sync.sh` 自動與 GitHub 保持雙向同步。
  2. 雲端排程：透過 GitHub Actions 工作流與外部 cron-job.org 連線，定時分析 TradingView 指標形態並產出報告。

---

## 雲端備份（Google Drive 專區）

所有專案皆已獨立壓縮備份於您的個人 Google Drive：
* **Google Drive 資料夾名稱**：`Antigravity專案發佈備份`
* **資料夾 ID**：`1GqGX4RsQmAsG9B7sRlbMe5MdCkfHcO6f`
* **備份 ZIP 檔案**：
  1. `20261127-已發佈-大飆股DNA-TWSE多週期量化交易篩選.zip`
  2. `20261127-已發佈-大樂透智慧選號.zip`
  3. `20261125-已發佈-TradingView整合與排程發送.zip`
  4. `20261102-已發佈-TaiwanOutRun.zip`
  5. `20261104-已發佈-台股與0050戰情室.zip`
