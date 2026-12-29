#!/usr/bin/env python3
"""
TradingView Pine 篩選器一鍵擷取匯出工具 (CDP 9222)
==================================================
用途：
  當 TradingView Desktop 以偵錯模式開啟（./start_tradingview.sh）且右側 Pine 篩選器
  已跑出結果時，直接擷取畫面上的完整技術＋財務數值表格（自動捲動處理虛擬列表），
  並匯出為 Excel 可直接開啟的 UTF-8-SIG `.csv` 與 TradingView 觀察清單 `.txt`。

使用方式：
  python3 twse_screener/export_tv_pine_screener.py
  python3 twse_screener/export_tv_pine_screener.py --min-score 3
  python3 twse_screener/export_tv_pine_screener.py --min-score 4   # 只匯出滿分 4/4 買進訊號
"""

import argparse
import asyncio
import csv
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone

import requests
import websockets

OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
CDP_PORT = 9222

SCRAPE_JS = r"""
(async () => {
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const tbl = [...document.querySelectorAll('table')].find(t => t.getBoundingClientRect().x > 500);
  if (!tbl) return JSON.stringify({error: '找不到右側 Pine 篩選器表格，請確認已開啟 Pine 篩選器並執行「篩選」。'});

  const rawHeaders = [...tbl.querySelectorAll('thead th')].map(th => th.textContent.trim().replace(/\s+/g, ' '));
  // 去掉最右側空白設定欄
  let colCount = rawHeaders.length;
  while (colCount > 1 && rawHeaders[colCount - 1] === '') colCount--;
  const headers = rawHeaders.slice(0, colCount);

  // 找垂直捲動容器
  let sc = tbl.parentElement;
  while (sc && sc !== document.body && sc.scrollHeight <= sc.clientHeight + 5) {
    sc = sc.parentElement;
  }

  const rowMap = new Map();
  const harvest = () => {
    const trs = tbl.querySelectorAll('tbody tr');
    for (const tr of trs) {
      const tds = [...tr.querySelectorAll('td')];
      if (tds.length < 2) continue;
      const symCell = tds[0].textContent.trim().replace(/\s+/g, ' ');
      if (!symCell) continue;
      const vals = tds.slice(0, colCount).map(td => td.textContent.trim().replace(/\s+/g, ' '));
      if (!rowMap.has(symCell)) {
        rowMap.set(symCell, vals);
      }
    }
  };

  if (sc && sc.scrollHeight > sc.clientHeight + 5) {
    const origTop = sc.scrollTop;
    sc.scrollTop = 0;
    await sleep(200);
    harvest();
    const step = Math.max(250, Math.floor(sc.clientHeight * 0.65));
    for (let y = 0; y <= sc.scrollHeight + step; y += step) {
      sc.scrollTop = y;
      await sleep(120);
      harvest();
      if (sc.scrollTop + sc.clientHeight >= sc.scrollHeight - 2) break;
    }
    sc.scrollTop = origTop;
  } else {
    harvest();
  }

  return JSON.stringify({
    headers,
    rowCount: rowMap.size,
    rows: Array.from(rowMap.values())
  });
})()
"""


def get_chart_ws_url(port: int = CDP_PORT) -> str:
    resp = requests.get(f"http://127.0.0.1:{port}/json", timeout=5)
    resp.raise_for_status()
    targets = resp.json()
    for t in targets:
        if t.get("type") == "page" and "tradingview.com/chart" in t.get("url", ""):
            return t["webSocketDebuggerUrl"]
    raise RuntimeError("找不到已開啟的 TradingView 圖表分頁，請先執行 ./start_tradingview.sh")


async def cdp_eval(ws_url: str, expression: str):
    async with websockets.connect(ws_url, max_size=50 * 1024 * 1024) as ws:
        await ws.send(json.dumps({
            "id": 1,
            "method": "Runtime.evaluate",
            "params": {
                "expression": expression,
                "awaitPromise": True,
                "returnByValue": True,
            },
        }))
        while True:
            msg = json.loads(await ws.recv())
            if msg.get("id") == 1:
                if "error" in msg:
                    raise RuntimeError(f"CDP error: {msg['error']}")
                res = msg.get("result", {}).get("result", {})
                if res.get("subtype") == "error":
                    raise RuntimeError(f"JS error: {res.get('description')}")
                return res.get("value")


def parse_symbol_cell(cell: str):
    """將 '1229聯華D' 或 '2330 台積電 D' 拆成 (code, name)."""
    s = cell.strip()
    m = re.match(r"^([0-9A-Za-z]+)\s*(.*)$", s)
    if not m:
        return s, ""
    code, rest = m.group(1), m.group(2).strip()
    # 移除 TradingView 延遲報價尾碼 'D'
    if rest.endswith("D") and len(rest) > 1 and not rest[-2].isascii():
        rest = rest[:-1].strip()
    elif rest.endswith(" D"):
        rest = rest[:-2].strip()
    return code, rest


def to_float(v: str):
    if v is None:
        return None
    s = v.replace(",", "").replace("%", "").replace("—", "").replace("−", "-").strip()
    if not s or s == "-":
        return None
    try:
        return float(s)
    except ValueError:
        return None


