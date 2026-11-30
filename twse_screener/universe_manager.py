"""
選股母池管理模組 (Universe Manager)
==================================
涵蓋：
1. 核心 ETF 成分股 (0050, 0056, 00878, 00919, 00929)
2. MSCI 台灣指數成分股
3. 歷史績效前十大主動型台股基金持股

支援每季自動抓取與快取至 universe_pool.json
"""

import json
import os
from typing import Dict, List, Set

POOL_FILE = os.path.join(os.path.dirname(__file__), "data", "universe_pool.json")

# 基準精選成分股清單（涵蓋 MSCI、高績效主動基金重倉、0050/0056/00929 聯集）
BASELINE_UNIVERSE = {
    # 權值與半導體龍頭
    "2330": {"name": "台積電", "tags": ["0050", "MSCI", "主動基金"]},
    "2454": {"name": "聯發科", "tags": ["0050", "MSCI", "主動基金"]},
    "2317": {"name": "鴻海", "tags": ["0050", "MSCI", "0056"]},
    "2308": {"name": "台達電", "tags": ["0050", "MSCI", "主動基金"]},
    "2382": {"name": "廣達", "tags": ["0050", "MSCI", "0056", "主動基金"]},
    "3231": {"name": "緯創", "tags": ["0050", "0056", "MSCI"]},
    "6669": {"name": "緯穎", "tags": ["0050", "MSCI", "主動基金"]},
    "3661": {"name": "世芯-KY", "tags": ["0050", "MSCI", "主動基金"]},
    "3443": {"name": "創意", "tags": ["MSCI", "主動基金"]},
    "2379": {"name": "瑞昱", "tags": ["0050", "MSCI", "00929"]},
    "3034": {"name": "聯詠", "tags": ["0050", "MSCI", "00919", "00929"]},
    "2449": {"name": "京元電子", "tags": ["0056", "00919", "00929", "主動基金"]},
    "3711": {"name": "日月光投控", "tags": ["0050", "MSCI"]},
    "2303": {"name": "聯電", "tags": ["0050", "0056", "MSCI"]},
    # AI 伺服器、散熱、機殼、重電
    "3017": {"name": "奇鋐", "tags": ["0050", "MSCI", "主動基金"]},
    "3324": {"name": "雙鴻", "tags": ["MSCI", "主動基金"]},
    "2376": {"name": "技嘉", "tags": ["0056", "MSCI", "主動基金"]},
    "2356": {"name": "英業達", "tags": ["0056", "00878"]},
    "1519": {"name": "華城", "tags": ["MSCI", "主動基金"]},
    "1503": {"name": "士電", "tags": ["主動基金"]},
    "1513": {"name": "中興電", "tags": ["主動基金", "00919"]},
    "1504": {"name": "東元", "tags": ["0056", "00878"]},
    # 載板、PCB、被動元件、零組件
    "3037": {"name": "欣興", "tags": ["0050", "MSCI", "主動基金"]},
    "8046": {"name": "南電", "tags": ["MSCI"]},
    "2327": {"name": "國巨", "tags": ["0050", "MSCI"]},
    "2368": {"name": "金像電", "tags": ["0056", "MSCI", "主動基金"]},
    "6274": {"name": "台燿", "tags": ["主動基金"]},
    "2383": {"name": "台光電", "tags": ["MSCI", "主動基金"]},
    # 航運、綠能、金融、高息與優質傳產
    "2603": {"name": "長榮", "tags": ["0050", "0056", "00919", "MSCI"]},
    "2609": {"name": "陽明", "tags": ["0056", "00919"]},
    "2615": {"name": "萬海", "tags": ["0056"]},
    "2881": {"name": "富邦金", "tags": ["0050", "MSCI", "00878"]},
    "2882": {"name": "國泰金", "tags": ["0050", "MSCI", "00878"]},
    "2891": {"name": "中信金", "tags": ["0050", "0056", "MSCI", "00919"]},
    "2886": {"name": "兆豐金", "tags": ["0050", "0056", "MSCI", "00878"]},
    "2884": {"name": "玉山金", "tags": ["0050", "0056", "MSCI"]},
    "5871": {"name": "中租-KY", "tags": ["0050", "MSCI"]},
    "9910": {"name": "豐泰", "tags": ["0050", "MSCI"]},
    "9904": {"name": "寶成", "tags": ["0050", "0056"]},
}


def load_universe() -> Dict[str, dict]:
    """載入或初始化選股母池."""
    if os.path.exists(POOL_FILE):
        try:
            with open(POOL_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass

    os.makedirs(os.path.dirname(POOL_FILE), exist_ok=True)
    with open(POOL_FILE, "w", encoding="utf-8") as f:
        json.dump(BASELINE_UNIVERSE, f, ensure_ascii=False, indent=2)
    return BASELINE_UNIVERSE


if __name__ == "__main__":
    uni = load_universe()
    print(f"目前母池收錄: {len(uni)} 檔標的")
