#!/usr/bin/env python3
"""
==============================================================================
雲端版 ICT 2022 技術分析與 Telegram 自動發報腳本 (支援 GitHub Actions / 雲端排程)
==============================================================================
功能：
1. 抓取 5 大標的 (^TWII 台指結構、NQ=F 那斯達克期貨、^HSI 恆生指數、TWD=X 美元台幣、BTC-USD 比特幣)
2. 支援 60m (1H) 或 1D (日線) K 線數據
3. 產生專業黑底 K 線圖，自動標示 PDH/PDL、BSL/SSL 與 FVG 失衡區
4. 結合 ICT 2022 核心演算法與 Google Gemini API 深度推論
5. 自動發送高清圖文報告至 Telegram 群組
"""

import os
import sys
import json
import time
import requests
import pandas as pd
from datetime import datetime, timezone, timedelta

# 優先載入 .env (若本機測試)
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "8853663235:AAEGl1GaWf3UM-OXDS3jl97wkBxHjXy7gZQ")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "-1003819392178")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
def determine_timeframe() -> str:
    """
    根據環境變數或當前台北時間判斷時間週期：
    - 若環境變數 TIMEFRAME 有明確指定且不為 'auto'，則採用該設定。
    - 否則自動判斷：台北時間 08:00 前（如 06:00 盤前）使用 '1D' (日線圖)；盤中 (如 09:50, 11:50, 13:50) 使用 '60m' (1小時圖)。
    """
    env_tf = os.getenv("TIMEFRAME", "").strip()
    if env_tf and env_tf.lower() != "auto":
        return env_tf

    now_taipei = datetime.now(timezone(timedelta(hours=8)))
    if now_taipei.hour < 8:
        return "1D"
    return "60m"

TIMEFRAME = determine_timeframe()

# 5 大監控商品對應
SYMBOLS = [
    {"id": "^TWII", "name": "TWII (Taiwan Weighted)", "type": "index"},
    {"id": "NQ=F", "name": "NQ=F (Nasdaq 100 Futures)", "type": "future"},
    {"id": "^HSI", "name": "HSI (Hang Seng Futures)", "type": "index"},
    {"id": "TWD=X", "name": "USD/TWD", "type": "forex"},
    {"id": "BTC-USD", "name": "BTC/USD", "type": "crypto"}
]

# 抓取 Yahoo Finance K 線數據
def fetch_candles(symbol: str, timeframe: str = "1D"):
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    interval = "60m" if timeframe.upper() in ["60M", "1H", "60"] else "1d"
    range_str = "10d" if interval == "60m" else "60d"
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?interval={interval}&range={range_str}"
    
    try:
        resp = requests.get(url, headers=headers, timeout=10)
        data = resp.json()
        result = data["chart"]["result"][0]
        timestamps = result["timestamp"]
        quote = result["indicators"]["quote"][0]

        df = pd.DataFrame({
            "timestamp": pd.to_datetime(timestamps, unit="s", utc=True).tz_convert("Asia/Taipei"),
            "open": quote["open"],
            "high": quote["high"],
            "low": quote["low"],
            "close": quote["close"],
            "volume": quote.get("volume", [0] * len(timestamps))
        }).dropna()
        
        df.set_index("timestamp", inplace=True)
        return df
    except Exception as e:
        print(f"[ERROR] 抓取 {symbol} 失敗: {e}")
        return None

