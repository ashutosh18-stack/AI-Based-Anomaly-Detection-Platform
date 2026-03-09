import json
import logging
import time
import threading
from datetime import datetime
from functools import wraps
from typing import Any, Dict

from flask import Blueprint, Response, jsonify, request, current_app

log = logging.getLogger(__name__)

api_bp = Blueprint("api", __name__, url_prefix="/api")

_latest_cache: Dict[str, Any] = {}
_cache_lock = threading.Lock()



def _get_conn():
    """
    Return an open psycopg2 connection.
    Opens a fresh connection on every call so we never hit a stale / None conn.
    """
    from database.db_config import get_db_connection
    conn = current_app.config.get("DB_CONN")
    # Reconnect if connection is missing or closed
    if conn is None or conn.closed:
        try:
            conn = get_db_connection()
            current_app.config["DB_CONN"] = conn
        except Exception as exc:
            raise RuntimeError(f"Database unavailable: {exc}")
    return conn


def _json_serial(obj):
    """JSON serialiser that handles datetime and Decimal objects."""
    if isinstance(obj, datetime):
        return obj.isoformat()
    # PostgreSQL NUMERIC/ROUND() columns arrive as decimal.Decimal
    from decimal import Decimal
    if isinstance(obj, Decimal):
        return float(obj)
    raise TypeError(f"Type {type(obj)} not serialisable")


def success(data=None, **kwargs) -> Response:
    payload = {"status": "ok", "data": data or {}, **kwargs}
    return Response(
        json.dumps(payload, default=_json_serial),
        status=200,
        mimetype="application/json",
    )


def error(message: str, code: int = 400) -> Response:
    payload = {"status": "error", "message": message}
    return Response(json.dumps(payload), status=code, mimetype="application/json")



@api_bp.route("/latest", methods=["GET"])
def get_latest():
    """Return the single most recent monitoring record."""
    from database.db_config import fetch_latest
    try:
        limit = int(request.args.get("limit", 1))
        records = fetch_latest(_get_conn(), limit=limit)

        # Update SSE cache
        if records:
            with _cache_lock:
                _latest_cache.update(records[0])

        return success(data=records)
    except Exception as exc:
        log.exception("Error in /api/latest")
        return error(str(exc), 500)


@api_bp.route("/anomalies", methods=["GET"])
def get_anomalies():
    """Return recent anomaly records (MEDIUM and HIGH by default)."""
    from database.db_config import fetch_anomalies
    try:
        severity = request.args.get("severity", "MEDIUM").upper()
        limit    = int(request.args.get("limit", 50))
        records  = fetch_anomalies(_get_conn(), min_severity=severity, limit=limit)
        return success(data=records, count=len(records))
    except Exception as exc:
        log.exception("Error in /api/anomalies")
        return error(str(exc), 500)


@api_bp.route("/history", methods=["GET"])
def get_history():
    """Return paginated historical vital-sign records."""
    from database.db_config import fetch_history
    try:
        limit      = int(request.args.get("limit", 200))
        patient_id = request.args.get("patient_id")
        records    = fetch_history(_get_conn(), limit=limit, patient_id=patient_id)
        return success(data=records, count=len(records))
    except Exception as exc:
        log.exception("Error in /api/history")
        return error(str(exc), 500)


@api_bp.route("/stats", methods=["GET"])
def get_stats():
    """Return aggregate monitoring statistics."""
    from database.db_config import fetch_stats
    try:
        stats = fetch_stats(_get_conn())
        return success(data=stats)
    except Exception as exc:
        log.exception("Error in /api/stats")
        return error(str(exc), 500)


@api_bp.route("/patients", methods=["GET"])
def get_patients():
    """Return the list of distinct patient IDs in the database."""
    try:
        conn = _get_conn()
        with conn.cursor() as cur:
            cur.execute("SELECT DISTINCT patient_id FROM patient_monitoring ORDER BY patient_id")
            ids = [row[0] for row in cur.fetchall()]
        return success(data=ids)
    except Exception as exc:
        log.exception("Error in /api/patients")
        return error(str(exc), 500)


@api_bp.route("/ingest", methods=["POST"])
def ingest_vitals():
    """
    Manually ingest a vitals JSON payload (useful for testing without Kafka).

    Expected body:
    {
        "patient_id": "P001",
        "heart_rate": 88,
        "spo2": 96.5,
        "temperature": 37.0,
        "blood_pressure": 122
    }
    """
    from database.db_config import insert_vitals_record
    try:
        vitals = request.get_json(force=True)
        if not vitals:
            return error("Empty or invalid JSON body.")

        required = ["heart_rate", "spo2", "temperature", "blood_pressure"]
        missing  = [k for k in required if k not in vitals]
        if missing:
            return error(f"Missing required fields: {missing}")

        detector = current_app.config.get("DETECTOR")
        if detector:
            result = detector.detect(vitals)
        else:
            result = {"anomaly_score": 0.0, "severity": "LOW"}

        row_id = insert_vitals_record(
            _get_conn(), vitals, result["anomaly_score"], result["severity"]
        )

        if result["severity"] == "HIGH":
            from alerts.email_alert import send_high_severity_alert
            send_high_severity_alert(vitals, result["anomaly_score"])

        return success(data={"id": row_id, **result}, message="Record ingested.")
    except Exception as exc:
        log.exception("Error in /api/ingest")
        return error(str(exc), 500)



def _sse_stream(conn):
    """
    Generator that yields SSE-formatted JSON payloads every second,
    pulling the latest record from the database.
    """
    from database.db_config import fetch_latest, fetch_stats
    while True:
        try:
            records = fetch_latest(conn, limit=1)
            stats   = fetch_stats(conn)
            payload = {
                "latest": records[0] if records else {},
                "stats":  stats,
                "ts":     datetime.utcnow().isoformat(),
            }
            yield f"data: {json.dumps(payload, default=_json_serial)}\n\n"
        except Exception as exc:
            yield f"data: {json.dumps({'error': str(exc)})}\n\n"
        time.sleep(1)


@api_bp.route("/stream", methods=["GET"])
def stream():
    """Server-Sent Events endpoint for the real-time dashboard."""
    conn = _get_conn()
    return Response(
        _sse_stream(conn),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
