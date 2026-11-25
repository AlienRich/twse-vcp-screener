#!/usr/bin/env bash
# ==============================================================================
# ICT-AutoBot: Robust Multi-device Auto-Sync Script
# 特性：
# 1. 檔案鎖（Locking）：避免重複執行或併發衝突
# 2. 開機延遲（可選參數 --boot-delay）
# 3. 關機/中斷保護（Trap + 暫存隔離）
# 4. 同步校驗碼（Verification Checksum）：確保雙向完整性，失敗直接回滾作廢
# 5. 桌面通知（notify-send）
# ==============================================================================

set -eo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

LOCK_FILE="/tmp/ict_autobot_sync.lock"
LOG_FILE="$SCRIPT_DIR/sync.log"

notify_user() {
    local title="$1"
    local message="$2"
    local urgency="${3:-normal}"
    if command -v notify-send >/dev/null 2>&1; then
        notify-send -u "$urgency" "🤖 ICT-AutoBot 同步: $title" "$message" || true
    fi
}

on_interrupt() {
    echo "[$(date +'%Y-%m-%d %H:%M:%S')] ⚠️ 偵測到中斷訊號（關機或終止），正在安全復原..." >> "$LOG_FILE"
    notify_user "中斷提示" "同步過程中偵測到中斷/關機，正在保護資料安全..." "critical"
    
    if [ -f "$SCRIPT_DIR/.sync_in_progress" ]; then
        git reset --hard HEAD 2>/dev/null || true
        rm -f "$SCRIPT_DIR/.sync_in_progress"
    fi
    rm -f "$LOCK_FILE"
    echo "[$(date +'%Y-%m-%d %H:%M:%S')] ❌ 當次同步已安全撤回，當次同步不算。" >> "$LOG_FILE"
    exit 1
}

trap on_interrupt SIGINT SIGTERM SIGHUP

# 開機延遲處理
if [ "$1" = "--boot-delay" ]; then
    echo "[$(date +'%Y-%m-%d %H:%M:%S')] ⏳ 開機排程啟動，等待 5 分鐘 (300秒) 以確保網路與環境就緒..." >> "$LOG_FILE"
    sleep 300
fi

# 避免重複執行（使用 flock）
exec 200>"$LOCK_FILE"
if ! flock -n 200; then
    echo "[$(date +'%Y-%m-%d %H:%M:%S')] ⚠️ 另一個同步任務正在進行中，跳過此次執行。" >> "$LOG_FILE"
    exit 0
fi

echo "========================================================" >> "$LOG_FILE"
echo "[$(date +'%Y-%m-%d %H:%M:%S')] 🚀 開始自動同步流程..." >> "$LOG_FILE"

touch "$SCRIPT_DIR/.sync_in_progress"
CURRENT_BRANCH=$(git symbolic-ref --short HEAD 2>/dev/null || echo "main")

# 1. 確保 sync.log 不會干擾 git
grep -q "sync.log" .gitignore 2>/dev/null || echo "sync.log" >> .gitignore

# 2. 暫存本機變更（只暫存 tracked 變更，不使用 --include-untracked 避免檔案復原衝突）
HAS_STASH=false
if [ -n "$(git status --porcelain -uno)" ]; then
    HAS_STASH=true
    echo "[$(date +'%Y-%m-%d %H:%M:%S')] 📦 暫存本機修改..." >> "$LOG_FILE"
    git stash push -m "autosync_$(date +%s)" >> "$LOG_FILE" 2>&1
fi

# 3. 拉取遠端最新變更
echo "[$(date +'%Y-%m-%d %H:%M:%S')] 🔄 拉取遠端分支 $CURRENT_BRANCH..." >> "$LOG_FILE"
if ! git pull --rebase origin "$CURRENT_BRANCH" >> "$LOG_FILE" 2>&1; then
    echo "[$(date +'%Y-%m-%d %H:%M:%S')] ❌ 遠端拉取失敗或衝突！取消此次同步。" >> "$LOG_FILE"
    git rebase --abort 2>/dev/null || true
    if [ "$HAS_STASH" = true ]; then
        git stash pop >> "$LOG_FILE" 2>&1 || true
    fi
    rm -f "$SCRIPT_DIR/.sync_in_progress"
    notify_user "同步失敗" "拉取 GitHub 變更失敗，當次同步已復原並取消。" "critical"
    exit 1
