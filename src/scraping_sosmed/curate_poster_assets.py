"""Step 3C Cleanup: Remove non-YCIST passive-API noise, archive non-flyer media, and rebuild curated poster manifest."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Any, Dict, List, Set

ROOT = Path(__file__).resolve().parents[2]
IG_DIR = ROOT / "Informasi" / "antigravity" / "instagram"
FB_DIR = ROOT / "Informasi" / "antigravity" / "facebook"
POSTER_DIR = ROOT / "Informasi" / "antigravity" / "assets_poster"
CROPS_DIR = POSTER_DIR / "_crops"
IG_ARCHIVE_DIR = IG_DIR / "media_archive"
FB_ARCHIVE_DIR = FB_DIR / "media_archive"

HIGH_VALUE_MULTI_SLIDE = {
    "C86sNs7SwT-",
    "DOYMmgBEkf6",
    "C_fs109ybF9",
    "DB0RZy3ScJP",
    "CVm69KdDhEB",
    "DdQOW16j1pw",
    "DdFZ_uJkz6_",
    "DfOfBXdP311",
    "C9hcugMSn6V",
    "C8oFndtyF-_",
    "DYExZ0TgfRC",
    "C7X_Q0nSJMw",
    "CxogiRJSYag",
    "C03vfD8S0T7",
    "Cy4wvB2yOF4",
    "CvzmUayJUK_",
    "CGs4wTaAsb-",
    "CHwAdWujrPl",
    "CH5E2MGDOdQ",
    "C4zWTceSjsd",
    "CKsxpj0MhU8",
    "CJdtSWPgZyS",
    "CObWXTRM1dQ",
}

GREETING_PREFIXES = (
    "selamat hari raya",
    "selamat natal",
    "selamat tahun baru",
    "gong xi fa cai",
    "selamat merayakan deepavali",
    "selamat idul",
    "selamat merayakan imlek",
    "happy new year",
    "merry christmas",
    "selamat hari pahlawan",
    "selamat hari kemerdekaan",
    "selamat hari ibu",
    "selamat hari buruh",
    "selamat hari lahir pancasila",
    "selamat hari bumi",
    "selamat hari pendidikan",
)


def is_strict_ycist_post(p: Dict[str, Any]) -> bool:
    authors = [h.lower() for h in (p.get("author_and_collab_handles") or []) if h]
    cap = (p.get("caption") or "").lower()
    ut = [u.lower() for u in (p.get("photo_usertags") or [])]
    return (
        "cahaya.inspirasi.sofyantan" in authors
        or "cahaya.inspirasi.sofyantan" in ut
        or "@cahaya.inspirasi.sofyantan" in cap
        or "yayasan cahaya inspirasi sofyan tan" in cap
        or "cahaya inspirasi sofyan tan" in cap
        or "sofyan tan scholarship" in cap
        or "beasiswa sofyan tan" in cap
        or (re.search(r"\bycist\b", cap) is not None)
        or ("harmony cards" in cap and any(k in cap for k in ("indika", "medan", "sofyan", "ycist", "peace")))
        or ("gerak dampak academy" in cap or "gerakdampak academy" in cap)
        or ("inspiraction" in cap and any(k in cap for k in ("bhinneka", "sll", "rise", "ycist")))
    )


def main() -> None:
    ig_files = sorted(IG_DIR.glob("*instagram_full.json"))
    if not ig_files:
        raise FileNotFoundError("No *instagram_full.json found")
    ig_path = ig_files[-1]
    ig_data = json.loads(ig_path.read_text(encoding="utf-8"))

    all_image_exts = {".jpg", ".jpeg", ".png", ".webp"}
    existing_assets = {
        str(f.relative_to(ROOT)).replace("\\", "/"): f
        for f in POSTER_DIR.iterdir()
        if f.is_file() and f.suffix.lower() in all_image_exts
    }

    strict_posts: List[Dict[str, Any]] = []
    excluded_noise_posts = 0
    strict_all_imgs: Set[str] = set()

    for p in ig_data.get("posts", []):
        if is_strict_ycist_post(p):
            strict_posts.append(p)
            strict_all_imgs.update(p.get("downloaded_images") or [])
        else:
            excluded_noise_posts += 1

    # Determine which assets to KEEP in assets_poster/
    web_imgs = {k for k in existing_assets if Path(k).name.startswith("web_")}
    keep_imgs: Set[str] = set(web_imgs)

    for p in strict_posts:
        sc = p.get("shortcode", "")
        imgs = [im for im in (p.get("downloaded_images") or []) if im in existing_assets]
        if not imgs:
            continue
        cap = (p.get("caption") or "").lower()
        authors = [h.lower() for h in (p.get("author_and_collab_handles") or []) if h]
        if p.get("post_type") == "reel":
            continue
        if "#agentofimpactfulyouth" in cap and "cahaya.inspirasi.sofyantan" not in authors:
            continue
        if p.get("primary_author") == "goms_7barani89":
            continue
        if any(g in cap[:120] for g in GREETING_PREFIXES) and not p.get("is_collab"):
            continue
        keep_imgs.add(imgs[0])
        if sc in HIGH_VALUE_MULTI_SLIDE:
            keep_imgs.update(imgs)

    # Remove passive noise IG images, archive strict non-poster IG media & non-relevant FB images
    IG_ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
    FB_ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
    deleted_noise = 0
    archived_ig = 0
    archived_fb = 0
    moved_map: Dict[str, str] = {}

    for rel_path, fpath in existing_assets.items():
        if rel_path in keep_imgs:
            continue
        if rel_path in strict_all_imgs:
            dest = IG_ARCHIVE_DIR / fpath.name
            shutil.move(str(fpath), str(dest))
            moved_map[rel_path] = str(dest.relative_to(ROOT)).replace("\\", "/")
            archived_ig += 1
        elif fpath.name.startswith("fb_"):
            dest = FB_ARCHIVE_DIR / fpath.name
            shutil.move(str(fpath), str(dest))
            archived_fb += 1
        else:
            fpath.unlink(missing_ok=True)
            deleted_noise += 1

    # Update downloaded_images paths in strict_posts & update summary
    for p in strict_posts:
        new_imgs = []
        for im in p.get("downloaded_images") or []:
            if im in keep_imgs:
                new_imgs.append(im)
            elif im in moved_map:
                new_imgs.append(moved_map[im])
        p["downloaded_images"] = new_imgs
        p["kept_poster_images"] = [im for im in new_imgs if im in keep_imgs]

    raw_nodes = ig_data["summary"].get("total_posts_extracted", 11565)
    ig_data["summary"].update(
        {
            "raw_nodes_captured": raw_nodes,
            "ycist_relevant_posts": len(strict_posts),
            "strict_ycist_relevant_posts": len(strict_posts),
            "excluded_passive_noise_posts": excluded_noise_posts,
            "collab_posts_count": sum(1 for p in strict_posts if p.get("is_collab")),
            "tagged_posts_count": sum(1 for p in strict_posts if "tagged" in p.get("source_area", "")),
            "posters_kept_count": sum(len(p.get("kept_poster_images", [])) for p in strict_posts),
            "archived_non_poster_media_count": archived_ig,
        }
    )
    ig_data["posts"] = strict_posts
    ig_path.write_text(json.dumps(ig_data, indent=2, ensure_ascii=False), encoding="utf-8")

    # Clear stale _crops so poster_analyzer.py regenerates clean crops only for curated posters
    if CROPS_DIR.exists():
        shutil.rmtree(CROPS_DIR, ignore_errors=True)

    remaining = [f for f in POSTER_DIR.iterdir() if f.is_file() and f.suffix.lower() in all_image_exts]
    print(
        f"CURATE_POSTERS_OK: kept={len(remaining)}, archived_ig={archived_ig}, "
        f"archived_fb={archived_fb}, deleted_noise={deleted_noise}, strict_posts={len(strict_posts)}"
    )


if __name__ == "__main__":
    main()
