#!/usr/bin/env bash
# ==============================================================================
# 設定 10:30、13:45 排程 (Crontab)
# ==============================================================================

SCRIPT_PATH="/home/aasun731/DataSelect/run_scheduled_analysis.sh"
LOG_PATH="/home/aasun731/DataSelect/logs/cron.log"

CRON_JOB_1="30 10 * * 1-5 $SCRIPT_PATH >> $LOG_PATH 2>&1"
CRON_JOB_2="45 13 * * 1-5 $SCRIPT_PATH >> $LOG_PATH 2>&1"

# 取得現有 crontab，移除舊有的相同任務
CURRENT_CRON=$(crontab -l 2>/dev/null | grep -v "run_scheduled_analysis.sh")

# 寫入新 crontab
(
  echo "$CURRENT_CRON"
  echo "# TradingView ICT 2022 自動發報 (10:30, 13:45 週一至週五)"
  echo "$CRON_JOB_1"
  echo "$CRON_JOB_2"
) | sed '/^$/N;/^\n$/D' | crontab -

echo "[SUCCESS] Crontab 排程設定完成！目前排程清單："
crontab -l
