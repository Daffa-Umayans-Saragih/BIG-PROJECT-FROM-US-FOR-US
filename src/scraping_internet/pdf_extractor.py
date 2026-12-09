"""Stage 2B: PDF Downloader & Evidence Extractor for YCIST research."""

from __future__ import annotations

import hashlib
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple
from urllib.parse import unquote, urljoin, urlparse

import httpx
import pdfplumber
import pymupdf
from bs4 import BeautifulSoup
from ddgs import DDGS
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.processing.state_manager import update_stage

WEB_SCRAPE_DIR = ROOT / "Informasi" / "antigravity" / "web_scrape"
PDF_DIR = ROOT / "Informasi" / "antigravity" / "pdf_documents"
SCANNED_DIR = PDF_DIR / "scanned_pages"

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"

PDF_SEARCH_QUERIES = [
    'filetype:pdf "Yayasan Cahaya Inspirasi Sofyan Tan"',
    'filetype:pdf "Cahaya Inspirasi Sofyan Tan"',
    'filetype:pdf "YCIST" Medan',
    '"Menemukan Diri, Menggerakkan Negeri" pdf',
    'site:indikafoundation.org pdf',
    'site:indikafoundation.org "Laporan Tahunan" OR "Annual Report"',
    'site:satyaterrabhinneka.ac.id filetype:pdf',
    'filetype:pdf "Sofyan Tan Scholarship" OR "Beasiswa Sofyan Tan"',
]

INDIKA_PUBLICATION_PAGES = [
    "https://indikafoundation.org/",
    "https://indikafoundation.org/publikasi/",
    "https://indikafoundation.org/laporan-tahunan/",
    "https://indikafoundation.org/impact-collaboration/",
    "https://indikafoundation.org/cerita-perubahan/",
]

KEYWORDS = [
    ("yayasan cahaya inspirasi sofyan tan", "exact_full_name"),
    ("cahaya inspirasi sofyan tan", "cahaya_inspirasi_sofyan_tan"),
    ("ycist", "ycist"),
    ("sofyan tan", "sofyan_tan"),
    ("harmony cards", "harmony_cards"),
    ("harmony talk", "harmony_talk"),
    ("gerak dampak academy", "gerak_dampak_academy"),
    ("inspiraction", "inspiraction"),
]


def slugify_filename(url: str) -> str:
    parsed = urlparse(url)
    domain = re.sub(r"[^a-zA-Z0-9]+", "_", parsed.netloc.replace("www.", "")).strip("_")
    tail = unquote(Path(parsed.path).name or "document.pdf")
    stem = re.sub(r"[^a-zA-Z0-9\-_]+", "_", Path(tail).stem).strip("_")[:60] or "doc"
    short_hash = hashlib.sha1(url.encode("utf-8")).hexdigest()[:8]
    return f"{domain}_{stem}_{short_hash}.pdf"


def discover_extra_pdf_links(client: httpx.Client, extra_pages: Optional[Set[str]] = None) -> Dict[str, Set[str]]:
    """Find PDF links via fast DDGS and partner publication pages."""
    found: Dict[str, Set[str]] = {}
    ddgs = DDGS(timeout=6)
    for q in PDF_SEARCH_QUERIES:
        try:
            for item in ddgs.text(q, region="id-id", max_results=20):
                href = item.get("href") or ""
                if href:
                    if ".pdf" in href.lower() or "drive.google.com" in href.lower():
                        found.setdefault(href, set()).add(f"ddgs:{q}")
                    elif "indikafoundation.org" in href.lower() or "satyaterrabhinneka.ac.id" in href.lower():
                        found.setdefault(href, set()).add(f"crawl_page:{q}")
        except Exception:
            pass
        time.sleep(0.5)

    # Crawl candidate HTML pages to uncover embedded PDF download buttons
    pages_to_crawl = set(INDIKA_PUBLICATION_PAGES)
    if extra_pages:
        pages_to_crawl.update(extra_pages)
    for u, tags in list(found.items()):
        if any(t.startswith("crawl_page:") for t in tags):
            pages_to_crawl.add(u)

    pdf_urls: Dict[str, Set[str]] = {
        u: tags for u, tags in found.items() if ".pdf" in u.lower()
    }

    for page_url in sorted(pages_to_crawl):
        try:
            resp = client.get(page_url, follow_redirects=True, timeout=20.0)
            if resp.status_code != 200:
                continue
            ctype = resp.headers.get("content-type", "").lower()
            if "application/pdf" in ctype:
                pdf_urls.setdefault(str(resp.url), set()).add(f"direct:{page_url}")
                continue
            soup = BeautifulSoup(resp.text, "lxml")
            for a in soup.find_all("a", href=True):
                href = a["href"].strip()
                abs_u = urljoin(str(resp.url), href)
                low = abs_u.lower()
                if ".pdf" in low or "wp-content/uploads" in low and low.endswith(".pdf"):
                    pdf_urls.setdefault(abs_u, set()).add(f"linked_from:{page_url}")
                # Check Google Drive PDF links too
                if "drive.google.com/file/d/" in low:
                    m = re.search(r"/file/d/([a-zA-Z0-9_-]+)", abs_u)
                    if m:
                        dl_url = f"https://drive.google.com/uc?export=download&id={m.group(1)}"
                        pdf_urls.setdefault(dl_url, set()).add(f"gdrive_from:{page_url}")
        except Exception as exc:
            print(f"  [crawl pdf page warn] {page_url}: {exc}")
    return pdf_urls


