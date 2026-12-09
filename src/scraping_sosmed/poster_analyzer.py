"""Stage 3C: Poster Preparation, Web Poster Downloader, Deduplication & Crop Generator for Multimodal Vision."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Set
from urllib.parse import urlparse

import httpx
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.processing.state_manager import update_stage

POSTER_DIR = ROOT / "Informasi" / "antigravity" / "assets_poster"
CROPS_DIR = POSTER_DIR / "_crops"
WEB_SCRAPE_DIR = ROOT / "Informasi" / "antigravity" / "web_scrape"
IG_DIR = ROOT / "Informasi" / "antigravity" / "instagram"
FB_DIR = ROOT / "Informasi" / "antigravity" / "facebook"

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}


def download_web_posters() -> List[Dict[str, str]]:
    """Download candidate poster/event images referenced in relevant web articles."""
    downloaded: List[Dict[str, str]] = []
    seen_urls: Set[str] = set()

    with httpx.Client(follow_redirects=True, timeout=25.0) as client:
        for wf in sorted(WEB_SCRAPE_DIR.glob("*web_discovery.json")):
            data = json.loads(wf.read_text(encoding="utf-8"))
            for rec in data.get("records", []):
                if not rec.get("is_ycist_relevant"):
                    continue
                src_url = rec.get("canonical_url") or rec.get("url")
                domain = (rec.get("domain") or "web").replace("www.", "").replace(".", "_")
                pub_date = (rec.get("publish_date") or "nodate").replace("-", "")
                for img_url in rec.get("candidate_poster_images", [])[:5]:
                    if img_url in seen_urls:
                        continue
                    seen_urls.add(img_url)
                    low = img_url.lower()
                    if any(skip in low for skip in ("logo", "favicon", "avatar", "sprite", "icon", "ads")):
                        continue
                    h = hashlib.md5(img_url.encode("utf-8")).hexdigest()[:8]
                    fname = f"web_{pub_date}_{domain}_{h}.jpg"
                    dest = POSTER_DIR / fname
                    try:
                        if not dest.exists():
                            r = client.get(img_url, headers={"User-Agent": "Mozilla/5.0"})
                            if r.status_code != 200 or len(r.content) < 12000:
                                continue
                            dest.write_bytes(r.content)
                        with Image.open(dest) as im:
                            w, h_px = im.size
                        if w < 350 or h_px < 350:
                            dest.unlink(missing_ok=True)
                            continue
                        downloaded.append(
                            {
                                "poster_file": str(dest.relative_to(ROOT)).replace("\\", "/"),
                                "source_article_url": src_url,
                                "article_title": rec.get("title", ""),
                                "publish_date": rec.get("publish_date"),
                                "image_url": img_url,
                            }
                        )
                    except Exception:
                        dest.unlink(missing_ok=True)
    return downloaded


def build_parent_metadata_index() -> Dict[str, Dict[str, Any]]:
    """Map downloaded_images relative paths back to parent IG, FB, or Web metadata."""
    index: Dict[str, Dict[str, Any]] = {}

    for igf in sorted(IG_DIR.glob("*instagram_full*.json")):
        data = json.loads(igf.read_text(encoding="utf-8"))
        for post in data.get("posts", []):
            for rel_img in post.get("downloaded_images", []):
                index[rel_img] = {
                    "platform": "instagram",
                    "url_postingan_asal": post.get("permalink"),
                    "date": post.get("date"),
                    "author": post.get("primary_author"),
                    "collab_handles": post.get("author_and_collab_handles", []),
                    "mentions": post.get("mentions", []),
                    "caption_snippet": (post.get("caption") or "")[:600],
                }

    for fbf in sorted(FB_DIR.glob("*facebook_full*.json")):
        data = json.loads(fbf.read_text(encoding="utf-8"))
        for post in data.get("timeline_posts", []) + data.get("public_search_posts", []):
            for rel_img in post.get("downloaded_images", []):
                index[rel_img] = {
                    "platform": "facebook_post",
                    "url_postingan_asal": post.get("permalink"),
                    "date": post.get("date_hint"),
                    "caption_snippet": (post.get("text") or "")[:600],
                }
        for ev in data.get("events", []):
            for rel_img in ev.get("downloaded_images", []):
                index[rel_img] = {
                    "platform": "facebook_event",
                    "url_postingan_asal": ev.get("event_url"),
                    "date": None,
                    "caption_snippet": f"{ev.get('title', '')}\n{ev.get('full_text', '')}"[:600],
                }
        for ph in data.get("photos_albums", []):
            rel_img = ph.get("downloaded_image")
            if rel_img:
                index[rel_img] = {
                    "platform": "facebook_album",
                    "url_postingan_asal": ph.get("photo_url"),
                    "date": None,
                    "caption_snippet": ph.get("alt_text", ""),
                }

    return index


def prepare_manifest_and_crops() -> None:
    POSTER_DIR.mkdir(parents=True, exist_ok=True)
    CROPS_DIR.mkdir(parents=True, exist_ok=True)

    web_map = {item["poster_file"]: item for item in download_web_posters()}
    parent_index = build_parent_metadata_index()

    seen_hashes: Dict[str, str] = {}
    manifest_items: List[Dict[str, Any]] = []
    skipped_duplicates: List[str] = []
    skipped_small: List[str] = []

    for img_path in sorted(POSTER_DIR.iterdir()):
        if not img_path.is_file() or img_path.suffix.lower() not in IMAGE_EXTS:
            continue
        raw_bytes = img_path.read_bytes()
        sha = hashlib.sha256(raw_bytes).hexdigest()
        rel_path = str(img_path.relative_to(ROOT)).replace("\\", "/")

        if sha in seen_hashes:
            skipped_duplicates.append(f"{rel_path} == {seen_hashes[sha]}")
            continue
        seen_hashes[sha] = rel_path

        try:
            with Image.open(img_path) as im:
                w, h = im.size
                if w < 200 or h < 200:
                    skipped_small.append(rel_path)
                    continue
                rgb = im.convert("RGB")
                # Generate high-res top 28% and bottom 28% crops (2x upscaled) for tiny partner logos
                header_box = (0, 0, w, max(1, int(h * 0.28)))
                footer_box = (0, max(0, int(h * 0.72)), w, h)
                header_crop = rgb.crop(header_box).resize((w * 2, max(1, int(h * 0.28)) * 2), Image.Resampling.LANCZOS)
                footer_crop = rgb.crop(footer_box).resize((w * 2, max(1, h - int(h * 0.72)) * 2), Image.Resampling.LANCZOS)
                h_path = CROPS_DIR / f"{img_path.stem}_header.jpg"
                f_path = CROPS_DIR / f"{img_path.stem}_footer.jpg"
                header_crop.save(h_path, quality=92)
                footer_crop.save(f_path, quality=92)
        except Exception as exc:
            skipped_small.append(f"{rel_path} (error: {exc})")
            continue

        meta = parent_index.get(rel_path) or {}
        if not meta and rel_path in web_map:
            wm = web_map[rel_path]
            meta = {
                "platform": "web",
                "url_postingan_asal": wm["source_article_url"],
                "date": wm["publish_date"],
                "caption_snippet": wm["article_title"],
            }

        manifest_items.append(
            {
                "nama_file_poster": img_path.name,
                "relative_path": rel_path,
                "header_crop_path": str(h_path.relative_to(ROOT)).replace("\\", "/"),
                "footer_crop_path": str(f_path.relative_to(ROOT)).replace("\\", "/"),
                "width": w,
                "height": h,
                "sha256": sha,
                "parent_metadata": meta,
            }
        )

    manifest = {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "total_unique_posters": len(manifest_items),
        "skipped_duplicates_count": len(skipped_duplicates),
        "skipped_small_or_invalid_count": len(skipped_small),
        "skipped_duplicates": skipped_duplicates,
        "posters": manifest_items,
    }
    manifest_file = POSTER_DIR / "poster_manifest.json"
    manifest_file.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"POSTER_MANIFEST_READY: {len(manifest_items)} unique posters prepared in {manifest_file}")


def validate_poster_extracted() -> None:
    manifest = json.loads((POSTER_DIR / "poster_manifest.json").read_text(encoding="utf-8"))
    extracted_files = sorted(POSTER_DIR.glob("*poster_extracted*.json"))
    if not extracted_files:
        print("NO_POSTER_EXTRACTED_JSON_FOUND")
        sys.exit(1)

    extracted_names: Set[str] = set()
    total_partners_detected = 0
    for ef in extracted_files:
        data = json.loads(ef.read_text(encoding="utf-8"))
        for item in data.get("posters", []):
            extracted_names.add(item["nama_file_poster"])
            total_partners_detected += len(item.get("daftar_mitra_terdeteksi", []))

    manifest_names = {p["nama_file_poster"] for p in manifest.get("posters", [])}
    missing = sorted(manifest_names - extracted_names)
    print(f"Extracted {len(extracted_names)}/{len(manifest_names)} posters; total partner detections={total_partners_detected}")
    if missing:
        print(f"MISSING_POSTERS: {missing}")
        sys.exit(1)

    update_stage(
        "stage_3",
        "COMPLETED",
        outputs=[str(ef.relative_to(ROOT)).replace("\\", "/") for ef in extracted_files],
        metrics={
            "unique_posters_analyzed": len(extracted_names),
            "poster_partner_detections": total_partners_detected,
        },
        notes="Stage 3 (Instagram, Facebook, and Multimodal Poster Vision Intelligence) COMPLETED.",
    )
    print("STAGE_3_COMPLETED")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--validate", action="store_true", help="Validate Vision extraction coverage and complete Stage 3")
    args = parser.parse_args()
    if args.validate:
        validate_poster_extracted()
    else:
        prepare_manifest_and_crops()


if __name__ == "__main__":
    main()