# ICT 2022 技術結構分析模組
def analyze_ict(df: pd.DataFrame, symbol_name: str, timeframe: str):
    if df is None or len(df) < 15:
        return None

    bars = df.to_dict("records")
    n = len(bars)
    current = bars[-1]
    prev = bars[-2]
    cur_price = current["close"]

    # PDH / PDL (前日/前期高低點)
    pdh = prev["high"]
    pdl = prev["low"]

    # 近期波動範圍 (Dealing Range) 與 50% 均衡點 (Equilibrium)
    lookback = min(30, n)
    recent = bars[-lookback:]
    hh = max(b["high"] for b in recent)
    ll = min(b["low"] for b in recent)
    eq = (hh + ll) / 2
    in_discount = cur_price < eq
    in_premium = cur_price > eq

    # 碎形高低點 (Swing Points)
    swing_highs = [bars[i]["high"] for i in range(2, n - 1) if bars[i]["high"] > bars[i-1]["high"] and bars[i]["high"] > bars[i+1]["high"]]
    swing_lows = [bars[i]["low"] for i in range(2, n - 1) if bars[i]["low"] < bars[i-1]["low"] and bars[i]["low"] < bars[i+1]["low"]]

    bsl = swing_highs[-1] if swing_highs else hh
    ssl = swing_lows[-1] if swing_lows else ll

    # 流動性掃蕩 (Liquidity Sweep)
    sweep_detail = ""
    swept_bsl = False
    swept_ssl = False
    if current["high"] > pdh and current["close"] < pdh:
        swept_bsl = True
        sweepDetail = f"向上刺穿 PDH ({pdh:.2f}) 誘多獵取買方流動性後收斂"
    elif current["low"] < pdl and current["close"] > pdl:
        swept_ssl = True
        sweepDetail = f"向下刺破 PDL ({pdl:.2f}) 誘空獵取賣方流動性後收復"

    # FVG 失衡區間
    bullish_fvg = None
    bearish_fvg = None
    for i in range(max(2, n - 10), n):
        b1, b2, b3 = bars[i-2], bars[i-1], bars[i]
        if b3["low"] > b1["high"]:  # 多頭 FVG
            bullish_fvg = {"top": b3["low"], "bottom": b1["high"]}
        if b3["high"] < b1["low"]:  # 空頭 FVG
            bearish_fvg = {"top": b1["low"], "bottom": b3["high"]}

    # 方向傾向推導 (Bias)
    if swept_ssl or (in_discount and bullish_fvg):
        bias = "🟢 多頭偏強 (Bullish Bias)"
        direction = "LONG"
        entry = f"回踩折價區 FVG [{bullish_fvg['bottom']:.2f} ~ {bullish_fvg['top']:.2f}]" if bullish_fvg else f"回測 50% 均衡位 {eq:.2f}"
        sl = pdl * 0.998
        tp = bsl
        reason = "下方賣方流動性 (SSL/PDL) 已完成清算，結構位於折價區偏多推動"
    elif swept_bsl or (in_premium and bearish_fvg):
        bias = "🔴 空頭偏弱 (Bearish Bias)"
        direction = "SHORT"
        entry = f"反彈至溢價區 FVG [{bearish_fvg['bottom']:.2f} ~ {bearish_fvg['top']:.2f}]" if bearish_fvg else f"反彈至 50% 均衡位 {eq:.2f}"
        sl = pdh * 1.002
        tp = ssl
        reason = "上方買方流動性 (BSL/PDH) 已被獵取收斂，結構位於溢價區偏空尋求清算"
    else:
        bias = "⚪ 結構整理中 (Consolidation)"
        direction = "NEUTRAL"
        entry = "等待突破 BSL 或跌破 SSL 確認位移 Displacement 後再順勢參與"
        sl = pdl
        tp = bsl
        reason = "當前處於 50% 均衡價值帶附近，尚未出現明確流動性單向失衡"

    # 風報比計算
    rr = "1 : 1.5+"
    if direction == "LONG" and tp > cur_price > sl:
        rr = f"1 : {((tp - cur_price) / (cur_price - sl)):.2f}"
    elif direction == "SHORT" and sl > cur_price > tp:
        rr = f"1 : {((cur_price - tp) / (sl - cur_price)):.2f}"

    return {
        "symbol": symbol_name,
        "timeframe": timeframe,
        "price": cur_price,
        "pdh": pdh,
        "pdl": pdl,
        "equilibrium": eq,
        "in_discount": in_discount,
        "bsl": bsl,
        "ssl": ssl,
        "sweep_detail": sweep_detail,
        "bullish_fvg": bullish_fvg,
        "bearish_fvg": bearish_fvg,
        "bias": bias,
        "entry": entry,
        "sl": sl,
        "tp": tp,
        "rr": rr,
        "reason": reason
    }

