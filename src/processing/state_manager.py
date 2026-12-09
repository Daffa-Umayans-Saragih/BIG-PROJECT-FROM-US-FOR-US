"""Pipeline state management for autonomous 7-stage YCIST research execution."""

from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

STATE_FILE = Path("Informasi/master_data/pipeline_state.json")

STAGE_KEYS = [
    "stage_1",
    "stage_2",
    "stage_3",
    "stage_4",
    "stage_5",
    "stage_6",
    "stage_7",
]

STAGE_TITLES = {
    "stage_1": "Persiapan Lingkungan & Audit Awal",
    "stage_2": "Penjelajahan Internet Mendalam & Ekstraksi Dokumen PDF",
    "stage_3": "Penjelajahan Media Sosial Mendalam & Analisis Poster",
    "stage_4": "Penggalian Profil Mendalam Setiap Mitra",
    "stage_5": "Penggabungan, Deduplikasi, & Normalisasi",
    "stage_6": "Siklus Audit & Recheck Otonomus 6 Lapis",
    "stage_7": "Analisis Akhir & Penyusunan Laporan Komprehensif",
}


def now_iso() -> str:
    """Return local ISO 8601 timestamp."""
    return datetime.now().astimezone().isoformat(timespec="seconds")


def default_state() -> Dict[str, Any]:
    """Create a fresh pipeline state dictionary."""
    ts = now_iso()
    stages = {}
    for key in STAGE_KEYS:
        stages[key] = {
            "name": STAGE_TITLES[key],
            "status": "PENDING",
            "started_at": None,
            "updated_at": ts,
            "completed_at": None,
            "outputs": [],
            "metrics": {},
            "notes": "",
        }
    return {
        "project": "Yayasan Cahaya Inspirasi Sofyan Tan (YCIST) Partner & Collaboration Intelligence",
        "overall_status": "IN_PROGRESS",
        "created_at": ts,
        "updated_at": ts,
        "waiting_for_login": None,
        "tool_inventory": {},
        "gemini_website_status": {},
        "stages": stages,
    }


def load_state(state_path: Path = STATE_FILE) -> Dict[str, Any]:
    """Load pipeline_state.json or return default state if missing."""
    if not state_path.exists():
        return default_state()
    with state_path.open("r", encoding="utf-8") as f:
        return json.load(f)


def save_state(state: Dict[str, Any], state_path: Path = STATE_FILE) -> None:
    """Atomically save pipeline_state.json."""
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state["updated_at"] = now_iso()
    fd, tmp_path = tempfile.mkstemp(
        dir=str(state_path.parent), prefix=".tmp_state_", suffix=".json"
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=2, ensure_ascii=False)
        os.replace(tmp_path, state_path)
    except Exception:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
        raise


def update_stage(
    stage_key: str,
    status: str,
    outputs: Optional[List[str]] = None,
    metrics: Optional[Dict[str, Any]] = None,
    notes: Optional[str] = None,
    waiting_for_login: Optional[Dict[str, Any]] = None,
    overall_status: Optional[str] = None,
    state_path: Path = STATE_FILE,
) -> Dict[str, Any]:
    """Update a stage status and metadata atomically."""
    state = load_state(state_path)
    if stage_key not in state["stages"]:
        raise ValueError(f"Unknown stage key: {stage_key}")
    stage = state["stages"][stage_key]
    ts = now_iso()
    if status == "IN_PROGRESS" and not stage.get("started_at"):
        stage["started_at"] = ts
    stage["status"] = status
    stage["updated_at"] = ts
    if status == "COMPLETED":
        stage["completed_at"] = ts
    if outputs is not None:
        existing = stage.get("outputs", [])
        merged = list(dict.fromkeys(existing + outputs))
        stage["outputs"] = merged
    if metrics is not None:
        stage.setdefault("metrics", {}).update(metrics)
    if notes is not None:
        stage["notes"] = notes
    if waiting_for_login is not None:
        state["waiting_for_login"] = waiting_for_login
    elif status != "WAITING_FOR_LOGIN" and state.get("overall_status") == "WAITING_FOR_LOGIN":
        state["waiting_for_login"] = None

    if overall_status is not None:
        state["overall_status"] = overall_status
    elif status == "WAITING_FOR_LOGIN":
        state["overall_status"] = "WAITING_FOR_LOGIN"
    elif stage_key == "stage_7" and status == "COMPLETED":
        state["overall_status"] = "COMPLETED"
    else:
        state["overall_status"] = "IN_PROGRESS"

    save_state(state, state_path)
    return state
