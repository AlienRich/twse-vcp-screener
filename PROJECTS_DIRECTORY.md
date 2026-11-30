# 🚀 Antigravity 發佈專案導覽、公開網址與雲端同步中樞手冊 (Projects Hub & Deployment Directory)

本文件完整記錄了在多台電腦（公司 ↔ 家裡）之間協同開發時，已發佈的 5 大核心專案資訊、公開線上網址、第三方雲端託管平台（如 Render / Netlify / GitHub Pages）、自動同步連動機制，以及一鍵發動指令。

---

## 總覽索引表

| 序號 | 專案發佈名稱（對話名稱） | 公開線上網址 (Public URL) | 雲端託管平台與自動部署機制 | GitHub 儲存庫 (Git Remote) | 本地發動指令 (Local Run) |
| :---: | :--- | :--- | :--- | :--- | :--- |
| **1** | **20261127-已發佈-大飆股DNA-TWSE多週期量化交易篩選** | [線上視覺化相簿網址](https://alienrich.github.io/ICT-AutoBot/) | **GitHub Pages + Actions**<br>每天經 cron-job.org / Actions 算完自動推播並發布至 Pages | `https://github.com/AlienRich/twse-vcp-screener.git` *(或 ICT-AutoBot 內)* | `cd ~/DataSelect/twse_screener`<br>`python3 main.py` |
| **2** | **20261127-已發佈-大樂透智慧選號** | [大樂透動力學預測網頁](https://alienrich.github.io/TaiwanLotto-649/) | **GitHub Pages + Actions**<br>每週二、五晚間 21:00 雲端定時爬蟲，自動 commit 回 GitHub 即時刷新網頁 | `https://github.com/AlienRich/TaiwanLotto-649.git` | `cd /tmp/taiwan-lotto-project`<br>`python3 -m http.server 8000` |
| **3** | **20261125-已發佈-TradingView整合與排程發送** | *(後端中樞 / Telegram 推播)* | **cron-job.org + GitHub Actions**<br>定時觸發 Webhook，雲端產生 ICT 2022 報告並發送至 Telegram | `https://github.com/AlienRich/ICT-AutoBot.git` | `cd ~/DataSelect`<br>`./start_tradingview.sh`<br>`./sync.sh` |
| **4** | **20261102-已發佈-TaiwanOutRun** | [TaiwanRun 網頁版遊戲](https://alienrich.github.io/TaiwanRun/)<br>備援：`taiwan-run.netlify.app` | **GitHub Pages / Netlify**<br>靜態 PWA 網頁，代碼一 push 到 GitHub，Pages / Netlify 立即自動構建上線 | `https://github.com/AlienRich/TaiwanRun.git` | `cd ~/下載/TaiwanRun`<br>`./start.sh` |
| **5** | **20261104-已發佈-台股與0050戰情室** | [Render 即時戰情室看板](https://tw50-stockdashboard.onrender.com/) | **Render.com Web Service**<br>綁定 GitHub，每次 `git push` 到 main，Render 自動偵測、重構並熱重啟 | `https://github.com/AlienRich/TW50-StockDashboard.git` | `cd ~/twstock-dashboard`<br>`./run.sh` |

---

## 深入剖析：各專案的公開網站架構與 GitHub 連動機制

### 1. 台股與0050戰情室 (TW50-StockDashboard)
* **公開線上網址**：`https://tw50-stockdashboard.onrender.com/`
* **託管平台**：**Render (Web Service)**
* **雲端連動與同步原理**：
  1. 本專案是一個結合 Python 後端（FastAPI/Uvicorn 輕量代理）與前端 SSE 即時跳動的動態 Web 應用。
  2. 專案在 Render.com 上建立了與 GitHub `TW50-StockDashboard` 倉庫的 Webhook 關聯。
  3. **自動同步更新**：當您在本地修改代碼並執行 `./push_to_github.sh`（或 `git push origin main`）時，GitHub 會在秒級內發送部署通知給 Render，Render 自動拉取最新 commit、安裝 `requirements.txt`、並自動熱重啟服務，完全不需手動登入 Render 操作！

---

### 2. 大飆股DNA-TWSE多週期量化交易篩選 (twse-vcp-screener)
* **公開線上網址**：`https://alienrich.github.io/ICT-AutoBot/` （或 `https://alienrich.github.io/twse-vcp-screener/`）
* **託管平台**：**GitHub Pages + GitHub Actions**
* **雲端連動與同步原理**：
  1. 採用無伺服器（Serverless）架構。
  2. 每天下午透過外部定時排程（cron-job.org）或 GitHub Actions 工作流（`.github/workflows/screener.yml`）定時點火。
  3. Actions 虛擬機會自動執行 Python 演算法、計算 VCP 波動收縮與均線、產出 WebP 高清圖表到 `docs/charts/`，並自動呼叫 `deploy-pages` 發布至 GitHub Pages。
  4. 同時將選股結果與圖表摘要直接發布到您的 Telegram 頻道！

---

### 3. 大樂透智慧選號 (Taiwan Lotto 6/49 Dynamics Engine)
* **公開線上網址**：`https://alienrich.github.io/TaiwanLotto-649/`
* **託管平台**：**GitHub Pages + GitHub Actions**
* **雲端連動與同步原理**：
  1. 前端為符合 Google Modern Web Guidance 規範的靜態互動頁面（原生 `<dialog>`、無障礙設計、物理微擾 vs 數學唯一解雙引擎）。
  2. 透過 `.github/workflows/sync_lotto.yml`，在每週二、五晚間台灣大樂透開獎後（UTC 13:00 / 台灣 21:00），GitHub Actions 自動啟動爬蟲抓取台彩最新期數與號碼，自動 commit 推回儲存庫。
  3. GitHub Pages 偵測到 commit 後自動重繪，使用者打開網頁即永遠是最新一期！

---

### 4. TaiwanOutRun (台灣瘋狂大賽車)
* **公開線上網址**：`https://alienrich.github.io/TaiwanRun/` （備援：Netlify）
* **託管平台**：**GitHub Pages / Netlify**
* **雲端連動與同步原理**：
  1. 純前端 HTML5 Canvas 偽 3D 街機遊戲，支援 PWA 離線遊玩與 Web Audio 立體聲音場。
  2. 儲存庫開啟 GitHub Pages 後，任何推送到 `main` 分支的代碼變更都會在 1 分鐘內直接生效於線上。

---

### 5. TradingView整合與排程發送 (ICT-AutoBot)
* **主要輸出管道**：Telegram 自動化推播頻道 + GitHub Actions
* **運作與排程方式**：
  1. 本機排程：已設定每天 16:30、21:30、23:30 及開機 5 分鐘由 `sync.sh` 自動與 GitHub 保持同步。
  2. 雲端排程：透過 `.github/workflows/scheduled_ict_report.yml` 與外部 cron-job.org 連線，定時分析 TradingView 指標形態並產出決策建議發送至 Telegram。

---

## 雲端備份（Google Drive 專區）

所有專案皆已獨立壓縮備份於您的個人 Google Drive：
* **Google Drive 資料夾名稱**：`Antigravity專案發佈備份`
* **資料夾 ID**：`1GqGX4RsQmAsG9B7sRlbMe5MdCkfHcO6f`
* **備份 ZIP 檔案**：
  1. `20261127-已發佈-大飆股DNA-TWSE多週期量化交易篩選.zip` (ID: `1WukDjs93rDSbXyMkJ2QN96chxkCb5PBv`)
  2. `20261127-已發佈-大樂透智慧選號.zip` (ID: `1JZData6HgGeJ5S6JbjtgA4nHObwWGXtF`)
  3. `20261125-已發佈-TradingView整合與排程發送.zip` (ID: `1s4CtWwKo7bPtIw0NrMbgEyyEtryXpwaf`)
  4. `20261102-已發佈-TaiwanOutRun.zip` (ID: `1MhLz51HyLSALesqNGkJRLyD-L69AVaf5`)
  5. `20261104-已發佈-台股與0050戰情室.zip` (ID: `1l3lC1DqvvP2grE1ucEUY7fcA8ss4uvGQ`)