def download_pdf(client: httpx.Client, url: str, dest_path: Path) -> Tuple[bool, str]:
    if dest_path.exists() and dest_path.stat().st_size > 1000:
        with dest_path.open("rb") as f:
            if f.read(5) == b"%PDF-":
                return True, "cached"
    for attempt in range(3):
        try:
            resp = client.get(url, follow_redirects=True, timeout=45.0)
            if resp.status_code == 200 and resp.content[:5] == b"%PDF-":
                dest_path.write_bytes(resp.content)
                return True, "downloaded"
            return False, f"Not a valid PDF (status={resp.status_code}, ctype={resp.headers.get('content-type')})"
        except Exception as exc:
            time.sleep(1.5 * (attempt + 1))
            err = str(exc)
    return False, err


def extract_year_from_meta_and_text(meta: Dict[str, Any], first_pages_text: str, filename: str) -> Optional[str]:
    for key in ("CreationDate", "ModDate", "/CreationDate", "/ModDate"):
        val = str(meta.get(key, ""))
        m = re.search(r"(20\d{2}|19\d{2})", val)
        if m:
            return m.group(1)
    m_fn = re.search(r"(20\d{2})", filename)
    if m_fn:
        return m_fn.group(1)
    m_txt = re.search(r"\b(201[89]|202[0-6])\b", first_pages_text[:3000])
    return m_txt.group(1) if m_txt else None


def find_relevant_snippets(page_text: str, page_tables: List[List[List[str]]]) -> List[Dict[str, Any]]:
    matches: List[Dict[str, Any]] = []
    # Split into paragraph-like chunks
    paragraphs = [p.strip() for p in re.split(r"\n{2,}|\r\n\r\n", page_text) if p.strip()]
    if len(paragraphs) <= 1 and len(page_text) > 400:
        paragraphs = [p.strip() for p in page_text.splitlines() if p.strip()]

    # Combine adjacent short lines if needed or search rolling chunks
    for idx, para in enumerate(paragraphs):
        low = para.lower()
        matched_kws: List[str] = []
        for kw, label in KEYWORDS:
            if kw == "ycist":
                if re.search(r"\bycist\b", low):
                    matched_kws.append(label)
            elif kw in low:
                matched_kws.append(label)
        if not matched_kws:
            continue
        # Ensure strict relevance if only 'sofyan tan' or 'ycist' matched
        if set(matched_kws).issubset({"sofyan_tan"}):
            if not any(ctx in low for ctx in ("cahaya inspirasi", "ycist", "beasiswa", "scholarship", "indika", "harmony", "gerak dampak", "inspiraction")):
                continue
        context_start = max(0, idx - 1)
        context_end = min(len(paragraphs), idx + 2)
        quote = "\n".join(paragraphs[context_start:context_end]).strip()
        matches.append(
            {
                "matched_keywords": matched_kws,
                "quote": quote[:2000],
            }
        )

    # Also check tables
    for t_idx, table in enumerate(page_tables):
        flat = " ".join(" ".join(str(cell or "") for cell in row) for row in table).lower()
        if any(kw in flat for kw, _ in KEYWORDS):
            matches.append(
                {
                    "matched_keywords": ["table_match"],
                    "quote": f"[TABLE {t_idx+1}] " + flat[:1500],
                    "table_data": table[:30],
                }
            )
    return matches


