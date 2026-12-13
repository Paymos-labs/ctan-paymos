# Changelog

All notable changes to the `paymos` LaTeX2e package (`ctan-paymos`) are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-12-13

### Added
- Initial CTAN release of the official Paymos LaTeX2e package (`paymos.sty`, requires LaTeX2e >= 2022-06-01, LPPL 1.3c).
- `\paymossetup{...}` and package load options for `theme` (`light` | `dark`), `label`, `currency` (default currency fallback), `token`, `network`, `qr`, `qrheight`, and `width` with eager dimension validation.
- `\paymosamount{<amount>}{<currency>}` with compile-time validation of all 45 Paymos ISO 4217 fiat currencies (`0`, `2`, and `3` minor-unit decimals) and 5 settlement crypto assets (`USDT`, `USDC`, `USD1`, `DAI` at `2` decimals; gold-backed `XAUT` at `6` decimals).
- `\paymosbadge{<token>}[<network>]` with strict validation of all 5 Paymos assets, 13 mainnet deposit networks (including Merchant API aliases `TRC20`, `ERC20`, `BEP20`, `BNB`, `BNB Smart Chain`, `AVAX`, `SOL`), and asset-to-network acceptance compatibility.
- `\paymoslink[<label>]{<url>}` with catcode-safe RFC 3986 `%`-encoding and `#fragment` URL capture, enforcing strict `https://` URLs (TCP ports `1..65535`, zero spaces/control characters/userinfo/secret keys), with optional `hyperref` support and breakable monospace fallback.
- `\paymospaymentbox[<options>]{<invoice-id>}{<amount>}{<currency>}{<checkout-url>}` rendering commercial-invoice-ready light and dark payment blocks with printable-ASCII invoice references, strictly positive invoice amounts, optional `xcolor` and `hyperref` integration, and clamped clickable vector QR codes via `qrcode`.
- Complete documentation (`paymos.tex` and compiled `paymos.pdf`), deterministic CTAN archive builder (`scripts/build_ctan_zip.py`), and automated positive/negative `pdflatex` + `lualatex` + `xelatex` test suite.
