r"""Comprehensive verification suite for the official Paymos CTAN LaTeX2e package.

Covers:
1. CTAN directory layout, LPPL 1.3c license & file headers, and compiled PDF integrity.
2. Canonical Paymos facts (45 fiat currencies, 5 assets, 13 networks + API codes) and clean public hygiene.
3. Deterministic CTAN archive packaging (`scripts/build_ctan_zip.py` verified byte-for-byte against `dist/paymos.zip`
   without mutating committed artifacts).
4. Real `pdflatex`, `lualatex`, and `xelatex` positive compilation across minimal kernel-only
   and full-featured (`xcolor` + `hyperref` + `qrcode`) documents, RFC 3986 `%`-encoded and `#fragment`
   PDF `/URI` verification, and `paymos.tex` manual zero-warning verification.
5. Real `pdflatex` fail-closed negative compilation suite verifying `\PackageError{paymos}`
   on invalid currencies, decimal precision, tokens, networks, URLs, ports, secret keys, invoice IDs, and options.
"""

from __future__ import annotations

import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import zipfile
import zlib

import pytest

PACKAGE_ROOT = Path(__file__).resolve().parent.parent
FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"
SCRIPTS_DIR = PACKAGE_ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import build_ctan_zip  # noqa: E402

EXPECTED_CTAN_ARCHIVE_MEMBERS = [
    "paymos/CHANGELOG.md",
    "paymos/LICENSE",
    "paymos/README.md",
    "paymos/paymos.pdf",
    "paymos/paymos.sty",
    "paymos/paymos.tex",
]

FIAT_ZERO_DEC = ("JPY", "KRW", "VND", "CLP")
FIAT_THREE_DEC = ("BHD", "KWD")
FIAT_TWO_DEC = (
    "USD", "EUR", "GBP", "CHF", "CAD", "AUD", "NZD",
    "PLN", "CZK", "DKK", "SEK", "NOK", "HUF",
    "RUB", "UAH", "GEL",
    "CNY", "HKD", "INR", "IDR", "MYR", "PHP", "THB", "PKR", "SGD",
    "BRL", "MXN", "ARS",
    "TRY", "AED", "ILS", "NGN", "ZAR",
    "BDT", "BMD", "LKR", "MMK", "SAR", "TWD",
)
CRYPTO_TWO_DEC = ("USDT", "USDC", "USD1", "DAI")
CRYPTO_SIX_DEC = ("XAUT",)
MAINNET_NETWORKS = (
    "Tron", "Ethereum", "BSC", "Polygon", "Arbitrum", "Optimism",
    "Base", "TON", "Avalanche", "Solana", "NEAR", "Plasma", "Sui",
)
API_NETWORK_ALIASES = {
    "trc20": "Tron",
    "erc20": "Ethereum",
    "bep20": "BSC",
    "bnb": "BSC",
    "avax": "Avalanche",
    "sol": "Solana",
}


def _find_tex_engine(name: str) -> str | None:
    env_bin = os.environ.get("PAYMOS_TEX_BIN")
    if env_bin:
        for candidate in (Path(env_bin) / f"{name}.exe", Path(env_bin) / name):
            if candidate.is_file():
                return str(candidate)
    return shutil.which(name)


def _tex_env() -> dict[str, str]:
    env = os.environ.copy()
    sep = ";" if os.name == "nt" else ":"
    env["TEXINPUTS"] = f"{PACKAGE_ROOT.as_posix()}//{sep}{env.get('TEXINPUTS', '')}"
    env["max_print_line"] = "1000"
    return env


