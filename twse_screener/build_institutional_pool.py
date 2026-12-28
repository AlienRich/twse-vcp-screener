#!/usr/bin/env python3
"""
台股法人核心選股池自動建置腳本 (ETF 全家桶 + 主動型 ETF + MSCI 台灣 + 外資持股 >= 5%)
================================================================================
資料來源（全官方／公開即時介面，可隨時重跑更新）：
1. TWSE OpenAPI (t187ap47_L)：取得全市場「國內被動型股票 ETF (66檔)」＋「國內主動型股票 ETF (27檔)」清單
2. MoneyDJ ETF 持股明細：抓取全部 93 檔台股 ETF 與 MSCI Taiwan (EWT) 成分股，累加計算每檔個股的投信/ETF 持有家數
3. TWSE 官方「外資及陸資投資持股統計」(MI_QFIIS)：取得全體上市個股外資持股比率 (%)，篩選 >= 5%
4. TPEX OpenAPI：取得全體上櫃個股代號與名稱，精準區分 TradingView 的 TWSE: / TPEX: 前綴

輸出檔案（位於 twse_screener/data/）：
- TV_Watchlist_法人ETF外資_TOP1000.txt：排序前 1,000 檔（符合 TradingView 單一觀察清單上限，可直接匯入）
- TV_Watchlist_法人ETF外資_Part1.txt / Part2.txt（若總數 > 1,000 檔則自動分拆，1 檔不漏）
- institutional_pool_detail.csv：完整明細（代號、名稱、市場、外資持股%、被動ETF數、主動ETF數、MSCI、總得分、持有ETF清單）
"""

import csv
import json
import os
import re
import ssl
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone

OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
FOREIGN_MIN_PCT = 5.0
TV_WATCHLIST_LIMIT = 1000

CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE
HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"}


def fetch_text(url: str, timeout: int = 15) -> str:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout, context=CTX) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def fetch_json(url: str, timeout: int = 15):
    return json.loads(fetch_text(url, timeout=timeout))


def get_market_maps():
    """取得 TWSE 上市 & TPEX 上櫃 4 碼普通股清單與名稱."""
    twse_map = {}
    tpex_map = {}

    # TWSE 上市
    rows = fetch_json("https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_AVG_ALL", timeout=20)
    for r in rows:
        code = str(r.get("Code", "")).strip()
        name = str(r.get("Name", "")).strip()
        if re.fullmatch(r"[1-9]\d{3}", code):
            twse_map[code] = name

    # TPEX 上櫃
    rows_o = fetch_json("https://www.tpex.org.tw/openapi/v1/tpex_mainboard_peratio_analysis", timeout=20)
    for r in rows_o:
        code = str(r.get("SecuritiesCompanyCode", "")).strip()
        name = str(r.get("CompanyName", "")).strip()
        if re.fullmatch(r"[1-9]\d{3}", code):
            tpex_map[code] = name

    return twse_map, tpex_map


def get_twse_qfii():
    """取得 TWSE 官方外資及陸資持股比率 (%)."""
    data = fetch_json(
        "https://www.twse.com.tw/rwd/zh/fund/MI_QFIIS?response=json&selectType=ALLBUT0999",
        timeout=20,
    )
    qfii_date = data.get("date", "")
    qfii_map = {}
    for row in data.get("data", []):
        if len(row) < 8:
            continue
        code = str(row[0]).strip()
        name = str(row[1]).strip()
        if not re.fullmatch(r"[1-9]\d{3}", code):
            continue
        # row[7] = 全體外資及陸資持股比率 (%)
        pct_str = str(row[7]).replace(",", "").strip()
        try:
            pct = float(pct_str)
        except ValueError:
            pct = 0.0
        qfii_map[code] = {"name": name, "foreign_pct": pct}
    return qfii_date, qfii_map


def get_etf_lists():
    """從 TWSE OpenAPI 取得全體國內被動型股票 ETF 與主動型股票 ETF 清單."""
    etfs = fetch_json("https://openapi.twse.com.tw/v1/opendata/t187ap47_L", timeout=20)
    passive = []
    active = []
    for e in etfs:
        code = str(e.get("基金代號", "")).strip()
        ftype = str(e.get("基金類型", "")).strip()
        if ftype == "國內成分證券指數股票型基金":
            passive.append(code)
        elif ftype == "國內成分證券主動式交易所交易基金(股票)":
            active.append(code)
    return sorted(set(passive)), sorted(set(active))


