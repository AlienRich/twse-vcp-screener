# Modern Web Guidance & Secure Coding Mandatory Rules

All web frontend (HTML, CSS, JavaScript, TypeScript, Web Components, SPA frameworks) and Chrome Extension development in this workspace MUST strictly comply with **Modern Web Guidance** and the following hard security and platform standards.

## 1. Mandatory Pre-Implementation Lookup (`modern-web-guidance`)

Before authoring, refactoring, or reviewing any HTML, CSS, or client-side JavaScript/TypeScript code:
1. **Execute `modern-web-guidance` First**: You MUST consult the `modern-web-guidance` skill (`npx -y modern-web-guidance@latest search "<query>"` and `retrieve "<id>"`) before writing code. Never rely solely on model training weights for web UI, layout, form validation, animation, date/time, or browser security APIs.
2. **Browser Compatibility Baseline**:
   - **Baseline Widely Available** features are the mandatory default over legacy libraries or manual JS workarounds.
   - For features that are **Newly Available** or have limited support, you MUST implement the official fallback pattern specified in the retrieved `modern-web-guidance` guide.
3. **Disclosure Requirement**: Every response that generates or modifies web frontend code MUST end with a `### Modern Web Guidance` section listing the retrieved guide `<id>`s applied (including `security` and `privacy` guides where relevant).

## 2. Hard Information Security Gates (Zero-Tolerance)

The following secure coding rules are strictly enforced (and gated by `.agents/hooks.json`):

- **No Dynamic Code Execution**:
  - NEVER use `eval()`, `new Function()`, or string arguments to `setTimeout()` / `setInterval()`.
  - In Chrome Extensions, dynamic execution is only permitted inside sandboxed iframes (`sandbox.pages` in `manifest.json`) communicating via origin-validated `postMessage`.
- **DOM XSS Prevention (`sanitize-untrusted-html` & `trusted-types`)**:
  - NEVER assign untrusted or dynamic strings directly to `.innerHTML`, `.outerHTML`, `insertAdjacentHTML()`, or `document.write()`.
  - Use `.textContent` for plain text, the native Sanitizer API (`element.setHTML()`), or enforce **Trusted Types** (`trustedTypes.createPolicy`) paired with CSP (`require-trusted-types-for 'script'`).
- **Authentication & Cryptography (`passkeys`, `client-side-encryption`, `digital-signatures`)**:
  - Use **WebAuthn / Passkeys** for modern authentication and sensitive-action reauthentication.
  - Use the native **Web Cryptography API** (`crypto.subtle`) for client-side encryption and digital signatures; never roll custom cryptography or use deprecated hashes (`MD5`, `SHA-1`) for security.
- **Origin Validation & Network Controls (`validate-origins`, `secure-external-subresources`, `restrict-outbound-connections`)**:
  - Always validate `event.origin` using strict URL/Origin parsing (never substring/regex matching) in `window.addEventListener('message', ...)`.
  - Third-party `<script>` and `<link rel="stylesheet">` tags loaded from external CDNs MUST include Subresource Integrity (`integrity="sha384-..."` and `crossorigin="anonymous"`).
- **Chrome Extensions (`chrome-extensions`)**:
  - **Manifest V3 Only**: `"manifest_version": 2` is strictly prohibited.
  - Follow least-privilege permissions; never request `<all_urls>` when scoped `host_permissions` or `activeTab` suffice.

## 3. Modern Platform Replacements Over Legacy Patterns

- **UI Overlays & Dialogs**: Use native `<dialog>` (`showModal()`, `closedby`) and the **Popover API** (`popover`, `commandfor`) with CSS Anchor Positioning instead of custom JS modal/portal wrappers.
- **Dates & Timezones**: Use `Temporal` and `Intl.DurationFormat` / `Intl.DateTimeFormat` for timezone-safe and DST-safe calculations instead of legacy mutable `Date` hacks.
- **Performance & Responsiveness**: Yield long main-thread tasks using `scheduler.yield()`, optimize LCP/INP using `fetchpriority`, `content-visibility`, and native lazy loading.

---

# Trading Strategy Engineering Mandatory Auto-Load Rule

Whenever a conversation or task involves **trading strategies, Pine Script, TradingView charts/backtesting, technical indicators, entry/exit/stop-loss logic, filter evaluation, or quantitative performance auditing**:

1. **Mandatory Skill Auto-Load**: You MUST immediately read and follow `/home/aasun731/DataSelect/.agents/skills/trading-strategy-engineering/SKILL.md` before designing, modifying, backtesting, or reviewing any strategy code.
2. **Enforce Dual-Role Audit**:
   - **Code Reviewer**: Verify non-repainting, explicit `goLong`/`goShort` mutual exclusion, `strategy.position_avg_price` anchoring, bar-0 stop placement, inverted-stop breakeven guard, `extremePrice := na` initialization, and full-path `stopOK` coverage.
   - **Quant Strategy Auditor**: Verify one-variable A/B testing, multi-symbol × multi-timeframe benchmarking, real fee/slippage stress tests, year-by-year price-weighting stability, gap tail risk, slot-crowding effects, and full regression re-tests after any code change.
