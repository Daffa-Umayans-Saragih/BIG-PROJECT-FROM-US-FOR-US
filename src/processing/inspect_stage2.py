"""Utility to inspect extracted Stage 2 web, PDF, YouTube, and LinkedIn artifacts cleanly."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WEB_DIR = ROOT / "Informasi" / "antigravity" / "web_scrape"
PDF_DIR = ROOT / "Informasi" / "antigravity" / "pdf_documents"


def main() -> None:
    web_files = sorted(WEB_DIR.glob("*web_discovery.json"))
    if web_files:
        w = json.loads(web_files[-1].read_text(encoding="utf-8"))
        print("=== WEB DISCOVERY ===")
        print("Summary:", w.get("summary"))
        print("PDF links:", w.get("discovered_pdf_links"))
        for r in w.get("records", []):
            if r.get("is_ycist_relevant") and not any(
                s in (r.get("canonical_url") or "")
                for s in ("pinterest.com", "whatsapp.com", "t.me/", "orion.mncportal.id", "twitter.com")
            ):
                print(
                    f"- [{r.get('publish_date')}] {r.get('canonical_url')}\n"
                    f"  Title: {r.get('title')}\n"
                    f"  Orgs: {r.get('candidate_organizations')[:12]}\n"
                    f"  Handles: {r.get('mentioned_handles')}\n"
                    f"  Snippet: {(r.get('full_text') or '')[:350].replace(chr(10), ' ')}"
                )

    pdf_files = sorted(PDF_DIR.glob("*pdf_extracted.json"))
    if pdf_files:
        p = json.loads(pdf_files[-1].read_text(encoding="utf-8"))
        print("\n=== PDF EXTRACTION ===")
        print("Summary:", p.get("summary"))
        print("Scanned manifest:", p.get("scanned_pages_manifest"))
        for doc in p.get("documents", []):
            if doc.get("is_ycist_relevant"):
                print(f"- PDF: {doc['pdf_filename']} ({doc['publisher_org']}, {doc['document_year']}, {doc['total_pages']} pages)")
                print(f"  URL: {doc['source_url']}")
                for hit in doc.get("evidence_hits", [])[:8]:
                    print(f"    p.{hit['page_number']} [{hit['matched_keywords']}]: {hit['full_paragraph_quote'][:350].replace(chr(10), ' ')}")


if __name__ == "__main__":
    main()
