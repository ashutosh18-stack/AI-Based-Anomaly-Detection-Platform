import os
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import psycopg2
import psycopg2.extras
from psycopg2 import sql

try:
    from dotenv import load_dotenv as _load_dotenv
    _env = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
    _load_dotenv(_env, override=True)
except Exception:
    pass

log = logging.getLogger(__name__)


def _db_config() -> Dict:
    """Build connection params fresh from env each time – never stale."""
    return {
        "host":     os.getenv("DB_HOST",     "localhost"),
        "port":     int(os.getenv("DB_PORT", "5432")),
        "dbname":   os.getenv("DB_NAME",     "healthcare_db"),
        "user":     os.getenv("DB_USER",     "postgres"),
        "password": os.getenv("DB_PASSWORD", "postgres"),
    }



def get_db_connection(autocommit: bool = False) -> psycopg2.extensions.connection:
    """
    Open and return a new psycopg2 connection.

    Parameters
    ----------
    autocommit : bool
        If True the connection is put in autocommit mode (useful for DDL).

    Returns
    -------
    psycopg2.extensions.connection
    """
    cfg  = _db_config()
    conn = psycopg2.connect(**cfg)
    conn.autocommit = autocommit
    log.debug("Opened DB connection to %s/%s", cfg["host"], cfg["dbname"])
    return conn



def insert_vitals_record(conn, vitals: Dict[str, Any], anomaly_score: float, severity: str) -> int:
    """
    Insert one patient monitoring record.

    Parameters
    ----------
    conn          : open psycopg2 connection
    vitals        : dict with keys patient_id, timestamp, heart_rate, spo2,
                    temperature, blood_pressure
    anomaly_score : float – composite ML anomaly score
    severity      : str   – 'LOW' | 'MEDIUM' | 'HIGH'

    Returns
    -------
    int – id of the inserted row
    """
    query = """
        INSERT INTO patient_monitoring
            (patient_id, timestamp, heart_rate, spo2, temperature, blood_pressure,
             anomaly_score, severity)
        VALUES
            (%(patient_id)s, %(timestamp)s, %(heart_rate)s, %(spo2)s,
             %(temperature)s, %(blood_pressure)s, %(anomaly_score)s, %(severity)s)
        RETURNING id
    """
    ts = vitals.get("timestamp", datetime.now(timezone.utc).isoformat())

    params = {
        "patient_id":     vitals.get("patient_id", "UNKNOWN"),
        "timestamp":      ts,
        "heart_rate":     vitals["heart_rate"],
        "spo2":           vitals["spo2"],
        "temperature":    vitals["temperature"],
        "blood_pressure": vitals["blood_pressure"],
        "anomaly_score":  anomaly_score,
        "severity":       severity,
    }

    with conn.cursor() as cur:
        cur.execute(query, params)
        row_id = cur.fetchone()[0]
    conn.commit()
    return row_id



def fetch_latest(conn, limit: int = 1) -> List[Dict]:
    """Return the most recent *limit* monitoring records."""
    query = """
        SELECT * FROM patient_monitoring
        ORDER BY timestamp DESC
        LIMIT %s
    """
    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute(query, (limit,))
        return [dict(row) for row in cur.fetchall()]


def fetch_anomalies(conn, min_severity: str = "MEDIUM", limit: int = 50) -> List[Dict]:
    """Return records where severity is at or above *min_severity*."""
    levels = {"LOW": 0, "MEDIUM": 1, "HIGH": 2}
    target_levels = [k for k, v in levels.items() if v >= levels.get(min_severity, 1)]

    query = sql.SQL("""
        SELECT * FROM patient_monitoring
        WHERE severity = ANY(%s)
        ORDER BY timestamp DESC
        LIMIT %s
    """)
    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute(query, (target_levels, limit))
        return [dict(row) for row in cur.fetchall()]


def fetch_history(conn, limit: int = 200, patient_id: Optional[str] = None) -> List[Dict]:
    """Return historical records, optionally filtered by patient."""
    if patient_id:
        query = """
            SELECT * FROM patient_monitoring
            WHERE patient_id = %s
            ORDER BY timestamp DESC
            LIMIT %s
        """
        params = (patient_id, limit)
    else:
        query = """
            SELECT * FROM patient_monitoring
            ORDER BY timestamp DESC
            LIMIT %s
        """
        params = (limit,)

    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute(query, params)
        return [dict(row) for row in cur.fetchall()]


def fetch_stats(conn) -> Dict:
    """Return aggregate monitoring statistics."""
    query = """
        SELECT
            COUNT(*)                                        AS total_records,
            COUNT(*) FILTER (WHERE severity = 'HIGH')      AS high_alerts,
            COUNT(*) FILTER (WHERE severity = 'MEDIUM')    AS medium_alerts,
            COUNT(*) FILTER (WHERE severity = 'LOW')       AS low_records,
            ROUND(AVG(heart_rate)::NUMERIC, 2)             AS avg_heart_rate,
            ROUND(AVG(spo2)::NUMERIC, 2)                   AS avg_spo2,
            ROUND(AVG(temperature)::NUMERIC, 3)            AS avg_temperature,
            ROUND(AVG(blood_pressure)::NUMERIC, 2)         AS avg_blood_pressure,
            ROUND(AVG(anomaly_score)::NUMERIC, 6)          AS avg_anomaly_score,
            MAX(timestamp)                                  AS last_updated
        FROM patient_monitoring
    """
    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute(query)
        row = cur.fetchone()
        return dict(row) if row else {}



def init_schema(conn) -> None:
    """Apply schema.sql to the connected database (idempotent)."""
    schema_path = os.path.join(os.path.dirname(__file__), "schema.sql")
    with open(schema_path, "r", encoding="utf-8") as fh:
        ddl = fh.read()
    with conn.cursor() as cur:
        cur.execute(ddl)
    conn.commit()
    log.info("Schema initialised from %s", schema_path)