def process_pdf(pdf_path: Path, source_url: str, source_tags: List[str]) -> Dict[str, Any]:
    domain = urlparse(source_url).netloc.lower()
    total_pages = 0
    meta: Dict[str, Any] = {}
    page_texts: List[Tuple[int, str, List[List[List[str]]]]] = []
    scanned_pages: List[Dict[str, Any]] = []

    try:
        with pdfplumber.open(pdf_path) as pdf:
            meta = pdf.metadata or {}
            total_pages = len(pdf.pages)
            for idx, page in enumerate(pdf.pages, start=1):
                txt = page.extract_text() or ""
                try:
                    tables = page.extract_tables() or []
                except Exception:
                    tables = []
                page_texts.append((idx, txt, tables))
    except Exception as exc:
        print(f"  [pdfplumber warn] {pdf_path.name}: {exc}, trying pypdf")
        reader = PdfReader(str(pdf_path))
        meta = dict(reader.metadata or {})
        total_pages = len(reader.pages)
        for idx, page in enumerate(reader.pages, start=1):
            txt = page.extract_text() or ""
            page_texts.append((idx, txt, []))

    # Detect scanned pages via PyMuPDF and render PNGs for Vision inspection
    try:
        doc = pymupdf.open(str(pdf_path))
        for pno, txt, _ in page_texts:
            if len(txt.strip()) < 40 and pno <= len(doc):
                page_obj = doc[pno - 1]
                if page_obj.get_images():
                    SCANNED_DIR.mkdir(parents=True, exist_ok=True)
                    out_png = SCANNED_DIR / f"{pdf_path.stem}_p{pno:03d}.png"
                    if not out_png.exists():
                        pix = page_obj.get_pixmap(dpi=200)
                        pix.save(str(out_png))
                    scanned_pages.append(
                        {
                            "page_number": pno,
                            "image_path": str(out_png.relative_to(ROOT)).replace("\\", "/"),
                            "text_chars": len(txt.strip()),
                        }
                    )
        doc.close()
    except Exception as exc:
        print(f"  [pymupdf scan check warn] {pdf_path.name}: {exc}")

    first_text = "\n".join(t for _, t, _ in page_texts[:3])
    doc_year = extract_year_from_meta_and_text(meta, first_text, pdf_path.name)

    evidence_hits: List[Dict[str, Any]] = []
    for pno, txt, tables in page_texts:
        hits = find_relevant_snippets(txt, tables)
        for h in hits:
            evidence_hits.append(
                {
                    "page_number": pno,
                    "matched_keywords": h["matched_keywords"],
                    "full_paragraph_quote": h["quote"],
                    "extracted_tables": h.get("table_data", []),
                }
            )

    publisher = meta.get("Author") or meta.get("Creator") or domain
    if "indikafoundation" in domain or "indika foundation" in first_text.lower():
        publisher = "Indika Foundation"
    elif "satyaterrabhinneka" in domain or "satya terra bhinneka" in first_text.lower():
        publisher = "Universitas Satya Terra Bhinneka"

    return {
        "pdf_filename": pdf_path.name,
        "local_path": str(pdf_path.relative_to(ROOT)).replace("\\", "/"),
        "source_url": source_url,
        "source_tags": source_tags,
        "domain": domain,
        "publisher_org": str(publisher),
        "document_year": doc_year,
        "total_pages": total_pages,
        "scanned_pages_count": len(scanned_pages),
        "scanned_pages": scanned_pages,
        "is_ycist_relevant": len(evidence_hits) > 0,
        "evidence_hits_count": len(evidence_hits),
        "evidence_hits": evidence_hits,
    }


