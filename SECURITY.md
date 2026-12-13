# Security Policy

## Reporting a Vulnerability

If you discover a security issue in the `paymos` LaTeX2e package (`ctan-paymos`), please report it privately to **security@paymos.io** instead of opening a public issue.

Please include:

- A description of the issue and affected file(s)
- Minimal `.tex` reproduction snippet
- TeX engine (`pdflatex`, `lualatex`, `xelatex`) and TeX Live / MiKTeX version

## Compile-Time Security & Validation Guarantees

1. **Zero Shell Execution:** `paymos.sty` never invokes `\write18`, external commands, or network requests during compilation.
2. **Strict HTTPS Checkout URLs (Catcode-Safe):** `\paymoslink` and `\paymospaymentbox` capture URLs with normalized catcodes (supporting RFC 3986 `%`-encoding and `#fragment` without truncation or `##` doubling) and fail closed via `\PackageError{paymos}` on empty URLs, non-`https://` schemes (`http://`, `javascript:`, `file:`, `data:`), single-label hosts (`localhost`), invalid TCP ports (`0` or `>= 65536`), credentials in authority (`user:pass@host`), whitespace, control characters, and unsafe delimiters (`"`, `<`, `>`, `\`, `{`, `}`, `|`, `^`, `` ` ``).
3. **Secret Key Leak Prevention:** URLs containing Paymos secret, payout, or webhook signing key prefixes (`sk_live_`, `sk_test_`, `rk_live_`, `rk_test_`, `rs_live_`, `rs_test_`, `whsec_`) are rejected at compile time so merchants cannot accidentally publish private keys inside distributed PDFs.
4. **Canonical Asset, Network, Invoice ID, and Precision Enforcement:** Currency codes, decimal precision (non-negative on `\paymosamount`, strictly positive on `\paymospaymentbox`), printable-ASCII invoice references, crypto asset tickers, mainnet networks (including Merchant API aliases), and TeX dimensions (`qrheight`, `width`) are strictly checked at compile time before a PDF invoice is issued to a customer.
5. **Server-Side Payment Verification:** PDF payment blocks and QR codes direct payers to Paymos Hosted Checkout (`https://checkout.paymos.io/invoice/<id>`). Always fulfill orders only after verifying signed `invoice.paid` webhooks on your server — see [Paymos Documentation](https://paymos.io/docs/overview).