def _compile_tex(engine: str, tex_file: Path, out_dir: Path, passes: int = 1) -> subprocess.CompletedProcess[str]:
    exe = _find_tex_engine(engine)
    if not exe:
        pytest.fail(f"Required TeX engine '{engine}' was not found on PATH or PAYMOS_TEX_BIN.")

    out_dir.mkdir(parents=True, exist_ok=True)
    result: subprocess.CompletedProcess[str] | None = None
    for _ in range(passes):
        result = subprocess.run(
            [
                exe,
                "-interaction=nonstopmode",
                "-halt-on-error",
                f"-output-directory={out_dir}",
                str(tex_file),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=_tex_env(),
            timeout=60,
        )
        if result.returncode != 0:
            break
    assert result is not None
    return result


def _extract_pdf_text_and_uris(pdf_path: Path) -> tuple[str, list[str]]:
    raw = pdf_path.read_bytes()
    chunks = [raw]
    for match in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", raw, re.S):
        try:
            chunks.append(zlib.decompress(match.group(1)))
        except zlib.error:
            pass
    combined = b"\n".join(chunks).decode("latin-1")
    uris = re.findall(r"/URI\s*\(([^)]+)\)", combined)
    return combined, uris


def _assert_full_fixture_uris(pdf_path: Path, aux_path: Path | None = None) -> None:
    """Verify exact RFC 3986 percent-encoding and single-# fragment preservation in PDF /URI."""
    pdf_text, uris = _extract_pdf_text_and_uris(pdf_path)
    expected_percent_uri = (
        "https://checkout.paymos.io/invoice/inv_full_001"
        "?memo=Order%2042&returnUrl=https%3A%2F%2Fshop.example.com#pay"
    )
    for expected_uri in (
        expected_percent_uri,
        "https://checkout.paymos.io/invoice/inv_full_002#pay",
        "https://checkout.paymos.io/invoice/inv_link_42?memo=Order%2042&returnUrl=https%3A%2F%2Fshop.example.com",
        "https://checkout.paymos.io:443/invoice/inv_link_42#pay",
        "https://checkout.paymos.io/invoice/inv_fn?a=1&b=2#pay",
        "https://checkout.paymos.io/invoice/inv_wrap#pay",
        "https://checkout.paymos.io/invoice/inv_parbox#pay",
    ):
        assert expected_uri in uris, f"Expected URI {expected_uri!r} missing from {pdf_path.name} /URI list: {uris}"
    assert "##pay" not in pdf_text, f"Fragment '#' was doubled to '##' inside {pdf_path.name}"
    assert "INV##FULL" not in pdf_text, f"Invoice ID '#' was doubled to '##' inside {pdf_path.name}"
    assert "INV##1" not in pdf_text, f"Parbox invoice ID '#' was doubled to '##' inside {pdf_path.name}"
    if aux_path is not None and aux_path.is_file():
        aux_text = aux_path.read_text(encoding="utf-8", errors="replace")
        assert expected_percent_uri in aux_text, "QR .aux cache missing exact percent-encoded/#fragment URL"
        assert "https://checkout.paymos.io/invoice/inv_parbox#pay" in aux_text


# ---------------------------------------------------------------------------
# 1. Static CTAN Package Structure, LPPL 1.3c, & Hygiene Checks
# ---------------------------------------------------------------------------


def test_required_files_and_lppl_headers() -> None:
    for rel in ("README.md", "LICENSE", "CHANGELOG.md", "SECURITY.md", "paymos.sty", "paymos.tex", "paymos.pdf"):
        path = PACKAGE_ROOT / rel
        assert path.is_file(), f"Missing required file: {rel}"
        assert path.stat().st_size > 0, f"File is empty: {rel}"

    license_text = (PACKAGE_ROOT / "LICENSE").read_text(encoding="utf-8")
    assert "The LaTeX Project Public License" in license_text
    assert "LPPL Version 1.3c  2008-05-04" in license_text
    assert len(license_text) > 15000

    sty_text = (PACKAGE_ROOT / "paymos.sty").read_text(encoding="utf-8")
    tex_text = (PACKAGE_ROOT / "paymos.tex").read_text(encoding="utf-8")

    assert r"\NeedsTeXFormat{LaTeX2e}[2022-06-01]" in sty_text
    assert r"\ProvidesPackage{paymos}[2026/12/13 v1.0.0 Paymos crypto invoice payment blocks and badges]" in sty_text
    assert r"\@ifpackageloaded" in sty_text
    assert r"\PackageError" in sty_text
    assert r"\g__paymos_colors_ready_bool" in sty_text
    assert r"\l__paymos_colors_ready_bool" not in sty_text

    # Complete LPPL 1.3c maintenance metadata in both paymos.sty and paymos.tex
    for fname, body in (("paymos.sty", sty_text), ("paymos.tex", tex_text)):
        assert "LaTeX Project Public License (LPPL), either version 1.3c" in body, fname
        assert "LPPL maintenance status `maintained'" in body, fname
        assert "Current Maintainer of this work is Paymos Labs <alex@paymos.io>" in body, fname
        assert "and the derived file paymos.pdf." in body, fname

    # Confirm exact 45 fiat + 5 crypto currencies, 13 networks, and Merchant API aliases
    assert len(FIAT_ZERO_DEC) + len(FIAT_THREE_DEC) + len(FIAT_TWO_DEC) == 45
    assert len(set(FIAT_ZERO_DEC + FIAT_THREE_DEC + FIAT_TWO_DEC)) == 45
    assert len(MAINNET_NETWORKS) == 13
    for code in FIAT_ZERO_DEC + FIAT_THREE_DEC + FIAT_TWO_DEC + CRYPTO_TWO_DEC + CRYPTO_SIX_DEC:
        assert re.search(rf"\b{code}\s*=", sty_text), f"Currency '{code}' missing in paymos.sty"
    for net in MAINNET_NETWORKS:
        assert re.search(rf"\b{net.lower()}\s*=\s*{net}\b", sty_text), f"Network '{net}' missing in paymos.sty"
    for alias, canonical in API_NETWORK_ALIASES.items():
        assert re.search(rf"\b{alias}\s*=\s*{canonical}\b", sty_text), f"API alias '{alias}' missing in paymos.sty"


def test_compiled_paymos_pdf_is_valid() -> None:
    pdf_path = PACKAGE_ROOT / "paymos.pdf"
    pdf_bytes = pdf_path.read_bytes()
    assert pdf_bytes.startswith(b"%PDF-"), "paymos.pdf must start with %PDF-"
    assert b"%%EOF" in pdf_bytes[-1024:], "paymos.pdf missing %%EOF trailer"
    assert len(pdf_bytes) > 50_000, f"paymos.pdf unexpectedly small ({len(pdf_bytes)} bytes)"


def test_public_repo_hygiene_and_canonical_urls() -> None:
    text_files = [
        PACKAGE_ROOT / "paymos.sty",
        PACKAGE_ROOT / "paymos.tex",
        PACKAGE_ROOT / "README.md",
        PACKAGE_ROOT / "CHANGELOG.md",
        PACKAGE_ROOT / "SECURITY.md",
        PACKAGE_ROOT / "scripts" / "build_ctan_zip.py",
        PACKAGE_ROOT / ".github" / "workflows" / "ci.yml",
    ]
    generic_local_path_patterns = [
        r"[A-Za-z]:\\(?:Users|Documents)\\",
        r"/Users/[A-Za-z0-9_.-]+/",
        r"/home/[A-Za-z0-9_.-]+/",
    ]
    for fpath in text_files:
        content = fpath.read_text(encoding="utf-8")
        for pat in generic_local_path_patterns:
            assert not re.search(pat, content), f"Local machine path pattern {pat!r} found in {fpath.name}"
        # Checkout URL examples must use canonical /invoice/ path
        assert "checkout.paymos.io/inv_" not in content, f"Non-canonical checkout URL missing /invoice/ in {fpath.name}"

    readme = (PACKAGE_ROOT / "README.md").read_text(encoding="utf-8")
    for url in (
        "https://paymos.io",
        "https://paymos.io/docs/overview",
        "https://paymos.io/docs/supported-currencies",
        "https://paymos.io/pricing",
        "https://github.com/Paymos-labs/ctan-paymos",
        "https://checkout.paymos.io/invoice/",
    ):
        assert url in readme, f"Canonical URL missing from README.md: {url}"


# ---------------------------------------------------------------------------
# 2. Deterministic CTAN ZIP Packaging Tests (Read-Only vs Committed dist/paymos.zip)
# ---------------------------------------------------------------------------


def test_deterministic_ctan_zip_matches_committed_artifact(tmp_path: Path) -> None:
    zip_a = tmp_path / "run_a" / "paymos.zip"
    zip_b = tmp_path / "run_b" / "paymos.zip"

    _, sha_a, entries_a = build_ctan_zip.build_ctan_zip(PACKAGE_ROOT, zip_a)
    _, sha_b, entries_b = build_ctan_zip.build_ctan_zip(PACKAGE_ROOT, zip_b)

    assert sha_a == sha_b, "CTAN ZIP build must be deterministic across runs"
    assert zip_a.read_bytes() == zip_b.read_bytes()
    assert [name for name, _ in entries_a] == EXPECTED_CTAN_ARCHIVE_MEMBERS

    # Verify archive structure directly from deterministic build
    with zipfile.ZipFile(zip_a, "r") as zf:
        names = zf.namelist()
        assert names == EXPECTED_CTAN_ARCHIVE_MEMBERS
        for name in names:
            assert not Path(name).name.startswith("."), f"Dotfile leaked into CTAN zip: {name}"
            assert "test" not in name.lower(), f"Test artifact leaked into CTAN zip: {name}"
        pdf_data = zf.read("paymos/paymos.pdf")
        assert pdf_data.startswith(b"%PDF-")
        assert b"%%EOF" in pdf_data[-1024:]

    # When dist/paymos.zip is present locally, verify byte-for-byte parity without overwriting it
    dist_zip = PACKAGE_ROOT / "dist" / "paymos.zip"
    if dist_zip.is_file():
        assert dist_zip.read_bytes() == zip_a.read_bytes(), (
            "dist/paymos.zip is stale; rebuild via python scripts/build_ctan_zip.py"
        )


# ---------------------------------------------------------------------------
# 3. Positive Real LaTeX Compilation Tests (pdfLaTeX, LuaLaTeX, XeLaTeX)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "fixture_name,passes",
    [
        ("pos_minimal_kernel.tex", 1),
        ("pos_full_featured.tex", 2),
        ("pos_load_order_after.tex", 2),
    ],
)
def test_pdflatex_positive_fixtures(fixture_name: str, passes: int, tmp_path: Path) -> None:
    tex_file = FIXTURES_DIR / fixture_name
    out_dir = tmp_path / tex_file.stem
    res = _compile_tex("pdflatex", tex_file, out_dir, passes=passes)
    assert res.returncode == 0, f"pdflatex failed on {fixture_name}:\n{res.stdout}\n{res.stderr}"
    pdf = out_dir / f"{tex_file.stem}.pdf"
    assert pdf.is_file() and pdf.read_bytes().startswith(b"%PDF-")
    log_text = (out_dir / f"{tex_file.stem}.log").read_text(encoding="utf-8", errors="replace")
    assert "Undefined control sequence" not in log_text
    assert "! Package paymos Error:" not in log_text

    if fixture_name == "pos_full_featured.tex":
        _assert_full_fixture_uris(pdf, out_dir / f"{tex_file.stem}.aux")
        assert "Overfull \\hbox" not in log_text, f"Clamped/wrapped full fixture overflowed:\n{log_text}"


