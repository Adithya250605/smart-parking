from __future__ import annotations

import os
import random
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from threading import Lock
from typing import Dict, List

from flask import Flask, jsonify, render_template, request

app = Flask(__name__)

ZONES = {
    "A": 12,
    "B": 10,
    "C": 8,
}

def _resolve_db_path() -> Path:
    override = os.environ.get("PARKING_DB_PATH")
    if override:
        return Path(override)
    if os.environ.get("VERCEL") or os.environ.get("NOW_REGION"):
        return Path("/tmp/parking.db")
    return Path(__file__).with_name("parking.db")


DB_PATH = _resolve_db_path()
DB_PATH.parent.mkdir(parents=True, exist_ok=True)
_state_lock = Lock()


@contextmanager
def _db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def _set_meta(conn: sqlite3.Connection, key: str, value: str) -> None:
    conn.execute(
        "INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)", (key, value)
    )


def _get_meta(conn: sqlite3.Connection, key: str, default: float) -> float:
    row = conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
    if not row:
        return default
    try:
        return float(row["value"])
    except (TypeError, ValueError):
        return default


def _init_slots(conn: sqlite3.Connection, density: float = 0.55) -> None:
    rows = []
    for zone, count in ZONES.items():
        for i in range(1, count + 1):
            slot_id = f"{zone}{i}"
            occupied = 1 if random.random() < density else 0
            rows.append((slot_id, zone, occupied))

    conn.executemany(
        "INSERT INTO slots (slot_id, zone, occupied) VALUES (?, ?, ?)", rows
    )


def _ensure_db() -> None:
    with _db() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS slots (
                slot_id TEXT PRIMARY KEY,
                zone TEXT NOT NULL,
                occupied INTEGER NOT NULL CHECK (occupied IN (0, 1))
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS meta (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
            """
        )
        count = conn.execute("SELECT COUNT(*) AS count FROM slots").fetchone()[
            "count"
        ]
        if count == 0:
            _init_slots(conn)
            _set_meta(conn, "last_updated", str(time.time()))
        conn.commit()


def _touch(conn: sqlite3.Connection) -> float:
    timestamp = time.time()
    _set_meta(conn, "last_updated", str(timestamp))
    return timestamp


def _snapshot() -> Dict[str, object]:
    with _state_lock:
        with _db() as conn:
            rows = conn.execute(
                "SELECT slot_id, zone, occupied FROM slots"
            ).fetchall()
            zones = {zone: 0 for zone in ZONES.keys()}
            slots_list: List[Dict[str, object]] = []
            for row in rows:
                occupied = bool(row["occupied"])
                slots_list.append(
                    {
                        "slot_id": row["slot_id"],
                        "zone": row["zone"],
                        "occupied": occupied,
                    }
                )
                if not occupied:
                    zones[row["zone"]] += 1

            total_available = sum(zones.values())
            total_slots = len(rows)
            last_updated = _get_meta(conn, "last_updated", time.time())

    return {
        "slots": sorted(slots_list, key=lambda s: (s["zone"], s["slot_id"])),
        "zones": zones,
        "total_available": total_available,
        "total_slots": total_slots,
        "last_updated": last_updated,
    }


@app.route("/")
def index():
    return render_template("index.html", zones=ZONES)


@app.route("/admin")
def admin():
    return render_template("admin.html", zones=ZONES)


@app.route("/api/state")
def api_state():
    return jsonify(_snapshot())


@app.route("/api/toggle/<slot_id>", methods=["POST"])
def api_toggle(slot_id: str):
    with _state_lock:
        with _db() as conn:
            row = conn.execute(
                "SELECT occupied FROM slots WHERE slot_id = ?", (slot_id,)
            ).fetchone()
            if not row:
                return jsonify({"ok": False, "error": "Unknown slot"}), 404
            new_value = 0 if row["occupied"] else 1
            conn.execute(
                "UPDATE slots SET occupied = ? WHERE slot_id = ?",
                (new_value, slot_id),
            )
            _touch(conn)
            conn.commit()
            status = "occupied" if new_value else "available"

    return jsonify({"ok": True, "slot_id": slot_id, "status": status})


@app.route("/api/randomize", methods=["POST"])
def api_randomize():
    data = request.get_json(silent=True) or {}
    density = data.get("density", 0.55)
    try:
        density = float(density)
    except (TypeError, ValueError):
        density = 0.55
    density = max(0.05, min(0.95, density))

    with _state_lock:
        with _db() as conn:
            slot_ids = [
                row["slot_id"]
                for row in conn.execute("SELECT slot_id FROM slots").fetchall()
            ]
            updates = [
                (1 if random.random() < density else 0, slot_id)
                for slot_id in slot_ids
            ]
            conn.executemany(
                "UPDATE slots SET occupied = ? WHERE slot_id = ?", updates
            )
            _touch(conn)
            conn.commit()

    return jsonify({"ok": True, "density": density})


@app.route("/api/set_all", methods=["POST"])
def api_set_all():
    data = request.get_json(silent=True) or {}
    occupied = bool(data.get("occupied", True))
    value = 1 if occupied else 0

    with _state_lock:
        with _db() as conn:
            conn.execute("UPDATE slots SET occupied = ?", (value,))
            _touch(conn)
            conn.commit()

    return jsonify({"ok": True, "occupied": occupied})


@app.route("/api/set_zone/<zone>", methods=["POST"])
def api_set_zone(zone: str):
    if zone not in ZONES:
        return jsonify({"ok": False, "error": "Unknown zone"}), 404

    data = request.get_json(silent=True) or {}
    occupied = bool(data.get("occupied", True))
    value = 1 if occupied else 0

    with _state_lock:
        with _db() as conn:
            conn.execute(
                "UPDATE slots SET occupied = ? WHERE zone = ?", (value, zone)
            )
            _touch(conn)
            conn.commit()

    return jsonify({"ok": True, "zone": zone, "occupied": occupied})


@app.route("/api/reset", methods=["POST"])
def api_reset():
    with _state_lock:
        with _db() as conn:
            conn.execute("DELETE FROM slots")
            _init_slots(conn)
            _touch(conn)
            conn.commit()
    return jsonify({"ok": True})


_ensure_db()


def _get_host() -> str:
    return os.environ.get("HOST", "0.0.0.0")


def _get_port() -> int:
    raw = os.environ.get("PORT", "5000")
    try:
        return int(raw)
    except (TypeError, ValueError):
        return 5000


def _get_debug() -> bool:
    raw = os.environ.get("FLASK_DEBUG")
    if raw is None:
        return not (os.environ.get("VERCEL") or os.environ.get("NOW_REGION"))
    return raw.strip().lower() in {"1", "true", "yes", "on"}


if __name__ == "__main__":
    app.run(host=_get_host(), port=_get_port(), debug=_get_debug())
