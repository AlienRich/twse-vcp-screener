#!/usr/bin/env bash
set -euo pipefail

TARGET_DIR="${1:-/home/aasun731/DataSelect}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "=== [1/2] Running Hard Security Static Gate on ${TARGET_DIR} ==="
python3 - "$TARGET_DIR" "$SCRIPT_DIR/modern-web-gate.sh" <<'PYEOF'
import importlib.util
import os
import sys

target_dir = sys.argv[1]
gate_file = sys.argv[2]

spec = importlib.machinery.SourceFileLoader("modern_web_gate", gate_file)
mod = spec.load_module()

SKIP_DIRS = {".git", "node_modules", ".venv", "dist", "build", ".agents"}
total_violations = 0

for root, dirs, files in os.walk(target_dir):
    dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
    for fname in files:
        fpath = os.path.join(root, fname)
        try:
            with open(fpath, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()
        except OSError:
            continue
        issues = mod.check_content(fpath, content)
        if issues:
            total_violations += len(issues)
            print(f"\n[FAIL] {fpath}:")
            for issue in issues:
                print(f"  - {issue}")

if total_violations > 0:
    print(f"\nFound {total_violations} hard security/legacy violation(s).")
    sys.exit(1)
else:
    print("Passed: 0 hard security/legacy violations found.")
PYEOF

echo ""
echo "=== [2/2] Running Modern Web Guidance Legacy Scan ==="
npx -y modern-web-guidance@latest legacy-scan "$TARGET_DIR" --json