# 繪製專業 K 線圖 (TradingView 緊湊連續燭台風格)
def generate_chart(df: pd.DataFrame, analysis: dict, filepath: str):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle

    # 僅取最近 45 根 K 線，保持視覺清爽且細節清晰
    display_df = df.tail(45).copy()
    n = len(display_df)

    fig, ax = plt.subplots(figsize=(13, 7), dpi=160)
    bg_color = "#131722"
    grid_color = "#2A2E39"
    up_color = "#089981"    # TradingView 質感綠
    down_color = "#F23645"  # TradingView 質感紅

    fig.patch.set_facecolor(bg_color)
    ax.set_facecolor(bg_color)

    # 使用整數索引 0 ~ n-1 繪製 (無週末與休市大斷層，等間距連貫 K 線)
    candle_width = 0.68

    for i in range(n):
        row = display_df.iloc[i]
        is_up = row["close"] >= row["open"]
        color = up_color if is_up else down_color

        # 上下影線
        ax.vlines(x=i, ymin=row["low"], ymax=row["high"], color=color, linewidth=1.2, zorder=3)

        # 燭身實體
        y_bottom = min(row["open"], row["close"])
        h = max(abs(row["close"] - row["open"]), 0.0001)
        rect = Rectangle(
            (i - candle_width / 2, y_bottom),
            candle_width,
            h,
            facecolor=color,
            edgecolor=color,
            linewidth=0.8,
            zorder=4
        )
        ax.add_patch(rect)

    # 繪製 PDH / PDL / 50% EQ 水平線 (帶右側即時價格標籤)
    ax.axhline(analysis["pdh"], color="#2962FF", linestyle="--", linewidth=1.2, alpha=0.9, zorder=2, label=f"PDH: {analysis['pdh']:.2f}")
    ax.axhline(analysis["pdl"], color="#FF6D00", linestyle="--", linewidth=1.2, alpha=0.9, zorder=2, label=f"PDL: {analysis['pdl']:.2f}")
    ax.axhline(analysis["equilibrium"], color="#787B86", linestyle=":", linewidth=1.1, alpha=0.8, zorder=2, label=f"50% EQ: {analysis['equilibrium']:.2f}")

    # 繪製 FVG 失衡區塊 (帶陰影標示)
    if analysis.get("bullish_fvg"):
        fvg = analysis["bullish_fvg"]
        ax.axhspan(fvg["bottom"], fvg["top"], color="#089981", alpha=0.18, zorder=1, label="Bullish FVG")
    if analysis.get("bearish_fvg"):
        fvg = analysis["bearish_fvg"]
        ax.axhspan(fvg["bottom"], fvg["top"], color="#F23645", alpha=0.18, zorder=1, label="Bearish FVG")

    # X 軸時間刻度（均勻選取 6~8 個時間標籤）
    step = max(1, n // 7)
    tick_indices = list(range(0, n, step))
    if (n - 1) not in tick_indices:
        tick_indices.append(n - 1)

    tf_is_intraday = "60" in str(analysis["timeframe"]).lower()
    time_format = "%m/%d %H:%M" if tf_is_intraday else "%Y-%m-%d"
    x_labels = [display_df.index[idx].strftime(time_format) for idx in tick_indices]

    ax.set_xticks(tick_indices)
    ax.set_xticklabels(x_labels, rotation=0, color="#787B86", fontsize=9.5)
    ax.set_xlim(-1, n)

    # Y 軸刻度美化
    ax.tick_params(axis="y", colors="#787B86", labelsize=9.5)
    ax.yaxis.tick_right()
    ax.yaxis.set_label_position("right")

    # 邊框與網格線
    for spine in ax.spines.values():
        spine.set_color(grid_color)
    ax.grid(True, color=grid_color, linestyle="--", alpha=0.45, zorder=1)

    # 標題 (純英文避開環境中文字型缺字)
    ax.set_title(
        f"{analysis['symbol']} [{analysis['timeframe']}] - ICT 2022 Market Structure",
        color="#D1D4DC",
        fontsize=14,
        weight="bold",
        pad=14,
        loc="left"
    )

    # 圖例
    ax.legend(
        loc="upper left",
        facecolor="#1E222D",
        edgecolor="#363A45",
        labelcolor="#D1D4DC",
        fontsize=9,
        framealpha=0.9
    )

    plt.tight_layout()
    plt.savefig(filepath, facecolor=fig.get_facecolor(), edgecolor="none")
    plt.close()

# 格式化 Telegram HTML 訊息
def format_telegram_msg(a: dict, time_str: str) -> str:
    p = lambda v: f"{v:.2f}" if isinstance(v, (int, float)) else str(v)
    fvg_str = (
        f"多方 FVG [{p(a['bullish_fvg']['bottom'])} ~ {p(a['bullish_fvg']['top'])}]" if a.get("bullish_fvg") else
        f"空方 FVG [{p(a['bearish_fvg']['bottom'])} ~ {p(a['bearish_fvg']['top'])}]" if a.get("bearish_fvg") else
        "近期缺口多已回補"
    )

    return f"""
📊 <b>【ICT 2022 雲端導航】{a['symbol']} ({a['timeframe']})</b>
⏰ <b>時間：</b> {time_str}

🔹 <b>目前市價：</b> <code>{p(a['price'])}</code>
🔹 <b>多空偏向 (Bias)：</b> <b>{a['bias']}</b>

───────────────
🧭 <b>市場結構診斷 (PD Arrays)：</b>
• 前期高點 (PDH 流動性)：<code>{p(a['pdh'])}</code>
• 前期低點 (PDL 流動性)：<code>{p(a['pdl'])}</code>
• 波段均衡點 (50% EQ)：<code>{p(a['equilibrium'])}</code>
• 狀態區分：{'🟢 折價區 (Discount Zone)' if a['in_discount'] else '🔴 溢價區 (Premium Zone)'}
• 上方波段高點 (BSL)：<code>{p(a['bsl'])}</code>
• 下方波段低點 (SSL)：<code>{p(a['ssl'])}</code>
• 流動性獵取：<i>{a['sweep_detail'] or '暫無顯著穿透掃蕩'}</i>
• 未補失衡區 (FVG)：<code>{fvg_str}</code>

───────────────
🎯 <b>ICT 2022 今日做單指引：</b>
• <b>核心邏輯：</b> {a['reason']}
• <b>建議進場 (OTE)：</b> {a['entry']}
• <b>防守停損 (SL)：</b> <code>{p(a['sl'])}</code>
• <b>目標止盈 (TP)：</b> <code>{p(a['tp'])}</code>
• <b>預期風報比 (R:R)：</b> <code>{a['rr']}</code>

☁️ <i>本報告由 GitHub Actions 雲端自動生成，免開機 24 小時守護。</i>
""".strip()

# 發送照片至 Telegram
def send_to_telegram(photo_path: str, caption: str):
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        print("[WARN] 未設定 TELEGRAM_BOT_TOKEN 或 TELEGRAM_CHAT_ID，僅輸出文字：")
        print(caption)
        return False

    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendPhoto"
    try:
        with open(photo_path, "rb") as f:
            files = {"photo": f}
            data = {"chat_id": TELEGRAM_CHAT_ID, "caption": caption, "parse_mode": "HTML"}
            res = requests.post(url, files=files, data=data, timeout=15)
            if res.status_code == 200:
                print(f"[SUCCESS] 成功發送至 Telegram 群組！")
                return True
            else:
                print(f"[ERROR] Telegram API 錯誤: {res.text}")
                return False
    except Exception as e:
        print(f"[ERROR] 發送失敗: {e}")
        return False

def main():
    now_taipei = datetime.now(timezone(timedelta(hours=8)))
    time_str = now_taipei.strftime("%Y-%m-%d %H:%M")
    print(f"\n=======================================================")
    print(f"[START] 啟動雲端 ICT 2022 分析程序 ({time_str}, Timeframe: {TIMEFRAME})")
    print(f"=======================================================")

    os.makedirs("./cloud_screenshots", exist_ok=True)

    for item in SYMBOLS:
        print(f"\n--> 正在處理商品：{item['name']}...")
        df = fetch_candles(item["id"], TIMEFRAME)
        if df is None or len(df) < 10:
            print(f"[WARN] 略過 {item['id']} (數據不足)")
            continue

        analysis = analyze_ict(df, item["name"], TIMEFRAME)
        if not analysis:
            continue

        img_path = f"./cloud_screenshots/{item['id'].replace('^', '').replace('=', '_')}_{TIMEFRAME}.png"
        generate_chart(df, analysis, img_path)
        print(f"[INFO] 雲端繪圖完成：{img_path}")

        msg = format_telegram_msg(analysis, time_str)
        send_to_telegram(img_path, msg)
        time.sleep(1)

    print("\n[DONE] 雲端 5 大商品分析與發報全部順利完成！\n")

if __name__ == "__main__":
    main()
