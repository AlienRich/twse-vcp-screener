"""
Telegram 通知推播模組 (Telegram Notifier)
=========================================
以結構化格式推播每日被挑選出的股票，
附帶挑選原因說明、個股買進/停損點與風報比。
"""

import os
import requests
from typing import List
from strategy_engine import CandidateStock


def send_telegram_alert(stocks: List[CandidateStock], date_str: str, web_url: str = ""):
    """發送 Telegram 格式化警報."""
    bot_token = os.environ.get("TELEGRAM_BOT_TOKEN")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID")

    if not bot_token or not chat_id:
        print("未設定 TELEGRAM_BOT_TOKEN 或 TELEGRAM_CHAT_ID，跳過推播。")
        return

    if not stocks:
        msg = (
            f"📊 【台股波段量化雷達】 {date_str}\n\n"
            "🛡️ 今日盤勢評估：\n"
            "全市場精選母池經 VCP 與 3 條均線 (MA50/150/200) 嚴格檢驗，"
            "今日【0 檔】符合安全進場標準。\n\n"
            "💡 建議：市場處於震盪修正階段，請耐心空倉觀望以保護資金。"
        )
    else:
        surge_count = sum(1 for s in stocks if s.surge.is_surge)
        lines = [
            f"📊 <b>【台股精選波段量化雷達 - 每日報告】</b>",
            f"📅 掃描日期：{date_str} 18:00",
            f"🎯 策略核心：從 MSCI＋前十大主動基金＋核心ETF 中，篩選符合 <b>VCP 波動收縮</b> 形態之低風險進場點，並以 <b>大飆股 DNA</b> 加持。\n",
            f"📌 <b>今日符合標的清單 (共 {len(stocks)} 檔，含 {surge_count} 檔飆股DNA)：</b>",
            "━━━━━━━━━━━━━━━━━━━━"
        ]

        for s in stocks:
            dna_badge = "⭐️ <b>【符合-大飆股DNA】</b>" if s.surge.is_surge else "🔹 VCP收斂結構"
            contractions_str = " ➔ ".join(f"{c}%" for c in s.vcp.contractions)
            stock_block = (
                f"\n🏢 <b>{s.ticker} {s.name}</b> ｜ {dna_badge}\n"
                f"  • VCP 振幅收斂: {contractions_str} (量縮: {int(s.vcp.vol_dry_ratio*100)}%)\n"
                f"  • 結構判定: {'MSS破底翻成立' if s.ict.has_mss else '高檔整理'}\n"
                f"  • <b>建議買進:</b> {s.vcp.pivot_price} 元 (突破樞紐)\n"
                f"  • <b>防守停損:</b> {s.vcp.stop_loss} 元\n"
                f"  • <b>預期目標:</b> {s.target_price} 元 ｜ <b>風報比:</b> 1:{s.risk_reward:.1f}"
            )
            lines.append(stock_block)

        if web_url:
            lines.append(f"\n🌐 <a href='{web_url}'>點此瀏覽完整高清技術線圖相簿 (GitHub Pages)</a>")

        msg = "\n".join(lines)

    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": msg,
        "parse_mode": "HTML",
        "disable_web_page_preview": False
    }

    try:
        resp = requests.post(url, json=payload, timeout=10)
        if resp.status_code == 200:
            print("Telegram 推播成功！")
        else:
            print(f"Telegram 推播失敗: {resp.text}")
    except Exception as e:
        print(f"Telegram 連線錯誤: {e}")
