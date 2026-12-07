"""Download a legal act from the Sejm ELI API and save it with its source metadata.

Saves the HTML text when the API has one, otherwise the PDF.

Usage (from the ingestion folder):
    uv run python -m ingestion.fetch_act DU/2026/1245 --out ../data/raw/kodeks-pracy
"""

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

import httpx

API_URL = "https://api.sejm.gov.pl/eli/acts"


def fetch_act(eli_id: str, out_dir: Path) -> None:
    with httpx.Client(timeout=60, follow_redirects=True) as client:
        metadata_response = client.get(f"{API_URL}/{eli_id}")
        metadata_response.raise_for_status()
        metadata = metadata_response.json()

        if metadata.get("textHTML"):
            text_format = "html"
        elif metadata.get("textPDF"):
            text_format = "pdf"
        else:
            raise SystemExit(f"{eli_id} has neither an HTML nor a PDF text")

        text_url = f"{API_URL}/{eli_id}/text.{text_format}"
        text_response = client.get(text_url)
        text_response.raise_for_status()

    if not text_response.content:
        raise SystemExit(f"{eli_id}: the API returned an empty {text_format.upper()} text")

    out_dir.mkdir(parents=True, exist_ok=True)
    text_path = out_dir / f"text.{text_format}"
    text_path.write_bytes(text_response.content)

    source = {
        "eli": eli_id,
        "title": metadata.get("title"),
        "announcementDate": metadata.get("announcementDate"),
        "promulgation": metadata.get("promulgation"),
        "format": text_format,
        "url": text_url,
        "downloadedAt": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    (out_dir / "source.json").write_text(
        json.dumps(source, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Saved {eli_id} as {text_path} ({len(text_response.content):,} bytes)")


def main() -> None:
    parser = argparse.ArgumentParser(description="Download a legal act from the Sejm ELI API.")
    parser.add_argument("eli_id", help="ELI identifier, e.g. DU/2026/1245")
    parser.add_argument("--out", type=Path, required=True, help="Output directory")
    args = parser.parse_args()
    fetch_act(args.eli_id, args.out)


if __name__ == "__main__":
    main()