def test_pdflatex_percent_continuations_and_macro_wrappers(tmp_path: Path) -> None:
    """Verify verbatim Quick Start % line continuations, space before dim units, and moving/wrapper args."""
    out_dir = tmp_path / "continuations_and_wrappers"
    out_dir.mkdir(parents=True, exist_ok=True)
    tex_file = out_dir / "continuations.tex"
    tex_file.write_text(
        "\\documentclass{article}\n"
        "\\usepackage{xcolor}\n"
        "\\usepackage{qrcode}\n"
        "\\usepackage{paymos}\n"
        "\\usepackage{hyperref}\n"
        "\\newcommand{\\mybtn}[1]{\\paymoslink[Pay]{#1}}\n"
        "\\begin{document}\n"
        "\\paymossetup{width=12 cm, qrheight=2.2 cm}\n"
        "% Exact verbatim Quick Start snippet from paymos.tex\n"
        "Due: \\paymosamount{250.00}{USD} via \\paymosbadge{USDT}[TRC20].\n"
        "\\paymospaymentbox{INV-2026-0042}{250.00}{USD}%\n"
        "  {https://checkout.paymos.io/invoice/inv_01JXYZ}\n"
        "\\paymoslink[Open Checkout]%\n"
        "  {https://checkout.paymos.io/invoice/inv_01JXYZ?memo=Order%2042#pay}\n"
        "\\paymospaymentbox[theme=light, width=0.9 \\linewidth]%\n"
        "  {INV-2026-0042}{250.00}{USD}{https://checkout.paymos.io/invoice/inv_01JXYZ}\n"
        "Note\\footnote{\\paymoslink[Pay]{https://checkout.paymos.io/invoice/inv_1?a=1&b=2#pay}}.\n"
        "\\mybtn{https://checkout.paymos.io/invoice/inv_2#pay}\n"
        "\\parbox{12 cm}{\\paymospaymentbox{INV#1}{10.00}{USD}{https://checkout.paymos.io/invoice/inv_3#pay}}\n"
        "\\end{document}\n",
        encoding="utf-8",
    )
    res = _compile_tex("pdflatex", tex_file, out_dir, passes=2)
    assert res.returncode == 0, f"pdflatex failed on continuations/wrappers:\n{res.stdout}\n{res.stderr}"
    pdf = out_dir / "continuations.pdf"
    assert pdf.is_file() and pdf.read_bytes().startswith(b"%PDF-")
    pdf_text, uris = _extract_pdf_text_and_uris(pdf)
    for expected in (
        "https://checkout.paymos.io/invoice/inv_01JXYZ",
        "https://checkout.paymos.io/invoice/inv_01JXYZ?memo=Order%2042#pay",
        "https://checkout.paymos.io/invoice/inv_1?a=1&b=2#pay",
        "https://checkout.paymos.io/invoice/inv_2#pay",
        "https://checkout.paymos.io/invoice/inv_3#pay",
    ):
        assert expected in uris, f"Missing expected URI {expected!r} in {uris}"
    assert "##pay" not in pdf_text
    assert "INV##1" not in pdf_text
    assert "INV#1" in pdf_text