def fetch_moneydj_holdings(etf_id: str):
    """抓取單一 ETF (或 EWT) 在 MoneyDJ 的成分股 4 碼代號集合."""
    url = f"https://www.moneydj.com/ETF/X/Basic/Basic0007B.xdjhtm?etfid={etf_id}"
    try:
        html = fetch_text(url, timeout=15)
        codes = set(re.findall(r"etfid=([1-9]\d{3})\.TW", html))
        return etf_id, codes
    except Exception:
        return etf_id, set()


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    print("[1/4] 取得 TWSE 上市 & TPEX 上櫃股票清單...")
    twse_map, tpex_map = get_market_maps()
    print(f"      TWSE 上市普通股: {len(twse_map)} 檔 | TPEX 上櫃普通股: {len(tpex_map)} 檔")

    print("[2/4] 取得 TWSE 官方外資持股統計 (MI_QFIIS)...")
    qfii_date, qfii_map = get_twse_qfii()
    qfii_ge5 = {c for c, v in qfii_map.items() if v["foreign_pct"] >= FOREIGN_MIN_PCT}
    print(f"      資料日期: {qfii_date} | 外資持股 >= {FOREIGN_MIN_PCT}% 上市股: {len(qfii_ge5)} 檔")

    print("[3/4] 取得全體台股被動型 + 主動型 ETF 清單並抓取成分股 + MSCI 台灣 (EWT)...")
    passive_etfs, active_etfs = get_etf_lists()
    print(f"      被動型股票 ETF: {len(passive_etfs)} 檔 | 主動型股票 ETF: {len(active_etfs)} 檔")

    tasks = [(f"{c}.TW", "passive", c) for c in passive_etfs] + \
            [(f"{c}.TW", "active", c) for c in active_etfs] + \
            [("EWT", "msci", "MSCI_EWT")]

    passive_by_stock = {}
    active_by_stock = {}
    msci_stocks = set()
    ok_passive = 0
    ok_active = 0

    with ThreadPoolExecutor(max_workers=10) as ex:
        fut_map = {ex.submit(fetch_moneydj_holdings, t[0]): t for t in tasks}
        for fut in as_completed(fut_map):
            _, kind, label = fut_map[fut]
            _, codes = fut.result()
            valid_codes = {c for c in codes if c in twse_map or c in tpex_map}
            if kind == "passive" and valid_codes:
                ok_passive += 1
                for c in valid_codes:
                    passive_by_stock.setdefault(c, []).append(label)
            elif kind == "active" and valid_codes:
                ok_active += 1
                for c in valid_codes:
                    active_by_stock.setdefault(c, []).append(label)
            elif kind == "msci":
                msci_stocks = valid_codes

    print(f"      成功抓取: 被動 ETF {ok_passive}/{len(passive_etfs)} 檔 | 主動 ETF {ok_active}/{len(active_etfs)} 檔 | MSCI 台灣 {len(msci_stocks)} 檔")
    print(f"      被動 ETF 涵蓋不重複個股: {len(passive_by_stock)} 檔 | 主動 ETF 涵蓋不重複個股: {len(active_by_stock)} 檔")

    print("[4/4] 彙整聯集選股池並輸出 TradingView 觀察清單與明細 CSV...")
    all_codes = set(passive_by_stock.keys()) | set(active_by_stock.keys()) | msci_stocks | qfii_ge5

    records = []
    for code in all_codes:
        if code in twse_map:
            market = "TWSE"
            name = twse_map[code]
        elif code in tpex_map:
            market = "TPEX"
            name = tpex_map[code]
        else:
            continue

        p_list = sorted(passive_by_stock.get(code, []))
        a_list = sorted(active_by_stock.get(code, []))
        in_msci = code in msci_stocks
        f_pct = qfii_map.get(code, {}).get("foreign_pct", 0.0)
        etf_total = len(p_list) + len(a_list)

        # 法人綜合熱度排序分（確保最核心的法人＋ETF＋MSCI＋外資標的排在最前面）
        score = etf_total * 3.0 + len(a_list) * 2.0 + (15.0 if in_msci else 0.0) + min(f_pct, 60.0) * 0.5

        records.append({
            "code": code,
            "name": name,
            "market": market,
            "tv_symbol": f"{market}:{code}",
            "foreign_pct": round(f_pct, 2),
            "passive_etf_cnt": len(p_list),
            "active_etf_cnt": len(a_list),
            "total_etf_cnt": etf_total,
            "in_msci": "Y" if in_msci else "",
            "score": round(score, 2),
            "active_etfs": " ".join(a_list[:15]),
            "passive_etfs": " ".join(p_list[:15]),
        })

    # 依法人綜合熱度降冪排序
    records.sort(key=lambda x: (-x["score"], -x["total_etf_cnt"], -x["foreign_pct"], x["code"]))

    # 讀取上一版清單計算增減異動
    csv_path = os.path.join(OUT_DIR, "institutional_pool_detail.csv")
    prev_codes = {}
    if os.path.exists(csv_path):
        try:
            with open(csv_path, "r", encoding="utf-8-sig") as f:
                for row in csv.DictReader(f):
                    prev_codes[row["code"]] = row.get("name", "")
        except Exception:
            pass

    curr_codes = {r["code"]: r["name"] for r in records}
    added = sorted(set(curr_codes.keys()) - set(prev_codes.keys()))
    removed = sorted(set(prev_codes.keys()) - set(curr_codes.keys()))

    # 1. 輸出完整明細 CSV
    fieldnames = [
        "code", "name", "market", "tv_symbol", "foreign_pct",
        "passive_etf_cnt", "active_etf_cnt", "total_etf_cnt",
        "in_msci", "score", "active_etfs", "passive_etfs"
    ]
    with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(records)

    # 2. 輸出 TradingView 觀察清單 .txt（固定最新檔 + 台灣日期版）
    tw_today = datetime.now(timezone(timedelta(hours=8))).strftime("%Y%m%d")
    top1000 = records[:TV_WATCHLIST_LIMIT]
    watchlist_body = ",".join(r["tv_symbol"] for r in top1000)

    top_txt = os.path.join(OUT_DIR, "TV_Watchlist_法人ETF外資_TOP1000.txt")
    dated_txt = os.path.join(OUT_DIR, f"{tw_today}--Watchlist_法人ETF外資_TOP1000.txt")
    for p in (top_txt, dated_txt):
        with open(p, "w", encoding="utf-8") as f:
            f.write(watchlist_body)

    if len(records) > TV_WATCHLIST_LIMIT:
        p1_txt = os.path.join(OUT_DIR, "TV_Watchlist_法人ETF外資_Part1.txt")
        p2_txt = os.path.join(OUT_DIR, "TV_Watchlist_法人ETF外資_Part2.txt")
        with open(p1_txt, "w", encoding="utf-8") as f:
            f.write(",".join(r["tv_symbol"] for r in records[:TV_WATCHLIST_LIMIT]))
        with open(p2_txt, "w", encoding="utf-8") as f:
            f.write(",".join(r["tv_symbol"] for r in records[TV_WATCHLIST_LIMIT:]))

    summary_lines = [
        f"📊 MSCI 季度換股後｜法人+ETF+外資選股池更新 ({tw_today})",
        f"• 總檔數：{len(records)} 檔（TWSE {sum(1 for r in records if r['market']=='TWSE')} / TPEX {sum(1 for r in records if r['market']=='TPEX')}）",
        f"• 來源：被動ETF {ok_passive} 檔 + 主動ETF {ok_active} 檔 + MSCI台灣 {len(msci_stocks)} 檔 + 外資≥{FOREIGN_MIN_PCT}% ({len(qfii_ge5)} 檔)",
        f"• 較前次異動：新增 {len(added)} 檔 / 剔除 {len(removed)} 檔",
    ]
    if added:
        summary_lines.append("• 新增前10：" + "、".join(f"{c}{curr_codes[c]}" for c in added[:10]))
    if removed:
        summary_lines.append("• 剔除前10：" + "、".join(f"{c}{prev_codes[c]}" for c in removed[:10]))
    summary_lines.append(f"• TradingView 匯入檔：{os.path.basename(dated_txt)}")
    summary_text = "\n".join(summary_lines)

    with open(os.path.join(OUT_DIR, "last_update_summary.txt"), "w", encoding="utf-8") as f:
        f.write(summary_text + "\n")

    # 選配：若設定 Telegram Secrets 則自動推播通知
    tg_token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    tg_chat = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if tg_token and tg_chat:
        try:
            tg_url = f"https://api.telegram.org/bot{tg_token}/sendMessage"
            payload = urllib.parse.urlencode({"chat_id": tg_chat, "text": summary_text}).encode("utf-8")
            req = urllib.request.Request(tg_url, data=payload, method="POST")
            urllib.request.urlopen(req, timeout=10, context=CTX).read()
            print("[OK] 已發送 Telegram 季度更新通知。")
        except Exception as e:
            print(f"[WARN] Telegram 推播失敗（不影響檔案產出）: {e}")

    print("=" * 75)
    print(summary_text)
    print(f"  - 日期版清單: {dated_txt} ({len(top1000)} 檔)")
    print(f"  - 完整明細 CSV: {csv_path}")
    print("\n前 15 名法人／ETF／MSCI／外資最集中標的：")
    for i, r in enumerate(records[:15], 1):
        print(f"  {i:2d}. {r['tv_symbol']:10s} {r['name']:8s} | 被動ETF:{r['passive_etf_cnt']:2d} 主動ETF:{r['active_etf_cnt']:2d} MSCI:{r['in_msci'] or '-':1s} | 外資:{r['foreign_pct']:5.1f}%")


if __name__ == "__main__":
    main()
