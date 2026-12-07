"""Extract plain text from a PDF so it can be inspected and, later, parsed.

Every page is preceded by a marker line, so page headers and footers are easy to spot.

Usage (from the ingestion folder):
    uv run python -m ingestion.extract_pdf_text ../data/raw/kodeks-pracy/text.pdf
"""

import argparse
from pathlib import Path

import pdfplumber


def extract_text(pdf_path: Path) -> Path:
    out_path = pdf_path.with_suffix(".txt")
    with pdfplumber.open(pdf_path) as pdf:
        pages = [
            f"===== page {number} =====\n{page.extract_text() or ''}"
            for number, page in enumerate(pdf.pages, start=1)
        ]
    out_path.write_text("\n\n".join(pages) + "\n", encoding="utf-8")
    print(f"Extracted {len(pages)} pages to {out_path}")
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract plain text from a PDF.")
    parser.add_argument("pdf_path", type=Path)
    args = parser.parse_args()
    extract_text(args.pdf_path)


if __name__ == "__main__":
    main()