def main() -> None:
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    SCANNED_DIR.mkdir(parents=True, exist_ok=True)

    pdf_candidates: Dict[str, Set[str]] = {}
    extra_partner_pages: Set[str] = set()
    for wf in sorted(WEB_SCRAPE_DIR.glob("*web_discovery.json")):
        with wf.open("r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            continue
        for u in data.get("discovered_pdf_links", []):
            pdf_candidates.setdefault(u, set()).add(f"web_discovery:{wf.name}")
        for rec in data.get("records", []):
            if rec.get("is_pdf") and rec.get("is_ycist_relevant"):
                u = rec.get("canonical_url") or rec.get("url")
                if u:
                    pdf_candidates.setdefault(u, set()).add("web_discovery_direct")
            if rec.get("is_ycist_relevant"):
                for u in rec.get("pdf_links", []):
                    pdf_candidates.setdefault(u, set()).add("web_discovery_linked")
                rec_url = rec.get("canonical_url") or rec.get("url") or ""
                if any(dom in rec_url.lower() for dom in ("indikafoundation.org", "satyaterrabhinneka.ac.id", ".ac.id", ".go.id", ".or.id")):
                    extra_partner_pages.add(rec_url)
                for out_u in rec.get("outbound_links", []):
                    if "drive.google.com" in out_u.lower() or ".pdf" in out_u.lower():
                        if "drive.google.com/file/d/" in out_u:
                            m = re.search(r"/file/d/([a-zA-Z0-9_-]+)", out_u)
                            if m:
                                pdf_candidates.setdefault(f"https://drive.google.com/uc?export=download&id={m.group(1)}", set()).add("gdrive_outbound")
                        elif ".pdf" in out_u.lower():
                            pdf_candidates.setdefault(out_u, set()).add("outbound_pdf")

    with httpx.Client(headers={"User-Agent": USER_AGENT}, verify=True) as client:
        extra_pdfs = discover_extra_pdf_links(client, extra_partner_pages)
        for u, tags in extra_pdfs.items():
            pdf_candidates.setdefault(u, set()).update(tags)

        print(f"Total unique PDF candidate URLs: {len(pdf_candidates)}")
        extracted_docs: List[Dict[str, Any]] = []
        failed_downloads: List[Dict[str, str]] = []

        for idx, (url, tags) in enumerate(sorted(pdf_candidates.items()), start=1):
            fname = slugify_filename(url)
            dest = PDF_DIR / fname
            ok, msg = download_pdf(client, url, dest)
            print(f"  [{idx}/{len(pdf_candidates)}] {ok} ({msg}) -> {url[:85]}")
            if not ok:
                failed_downloads.append({"url": url, "reason": msg})
                continue
            doc_info = process_pdf(dest, url, sorted(tags))
            extracted_docs.append(doc_info)

    relevant_docs = [d for d in extracted_docs if d["is_ycist_relevant"]]
    scanned_queue = [
        {"pdf_filename": d["pdf_filename"], "source_url": d["source_url"], "scanned_pages": d["scanned_pages"]}
        for d in extracted_docs
        if d["scanned_pages_count"] > 0
    ]

    date_prefix = datetime.now().strftime("%Y-%m-%d")
    out_file = PDF_DIR / f"{date_prefix}_pdf_extracted.json"
    payload = {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "summary": {
            "candidate_pdf_urls": len(pdf_candidates),
            "downloaded_pdfs": len(extracted_docs),
            "relevant_pdfs": len(relevant_docs),
            "total_evidence_hits": sum(d["evidence_hits_count"] for d in relevant_docs),
            "pdfs_with_scanned_pages": len(scanned_queue),
            "failed_downloads_count": len(failed_downloads),
        },
        "scanned_pages_manifest": scanned_queue,
        "failed_downloads": failed_downloads,
        "documents": extracted_docs,
    }
    with out_file.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)

    rel_out = str(out_file.relative_to(ROOT)).replace("\\", "/")
    update_stage(
        "stage_2",
        "IN_PROGRESS",
        outputs=[rel_out],
        metrics={
            "pdfs_downloaded": len(extracted_docs),
            "pdfs_relevant": len(relevant_docs),
            "pdf_evidence_hits": payload["summary"]["total_evidence_hits"],
        },
        notes=f"Stage 2B PDF extraction complete: {len(relevant_docs)} relevant PDFs.",
    )
    print(f"STAGE_2B_DONE: {out_file} ({len(relevant_docs)} relevant PDFs)")


if __name__ == "__main__":
    main()