def main():
    parser = argparse.ArgumentParser(description="從 TradingView Pine 篩選器一鍵匯出完整 CSV")
    parser.add_argument("--port", type=int, default=CDP_PORT, help="CDP 連接埠 (預設 9222)")
    parser.add_argument("--min-score", type=float, default=3.0, help="額外篩選『達成條件數 >= N』之精選檔 (預設 3)")
    args = parser.parse_args()

    os.makedirs(OUT_DIR, exist_ok=True)
    ws_url = get_chart_ws_url(args.port)
    raw_json = asyncio.run(cdp_eval(ws_url, SCRAPE_JS))
    data = json.loads(raw_json)
    if "error" in data:
        print(f"[ERROR] {data['error']}", file=sys.stderr)
        sys.exit(1)

    headers = data["headers"]
    rows = data["rows"]
    if not rows:
        print("[WARN] 未擷取到任何資料列，請確認右側 Pine 篩選器已完成掃描。")
        sys.exit(1)

    # 讀取現有市場對照（TWSE vs TPEX）方便產出 .txt 觀察清單
    market_map = {}
    detail_csv = os.path.join(OUT_DIR, "institutional_pool_detail.csv")
    if os.path.exists(detail_csv):
        with open(detail_csv, "r", encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                market_map[r["code"]] = r["market"]

    # 整理欄位：將第 0 欄「商品」拆為「代號」「名稱」
    out_headers = ["代號", "名稱"] + headers[1:]
    parsed_rows = []
    for r in rows:
        code, name = parse_symbol_cell(r[0])
        parsed_rows.append([code, name] + r[1:])

    tw_today = datetime.now(timezone(timedelta(hours=8))).strftime("%Y%m%d")

    # 1. 匯出畫面上全部擷取到的列
    all_csv = os.path.join(OUT_DIR, f"{tw_today}_PineScreener_全部結果.csv")
    with open(all_csv, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(out_headers)
        w.writerows(parsed_rows)

    print(f"[OK] 已匯出全部畫面結果：{all_csv}（共 {len(parsed_rows)} 檔 × {len(out_headers)} 欄）")

    # 2. 若包含「達成條件數」欄位，另匯出 >= min_score 的精選 CSV + TradingView 觀察清單 .txt
    score_idx = next((i for i, h in enumerate(out_headers) if "達成條件數" in h), None)
    bias_idx = next((i for i, h in enumerate(out_headers) if "55MA乖離率" in h), None)

    if score_idx is not None:
        filtered = []
        for r in parsed_rows:
            sc = to_float(r[score_idx])
            if sc is not None and sc >= args.min_score:
                filtered.append(r)

        # 依達成條件數降冪（4 排在 3 前面），同分依 55MA 乖離率升冪（剛起漲排前面）
        filtered.sort(key=lambda r: (
            -(to_float(r[score_idx]) or 0.0),
            to_float(r[bias_idx]) if (bias_idx is not None and to_float(r[bias_idx]) is not None) else 999.0,
            r[0],
        ))

        filt_csv = os.path.join(OUT_DIR, f"{tw_today}_豐足安樂_篩出名單_GE{int(args.min_score)}.csv")
        with open(filt_csv, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(out_headers)
            w.writerows(filtered)

        filt_txt = os.path.join(OUT_DIR, f"{tw_today}_豐足安樂_篩出名單_GE{int(args.min_score)}.txt")
        tv_syms = [f"{market_map.get(r[0], 'TWSE')}:{r[0]}" for r in filtered]
        with open(filt_txt, "w", encoding="utf-8") as f:
            f.write(",".join(tv_syms))

        cnt_4 = sum(1 for r in filtered if (to_float(r[score_idx]) or 0) >= 4)
        cnt_3 = len(filtered) - cnt_4
        print(f"[OK] 已匯出精選名單（達成條件數 >= {int(args.min_score)}）：{filt_csv}")
        print(f"     共 {len(filtered)} 檔（滿分 4/4 買進訊號：{cnt_4} 檔｜3/4 潛力觀察：{cnt_3} 檔）")
        print(f"[OK] TradingView 觀察清單：{filt_txt}")
        print("\n前 15 檔（依達成條件數 ↓、55MA乖離率 ↑ 排序）：")
        for i, r in enumerate(filtered[:15], 1):
            sc_v = r[score_idx]
            bias_v = r[bias_idx] if bias_idx is not None else "-"
            pe_idx = next((idx for idx, h in enumerate(out_headers) if h == "P/E"), None)
            roe_idx = next((idx for idx, h in enumerate(out_headers) if "ROE" in h), None)
            pe_v = r[pe_idx] if pe_idx is not None else "-"
            roe_v = r[roe_idx] if roe_idx is not None else "-"
            print(f"  {i:2d}. {r[0]} {r[1]:8s} | 條件:{sc_v:4s} | 55MA乖離:{bias_v:>6s}% | P/E:{pe_v:>6s} | ROE:{roe_v:>6s}%")


if __name__ == "__main__":
    main()
