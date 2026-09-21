# Focused preview regression checks

All tooling in `scripts/` is excluded from the published website by the existing `_config.yml`.

- `node --test scripts/preview.test.mjs`: zero-dependency policy and animation-order contracts.
- `python scripts/preview-regressions.py --output <absolute-path-outside-site.json>`: requires Python Playwright and installed Chrome at the path in the script. Uses a fresh headless context per scenario. No real network requests are allowed: every request is fulfilled by a local fixture or aborted, and all external non-read methods are rejected except explicitly fulfilled test fixtures. No production form submission or analytics ingestion occurs.
- Optional `--gsap-fixture <local-file>` exercises real GSAP entrance and reduced-motion behavior. The fixture must exactly match the page's pinned SHA384 hash, checked before use. Without it, the suite still tests slow/blocked CDN behavior; real-library entrance cases are omitted, not reported as passes.
- `node scripts/check-sri.mjs`: existing live-CDN GET-only hash check.

The browser tests cover confirmation spoofing, blocked storage reads/writes, actual CAPTCHA BFCache restoration, duplicate-send locking, validation focus, stalled response-body timeout/retry, AJAX success/decline/reload/send-another, recoverable 422/network errors, manual URL context, optional CDN stalls, all public CSP policies, and an altered-module SRI negative/positive control.

The timeout mutation control deliberately reintroduces early watchdog clearing in memory and asserts the original hang. It asserts its replacement matched, so it cannot silently become a no-op. The original audit's one-line positive control passed during the pre-repair baseline and is retained in external receipts. The frozen audit is never written. The 30-second production timer is accelerated to 120 ms only inside the test context. Script/transport CSP testing injects a harmless synthetic beacon at the real permitted script origin and mocks same-origin `/cdn-cgi/rum`; it does not certify production Cloudflare configuration.

No-JS boundary: the static index meta-refresh has a literal destination and cannot read/copy incoming query parameters. JavaScript manual switches preserve query and fragment; no no-JS query/fragment guarantee is made.

Do not serve the repository with a generic directory server for user review: it exposes housekeeping files and leaves a live Formspree action. The implementation task provides a separate loopback-only public-file-allowlisted launcher with a visible simulation banner, mocked RSVP action and restrictive response CSP. Preview-only behavior is outside production assets.
