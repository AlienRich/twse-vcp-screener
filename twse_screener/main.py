"""
每日全自動掃描器 (Main Scanner Pipeline)
=====================================
1. 讀取 Universe Pool (MSCI + 頂尖主動基金 + 核心 ETF)
2. 抓取近 300 天日 K 線 (以 yfinance / TWSE 備援)
3. 執行 VCP + 3條均線 + ICT + 大飆股 DNA 運算
4. 繪製高壓縮 WebP 圖表 (壓印靠左 30% 無底色文字)
5. 輸出 docs/data/latest_scan.json 供前端讀取
6. 發送 Telegram 結構化推播
"""

import json
import os
import sys
from datetime import datetime, date, timedelta
from typing import List
import pandas as pd
import requests

from universe_manager import load_universe
from strategy_engine import (
    analyze_vcp, analyze_ict, analyze_surge_dna, CandidateStock
)
from chart_generator import generate_chart
from telegram_notifier import send_telegram_alert


import requests
import json
import numpy as np
import pandas as pd
from datetime import datetime, timedelta

def apply_backward_adjustment_finmind(df: pd.DataFrame, ticker: str) -> pd.DataFrame:
    """從 FinMind 取得除權息事件並套用精確 Backward Adjustment (還原權值)."""
    if df.empty:
        return df

    div_url = "https://api.finmindtrade.com/api/v4/data"
    params = {
        "dataset": "TaiwanStockDividend",
        "data_id": ticker,
        "start_date": (datetime.today() - timedelta(days=400)).strftime("%Y-%m-%d")
    }
    event_map = {}
    try:
        r = requests.get(div_url, params=params, timeout=5)
        if r.status_code == 200:
            for item in r.json().get("data", []):
                # 現金股利除息日
                ex_cash_date = item.get("CashExDividendTradingDate")
                cash_div = float(item.get("CashEarningsDistribution", 0.0) or 0.0) + float(item.get("CashStatutorySurplus", 0.0) or 0.0)
                # 股票股利除權日
                ex_stock_date = item.get("StockExDividendTradingDate")
                stock_div = float(item.get("StockEarningsDistribution", 0.0) or 0.0)
                
                if ex_cash_date and cash_div > 0:
                    d = pd.to_datetime(ex_cash_date)
                    event_map[d] = event_map.get(d, [0.0, 1.0])
                    event_map[d][0] += cash_div
                if ex_stock_date and stock_div > 0:
                    d = pd.to_datetime(ex_stock_date)
                    split_ratio = 1.0 + (stock_div / 10.0)
                    event_map[d] = event_map.get(d, [0.0, 1.0])
                    event_map[d][1] *= split_ratio
    except Exception:
        pass

    # 若無除權息事件，還原價即原始價
    if not event_map:
        df["Adj_Open"] = df["Open"]
        df["Adj_High"] = df["High"]
        df["Adj_Low"] = df["Low"]
        df["Adj_Close"] = df["Close"]
        df["Adj_Volume"] = df["Volume"]
        return df

    # 計算累積還原因子
    dates = pd.to_datetime(df["Date"]).values
    closes = df["Close"].values.astype(np.float64)
    factors = np.ones(len(dates))
    date_idx = {pd.Timestamp(d).normalize(): i for i, d in enumerate(dates)}

    for ex_date, (dividend, split_ratio) in sorted(event_map.items()):
        ex_ts = pd.Timestamp(ex_date).normalize()
        # 尋找除權息日前最後一個交易日 (前一日收盤價需做調整)
        match_idx = [i for d, i in date_idx.items() if d < ex_ts]
        if match_idx:
            idx = max(match_idx)
            if closes[idx] > 0:
                adj_factor = (closes[idx] - dividend) / closes[idx] / split_ratio
                factors[:idx + 1] *= adj_factor

    df["Adj_Open"] = np.round(df["Open"] * factors, 2)
    df["Adj_High"] = np.round(df["High"] * factors, 2)
    df["Adj_Low"] = np.round(df["Low"] * factors, 2)
    df["Adj_Close"] = np.round(df["Close"] * factors, 2)
    df["Adj_Volume"] = df["Volume"]
    return df


