# 📈 TWSE VCP & 大飆股 DNA 雲端量化選股雷達 (`twse-vcp-screener`)

> 專為台灣證券交易所（TWSE）股票設計的全自動化、多週期價格行為選股系統。  
> 結合 **Mark Minervini VCP（波動度收縮）** ＋ **ICT 2022 結構破底翻** ＋ **超長週期大飆股 DNA**，由外部排程定時點火，全自動生成 150 根 WebP 高清技術線圖、發布至 GitHub Pages 雲端相簿，並將精確進出場風報比報告即時推播至 Telegram。

---

## 🏗️ 系統架構與自動化流程

```
[外部點火器 cron-job.org]
   │ (每週一至週五 18:05:00 準秒打 API 喚醒)
   ▼
[GitHub Actions 雲端虛擬機 (Ubuntu Linux)]
   ├─ 1. 【自動空間維護】：自動清理超過 14 天的歷史 WebP 圖檔 (防止空間塞爆)
   ├─ 2. 【載入精選母池】：MSCI 台灣指數 ＋ 前十大主動型基金持股 ＋ 核心 ETF (0050/0056/00929)
   ├─ 3. 【真除權息還原】：調用 FinMind 官方資料庫，套用 Backward Adjustment 精確還原歷史跳空
   ├─ 4. 【多維度量化引擎】：
   │      • 3 條關鍵均線 (MA50 > MA150 > MA200 且 MA200 抬頭向上)
   │      • VCP 波動度收斂檢測 (2~3 次收斂，最後收縮振幅 ≤ 6.5%，量能萎縮至 50% 以下)
   │      • ICT 2022 模型 (MSS 破底翻、FVG 公允價值缺口支撐)
   │      • 大飆股 DNA 檢核 (MACD 200/209/210 四箭頭全上 ＋ ADX300 趨勢 ＋ W%R50 超強勢)
   │      • 務實交易風控 (突破樞紐買點、嚴格 4%~6.5% 停損點、1:3.2 以上高風報比)
   ├─ 5. 【雲端無頭繪圖】：繪製 150 根日 K 線 (紅漲綠跌)，無底色文字壓印於成交量副圖上緣 (靠左放大 20%)
   ├─ 6. 【發布雲端相簿】：自動編譯並上傳至 GitHub Pages 原生 <dialog> 輕量無障礙相簿
   └─ 7. 【即時推播報告】：呼叫 Telegram Bot API 發送結構化決策摘要至指定群組/頻道
```

---

## 🛠️ 專案目錄結構

```
twse-vcp-screener/
├── .github/workflows/
│   └── screener.yml            # GitHub Actions 雲端自動化工作流
├── twse_screener/
│   ├── universe_manager.py     # 選股母池管理 (MSCI / 主動基金 / 核心 ETF，支援每季自動同步)
│   ├── strategy_engine.py      # 量化策略引擎 (VCP / ICT / 大飆股 DNA / 務實風控點位推算)
│   ├── chart_generator.py      # 雲端繪圖引擎 (150根 K棒、MA50/150/200、靠左無底色壓印、WebP 輸出)
│   ├── telegram_notifier.py    # Telegram 結構化訊息推播模組
│   ├── main.py                 # 每日主執行管線 (整合 FinMind 除權息資料與掃描邏輯)
│   ├── data/
│   │   └── universe_pool.json  # 母池快取資料
│   └── docs/                   # GitHub Pages 前端相簿網站
│       ├── index.html          # 符合 Google Web Guidance 標準的原生 <dialog> 燈箱相簿
│       ├── charts/             # 生成之 150 根日線 WebP 圖片 (自動保留 14 天)
│       └── data/latest_scan.json
└── README.md
```

---

## ⚙️ 雲端部署與維護指引

### 1. GitHub 密鑰設定（Secrets）
進入儲存庫：`Settings` ➔ `Secrets and variables` ➔ `Actions`，新增以下兩組 Repository secrets：

| Secret 名稱 | 設定範例 | 說明 |
| :--- | :--- | :--- |
| `TELEGRAM_BOT_TOKEN` | `8853663235:AAEGl...` | Telegram Bot Token (向 `@BotFather` 取得) |
| `TELEGRAM_CHAT_ID` | `-1003819392178` | 接收訊息的個人 ID 或群組 ID (記得帶負號 `-`) |