def test_pdflatex_manual_compiles_cleanly(tmp_path: Path) -> None:
    out_dir = tmp_path / "manual_pdflatex"
    res = _compile_tex("pdflatex", PACKAGE_ROOT / "paymos.tex", out_dir, passes=3)
    assert res.returncode == 0, f"pdflatex failed on paymos.tex:\n{res.stdout}\n{res.stderr}"
    pdf = out_dir / "paymos.pdf"
    assert pdf.is_file() and pdf.read_bytes().startswith(b"%PDF-")
    log_text = (out_dir / "paymos.log").read_text(encoding="utf-8", errors="replace")
    assert "Overfull \\hbox" not in log_text, f"Overfull hbox found in pdflatex paymos.log:\n{log_text}"
    assert "Font Warning" not in log_text
    assert "Undefined control sequence" not in log_text
    assert "! Package paymos Error:" not in log_text
    assert "Rerun to get" not in log_text


def test_lualatex_compiles_manual_and_full_fixture(tmp_path: Path) -> None:
    if not _find_tex_engine("lualatex"):
        pytest.skip("lualatex not installed in this environment")

    for target, passes in (
        (FIXTURES_DIR / "pos_full_featured.tex", 2),
        (PACKAGE_ROOT / "paymos.tex", 3),
    ):
        out_dir = tmp_path / f"lua_{target.stem}"
        res = _compile_tex("lualatex", target, out_dir, passes=passes)
        assert res.returncode == 0, f"lualatex failed on {target.name}:\n{res.stdout}\n{res.stderr}"
        pdf = out_dir / f"{target.stem}.pdf"
        assert pdf.is_file() and pdf.read_bytes().startswith(b"%PDF-")
        log_text = (out_dir / f"{target.stem}.log").read_text(encoding="utf-8", errors="replace")
        assert "Overfull \\hbox" not in log_text, f"Overfull hbox in LuaLaTeX {target.name}:\n{log_text}"
        assert "Undefined control sequence" not in log_text
        assert "! Package paymos Error:" not in log_text
        if target.name == "pos_full_featured.tex":
            _assert_full_fixture_uris(pdf, out_dir / f"{target.stem}.aux")


