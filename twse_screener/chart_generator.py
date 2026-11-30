"""
雲端圖表繪製引擎 (Cloud Headless Chart Generator)
==================================================
規格要求：
1. 輸出輕量高解析 WebP (或 SVG/PNG 兼顧相容性)
2. 包含日 K 線 + MA50 (藍) + MA150 (橘) + MA200 (紫)
3. 下方副圖為成交量 (Volume)
4. 【關鍵排版】：無底色，文字直接壓印在成交量圖表上，全部靠左，位於垂直約 30% 位置
5. 高對比陰影文字，清楚標記 VCP/ICT/停損買進/大飆股DNA
"""

import os
import matplotlib
matplotlib.use("Agg")  # 雲端無頭模式
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.patheffects import withStroke
import numpy as np
import pandas as pd
from strategy_engine import CandidateStock

# 設定中文字體支援 (優先使用系統已安裝的 Noto Sans CJK TC)
plt.rcParams['font.sans-serif'] = ['Noto Sans CJK TC', 'Noto Sans TC', 'Droid Sans Fallback', 'AR PL UMing TW', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False


def generate_chart(df: pd.DataFrame, stock: CandidateStock, output_path: str, scan_date: str = "") -> str:
    """繪製專業日線圖 (150 根 K 棒，文字放大 20% 貼齊成交量副圖上緣，標註分析日期)."""
    # 取近 150 根交易日 (約 7~8 個月)，大幅降低擁擠度，型態波段一覽無遺
    lookback = min(len(df), 150)
    plot_df = df.tail(lookback).copy().reset_index(drop=True)

    # 計算 3 條 VCP 關鍵均線 (在母體長資料上計算 rolling 以避免前期 NaN)
    close_series = df["Adj_Close"] if "Adj_Close" in df.columns else df["Close"]
    plot_df["MA50"] = close_series.rolling(50).mean().tail(lookback).values
    plot_df["MA150"] = close_series.rolling(150).mean().tail(lookback).values
    plot_df["MA200"] = close_series.rolling(200).mean().tail(lookback).values

    # 設定暗色系專業背景 (TradingView 質感)
    bg_color = "#131722"
    grid_color = "#202636"
    text_color = "#d1d4dc"

    fig, (ax_main, ax_vol) = plt.subplots(
        2, 1, figsize=(12, 7.2), dpi=140,
        gridspec_kw={"height_ratios": [3.2, 1.3], "hspace": 0.05}
    )
    fig.patch.set_facecolor(bg_color)

    # ── 1. 主圖繪製 (K 線與均線) ──
    ax_main.set_facecolor(bg_color)
    ax_main.grid(True, linestyle="--", alpha=0.3, color=grid_color)
    ax_main.tick_params(colors=text_color, labelsize=9)

    # 繪製 K 棒 (台股慣例：紅漲綠跌)
    x = np.arange(len(plot_df))
    opens = (plot_df["Adj_Open"] if "Adj_Open" in plot_df.columns else plot_df["Open"]).values
    highs = (plot_df["Adj_High"] if "Adj_High" in plot_df.columns else plot_df["High"]).values
    lows = (plot_df["Adj_Low"] if "Adj_Low" in plot_df.columns else plot_df["Low"]).values
    closes = (plot_df["Adj_Close"] if "Adj_Close" in plot_df.columns else plot_df["Close"]).values
    vols = (plot_df["Adj_Volume"] if "Adj_Volume" in plot_df.columns else plot_df["Volume"]).values

    # 嚴格布林遮罩 (漲: 收盤 >= 開盤, 跌: 收盤 < 開盤)
    up = closes >= opens
    down = closes < opens

    body_height = np.abs(closes - opens)
    body_bottom = np.minimum(opens, closes)

    # 150 根時適當加粗 K 棒寬度，線圖更舒適清晰
    wick_width = 1.1
    bar_width = 0.72

    # 紅漲綠跌 (台股市場慣例：上漲為鮮紅 #ef5350，下跌為翡翠綠 #26a69a)
    red_color = "#ef5350"
    green_color = "#26a69a"

    if np.any(up):
        ax_main.vlines(x[up], lows[up], highs[up], color=red_color, linewidth=wick_width, alpha=0.95)
        ax_main.bar(x[up], body_height[up], bottom=body_bottom[up], color=red_color, width=bar_width, alpha=0.95)

    if np.any(down):
        ax_main.vlines(x[down], lows[down], highs[down], color=green_color, linewidth=wick_width, alpha=0.95)
        ax_main.bar(x[down], body_height[down], bottom=body_bottom[down], color=green_color, width=bar_width, alpha=0.95)

    # 繪製 VCP 必備 3 條均線
    ax_main.plot(x, plot_df["MA50"], label="MA50 (中期波段)", color="#2962ff", linewidth=1.5)
    ax_main.plot(x, plot_df["MA150"], label="MA150 (多空線)", color="#ff9800", linewidth=1.5)
    ax_main.plot(x, plot_df["MA200"], label="MA200 (長期基底)", color="#9c27b0", linewidth=1.7)

    # 標示 ICT FVG 區域 (若有)
    if stock.ict.fvg_zone:
        fvg_low, fvg_high = stock.ict.fvg_zone
        ax_main.axhspan(fvg_low, fvg_high, xmin=0.85, xmax=1.0, color="#00bcd4", alpha=0.25, label="ICT FVG 支撐帶")

    # 樞紐突破買進線與停損水平線
    if stock.vcp.pivot_price > 0:
        ax_main.axhline(stock.vcp.pivot_price, color="#ffd700", linestyle="--", linewidth=1.3, label=f"VCP 樞紐買點 ({stock.vcp.pivot_price})")
        ax_main.axhline(stock.vcp.stop_loss, color="#f44336", linestyle=":", linewidth=1.3, label=f"防守停損 ({stock.vcp.stop_loss})")

    ax_main.legend(loc="upper left", facecolor="#1e222d", edgecolor="#2a2e39", labelcolor=text_color, fontsize=8.5)
    
    # 標題加入分析日期
    analysis_date_str = scan_date if scan_date else (plot_df["Date"].iloc[-1].strftime("%Y-%m-%d") if "Date" in plot_df.columns else "")
    ax_main.set_title(f"{stock.ticker} {stock.name} - 150日 K線圖 (分析日期: {analysis_date_str}) ｜ VCP ＋ ICT ＋ 大飆股 DNA", color="#ffffff", fontsize=12.5, fontweight="bold", pad=8)
    ax_main.set_xlim(-1, len(plot_df))
    ax_main.set_xticks([])

    # ── 2. 副圖繪製 (成交量：紅漲綠跌完全對齊 K 棒) ──
    ax_vol.set_facecolor(bg_color)
    ax_vol.grid(True, linestyle="--", alpha=0.2, color=grid_color)
    ax_vol.tick_params(colors=text_color, labelsize=8)

    if np.any(up):
        ax_vol.bar(x[up], vols[up], color=red_color, width=bar_width, alpha=0.65)
    if np.any(down):
        ax_vol.bar(x[down], vols[down], color=green_color, width=bar_width, alpha=0.65)
    ax_vol.set_xlim(-1, len(plot_df))

    # X 軸每隔約 15~20 根標示一次年月份
    if "Date" in plot_df.columns:
        date_series = pd.to_datetime(plot_df["Date"])
        tick_indices = np.arange(0, len(plot_df), max(1, len(plot_df) // 8))
        tick_labels = [date_series.iloc[i].strftime("%Y-%m-%d") for i in tick_indices]
        ax_vol.set_xticks(tick_indices)
        ax_vol.set_xticklabels(tick_labels, color=text_color, fontsize=8)

    # ── 3. 文字壓印：字體放大 20%，貼齊成交量副圖上緣，全部靠左，無底色 ──
    # 字體由原先 9.5pt 放大 20% 至 11.5pt，標題與重大標籤放大至 12pt
    stroke_effect = [withStroke(linewidth=2.8, foreground="#000000")]

    date_label = f"【量化分析日: {analysis_date_str}】"
    vcp_txt = f"• VCP 收縮振幅: {' -> '.join(str(c)+'%' for c in stock.vcp.contractions)} | 量能萎縮: {int(stock.vcp.vol_dry_ratio*100)}%"
    ict_txt = f"• ICT 2022: {'MSS破底翻成立' if stock.ict.has_mss else '結構盤整'} {'+ FVG缺口支撐' if stock.ict.fvg_zone else ''}"
    trade_txt = f"• 建議買進: {stock.vcp.pivot_price}  |  防守停損: {stock.vcp.stop_loss}  |  風報比: 1:{stock.risk_reward:.1f}"

    # y 軸位置設定在 0.28 ~ 0.20 貼齊成交量副圖上緣
    fig.text(0.08, 0.285, f"{date_label}  {trade_txt}", color="#76ff03", fontsize=11.5, fontweight="bold", path_effects=stroke_effect)
    fig.text(0.08, 0.245, vcp_txt, color="#00e5ff", fontsize=11.5, fontweight="bold", path_effects=stroke_effect)
    fig.text(0.08, 0.205, ict_txt, color="#b388ff", fontsize=11.5, fontweight="bold", path_effects=stroke_effect)

    # 若符合大飆股 DNA，壓印亮金醒目標示
    if stock.surge.is_surge:
        surge_txt = f"⭐️【符合 - 大飆股 DNA (MACD四箭頭全上 + ADX300爆發)】"
        fig.text(0.08, 0.165, surge_txt, color="#ffd700", fontsize=12.0, fontweight="bold", path_effects=stroke_effect)

    # 儲存圖片為高壓縮比輕量 WebP
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    plt.savefig(output_path, format="webp", bbox_inches="tight", facecolor=bg_color, pil_kwargs={"quality": 85})
    plt.close(fig)
    return output_path

    # 儲存圖片為高壓縮比輕量 WebP
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    plt.savefig(output_path, format="webp", bbox_inches="tight", facecolor=bg_color, pil_kwargs={"quality": 85})
    plt.close(fig)
    return output_path