### 2. 開啟 GitHub Pages（靜態相簿）
進入儲存庫：`Settings` ➔ `Pages`：
* **Source** 選擇：**`GitHub Actions`**。
* 部署網址為：`https://<your-username>.github.io/twse-vcp-screener/`

### 3. 外部點火器（cron-job.org）設定教學

為了避免 GitHub Actions 內建 cron 的延遲排隊問題與「超過 60 天無 commit 即自動休眠」的限制，本專案採用 **[cron-job.org](https://cron-job.org/)** 作為精確的外部點火器。

#### 步驟：
1. 登入 [cron-job.org](https://console.cron-job.org/) ➔ 點擊 **Create Cronjob**。
2. 捲至最下方，直接點擊 **`<> IMPORT FROM CURL`**。
3. 貼上以下標準命令（請將 `<YOUR_GITHUB_TOKEN>` 替換為您的 Personal Access Token）：
   ```bash
   curl -X POST https://api.github.com/repos/AlienRich/twse-vcp-screener/actions/workflows/screener.yml/dispatches \
     -H "Authorization: Bearer <YOUR_GITHUB_TOKEN>" \
     -H "Accept: application/vnd.github.v3+json" \
     -H "Content-Type: application/json" \
     -H "User-Agent: CronJob-Bot" \
     -d '{"ref":"main"}'
   ```
4. 點擊 **Import**。
5. 設定排程時間：
   * **Schedule**：自訂（User-defined）。
   * **Days of week**：勾選週一至週五（Mon - Fri）。
   * **Time**：`18:05`（時區確認為 `Asia/Taipei`）。
6. 點擊 **Save** 儲存！

---

## 📊 策略量化細節規範

### 1. 均線與趨勢樣板（Trend Template）
* **MA 50（藍線）**：中期波段生命線。
* **MA 150（橘線）**：中期多空轉折分水嶺。
* **MA 200（紫線）**：長期基底支撐線。
* **多頭排列**：股價 $>$ MA50 $>$ MA150 $>$ MA200，且 MA200 斜率向上。

### 2. 務實 VCP 風控計算
* **樞紐買點（Pivot Buy）**：突破最後收縮平台（近 5~10 日）高點。
* **嚴格防守停損（Stop Loss）**：錨定在最後收縮低點，且**嚴格限制在 4.0% ~ 6.5% 之內**（若技術回撤過深，強制收緊在 5.5%，絕不承受過大虧損）。
* **風報比（Risk/Reward Ratio）**：以小博大，預期目標價設定在風報比 **1 : 3.2 以上**。

### 3. 大飆股 DNA 雙重檢驗
* **MACD (200, 209, 210)**：快慢線與柱狀圖四箭頭全面向上。
* **ADX (300)**：長期動能爆發趨勢抬頭。
* **WMS%R (50)**：進入高檔多頭強勢區間。
* 符合者在圖表與推播中壓印金色勳章：`⭐️【符合 - 大飆股 DNA】`。

---

## 🧹 儲存空間與清理策略

* **WebP 高壓縮格式**：單張 150 根日線圖大小僅約 75 KB。
* **14 天生命週期淘汰**：工作流每次執行前，自動執行：
  ```bash
  find twse_screener/docs/charts -name "*.webp" -type f -mtime +14 -delete
  ```
  自動刪除 14 天以前的舊圖片，儲存庫空間始終保持在 20MB 以內，無溢出風險。

---

## 📱 Telegram 推播範例預覽

> 📊 **【台股精選波段量化雷達 - 每日報告】**  
> 📅 **掃描日期**：2026-11-30 18:00  
> 🎯 **策略核心**：MSCI＋前十大主動基金＋核心ETF ｜ VCP 收斂結構 ＋ ICT 價格行為 ＋ 大飆股 DNA  
> ━━━━━━━━━━━━━━━━━━━━  
> 🏢 **2330 台積電** ｜ ⭐️ **【符合-大飆股DNA】**  
> 　• VCP 振幅收斂: -8.2% ➔ -4.5% ➔ -2.1% (量能萎縮: 45%)  
> 　• 結構判定: MSS 破底翻成立 ＋ 具備 FVG 缺口支撐帶  
> 　• **建議買進:** 2,342.4 元 (突破樞紐)  
> 　• **防守停損:** 2,213.6 元 (-5.5%)  
> 　• **預期目標:** 2,754.6 元 ｜ **風報比:** 1:3.2  
> 
> 🌐 [點此開啟 GitHub Pages 瀏覽高清 150 根日線相簿](https://alienrich.github.io/twse-vcp-screener/)
