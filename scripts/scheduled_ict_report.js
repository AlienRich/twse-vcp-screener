#!/usr/bin/env node
/**
 * ==============================================================================
 * TradingView 60分鐘圖 ICT 2022 技術分析與 Telegram 自動發送腳本
 * 
 * 監控標的：TXF1!、HSI1!、NQ1!、USDTWD、BTCUSD
 * 分析架構：ICT 2022 Mentorship (Liquidity Sweeps, MSS, FVG, OB, Premium/Discount)
 * ==============================================================================
 */

import { chart, data, capture, health } from '../tradingview-mcp/src/core/index.js';
import { evaluate } from '../tradingview-mcp/src/connection.js';
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT_DIR = path.resolve(__dirname, '..');
const ENV_PATH = path.join(ROOT_DIR, '.env');
const SCREENSHOT_DIR = path.join(ROOT_DIR, 'screenshots');

// 讀取 .env 簡易解析
function loadEnv() {
  const env = {};
  if (fs.existsSync(ENV_PATH)) {
    const lines = fs.readFileSync(ENV_PATH, 'utf-8').split('\n');
    for (const line of lines) {
      const trimmed = line.trim();
      if (!trimmed || trimmed.startsWith('#')) continue;
      const idx = trimmed.indexOf('=');
      if (idx !== -1) {
        const key = trimmed.slice(0, idx).trim();
        const val = trimmed.slice(idx + 1).trim().replace(/^["']|["']$/g, '');
        env[key] = val;
      }
    }
  }
  return { ...process.env, ...env };
}

const env = loadEnv();
const TELEGRAM_BOT_TOKEN = env.TELEGRAM_BOT_TOKEN || '';
const TELEGRAM_CHAT_ID = env.TELEGRAM_CHAT_ID || '';
const CDP_PORT = parseInt(env.CDP_PORT || '9222', 10);

const SYMBOLS = [
  { symbol: 'TXF1!', name: '臺指期近月 (TXF1!)', timeframe: '1D' },
  { symbol: 'HSI1!', name: '恆生期貨近月 (HSI1!)', timeframe: '1D' },
  { symbol: 'NQ1!', name: '那斯達克期貨近月 (NQ1!)', timeframe: '60' },
  { symbol: 'USDTWD', name: '美元/新台幣 (USDTWD)', timeframe: '60' },
  { symbol: 'BTCUSD', name: '比特幣 (BTCUSD)', timeframe: '60' }
];

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

/**
 * ICT 2022 核心技術分析模組 (基於 60 分鐘 K 線數據)
 */
function analyzeICT2022(bars, symbolName) {
  if (!bars || bars.length < 15) {
    return {
      success: false,
      error: 'K線數據不足，無法完成ICT結構分析'
    };
  }

  const n = bars.length;
  const currentBar = bars[n - 1];
  const prevBar = n >= 2 ? bars[n - 2] : null;
  const currentPrice = currentBar.close;

  // 0. 前日高低點 (PDH / PDL - Previous Day High / Low) 流動性
  const pdh = prevBar ? prevBar.high : null;
  const pdl = prevBar ? prevBar.low : null;

  // 1. 計算近期波動範圍 (Dealing Range) 與 均衡點 (Equilibrium 50%)
  const lookback = Math.min(30, n);
  const recentBars = bars.slice(n - lookback);
  let highestHigh = -Infinity;
  let lowestLow = Infinity;
  for (const b of recentBars) {
    if (b.high > highestHigh) highestHigh = b.high;
    if (b.low < lowestLow) lowestLow = b.low;
  }
  const equilibrium = (highestHigh + lowestLow) / 2;
  const inDiscount = currentPrice < equilibrium;
  const inPremium = currentPrice > equilibrium;

  // 2. 尋找碎形高低點 (Swing Highs & Swing Lows) 作為流動性池 (BSL / SSL)
  const swingHighs = [];
  const swingLows = [];

  for (let i = 2; i < n - 1; i++) {
    // 3-bar Swing High
    if (bars[i].high > bars[i - 1].high && bars[i].high > bars[i + 1].high) {
      swingHighs.push({ index: i, price: bars[i].high, time: bars[i].time });
    }
    // Swing Low
    if (bars[i].low < bars[i - 1].low && bars[i].low < bars[i + 1].low) {
      swingLows.push({ index: i, price: bars[i].low, time: bars[i].time });
    }
  }

  const recentBSL = swingHighs.slice(-3).map(h => h.price);
  const recentSSL = swingLows.slice(-3).map(l => l.price);

  const nearestBSL = recentBSL.length > 0 ? recentBSL[recentBSL.length - 1] : highestHigh;
  const nearestSSL = recentSSL.length > 0 ? recentSSL[recentSSL.length - 1] : lowestLow;

  // 3. 檢查流動性獵取 (Liquidity Sweep / Raid)
  let sweptBSL = false;
  let sweptSSL = false;
  let sweepDetail = '';

  // 檢查當日或前一日是否刺破 PDH/PDL 或最近高低點後收斂 (Wick Sweep)
  if (pdh && currentBar.high > pdh && currentBar.close < pdh) {
    sweptBSL = true;
    sweepDetail = `今日盤中曾向上刺穿前日高點 (PDH: ${pdh.toFixed(2)}) 誘多獵取流動性後收斂`;
  } else if (pdl && currentBar.low < pdl && currentBar.close > pdl) {
    sweptSSL = true;
    sweepDetail = `今日盤中曾向下刺破前日低點 (PDL: ${pdl.toFixed(2)}) 誘空獵取流動性後收斂`;
  } else {
    for (let i = n - 2; i < n; i++) {
      if (i < 0) continue;
      const b = bars[i];
      if (recentBSL.some(lvl => b.high > lvl && b.close < lvl)) {
        sweptBSL = true;
        sweepDetail = `近期曾向上獵取波段前高 (BSL: ${nearestBSL.toFixed(2)}) 後收斂實體`;
      }
      if (recentSSL.some(lvl => b.low < lvl && b.close > lvl)) {
        sweptSSL = true;
        sweepDetail = `近期曾向下獵取波段前低 (SSL: ${nearestSSL.toFixed(2)}) 後收復實體`;
      }
    }
  }

  // 4. 市場結構轉變 (MSS - Market Structure Shift)
  let mssType = '無顯著MSS';
  let mssLevel = 0;
  if (swingHighs.length > 0 && currentBar.close > nearestBSL && currentPrice > currentBar.open) {
    mssType = '多頭突破 (Bullish MSS)';
    mssLevel = nearestBSL;
  } else if (swingLows.length > 0 && currentBar.close < nearestSSL && currentPrice < currentBar.open) {
    mssType = '空頭跌破 (Bearish MSS)';
    mssLevel = nearestSSL;
  }

  // 5. 尋找公允價值缺口 (FVG - Fair Value Gap / Imbalance)
  const fvgs = [];
  for (let i = n - 15; i < n; i++) {
    if (i < 2) continue;
    const b1 = bars[i - 2];
    const b2 = bars[i - 1];
    const b3 = bars[i];

    // 多頭 FVG (BISI): 第3根低點高於第1根高點
    if (b3.low > b1.high) {
      const top = b3.low;
      const bottom = b1.high;
      // 檢查當前是否已被填補
      const isMitigated = currentPrice < bottom;
      fvgs.push({
        type: 'Bullish FVG',
        top,
        bottom,
        mid: (top + bottom) / 2,
        isMitigated,
        barIndex: i - 1
      });
    }

    // 空頭 FVG (SIBI): 第3根高點低於第1根低點
    if (b3.high < b1.low) {
      const top = b1.low;
      const bottom = b3.high;
      // 檢查當前是否已被填補
      const isMitigated = currentPrice > top;
      fvgs.push({
        type: 'Bearish FVG',
        top,
        bottom,
        mid: (top + bottom) / 2,
        isMitigated,
        barIndex: i - 1
      });
    }
  }

  // 取最近未完全填補的 FVG
  const activeBullishFVG = fvgs.filter(f => f.type === 'Bullish FVG' && !f.isMitigated).pop();
  const activeBearishFVG = fvgs.filter(f => f.type === 'Bearish FVG' && !f.isMitigated).pop();

  // 6. 綜合方向傾向 (Bias) 與 交易策略推演
  let bias = '⚪ 區間震盪觀望 (Neutral)';
  let biasDirection = 'NEUTRAL';
  let entrySuggestion = '';
  let stopLoss = 0;
  let takeProfit = 0;
  let riskReward = '1 : 1.5+';
  let setupReason = '';

  if (sweptSSL || mssType.includes('Bullish') || (inDiscount && activeBullishFVG)) {
    bias = '🟢 多頭偏強 (Bullish Bias)';
    biasDirection = 'LONG';
    const entryLow = activeBullishFVG ? activeBullishFVG.bottom : (nearestSSL + equilibrium) / 2;
    const entryHigh = activeBullishFVG ? activeBullishFVG.top : equilibrium;
    entrySuggestion = activeBullishFVG
      ? `等待價格回撤至 60分 FVG 折價區 [${entryLow.toFixed(2)} ~ ${entryHigh.toFixed(2)}] 分批承接`
      : `回測 50% 均衡位 ${equilibrium.toFixed(2)} 附近尋求多方訊號`;
    stopLoss = nearestSSL * 0.998;
    takeProfit = nearestBSL;
    setupReason = sweptSSL
      ? '下方賣方流動性(SSL)已完成清洗，結構轉強'
      : '處於折價區(Discount)且上方保有買方流動性目標(BSL)';
  } else if (sweptBSL || mssType.includes('Bearish') || (inPremium && activeBearishFVG)) {
    bias = '🔴 空頭偏弱 (Bearish Bias)';
    biasDirection = 'SHORT';
    const entryLow = activeBearishFVG ? activeBearishFVG.bottom : equilibrium;
    const entryHigh = activeBearishFVG ? activeBearishFVG.top : (nearestBSL + equilibrium) / 2;
    entrySuggestion = activeBearishFVG
      ? `等待價格反彈至 60分 FVG 溢價區 [${entryLow.toFixed(2)} ~ ${entryHigh.toFixed(2)}] 尋找受阻進場`
      : `反彈至 50% 均衡位 ${equilibrium.toFixed(2)} 附近觀察空頭受阻點`;
    stopLoss = nearestBSL * 1.002;
    takeProfit = nearestSSL;
    setupReason = sweptBSL
      ? '上方買方流動性(BSL)已被獵取並出現滯漲收斂'
      : '處於溢價區(Premium)且下方有未清算賣方流動性目標(SSL)';
  } else {
    bias = '⚪ 結構整理中 (Consolidation)';
    biasDirection = 'NEUTRAL';
    entrySuggestion = '暫無高勝率 OTE (Optimal Trade Entry) 模型，建議等待跌破 SSL 或突破 BSL 後再行順勢規劃';
    stopLoss = nearestSSL;
    takeProfit = nearestBSL;
    setupReason = '當前處於 50% 均衡價值帶附近，尚未出現實體 Displacement 或流動性掃蕩';
  }

  // 計算參考風報比
  if (biasDirection === 'LONG' && stopLoss > 0 && takeProfit > currentPrice && currentPrice > stopLoss) {
    const risk = currentPrice - stopLoss;
    const reward = takeProfit - currentPrice;
    riskReward = `1 : ${(reward / risk).toFixed(2)}`;
  } else if (biasDirection === 'SHORT' && stopLoss > 0 && currentPrice > takeProfit && stopLoss > currentPrice) {
    const risk = stopLoss - currentPrice;
    const reward = currentPrice - takeProfit;
    riskReward = `1 : ${(reward / risk).toFixed(2)}`;
  }

  return {
    success: true,
    symbol: symbolName,
    currentPrice,
    highestHigh,
    lowestLow,
    equilibrium,
    inDiscount,
    inPremium,
    pdh,
    pdl,
    nearestBSL,
    nearestSSL,
    sweptBSL,
    sweptSSL,
    sweepDetail,
    mssType,
    activeBullishFVG,
    activeBearishFVG,
    bias,
    biasDirection,
    entrySuggestion,
    stopLoss,
    takeProfit,
    riskReward,
    setupReason
  };
}

/**
 * 自動偵測並關閉 TradingView 的廣告、升級彈窗 (Go Pro / Trial)、促銷橫幅與 Toast 通知
 */
async function dismissAdsAndPopups() {
  try {
    await evaluate(`
      (function() {
        // 1. 自動點擊所有廣告、Toast、升級彈窗的關閉 (X) 按鈕
        var closeSelectors = [
          '[data-name="close"]',
          'button[class*="close"]',
          '[class*="closeButton"]',
          '[class*="close-button"]',
          '[aria-label="Close"]',
          '[aria-label="關閉"]',
          '[data-role="toast-container"] button',
          '[class*="toast"] button',
          '[class*="notification"] button',
          '[class*="banner"] button[class*="close"]',
          '[data-dialog-name] [data-name="close"]',
          '[data-name="toast"] [data-name="close"]'
        ];

        closeSelectors.forEach(function(sel) {
          try {
            var btns = document.querySelectorAll(sel);
            btns.forEach(function(btn) {
              // 避免誤點圖表頂部工具列本身的按鈕
              var isToolbar = btn.closest('[data-name="header-toolbar"]') || btn.closest('[class*="chart-toolbar"]');
              if (!isToolbar) {
                btn.click();
              }
            });
          } catch(e) {}
        });

        // 2. 徹底隱藏與移除畫面上的促銷橫幅、Toast 廣告、升級提示 (DOM 隱藏)
        var bannerSelectors = [
          '[data-role="toast-container"]',
          '[class*="toast-container"]',
          '[class*="tv-toast"]',
          '[class*="toast-"]',
          '[class*="bottom-banner"]',
          '[class*="banner-container"]',
          '[data-dialog-name*="gopro"]',
          '[data-dialog-name*="trial"]',
          '[data-dialog-name*="pricing"]',
          '[data-dialog-name*="promo"]',
          'div[class*="advertising"]',
          'div[class*="promo-"]',
          'div[class*="trial-"]',
          'div[class*="gopro-"]'
        ];

        bannerSelectors.forEach(function(sel) {
          try {
            var elements = document.querySelectorAll(sel);
            elements.forEach(function(el) {
              // 確保不誤刪圖表本體
              if (!el.querySelector('canvas') && !el.closest('[data-name="pane-canvas"]')) {
                el.style.setProperty('display', 'none', 'important');
                el.style.setProperty('visibility', 'hidden', 'important');
                el.style.setProperty('opacity', '0', 'important');
                el.style.setProperty('pointer-events', 'none', 'important');
              }
            });
          } catch(e) {}
        });

        // 3. 發送 Escape 鍵關閉任何可能擋住的焦點選單或彈窗
        document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', code: 'Escape', keyCode: 27, which: 27, bubbles: true }));
      })()
    `);
  } catch (err) {
    // 忽略評估錯誤，不阻斷主流程
  }
}

/**
 * 格式化 Telegram HTML 訊息
 */
function formatTelegramMessage(analysis, timeStr, timeframeLabel = '1D') {
  const p = (v) => (typeof v === 'number' ? v.toFixed(2) : (v || 'N/A'));
  const tfText = (timeframeLabel === '1D' || timeframeLabel.toLowerCase() === '1d') ? '日線圖 (1D)' : `${timeframeLabel}分圖`;

  return `
📊 <b>【ICT 2022 交易導航】${analysis.symbol} [${tfText}] 分析</b>
⏰ <b>時間：</b> ${timeStr}

🔹 <b>目前市價：</b> <code>${p(analysis.currentPrice)}</code>
🔹 <b>多空偏向 (Bias)：</b> <b>${analysis.bias}</b>

───────────────
🧭 <b>市場結構診斷 (PD Arrays)：</b>
• 前期高點 (PDH 買方流動性)：<code>${p(analysis.pdh)}</code>
• 前期低點 (PDL 賣方流動性)：<code>${p(analysis.pdl)}</code>
• 波段均衡點 (50% EQ)：<code>${p(analysis.equilibrium)}</code>
• 當前價格狀態：${analysis.inDiscount ? '🟢 處於折價區 (Discount Zone - 偏多觀點)' : '🔴 處於溢價區 (Premium Zone - 偏空觀點)'}
• 上方波段高點 (BSL)：<code>${p(analysis.nearestBSL)}</code>
• 下方波段低點 (SSL)：<code>${p(analysis.nearestSSL)}</code>
• 流動性獵取狀況：${analysis.sweepDetail ? `⚠️ <i>${analysis.sweepDetail}</i>` : '暫無顯著高低點刺穿'}
• 結構轉變 (MSS)：<code>${analysis.mssType}</code>
• 未補失衡區 (FVG)：${
    analysis.activeBullishFVG
      ? `多方 FVG [${p(analysis.activeBullishFVG.bottom)} ~ ${p(analysis.activeBullishFVG.top)}]`
      : analysis.activeBearishFVG
      ? `空方 FVG [${p(analysis.activeBearishFVG.bottom)} ~ ${p(analysis.activeBearishFVG.top)}]`
      : '近期缺口多已回補'
  }

───────────────
🎯 <b>ICT 2022 今日做單指引 (Draw on Liquidity)：</b>
• <b>核心邏輯：</b> ${analysis.setupReason}
• <b>建議進場 (OTE)：</b> ${analysis.entrySuggestion}
• <b>防守停損 (Invalidation)：</b> <code>${p(analysis.stopLoss)}</code>
• <b>目標止盈 (TP Liquidity)：</b> <code>${p(analysis.takeProfit)}</code>
• <b>預期風報比 (R:R)：</b> <code>${analysis.riskReward}</code>

⚠️ <i>註：本報告由 TradingView 桌面端數據與 ICT 2022 模型運算生成，嚴格執行防守停損。</i>
`.trim();
}

/**
 * 發送照片至 Telegram 群組
 */
async function sendToTelegram(photoPath, caption) {
  if (!TELEGRAM_BOT_TOKEN || !TELEGRAM_CHAT_ID) {
    console.log('[INFO] 未配置 TELEGRAM_BOT_TOKEN 或 TELEGRAM_CHAT_ID，僅於本地顯示訊息：');
    console.log('--- 訊息預覽 ---');
    console.log(caption);
    console.log('--- 截圖路徑 ---');
    console.log(photoPath);
    return false;
  }

  try {
    const url = `https://api.telegram.org/bot${TELEGRAM_BOT_TOKEN}/sendPhoto`;
    const formData = new FormData();
    formData.append('chat_id', TELEGRAM_CHAT_ID);
    formData.append('caption', caption);
    formData.append('parse_mode', 'HTML');

    const fileBuffer = fs.readFileSync(photoPath);
    const blob = new Blob([fileBuffer], { type: 'image/png' });
    formData.append('photo', blob, path.basename(photoPath));

    const res = await fetch(url, {
      method: 'POST',
      body: formData
    });

    const json = await res.json();
    if (json.ok) {
      console.log(`[SUCCESS] 成功發送 ${path.basename(photoPath)} 至 Telegram 群組！`);
      return true;
    } else {
      console.error(`[ERROR] Telegram API 回傳錯誤:`, json);
      return false;
    }
  } catch (err) {
    console.error(`[ERROR] 發送至 Telegram 失敗:`, err.message);
    return false;
  }
}

/**
 * 主執行流程
 */
async function main() {
  const now = new Date();
  const timeStr = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')} ${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`;
  console.log(`\n======================================================`);
  console.log(`[START] 啟動 TradingView 日線圖 (1D) ICT 2022 分析程序 (${timeStr})`);
  console.log(`======================================================`);

  fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });

  // 1. 檢查連線
  console.log(`[1/4] 檢查 TradingView Desktop CDP 連線 (Port: ${CDP_PORT})...`);
  try {
    const h = await health.healthCheck();
    if (!h.success || !h.cdp_connected) {
      console.error('[ERROR] 無法連線至 TradingView Desktop！請確認 TradingView 是否已啟動且帶有 --remote-debugging-port=9222。');
      process.exit(1);
    }
    console.log('[INFO] TradingView Desktop 連線正常。當前圖表：', h.chart_symbol);
  } catch (err) {
    console.error('[ERROR] CDP 連線失敗:', err.message);
    process.exit(1);
  }

  // 2. 備份使用者當前圖表狀態 (操作無縫恢復)
  let originalState = null;
  try {
    originalState = await chart.getState();
    console.log(`[INFO] 記錄目前圖表狀態：${originalState.symbol} (${originalState.resolution})`);
  } catch (err) {
    console.log('[WARN] 無法記錄目前圖表狀態，略過恢復步驟。');
  }

  // 3. 逐一處理 5 個標的
  for (let idx = 0; idx < SYMBOLS.length; idx++) {
    const item = SYMBOLS[idx];
    console.log(`\n[${idx + 1}/${SYMBOLS.length}] 處理商品：${item.name} (${item.symbol})...`);

    try {
      // 切換商品
      await chart.setSymbol({ symbol: item.symbol });
      await sleep(1000);

      // 切換時間週期 (優先使用商品獨立配置，預設 1D)
      const TIMEFRAME = item.timeframe || env.TIMEFRAME || '1D';
      await chart.setTimeframe({ timeframe: TIMEFRAME });
      await sleep(1500);

      // 自動清除廣告橫幅與關閉彈窗
      await dismissAdsAndPopups();
      await sleep(300);

      // 截取圖表畫面
      const screenshotFilename = `ict_${item.symbol.replace(/[^a-zA-Z0-9]/g, '_')}_${TIMEFRAME}`;
      const captureResult = await capture.captureScreenshot({
        region: 'chart',
        filename: screenshotFilename,
        waitForRender: true
      });
      console.log(`[INFO] 截圖已儲存：${captureResult.file_path}`);

      // 取得 K線數據 (1D 或 60分)
      const ohlcvResult = await data.getOhlcv({ count: 60 });
      console.log(`[INFO] 成功取得 ${ohlcvResult.bars.length} 根 (${TIMEFRAME}) K線數據。`);

      // 執行 ICT 2022 結構分析
      const analysis = analyzeICT2022(ohlcvResult.bars, item.name);

      // 產生 Telegram 訊息
      const message = formatTelegramMessage(analysis, timeStr, TIMEFRAME);

      // 發送至 Telegram
      await sendToTelegram(captureResult.file_path, message);

      await sleep(1500);
    } catch (err) {
      console.error(`[ERROR] 處理 ${item.symbol} 失敗:`, err.message);
    }
  }

  // 4. 恢復使用者原先操作的圖表狀態
  if (originalState && originalState.symbol) {
    try {
      console.log(`\n[4/4] 恢復您原先操作的圖表：${originalState.symbol} (${originalState.resolution})...`);
      await chart.setSymbol({ symbol: originalState.symbol });
      if (originalState.resolution) {
        await chart.setTimeframe({ timeframe: originalState.resolution });
      }
      console.log('[INFO] 圖表已順利恢復至原先狀態！');
    } catch (err) {
      console.log('[WARN] 恢復原圖表失敗:', err.message);
    }
  }

  console.log(`\n[DONE] 5 大商品 ICT 2022 60分圖分析與拋送作業全部完成！\n`);
}

export { analyzeICT2022, formatTelegramMessage, sendToTelegram };

const isMain = process.argv[1] && path.resolve(process.argv[1]) === path.resolve(fileURLToPath(import.meta.url));
if (isMain) {
  main().catch((err) => {
    console.error('[FATAL]', err);
    process.exit(1);
  });
}