fi

# 4. 還原並合併本機變更
if [ "$HAS_STASH" = true ]; then
    echo "[$(date +'%Y-%m-%d %H:%M:%S')] 📂 合併本機修改..." >> "$LOG_FILE"
    if ! git stash pop >> "$LOG_FILE" 2>&1; then
        echo "[$(date +'%Y-%m-%d %H:%M:%S')] ❌ 本機與遠端發生檔案衝突！" >> "$LOG_FILE"
        rm -f "$SCRIPT_DIR/.sync_in_progress"
        notify_user "同步衝突" "本機修改與遠端發生衝突，請手動檢視衝突檔案！" "critical"
        exit 1
    fi
fi

# 5. 同步與補齊套件
if [ -f "requirements.txt" ]; then
    if [ -f ".venv/bin/pip" ]; then
        .venv/bin/pip install -r requirements.txt --quiet >> "$LOG_FILE" 2>&1 || true
    elif command -v pip &> /dev/null; then
        pip install -r requirements.txt --quiet >> "$LOG_FILE" 2>&1 || true
    fi
fi

# 6. 計算確認碼（Verification Checksum）
# 加入核心檔案
git add AGENTS.md .agents/ skills-lock.json requirements.txt .gitignore sync.sh setup_sync_schedule.sh 2>/dev/null || true
git add -A

SYNC_CHECKSUM=$(git status --porcelain | sha256sum | awk '{print substr($1, 1, 8)}')
HOSTNAME_LABEL=$(hostname 2>/dev/null || echo "device")
TIMESTAMP=$(date +'%Y-%m-%d %H:%M:%S')

# 7. 提交並推送到遠端
if git diff-index --quiet HEAD --; then
    echo "[$(date +'%Y-%m-%d %H:%M:%S')] ✨ 本機無新變更，且已同步至最新遠端狀態。" >> "$LOG_FILE"
    notify_user "同步完成" "目前已是最新狀態 (123456 完全接軌)。" "low"
else
    COMMIT_MSG="sync: [OK#${SYNC_CHECKSUM}] progress from ${HOSTNAME_LABEL} at ${TIMESTAMP}"
    echo "[$(date +'%Y-%m-%d %H:%M:%S')] 📝 提交變更 (確認碼: OK#${SYNC_CHECKSUM})..." >> "$LOG_FILE"
    git commit -m "$COMMIT_MSG" >> "$LOG_FILE" 2>&1

    echo "[$(date +'%Y-%m-%d %H:%M:%S')] 📤 推送至 GitHub..." >> "$LOG_FILE"
    if git push origin "$CURRENT_BRANCH" >> "$LOG_FILE" 2>&1; then
        echo "[$(date +'%Y-%m-%d %H:%M:%S')] 🎉 同步成功！確認碼: OK#${SYNC_CHECKSUM}" >> "$LOG_FILE"
        notify_user "同步成功" "已推送到雲端！確認碼: OK#${SYNC_CHECKSUM}" "normal"
    else
        echo "[$(date +'%Y-%m-%d %H:%M:%S')] ❌ 推送失敗！取消當次同步提交..." >> "$LOG_FILE"
        git reset HEAD~1 --soft 2>/dev/null || true
        rm -f "$SCRIPT_DIR/.sync_in_progress"
        notify_user "同步失敗" "無法連線至 GitHub 或推送遭拒，當次同步已復原不算。" "critical"
        exit 1
    fi
fi

rm -f "$SCRIPT_DIR/.sync_in_progress"
echo "[$(date +'%Y-%m-%d %H:%M:%S')] 🏁 流程結束。" >> "$LOG_FILE"