def test_xelatex_compiles_manual_and_full_fixture(tmp_path: Path) -> None:
    if not _find_tex_engine("xelatex"):
        pytest.skip("xelatex not installed in this environment")

    for target, passes in (
        (FIXTURES_DIR / "pos_full_featured.tex", 2),
        (PACKAGE_ROOT / "paymos.tex", 3),
    ):
        out_dir = tmp_path / f"xe_{target.stem}"
        res = _compile_tex("xelatex", target, out_dir, passes=passes)
        assert res.returncode == 0, f"xelatex failed on {target.name}:\n{res.stdout}\n{res.stderr}"
        pdf = out_dir / f"{target.stem}.pdf"
        assert pdf.is_file() and pdf.read_bytes().startswith(b"%PDF-")
        log_text = (out_dir / f"{target.stem}.log").read_text(encoding="utf-8", errors="replace")
        assert "Overfull \\hbox" not in log_text, f"Overfull hbox in XeLaTeX {target.name}:\n{log_text}"
        assert "Undefined control sequence" not in log_text
        assert "! Package paymos Error:" not in log_text
        if target.name == "pos_full_featured.tex":
            _assert_full_fixture_uris(pdf, out_dir / f"{target.stem}.aux")


# ---------------------------------------------------------------------------
# 4. Negative Fail-Closed Real pdfLaTeX Compilation Tests (\PackageError{paymos})
# ---------------------------------------------------------------------------

