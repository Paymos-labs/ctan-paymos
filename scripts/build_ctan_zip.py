#!/usr/bin/env python3
"""Deterministic CTAN archive builder for the official Paymos LaTeX2e package.

Creates ``dist/paymos.zip`` with the canonical CTAN top-level directory layout:
    paymos/CHANGELOG.md
    paymos/LICENSE
    paymos/README.md
    paymos/paymos.pdf
    paymos/paymos.sty
    paymos/paymos.tex

Zero tests, dotfiles, build intermediates, or repository tooling are included.
"""

from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import sys
import zipfile

PACKAGE_NAME = "paymos"
CTAN_FILES = (
    "CHANGELOG.md",
    "LICENSE",
    "README.md",
    "paymos.pdf",
    "paymos.sty",
    "paymos.tex",
)
FIXED_ZIP_TIMESTAMP = (2026, 12, 13, 0, 0, 0)
UNIX_FILE_MODE = 0o100644 << 16


def validate_package_files(root: Path) -> None:
    """Fail closed if any required CTAN file is missing or malformed."""
    missing = [name for name in CTAN_FILES if not (root / name).is_file()]
    if missing:
        raise FileNotFoundError(
            f"Missing required CTAN package files in {root}: {', '.join(missing)}"
        )

    for name in CTAN_FILES:
        if (root / name).stat().st_size == 0:
            raise ValueError(f"Required CTAN file is empty: {name}")

    pdf_bytes = (root / "paymos.pdf").read_bytes()
    if not pdf_bytes.startswith(b"%PDF-") or b"%%EOF" not in pdf_bytes[-1024:]:
        raise ValueError("paymos.pdf does not have valid %PDF- / %%EOF markers")

    license_text = (root / "LICENSE").read_text(encoding="utf-8")
    if "LPPL Version 1.3c" not in license_text:
        raise ValueError("LICENSE must contain the verbatim LPPL Version 1.3c text")

    sty_text = (root / "paymos.sty").read_text(encoding="utf-8")
    if r"\NeedsTeXFormat{LaTeX2e}[2022-06-01]" not in sty_text:
        raise ValueError("paymos.sty missing \\NeedsTeXFormat{LaTeX2e}[2022-06-01]")
    if r"\ProvidesPackage{paymos}[2026/12/13 v1.0.0" not in sty_text:
        raise ValueError("paymos.sty missing expected \\ProvidesPackage{paymos} header")


def build_ctan_zip(root: Path, output_zip: Path) -> tuple[Path, str, list[tuple[str, int]]]:
    """Build a deterministic CTAN-ready paymos.zip archive and return (path, sha256, entries)."""
    validate_package_files(root)
    output_zip.parent.mkdir(parents=True, exist_ok=True)

    entries: list[tuple[str, int]] = []
    with zipfile.ZipFile(output_zip, mode="w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for rel_name in sorted(CTAN_FILES):
            src = root / rel_name
            data = src.read_bytes()
            arcname = f"{PACKAGE_NAME}/{rel_name}"

            info = zipfile.ZipInfo(filename=arcname, date_time=FIXED_ZIP_TIMESTAMP)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3  # Unix permissions for CTAN Linux mirrors
            info.external_attr = UNIX_FILE_MODE
            zf.writestr(info, data)
            entries.append((arcname, len(data)))

    digest = hashlib.sha256(output_zip.read_bytes()).hexdigest()
    return output_zip, digest, entries


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build deterministic CTAN paymos.zip archive.")
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="Package root directory (default: repository root).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Output archive path (default: <root>/dist/paymos.zip).",
    )
    args = parser.parse_args(argv)

    root = args.root.resolve()
    output = args.output.resolve() if args.output else root / "dist" / "paymos.zip"

    zip_path, digest, entries = build_ctan_zip(root, output)
    print(f"Built deterministic CTAN archive: {zip_path} ({zip_path.stat().st_size} bytes)")
    print(f"SHA-256: {digest}")
    for arcname, size in entries:
        print(f"  - {arcname} ({size} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
