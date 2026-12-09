"""Read-only cross-source miner to enumerate every partner, collab, tagged post, and earliest date."""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[2]
INFO = ROOT / "Informasi" / "antigravity"

ECOSYSTEM_SELF_HANDLES = {
    "cahaya.inspirasi.sofyantan",
    "rise.stbhinneka",
    "sll.stbhinneka",
    "stbhinneka_uni",
    "stbhinneka.healingspace",
    "stbhinneka.career",
    "pamas.stbhinneka",
    "kmmh_stbhinneka",
    "perguruansultaniskandarmuda",
    "smasultaniskandarmuda",
    "smksultaniskandarmuda",
    "sdsultaniskandarmuda",
    "layananpsikologiypsim",
    "anakasuhsultaniskandarmuda",
    "drsofyantan",
    "sofyantan1959",
    "smpsultaniskandarmuda",
    "cims.stbhinneka",
    "lppm_stbhinneka",
    "informatika.stbhinneka",
    "ppkpt.stbhinneka",
    "pamasdr.sofyantan",
}


def load_latest(folder: Path, pattern: str) -> Dict[str, Any]:
    files = sorted(folder.glob(pattern))
    if not files:
        return {}
    return json.loads(files[-1].read_text(encoding="utf-8"))


def main() -> None:
    ig = load_latest(INFO / "instagram", "*instagram_full.json")
    fb = load_latest(INFO / "facebook", "*facebook_full.json")
    web = load_latest(INFO / "web_scrape", "*web_discovery.json")
    ypsim_path = INFO / "web_scrape" / "ypsim_official_crawl.json"
    ypsim = json.loads(ypsim_path.read_text(encoding="utf-8")) if ypsim_path.exists() else {}
    pdf = load_latest(INFO / "pdf_documents", "*pdf_extracted.json")
    ytli = load_latest(INFO / "web_scrape", "*youtube_linkedin.json")
    poster = load_latest(INFO / "assets_poster", "*poster_extracted.json")

    print("=== SUMMARY COUNTS ===")
    print("IG relevant posts:", len(ig.get("posts", [])))
    print("FB timeline:", len(fb.get("timeline_posts", [])), "events:", len(fb.get("events", [])), "search:", len(fb.get("public_search_posts", [])))
    print("Web relevant:", sum(1 for r in web.get("records", []) if r.get("is_ycist_relevant")))
    print("YPSIM crawl pages:", len(ypsim.get("pages", [])))
    print("PDF relevant hits:", sum(len(d.get("hits", [])) for d in pdf.get("documents", [])))
    print("YouTube videos:", len(ytli.get("youtube_videos", [])), "LI companies:", len(ytli.get("linkedin", {}).get("companies", [])))
    print("Posters extracted:", len(poster.get("posters", [])))

    posts = ig.get("posts", [])
    print("\n=== IG EXTERNAL COLLABS & TAGGED POSTS (NON-ECOSYSTEM-SELF) ===")
    ext_items = []
    for p in posts:
        authors = [a.lower() for a in p.get("author_and_collab_handles", []) if a]
        non_self = [a for a in authors if a not in ECOSYSTEM_SELF_HANDLES]
        if non_self and (p.get("is_collab") or "tagged" in p.get("source_area", "")):
            ext_items.append(p)
    for p in sorted(ext_items, key=lambda x: x.get("date") or "9999"):
        cap = (p.get("caption") or "").replace("\n", " ")[:180]
        print(f"  {p.get('date')} | {p.get('source_area')} | authors={p.get('author_and_collab_handles')} | imgs={len(p.get('downloaded_images',[]))} | {p.get('permalink')} | {cap}")

    print("\n=== IG ECOSYSTEM COLLABS / PARTNERSHIPS MENTIONING YPSIM/USTB/GDA/HARMONY/INSPIRACTION ===")
    eco_collabs = []
    for p in posts:
        authors = [a.lower() for a in p.get("author_and_collab_handles", []) if a]
        if p.get("is_collab") or p.get("source_area", "").startswith("ycist_"):
            mentions = [m.lower().lstrip("@") for m in p.get("mentions", [])]
            ext_m = [m for m in mentions if m not in ECOSYSTEM_SELF_HANDLES]
            if ext_m:
                eco_collabs.append((p.get("date") or "9999", ext_m, p))
    by_ext = defaultdict(list)
    for d, ext_m, p in eco_collabs:
        for m in ext_m:
            by_ext[m].append((d, p.get("permalink"), (p.get("caption") or "").replace("\n", " ")[:140]))
    for m, occs in sorted(by_ext.items(), key=lambda x: (-len(x[1]), x[0])):
        occs_sorted = sorted(occs)
        print(f"  @{m} ({len(occs)} posts, earliest {occs_sorted[0][0]}): {occs_sorted[0][1]} | {occs_sorted[0][2]}")

    print("\n=== IG EARLIEST 20 POSTS CHRONOLOGICALLY ===")
    dated = [p for p in posts if p.get("date")]
    for p in sorted(dated, key=lambda x: x["date"])[:20]:
        cap = (p.get("caption") or "").replace("\n", " ")[:140]
        print(f"  {p['date']} | {p.get('source_area')} | authors={p.get('author_and_collab_handles')} | {p.get('permalink')} | {cap}")

    print("\n=== IG POSTS WITH EXTERNAL URLS / PARTNER KEYWORDS ===")
    kw_pat = re.compile(r"(peacegen|indika|beneran|campaign\.com|positif|posi|kamar belajar|yelmedan|nauli|aequum|mimpimovement|kemenpora|komisi x|perbasi|pusdatin|kemendik|methodist|muhammadiyah|khairul imam|sman |duta muda|hostinger|inki|king's college|usu|unimed|uinsu|mpr ri|bpip|bnpt|wahid|maarif|setara|kesbangpol|disdik|pemko|dinas|rotary|unesco|unicef|undp|usaid|kompas|tribun|inews|waspada|analisa)", re.I)
    kw_hits = defaultdict(list)
    for p in posts:
        cap = (p.get("caption") or "").replace("\n", " ")
        for m in kw_pat.findall(cap):
            kw_hits[m.lower()].append((p.get("date") or "9999", p.get("permalink"), cap[:140]))
    for k, occs in sorted(kw_hits.items(), key=lambda x: -len(x[1])):
        occs_sorted = sorted(occs)
        print(f"  KW '{k}' ({len(occs)} hits, earliest {occs_sorted[0][0]}): {occs_sorted[0][1]} | {occs_sorted[0][2]}")

    if fb:
        print("\n=== FB SUMMARY & POSTS/EVENTS ===")
        for ev in fb.get("events", []):
            print(f"  FB_EVENT: {ev.get('title')} | {ev.get('event_url')} | {ev.get('full_text','')[:160].replace(chr(10),' ')}")
        for tp in fb.get("timeline_posts", []) + fb.get("public_search_posts", []):
            print(f"  FB_POST: {tp.get('date_hint')} | {tp.get('source_tag')} | {tp.get('permalink')} | {tp.get('text','')[:160].replace(chr(10),' ')}")


if __name__ == "__main__":
    main()