def fetch_stock_data(ticker: str) -> pd.DataFrame:
    """優先使用 FinMind 取得乾淨日 K 線並套用 Backward Adjustment 還原權值."""
    start_date = (datetime.today() - timedelta(days=280)).strftime("%Y-%m-%d")
    
    finmind_url = "https://api.finmindtrade.com/api/v4/data"
    params = {
        "dataset": "TaiwanStockPrice",
        "data_id": ticker,
        "start_date": start_date
    }
    try:
        r = requests.get(finmind_url, params=params, timeout=8)
        if r.status_code == 200:
            raw_data = r.json().get("data", [])
            if len(raw_data) >= 80:
                df = pd.DataFrame(raw_data)
                df["Date"] = pd.to_datetime(df["date"])
                df["Open"] = df["open"].astype(float)
                df["High"] = df["max"].astype(float)
                df["Low"] = df["min"].astype(float)
                df["Close"] = df["close"].astype(float)
                df["Volume"] = df["Trading_Volume"].astype(float)
                df = apply_backward_adjustment_finmind(df, ticker)
                return df[["Date", "Open", "High", "Low", "Close", "Volume", "Adj_Open", "Adj_High", "Adj_Low", "Adj_Close", "Adj_Volume"]]
    except Exception as e:
        print(f"[{ticker}] FinMind 連線提示: {e}")

    # 2. 備援：Yahoo Finance 原生 v8 端點 (加上適配 Header)
    for ext in [".TW", ".TWO"]:
        symbol = f"{ticker}{ext}"
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range=1y&interval=1d"
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
        try:
            resp = requests.get(url, headers=headers, timeout=6)
            if resp.status_code == 200:
                data = resp.json()
                result = data.get("chart", {}).get("result", [{}])[0]
                timestamps = result.get("timestamp", [])
                quote = result.get("indicators", {}).get("quote", [{}])[0]
                if timestamps and quote.get("close"):
                    df = pd.DataFrame({
                        "Date": pd.to_datetime(timestamps, unit="s"),
                        "Open": quote.get("open"),
                        "High": quote.get("high"),
                        "Low": quote.get("low"),
                        "Close": quote.get("close"),
                        "Volume": quote.get("volume")
                    }).dropna().reset_index(drop=True)
                    df["Adj_Open"] = df["Open"]
                    df["Adj_High"] = df["High"]
                    df["Adj_Low"] = df["Low"]
                    df["Adj_Close"] = df["Close"]
                    df["Adj_Volume"] = df["Volume"]
                    if len(df) >= 80:
                        return df
        except Exception:
            continue

    print(f"[{ticker}] 無法取得行情資料")
    return pd.DataFrame()


def run_pipeline():
    today_str = date.today().strftime("%Y-%m-%d")
    print(f"🚀 開始執行每日波段量化掃描: {today_str} ...")

    universe = load_universe()
    print(f"📦 載入精選母池: 共 {len(universe)} 檔標的")

    charts_dir = os.path.join(os.path.dirname(__file__), "docs", "charts")
    os.makedirs(charts_dir, exist_ok=True)

    qualified_stocks: List[CandidateStock] = []
    json_output_list = []

    for ticker, info in universe.items():
        name = info["name"]
        print(f"🔍 掃描分析 {ticker} {name} ...", end=" ")

        df = fetch_stock_data(ticker)
        if df.empty or len(df) < 120:
            print("跳過 (資料不足)")
            continue

        # 1. 檢驗 VCP 形態與 3 條均線 (MA50/150/200)
        vcp_res = analyze_vcp(df)
        if not vcp_res.is_valid:
            print("不符合 VCP 形態")
            continue

        # 2. 檢驗 ICT 結構與大飆股 DNA
        ict_res = analyze_ict(df)
        surge_res = analyze_surge_dna(df)

        # 計算風報比 (預期目標設為前波高點或 1.25 倍)
        current_close = float(df["Adj_Close"].iloc[-1])
        risk = vcp_res.pivot_price - vcp_res.stop_loss
        if risk <= 0:
            risk = current_close * 0.04  # 預設 4% 風險

        target = vcp_res.pivot_price + (risk * 3.2)  # 目標設定在風報比 1:3.2
        rr_ratio = (target - vcp_res.pivot_price) / risk

        candidate = CandidateStock(
            ticker=ticker,
            name=name,
            close=current_close,
            vcp=vcp_res,
            ict=ict_res,
            surge=surge_res,
            risk_reward=round(rr_ratio, 1),
            target_price=round(target, 1),
            tags=info.get("tags", [])
        )
        qualified_stocks.append(candidate)
        print(f"✅ 符合 VCP! {'(⭐️ 大飆股DNA)' if surge_res.is_surge else ''}")

        # 3. 繪製圖表 (WebP 格式，150 根，字體放大 20% 貼齊成交量上緣)
        chart_filename = f"{ticker}_{today_str}.webp"
        chart_path = os.path.join(charts_dir, chart_filename)
        generate_chart(df, candidate, chart_path, scan_date=today_str)

        json_output_list.append({
            "ticker": ticker,
            "name": name,
            "close": current_close,
            "pivot_price": candidate.vcp.pivot_price,
            "stop_loss": candidate.vcp.stop_loss,
            "risk_reward": candidate.risk_reward,
            "is_surge": candidate.surge.is_surge,
            "chart_url": f"charts/{chart_filename}",
            "tags": candidate.tags
        })

    # 4. 輸出 JSON 供前端讀取
    output_data = {
        "date": today_str,
        "count": len(qualified_stocks),
        "stocks": json_output_list
    }
    json_path = os.path.join(os.path.dirname(__file__), "docs", "data", "latest_scan.json")
    os.makedirs(os.path.dirname(json_path), exist_ok=True)
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(output_data, f, ensure_ascii=False, indent=2)

    print(f"\n🎉 掃描完成！今日共挑選出 {len(qualified_stocks)} 檔符合 VCP 形態。")

    # 5. Telegram 推播
    web_url = os.environ.get("GITHUB_PAGES_URL", "")
    send_telegram_alert(qualified_stocks, today_str, web_url)


if __name__ == "__main__":
    run_pipeline()
