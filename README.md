# Paymos for LaTeX (`paymos`)

Official LaTeX2e package for [Paymos](https://paymos.io), enabling commercial invoices, billing statements, proposals, academic sponsorship pages, and technical PDFs to embed validated crypto payment blocks, formatted multi-currency invoice amounts, asset/network badges, and clickable HTTPS checkout links with optional vector QR codes.

Paymos is a custodial crypto payment processor accepting **4 stablecoins** (`USDT`, `USDC`, `USD1`, `DAI`) and **1 gold-backed real-world asset** (`XAUT`) across **13 mainnet deposit networks** (**11 networks for withdrawals**; `NEAR` and `Sui` are deposit-only) with invoice pricing in **45 ISO 4217 fiat currencies**.

## Features

- **Zero mandatory external dependencies:** Built purely on the modern LaTeX2e kernel (`>= 2022-06-01`, `expl3`/`l3keys`/`\ProcessKeyOptions`). Compiles cleanly under `pdflatex`, `lualatex`, and `xelatex`.
- **Automatic optional integrations (load-order independent):**
  - `xcolor` — activates Paymos light and dark brand themes and gold-accented `XAUT` badges.
  - `hyperref` — converts checkout labels and QR codes into clickable PDF hyperlinks (both with and without `xcolor`).
  - `qrcode` — embeds clamped vector QR codes on a guaranteed white quiet-zone pad (including inside dark-themed payment boxes).
- **Compile-time fail-closed validation (`\PackageError{paymos}`):**
  - Validates all **45 Paymos ISO 4217 fiat currencies** (`0` decimals: `JPY`, `KRW`, `VND`, `CLP`; `3` decimals: `BHD`, `KWD`; `2` decimals: remaining 39) and **5 crypto settlement assets** (`USDT`, `USDC`, `USD1`, `DAI` at `2` decimals; `XAUT` at `6` decimals), with default currency fallback from `\paymossetup{currency=...}` when `{}` is passed.
  - Enforces non-negative ASCII numeric syntax (`>= 0` on `\paymosamount`, strictly `> 0` on `\paymospaymentbox`) and exact decimal precision.
  - Accepts both display network names and official Paymos Merchant API network codes (`TRC20`, `ERC20`, `BEP20`, `BNB`, `BNB Smart Chain`, `AVAX`, `SOL`, etc.), validating asset-to-network acceptance compatibility.
  - Captures checkout URLs and invoice IDs with normalized catcodes so RFC 3986 percent-encoding (`%20`, `%3A`) and `#fragment` URLs work verbatim, while rejecting `http://`, `javascript:`, `file:`, `data:`, userinfo (`user@host`), out-of-range TCP ports (`0`, `>= 65536`), spaces, control characters, and embedded Paymos secret/payout/webhook keys (`sk_*`, `rk_*`, `rs_*`, `whsec_*`).

## Installation

### TeX Live / MiKTeX (via CTAN)

Once installed from CTAN via your TeX package manager:

```bash
tlmgr install paymos
```

### Manual Installation

Copy `paymos.sty` into your document directory or your local TDS tree (`texmf-local/tex/latex/paymos/paymos.sty`) and refresh the filename database (`mktexlsr` / `texhash`).

## Quick Start

```latex
\documentclass{article}
\usepackage{xcolor}    % Optional: Paymos light & dark brand themes
\usepackage{qrcode}    % Optional: vector QR code inside payment boxes
\usepackage{paymos}
\usepackage{hyperref}  % Optional: clickable checkout links (any load order)

\paymossetup{
  theme=light,
  currency=USD,
  qr=true,
  qrheight=2.2cm,
  label={Pay invoice with crypto}
}

\begin{document}

Total due: \paymosamount{250.00}{USD}
(also accepts \paymosbadge{USDT}[TRC20], \paymosbadge{USDC}[Arbitrum],
or gold-backed \paymosbadge{XAUT}[ERC20]).

Direct link: \paymoslink[Open Paymos Checkout]{https://checkout.paymos.io/invoice/inv_01JXYZ?memo=Order%2042#pay}

\paymospaymentbox[token=USDT, network=TRC20]{INV-2026-0042}{250.00}{}{https://checkout.paymos.io/invoice/inv_01JXYZ}

\end{document}
```

## Public Commands

| Command | Description |
| --- | --- |
| `\paymossetup{<options>}` | Configure defaults: `theme` (`light` \| `dark`), `label`, `currency`, `token`, `network`, `qr` (`true` \| `false`), `qrheight` (positive dimension, default `2.2cm`), `width` (`> 2cm`, default `\linewidth`). Also accepted as `\usepackage[...]{paymos}` options. |
| `\paymosamount{<amount>}{<currency>}` | Validate `<currency>` (or fall back to `\paymossetup{currency=...}` when `{}` is passed) against 45 ISO 4217 fiat codes + 5 crypto assets and enforce exact non-negative decimal precision, rendering `<amount> <currency>` on a non-breaking line. |
| `\paymosbadge{<token>}[<network>]` | Validate `<token>` (`USDT`, `USDC`, `USD1`, `DAI`, `XAUT`) and optional `<network>` (13 Paymos mainnet deposit networks or Merchant API codes, checked for asset compatibility) and render a styled badge. |
| `\paymoslink[<label>]{<url>}` | Capture `<url>` with normalized catcodes (`%20`, `#fragment` verbatim), validate strict `https://` URL (port `1..65535`, no spaces/control chars/secret keys), and render a clickable hyperlink when `hyperref` is loaded or breakable monospace fallback otherwise. |
| `\paymospaymentbox[<options>]{<invoice-id>}{<amount>}{<currency>}{<checkout-url>}` | Render a commercial-invoice-ready payment box with printable-ASCII invoice reference, strictly positive validated amount, accepted asset summary, clickable checkout link, and clamped vector QR code when `qrcode` is loaded and `qr=true`. |

See `paymos.pdf` (built from `paymos.tex`) for the complete manual, full 45-currency and 13-network compatibility tables, security guarantees, and rendered light/dark invoice examples.

## Pricing & Platform Overview

- **Standard incoming processing fee:** **1.0%** per settled incoming transfer (rounded down to the asset's smallest unit, never up; configurable `0%–100%` pass-through to the payer). High-volume merchants may qualify for a reduced rate of **0.3%** on request.
- **Withdrawals:** **0%** Paymos withdrawal commission (only the route's disclosed, subsidised network fee applies).
- **No setup fee, no monthly fee, no reserves or rolling reserves**, and no forced conversion to fiat or native gas coins.

## Building & Testing

```bash
# Compile manual PDF (three passes for converged TOC and QR cache)
pdflatex -interaction=nonstopmode -halt-on-error paymos.tex
pdflatex -interaction=nonstopmode -halt-on-error paymos.tex
pdflatex -interaction=nonstopmode -halt-on-error paymos.tex

# Build deterministic CTAN upload archive (dist/paymos.zip)
python scripts/build_ctan_zip.py

# Run full positive + negative LaTeX and packaging test suite
pytest -v tests/test_ctan_package.py
```

## Links & Support

- Home page: https://paymos.io
- Documentation: https://paymos.io/docs/overview
- Supported Currencies & Networks: https://paymos.io/docs/supported-currencies
- Pricing: https://paymos.io/pricing
- Source Repository: https://github.com/Paymos-labs/ctan-paymos
- Support: support@paymos.io
- Maintainer: Paymos Labs / Alex Volkov <alex@paymos.io>

## License

Copyright (C) 2026 Paymos Labs.

Distributed under the **LaTeX Project Public License (LPPL), version 1.3c** or later. See [LICENSE](./LICENSE).