NEGATIVE_CASES = [
    # Currency validation & empty fallback guard
    ("invalid_currency_xyz", r"\paymosamount{10.00}{XYZ}", "Unsupported currency 'XYZ'"),
    ("lowercase_currency_usd", r"\paymosamount{10.00}{usd}", "Unsupported currency 'usd'"),
    ("unsupported_crypto_btc", r"\paymosamount{0.50}{BTC}", "Unsupported currency 'BTC'"),
    ("missing_currency_when_default_cleared", r"\paymossetup{currency=}\paymosamount{10.00}{}", "Missing currency code"),
    ("whitespace_currency", r"\paymosamount{10.00}{   }", "Unsupported currency"),
    # Precision & numeric format validation
    ("jpy_with_decimals", r"\paymosamount{10.50}{JPY}", "zero-decimal currency"),
    ("krw_with_dot_zero", r"\paymosamount{10.0}{KRW}", "zero-decimal currency"),
    ("usd_three_decimals", r"\paymosamount{10.123}{USD}", "max 2 decimals"),
    ("kwd_four_decimals", r"\paymosamount{10.1234}{KWD}", "max 3 decimals"),
    ("usdt_three_decimals", r"\paymosamount{10.123}{USDT}", "max 2 decimals"),
    ("xaut_seven_decimals", r"\paymosamount{10.1234567}{XAUT}", "max 6 decimals"),
    ("negative_amount", r"\paymosamount{-10.00}{USD}", "Invalid amount '-10.00'"),
    ("negative_zero_amount", r"\paymosamount{-0.00}{USD}", "Invalid amount '-0.00'"),
    ("leading_zero_amount", r"\paymosamount{00.50}{USD}", "Invalid amount '00.50'"),
    ("oversized_13_digit_amount", r"\paymosamount{1000000000000}{USD}", "Invalid amount '1000000000000'"),
    ("non_numeric_amount", r"\paymosamount{abc}{USD}", "Invalid amount 'abc'"),
    ("trailing_dot_amount", r"\paymosamount{10.}{USD}", "Invalid amount '10.'"),
    ("leading_dot_amount", r"\paymosamount{.50}{USD}", "Invalid amount '.50'"),
    ("empty_amount", r"\paymosamount{}{USD}", "Empty amount for currency 'USD'"),
    ("zero_amount_in_payment_box", r"\paymospaymentbox{INV-1}{0.00}{USD}{https://checkout.paymos.io/invoice/inv_1}", "must be strictly positive"),
    ("zero_int_in_payment_box", r"\paymospaymentbox{INV-1}{0}{JPY}{https://checkout.paymos.io/invoice/inv_1}", "must be strictly positive"),
    # Token, network, and asset/network pair validation
    ("invalid_token_btc", r"\paymosbadge{BTC}", "Unsupported Paymos crypto asset 'BTC'"),
    ("lowercase_token_usdt", r"\paymosbadge{usdt}", "Unsupported Paymos crypto asset 'usdt'"),
    ("invalid_network_unknown", r"\paymosbadge{USDT}[UnknownNet]", "Unsupported Paymos network 'UnknownNet'"),
    ("blank_network_opt", r"\paymosbadge{USDT}[   ]", "Network argument cannot be blank"),
    ("incompatible_xaut_tron", r"\paymosbadge{XAUT}[Tron]", "Asset 'XAUT' is not accepted on network 'Tron'"),
    ("incompatible_xaut_trc20", r"\paymosbadge{XAUT}[TRC20]", "Asset 'XAUT' is not accepted on network 'Tron'"),
    ("incompatible_usdc_tron", r"\paymosbadge{USDC}[Tron]", "Asset 'USDC' is not accepted on network 'Tron'"),
    ("incompatible_usdc_trc20", r"\paymosbadge{USDC}[TRC20]", "Asset 'USDC' is not accepted on network 'Tron'"),
    ("incompatible_usdt_base", r"\paymosbadge{USDT}[Base]", "Asset 'USDT' is not accepted on network 'Base'"),
    ("incompatible_dai_sol", r"\paymosbadge{DAI}[SOL]", "Asset 'DAI' is not accepted on network 'Solana'"),
    ("incompatible_setup_pair", r"\paymossetup{token=XAUT, network=Tron}", "Asset 'XAUT' is not accepted on network 'Tron'"),
    # URL scheme, host, userinfo, port, whitespace, and secret-key guards
    ("insecure_http_url", r"\paymoslink{http://checkout.paymos.io/invoice/inv_1}", "Invalid or insecure URL"),
    ("javascript_url", r"\paymoslink{javascript:alert(1)}", "Invalid or insecure URL"),
    ("file_url", r"\paymoslink{file:///etc/passwd}", "Invalid or insecure URL"),
    ("data_url", r"\paymoslink{data:text/html,x}", "Invalid or insecure URL"),
    ("bare_https_scheme", r"\paymoslink{https://}", "Invalid or insecure URL"),
    ("userinfo_at_host", r"\paymoslink{https://evil@checkout.paymos.io/invoice/inv_1}", "Invalid or insecure URL"),
    ("user_pass_at_host", r"\paymoslink{https://user:pass@checkout.paymos.io/invoice/inv_1}", "Invalid or insecure URL"),
    ("single_label_localhost", r"\paymoslink{https://localhost/invoice/inv_1}", "Invalid or insecure URL"),
    ("empty_url", r"\paymoslink{}", "Empty checkout URL"),
    ("url_with_space", r"\paymoslink{https://checkout.paymos.io/invoice/inv 1}", "contains whitespace or disallowed characters"),
    ("port_zero", r"\paymoslink{https://checkout.paymos.io:0/invoice/inv_1}", "Invalid TCP port '0'"),
    ("port_65536", r"\paymoslink{https://checkout.paymos.io:65536/invoice/inv_1}", "Invalid TCP port '65536'"),
    ("port_99999", r"\paymoslink{https://checkout.paymos.io:99999/invoice/inv_1}", "Invalid TCP port '99999'"),
    ("url_with_sk_live", r"\paymoslink{https://checkout.paymos.io/invoice/inv_1?key=sk_live_secret123}", "secret or payout API key"),
    ("url_with_rk_live", r"\paymoslink{https://checkout.paymos.io/invoice/inv_1?key=rk_live_secret123}", "secret or payout API key"),
    ("url_with_rs_live", r"\paymoslink{https://checkout.paymos.io/invoice/inv_1?key=rs_live_secret123}", "secret or payout API key"),
    ("url_with_whsec", r"\paymoslink{https://checkout.paymos.io/invoice/inv_1?sig=whsec_secret123}", "secret or payout API key"),
    ("empty_link_label", r"\paymoslink[   ]{https://checkout.paymos.io/invoice/inv_1}", "Link label cannot be empty"),
    # Invoice ID guards
    ("empty_invoice_id", r"\paymospaymentbox{}{10.00}{USD}{https://checkout.paymos.io/invoice/inv_1}", "Invoice ID cannot be empty"),
    ("whitespace_invoice_id", r"\paymospaymentbox{   }{10.00}{USD}{https://checkout.paymos.io/invoice/inv_1}", "Invoice ID cannot be empty"),
    ("non_ascii_invoice_id", "\\paymospaymentbox{INV-caf\u00e9}{10.00}{USD}{https://checkout.paymos.io/invoice/inv_1}", "printable ASCII"),
    # Setup & eager dimension guards
    ("invalid_theme", r"\paymossetup{theme=neon}", "Invalid theme 'neon'"),
    ("invalid_qr_bool", r"\paymossetup{qr=maybe}", "Invalid value 'maybe' for option 'qr'"),
    ("zero_qrheight", r"\paymossetup{qrheight=0pt}", "Option 'qrheight' must be positive"),
    ("negative_qrheight", r"\paymossetup{qrheight=-1cm}", "Option 'qrheight' must be positive"),
    ("malformed_qrheight", r"\paymossetup{qrheight=abc}", "Invalid TeX dimension 'abc' for option 'qrheight'"),
    ("eager_tiny_width", r"\paymossetup{width=1cm}", "Option 'width' must be greater than 2cm"),
    ("malformed_width", r"\paymossetup{width=abc}", "Invalid TeX dimension 'abc' for option 'width'"),
    ("invalid_setup_currency", r"\paymossetup{currency=XYZ}", "Unsupported currency 'XYZ'"),
    ("invalid_setup_token", r"\paymossetup{token=ETH}", "Unsupported Paymos crypto asset 'ETH'"),
    ("invalid_setup_network", r"\paymossetup{network=UnknownNet}", "Unsupported Paymos network 'UnknownNet'"),
    ("unknown_setup_option", r"\paymossetup{unknownopt=1}", "Unknown option 'unknownopt'"),
    ("tiny_box_width", r"\paymospaymentbox[width=1cm]{INV-1}{10.00}{USD}{https://checkout.paymos.io/invoice/inv_1}", "Option 'width' must be greater than 2cm"),
]


