#!/usr/bin/env bash
# ==============================================================================
# ICT-AutoBot: 排程設定安裝腳本 (setup_sync_schedule.sh)
# 在新電腦或當前電腦上執行一次，自動設定 crontab 背景同步排程
# ==============================================================================

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SYNC_CMD="$SCRIPT_DIR/sync.sh"

chmod +x "$SYNC_CMD"

# 確保 log 檔存在
touch "$SCRIPT_DIR/sync.log"

echo "🔧 正在為您設定自動同步排程 (Crontab)..."

# 暫存現有 crontab（排除本專案舊有的 sync 規則，避免重複加入）
TEMP_CRON=$(mktemp)
crontab -l 2>/dev/null | grep -v "$SYNC_CMD" > "$TEMP_CRON" || true

# 加入排程規則：
# 1. 開機後 5 分鐘執行一次 (@reboot 延遲 300 秒)
# 2. 每天 16:30, 21:30, 23:30 執行
cat << EOF >> "$TEMP_CRON"
# === ICT-AutoBot Auto-Sync Schedule ===
@reboot DISPLAY=:0 $SYNC_CMD --boot-delay >> $SCRIPT_DIR/sync.log 2>&1
30 16 * * * DISPLAY=:0 $SYNC_CMD >> $SCRIPT_DIR/sync.log 2>&1
30 21 * * * DISPLAY=:0 $SYNC_CMD >> $SCRIPT_DIR/sync.log 2>&1
30 23 * * * DISPLAY=:0 $SYNC_CMD >> $SCRIPT_DIR/sync.log 2>&1
# ======================================
EOF

# 套用新的 crontab
crontab "$TEMP_CRON"
rm -f "$TEMP_CRON"

echo "✅ 排程設定完成！"
echo "已排定以下時段背景自動同步："
echo "  1. 開機後 5 分鐘"
echo "  2. 每天 16:30（上班收尾）"
echo "  3. 每天 21:30（家裡第一階段）"
echo "  4. 每天 23:30（就寢收尾）"
echo "  * 若時間過後電腦未開機，cron 本身特性即自動跳過，不會補跑舊任務。"
echo "  * 若同步遇到關機中斷或失敗，將自動撤回，當次同步不作數。"
echo "  * 每次成功同步皆附帶 8 碼確認碼 (如 OK#a1b2c3d4)。"
