#!/usr/bin/env bash
# ==============================================================================
# TradingView ICT 2022 自動發報排程啟動腳本
# ==============================================================================

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

mkdir -p "$DIR/logs"
LOG_FILE="$DIR/logs/run_$(date +%Y%m%d).log"

echo "==========================================================" >> "$LOG_FILE"
echo "[$(date '+%Y-%m-%d %H:%M:%S')] 觸發排程發報程序..." >> "$LOG_FILE"

# 檢查 TradingView 是否已在偵錯模式運行
PORT=9222
if ! curl -s "http://localhost:$PORT/json/version" > /dev/null 2>&1; then
  echo "[WARN] 偵測到 TradingView Desktop 尚未啟動或未開啟 CDP，嘗試自動拉起..." >> "$LOG_FILE"
  "$DIR/start_tradingview.sh" >> "$LOG_FILE" 2>&1
  sleep 5
fi

# 執行 60 分鐘圖 ICT 分析與發報
node "$DIR/scripts/scheduled_ict_report.js" >> "$LOG_FILE" 2>&1
EXIT_CODE=$?

if [ $EXIT_CODE -eq 0 ]; then
  echo "[$(date '+%Y-%m-%d %H:%M:%S')] 排程發報成功完成。" >> "$LOG_FILE"
else
  echo "[$(date '+%Y-%m-%d %H:%M:%S')] 排程發報過程中有錯誤 (Exit code: $EXIT_CODE)。" >> "$LOG_FILE"
fi

exit $EXIT_CODE
