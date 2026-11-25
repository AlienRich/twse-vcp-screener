#!/usr/bin/env python3
"""
Antigravity PreToolUse Security & Modern Web Gate.
Blocks write_file / edit_file calls on web frontend & Chrome Extension files
when hard security or legacy violations are detected.
"""
import json
import os
import re
import sys

WEB_EXTENSIONS = {
    ".html", ".htm", ".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx", ".vue", ".svelte"
}


def check_content(path: str, content: str) -> list[str]:
    violations = []
    basename = os.path.basename(path)
    _, ext = os.path.splitext(basename.lower())

    # 1. Chrome Extension Manifest V2 check
    if basename == "manifest.json":
        if re.search(r'"manifest_version"\s*:\s*2\b', content):
            violations.append(
                "[Chrome Extensions] Manifest V2 is prohibited. Use \"manifest_version\": 3."
            )

    if ext not in WEB_EXTENSIONS:
        return violations

    # 2. Dynamic code execution (eval / new Function)
    if re.search(r'\beval\s*\(', content) or re.search(r'\bnew\s+Function\s*\(', content):
        violations.append(
            "[Security: CSP/Code Execution] Dynamic code execution via eval() or new Function() is prohibited."
        )

    # 3. Legacy document.write / writeln
    if re.search(r'\bdocument\.write(?:ln)?\s*\(', content):
        violations.append(
            "[Security: DOM XSS] document.write() is prohibited. Use modern DOM APIs or setHTML()."
        )

    # 4. Unsafe innerHTML / outerHTML assignment without Trusted Types or Sanitizer
    if re.search(r'\.\s*(?:innerHTML|outerHTML)\s*\+?=', content):
        if not re.search(r'(?:trustedTypes|createPolicy|DOMPurify\.sanitize|setHTML)', content):
            violations.append(
                "[Security: sanitize-untrusted-html / trusted-types] Direct .innerHTML/.outerHTML assignment detected without Trusted Types or Sanitizer API. Use .textContent, element.setHTML(), or a Trusted Types policy."
            )

    # 5. Inline javascript: pseudo-protocol in HTML attributes
    if re.search(r'(?:href|src|action)\s*=\s*["\']\s*javascript:', content, re.IGNORECASE):
        violations.append(
            "[Security: XSS] Inline 'javascript:' URLs are prohibited. Use event listeners or declarative invoker commands (commandfor)."
        )

    return violations


def main() -> None:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        print(json.dumps({"decision": "allow"}))
        return

    tool_call = payload.get("toolCall") or {}
    tool_name = tool_call.get("name", "")
    args = tool_call.get("args") or {}

    if tool_name not in ("write_file", "edit_file"):
        print(json.dumps({"decision": "allow"}))
        return

    target_path = args.get("Path") or ""
    content = args.get("Content") or args.get("Replacement") or ""

    violations = check_content(target_path, content)
    if violations:
        reason = (
            "Blocked by Modern Web & Security Hard Gate (.agents/hooks.json):\n- "
            + "\n- ".join(violations)
            + "\nConsult `modern-web-guidance` (e.g., `sanitize-untrusted-html`, `trusted-types`, `chrome-extensions`) and refactor before writing."
        )
        print(json.dumps({"decision": "deny", "reason": reason}))
    else:
        print(json.dumps({"decision": "allow"}))


if __name__ == "__main__":
    main()
