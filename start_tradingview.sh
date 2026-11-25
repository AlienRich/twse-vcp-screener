#!/usr/bin/env bash
# ==============================================================================
# TradingView Desktop 偵錯模式啟動腳本
# 用途：啟動 TradingView Desktop 並開啟 CDP 遠端偵錯通訊埠 (9222)，
#       以供 AI 助理、MCP Server 或自動化程式進行串接與控制。
# ==============================================================================

PORT="${1:-9222}"

# 檢查是否已在運行
if pgrep -f "[Tt]rading[Vv]iew.*remote-debugging-port" > /dev/null; then
  echo "[INFO] TradingView Desktop 已經在偵錯模式 (埠號: $PORT) 下運行中。"
  curl -s "http://localhost:$PORT/json/version" | python3 -m json.tool 2>/dev/null || curl -s "http://localhost:$PORT/json/version"
  exit 0
fi

# 尋找 TradingView 執行檔路徑
APP=""
LOCATIONS=(
  "/opt/TradingView/tradingview"
  "/opt/TradingView/TradingView"
  "$HOME/.local/share/TradingView/TradingView"
  "/usr/bin/tradingview"
  "/usr/local/bin/tradingview"
  "/snap/bin/tradingview"
)

for loc in "${LOCATIONS[@]}"; do
  if [ -f "$loc" ] && [ -x "$loc" ]; then
    APP="$loc"
    break
  fi
done

if [ -z "$APP" ]; then
  APP=$(which tradingview 2>/dev/null || which TradingView 2>/dev/null)
fi

if [ -z "$APP" ] || [ ! -f "$APP" ]; then
  echo "[ERROR] 找不到 TradingView 執行檔，請確認是否安裝於標準路徑 (/opt/TradingView/tradingview)。"
  exit 1
fi

echo "[INFO] 找到 TradingView 執行檔: $APP"
echo "[INFO] 正在以遠端偵錯模式啟動 (CDP Port: $PORT)..."

# 啟動 TradingView Desktop
"$APP" --remote-debugging-port=$PORT &
TV_PID=$!
echo "[INFO] 進程 PID: $TV_PID"

echo "[INFO] 等待 CDP 服務就緒..."
for i in $(seq 1 15); do
  if curl -s "http://localhost:$PORT/json/version" > /dev/null 2>&1; then
    echo "[SUCCESS] TradingView CDP 偵錯介面已就緒 (http://localhost:$PORT)！"
    curl -s "http://localhost:$PORT/json/version" | python3 -m json.tool 2>/dev/null
    exit 0
  fi
  sleep 1
done

echo "[WARN] 15 秒內未收到 CDP 回應，TradingView 可能仍在初始化載入中。"
