# ICT-AutoBot 全自動雲端發報與排程設定指南

本文件記錄 **ICT-AutoBot**（台指期、那斯達克期貨、恆生期貨、美元台幣、比特幣 5 大商品圖文分析）的雲端自動化架構與 **cron-job.org** 精準觸發設定。

未來若更換電腦、重新設定或需要除錯時，可直接參照本指南進行設定與維護。

---

## 📌 系統架構簡述

- **運算與繪圖核心**：微軟 GitHub Actions 雲端虛擬機（Ubuntu）
  - 免開個人電腦，由雲端定期自動啟動運行。
  - 抓取 Yahoo Finance 權威行情，使用 Matplotlib 繪製 TradingView 質感連續燭台圖（標註 PDH/PDL、50% 均衡線、FVG 失衡區）。
  - 運行 ICT 2022 結構演算法，產生多空偏向、做單指引並拋送至 Telegram 群組。
- **高精度定時器**：`cron-job.org`（德國專業定時伺服器）
  - 解決 GitHub Actions 內建 cron 免費隊列在尖峰時段延遲的問題。
  - 透過 GitHub API Webhook，於指定時間點以毫秒級精準度發送 `POST` 請求喚醒 GitHub Actions 立即執行。

---

## ⏰ 發報時間表 (台灣時間 Asia/Taipei, UTC+8)

| 觸發時間 | 時間週期 | 監控內容與目的 |
| :--- | :---: | :--- |
| **06:50**（開盤前） | **日線圖 (1D)** | 全日宏觀架構、PDH/PDL 流動性池分佈、今日開盤做單偏向 |
| **09:50**（早盤中） | **1小時圖 (60m)** | 早盤突破確認、流動性獵取診斷、未補 FVG 失衡區動態 |
| **11:50**（午盤中） | **1小時圖 (60m)** | 歐亞盤交接前結構追蹤、折價/溢價區定位 |
| **13:50**（收盤前） | **1小時圖 (60m)** | 台股結算收盤前關鍵結構總評、隔夜做單防守點位 |

---

## 🛠️ cron-job.org 設定值完整清單

若需在 cron-job.org 重新建立或檢查設定，請依下列數值設定：

### 1. 基本資訊
- **標題 (Title)**：`ICT-AutoBot 發報`
- **網址 (URL)**：
  ```text
  https://api.github.com/repos/AlienRich/ICT-AutoBot/actions/workflows/scheduled_ict_report.yml/dispatches
  ```

### 2. 排程時間 (Schedule)
- **時區 (Timezone)**：`Asia/Taipei` (GMT+08:00)
- **執行方式**：使用者定義 (User-defined)
  - **分鐘 (Minutes)**：`50`
  - **小時 (Hours)**：`6`, `9`, `11`, `13`
  - **星期 (Days of week)**：`星期一` 至 `星期五`（週六、週日不勾選）

### 3. 請求設定 (Request Configuration)
- **請求方法 (Request Method)**：`POST`
- **Request Headers (標頭)**：
  | 標頭鍵名 (Key) | 標頭數值 (Value) |
  | :--- | :--- |
  | `Accept` | `application/vnd.github.v3+json` |
  | `Authorization` | `token <您的 GitHub Personal Access Token>` |
  | `User-Agent` | `cron-job.org` |
  | `Content-Type` | `application/json` |
- **Request Body (請求本體)**：
  ```json
  {"ref": "main"}
  ```

---

## 🔑 GitHub 倉庫密鑰 (Repository Secrets) 設定

本專案運行時需要以下 2 個密鑰，位於 GitHub 倉庫的 `Settings` -> `Secrets and variables` -> `Actions`：

1. **`TELEGRAM_BOT_TOKEN`**：
   - 您的 Telegram Bot Token（由 BotFather 產生）。
2. **`TELEGRAM_CHAT_ID`**：
   - 目標 Telegram 群組 ID（例如 `-1003819392178`）。
3. *(選填)* **`GEMINI_API_KEY`**：
   - Google AI Studio 產生的 Gemini API Key，用於啟用 AI 深度盤勢解讀。

---

## 🔍 手動測試與除錯

1. **GitHub 網頁手動測試**：
   - 進入 [https://github.com/AlienRich/ICT-AutoBot/actions](https://github.com/AlienRich/ICT-AutoBot/actions)
   - 點選左側 `ICT 2022 Scheduled Telegram Reporter`。
   - 點選右側 `Run workflow` -> 綠色按鈕 `Run workflow`。
2. **cron-job.org 測試**：
   - 在定時工作列表中，點擊該工作右側的 `▶ 測試 (Test)`。
   - 若回應狀態碼為 **`204 No Content`**（耗時約 1~2 秒），代表連線與觸發完全正常。