@pytest.mark.parametrize("case_id,snippet,expected_msg", NEGATIVE_CASES, ids=[c[0] for c in NEGATIVE_CASES])
def test_pdflatex_negative_fail_closed(case_id: str, snippet: str, expected_msg: str, tmp_path: Path) -> None:
    case_dir = tmp_path / case_id
    case_dir.mkdir(parents=True, exist_ok=True)
    tex_file = case_dir / f"{case_id}.tex"
    tex_file.write_text(
        "\\documentclass{article}\n"
        "\\usepackage{paymos}\n"
        "\\begin{document}\n"
        f"{snippet}\n"
        "\\end{document}\n",
        encoding="utf-8",
    )

    res = _compile_tex("pdflatex", tex_file, case_dir, passes=1)
    combined = f"{res.stdout}\n{res.stderr}"
    assert res.returncode != 0, f"Expected pdflatex failure for negative case '{case_id}', but exit was 0"
    assert "! Package paymos Error:" in combined, (
        f"Expected '! Package paymos Error:' for '{case_id}', got:\n{combined}"
    )
    unwrapped = combined.replace("\r\n", "").replace("\n", "")
    assert expected_msg in combined or expected_msg in unwrapped, (
        f"Expected diagnostic {expected_msg!r} for '{case_id}', got:\n{combined}"
    )
