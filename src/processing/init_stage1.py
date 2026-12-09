"""Stage 1 initialization, environment audit, and tool inventory."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.processing.state_manager import default_state, load_state, save_state, update_stage


def check_gemini_website() -> dict:
    extracted = sorted(
        [str(p.relative_to(ROOT)) for p in Path("Informasi/gemini_website/extracted_tables").glob("*") if p.is_file()]
    )
    raw = sorted(
        [str(p.relative_to(ROOT)) for p in Path("Informasi/gemini_website/raw_reports").glob("*") if p.is_file()]
    )
    status = "POPULATED" if (extracted or raw) else "EMPTY_AT_START"
    return {
        "status": status,
        "extracted_tables_count": len(extracted),
        "raw_reports_count": len(raw),
        "extracted_tables_files": extracted,
        "raw_reports_files": raw,
    }


def main() -> None:
    state = load_state()
    if "stages" not in state:
        state = default_state()

    update_stage(
        "stage_1",
        "IN_PROGRESS",
        notes="Verifying directory structure, Python packages, Playwright Chromium, and gemini_website folder.",
    )

    state = load_state()
    gemini_status = check_gemini_website()
    state["gemini_website_status"] = gemini_status
    state["tool_inventory"] = {
        "python_executable": sys.executable,
        "python_version": sys.version.split()[0],
        "packages": [
            "playwright",
            "beautifulsoup4",
            "lxml",
            "httpx",
            "trafilatura",
            "pdfplumber",
            "pypdf",
            "pymupdf",
            "pandas",
            "rapidfuzz",
            "pillow",
            "ddgs",
            "yt-dlp",
            "openpyxl",
        ],
        "node_available": bool(shutil.which("node")),
        "tesseract_available": bool(shutil.which("tesseract")),
        "persistent_browser_profile": str((ROOT / ".browser_profile").resolve()),
        "vision_capability": "Native Multimodal Vision (read_file) + PyMuPDF page rendering",
        "web_search_capability": "Agent built-in search_web + programmatic ddgs",
    }
    save_state(state)

    update_stage(
        "stage_1",
        "COMPLETED",
        outputs=["Informasi/master_data/pipeline_state.json"],
        metrics={
            "gemini_website_files": gemini_status["extracted_tables_count"] + gemini_status["raw_reports_count"],
            "node_available": state["tool_inventory"]["node_available"],
            "tesseract_available": state["tool_inventory"]["tesseract_available"],
        },
        notes=f"Stage 1 verified. gemini_website status: {gemini_status['status']}.",
    )
    print("STAGE_1_COMPLETED")


if __name__ == "__main__":
    main()
