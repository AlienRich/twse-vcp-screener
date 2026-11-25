# 雲端版 ICT 2022 自動發報機器人 (GitHub Actions 免開機方案)

本專案可讓您在**完全不開電腦**的情況下，透過微軟 GitHub Actions 的免費雲端主機，於指定時間自動抓取 5 大標的行情數據、繪製專業黑底 K 線圖（標註 PDH/PDL、BSL/SSL、FVG），並將 ICT 2022 技術分析報告拋送至 Telegram 群組：
- **開盤前 06:00 (台灣時間)**：自動採用 **日線圖 (1D)** 進行全日宏觀架構與流動性分析。
- **盤中 09:50、11:50、13:50 (台灣時間)**：自動採用 **1 小時圖 (60m)** 進行日內即時結構與獵取診斷。

---

## 5 大監控商品

1. **臺股加權/臺指結構** (`^TWII` - Yahoo Finance 權威行情，免除 TAIFEX 盤中付費限制)
2. **那斯達克期貨連續合約** (`NQ=F`)
3. **恆生指數/期貨連續合約** (`^HSI`)
4. **美元/新台幣** (`TWD=X`)
5. **比特幣** (`BTC-USD`)

---

## 3 步驟快速啟用

### 步驟 1：建立一個 GitHub 私人倉庫 (Private Repository)
1. 登入您的 GitHub 帳號。
2. 點擊右上角 **+** -> **New repository**。
3. 命名為例如 `ict-autobot`，選擇 **Private（私人，確保安全性）**，點擊 **Create repository**。
4. 將 `cloud_automation/` 目錄下的檔案（或本專案）上傳或 push 至該倉庫。

---

### 步驟 2：設定 Telegram 密鑰 (GitHub Secrets)
在您的 GitHub 倉庫頁面：
1. 點擊上方 **Settings** 標籤。
2. 在左側選單點擊 **Secrets and variables** -> **Actions**。
3. 點擊綠色按鈕 **New repository secret**，分別新增以下 2 個密鑰：

| 密鑰名稱 (Name) | 密鑰內容 (Secret) | 說明 |
| :--- | :--- | :--- |
| `TELEGRAM_BOT_TOKEN` | `8853663235:AAEGl1GaWf3UM-OXDS3jl97wkBxHjXy7gZQ` | 您的 Telegram Bot Token |
| `TELEGRAM_CHAT_ID` | `-1003819392178` | 您的群組 `RichMan0731-AutoBot` ID |

*(選填)*：若有 Google AI Studio 的 Gemini API Key，可額外新增 `GEMINI_API_KEY`。

---

### 步驟 3：手動測試與自動排程

1. **手動測試**：
   * 前往 GitHub 倉庫的 **Actions** 標籤頁。
   * 在左側點擊 **ICT 2022 Scheduled Telegram Reporter**。
   * 點擊右側 **Run workflow** -> 選擇時間週期（預設 1D）-> 點擊綠色 **Run workflow** 按鈕。
   * 約 40 秒後，您的 Telegram 群組就會收到雲端生成的完整圖文分析！
2. **自動定時發報**：
   * **開盤前 06:00**（UTC 22:00）：日線圖 (1D) 分析。
   * **盤中 09:50、11:50、13:50**（UTC 01:50, 03:50, 05:50）：1 小時圖 (60m) 分析。
   * 電腦關機狀態下依然由微軟雲端準時自動發送！
