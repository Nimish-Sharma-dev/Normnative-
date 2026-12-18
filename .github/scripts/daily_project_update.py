"""Apply one reviewed, date-specific hardening change from GitHub Actions."""

from __future__ import annotations

import argparse
from datetime import date, datetime
import os
from zoneinfo import ZoneInfo

from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
API_FILE = ROOT / "src" / "dashboard_api" / "api" / "main.py"
INDIA_TZ = ZoneInfo("Asia/Kolkata")


def replace_once(source: str, old: str, new: str, label: str) -> str:
    count = source.count(old)
    if count != 1:
        raise RuntimeError(f"Expected one match for {label}, found {count}; refusing to edit")
    return source.replace(old, new, 1)


def harden_incident_file_access(source: str) -> str:
    source = replace_once(
        source,
        "from fastapi import FastAPI, WebSocket, WebSocketDisconnect\n",
        "from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect\n",
        "FastAPI imports",
    )
    source = replace_once(
        source,
        "import os\n",
        "import os\nfrom pathlib import Path\n",
        "pathlib import",
    )
    source = replace_once(
        source,
        "OUTPUT_DIR = os.getenv(\"OUTPUT_DIR\", os.path.join(os.path.dirname(os.path.abspath(__file__)), \"..\", \"..\", \"..\", \"output\", \"incidents\"))\n",
        "OUTPUT_DIR = Path(os.getenv(\"OUTPUT_DIR\", os.path.join(os.path.dirname(os.path.abspath(__file__)), \"..\", \"..\", \"..\", \"output\", \"incidents\"))).resolve()\n\n\ndef _incident_file_path(incident_id: str) -> Path | None:\n    \"\"\"Resolve an incident file only when it stays inside OUTPUT_DIR.\"\"\"\n    root = OUTPUT_DIR.resolve()\n    candidate = (root / f\"{incident_id}.json\").resolve()\n    return candidate if candidate.is_relative_to(root) else None\n",
        "incident output path configuration",
    )
    source = replace_once(
        source,
        "        path = f\"{OUTPUT_DIR}/{incident_id}.json\"\n        if os.path.exists(path):\n            with open(path) as f:\n                return json.load(f)\n",
        "        path = _incident_file_path(incident_id)\n        if path is not None and path.is_file():\n            with path.open(encoding=\"utf-8\") as f:\n                return json.load(f)\n",
        "incident lookup file access",
    )
    source = replace_once(
        source,
        "    path = f\"{OUTPUT_DIR}/{incident_id}.json\"\n    if not os.path.exists(path):\n        incident = get_incident(incident_id)\n        if incident:\n            os.makedirs(OUTPUT_DIR, exist_ok=True)\n            with open(path, \"w\") as f:\n                json.dump(incident, f, indent=2)\n    return FileResponse(\n        path,\n",
        "    path = _incident_file_path(incident_id)\n    if path is None:\n        raise HTTPException(status_code=400, detail=\"Invalid incident ID\")\n    if not path.is_file():\n        incident = get_incident(incident_id)\n        if not incident:\n            raise HTTPException(status_code=404, detail=\"Incident not found\")\n        path.parent.mkdir(parents=True, exist_ok=True)\n        with path.open(\"w\", encoding=\"utf-8\") as f:\n            json.dump(incident, f, indent=2)\n    return FileResponse(\n        str(path),\n",
        "incident download file access",
    )
    return source


def bound_list_limits(source: str) -> str:
    source = replace_once(
        source,
        "from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect\n",
        "from fastapi import FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect\n",
        "FastAPI query import",
    )
    source = replace_once(
        source,
        "def get_incidents(limit: int = 50) -> list:",
        "def get_incidents(limit: int = Query(default=50, ge=1, le=500)) -> list:",
        "incident list limit",
    )
    return replace_once(
        source,
        "def get_events(limit: int = 100) -> list:",
        "def get_events(limit: int = Query(default=100, ge=1, le=500)) -> list:",
        "event list limit",
    )


def restrict_cors_origins(source: str) -> str:
    return replace_once(
        source,
        "app.add_middleware(\n    CORSMiddleware,\n    allow_origins=[\"*\"],\n",
        "CORS_ORIGINS = [\n    origin.strip()\n    for origin in os.getenv(\"CORS_ORIGINS\", \"http://localhost:3000\").split(\",\")\n    if origin.strip()\n]\n\napp.add_middleware(\n    CORSMiddleware,\n    allow_origins=CORS_ORIGINS,\n",
        "CORS origin configuration",
    )


UPDATES = {
    date(2026, 12, 19): ("fix(api): prevent incident path traversal", harden_incident_file_access),
    date(2026, 12, 20): ("fix(api): bound event and incident list sizes", bound_list_limits),
    date(2026, 12, 21): ("security(api): configure explicit CORS origins", restrict_cors_origins),
}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, default=ROOT)
    repository = parser.parse_args().repo.resolve()
    api_file = repository / "src" / "dashboard_api" / "api" / "main.py"

    today = datetime.now(INDIA_TZ).date()
    update = UPDATES.get(today)
    if update is None:
        print(f"No queued update for {today.isoformat()}; leaving branch unchanged.")
        return 0

    commit_subject, edit = update
    source = api_file.read_text(encoding="utf-8")
    updated = edit(source)
    if updated == source:
        print(f"{today.isoformat()} update is already present; leaving branch unchanged.")
        return 0

    api_file.write_text(updated, encoding="utf-8", newline="\n")
    output_file = os.getenv("GITHUB_OUTPUT")
    if output_file:
        with open(output_file, "a", encoding="utf-8") as stream:
            stream.write(f"subject={commit_subject}\n")
    print(commit_subject)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
