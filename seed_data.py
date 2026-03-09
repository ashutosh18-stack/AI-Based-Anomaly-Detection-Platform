"""
seed_data.py
------------
Push 50 simulated vitals records (mix of normal + anomalous) into the
running Flask API via POST /api/ingest.  Run while the server is running.

    python seed_data.py
"""
import sys
import os
import json
import time
import urllib.request
import urllib.error

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from utils.data_simulator import generate_vitals

API_URL   = "http://localhost:5000/api/ingest"
N_RECORDS = 50
ANOMALY_P = 0.20   # 20% anomaly rate so the dashboard shows alerts


def post_vitals(vitals: dict) -> dict:
    body = json.dumps(vitals).encode("utf-8")
    req  = urllib.request.Request(
        API_URL,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read())


def main():
    print(f"Seeding {N_RECORDS} records → {API_URL}")
    ok = err = 0
    for i in range(1, N_RECORDS + 1):
        vitals = generate_vitals(anomaly_probability=ANOMALY_P)
        try:
            res = post_vitals(vitals)
            sev = res.get("data", {}).get("severity", "?")
            print(f"  [{i:02d}] {vitals['patient_id']}  HR={vitals['heart_rate']}  SpO2={vitals['spo2']}  Severity={sev}")
            ok += 1
        except urllib.error.HTTPError as exc:
            print(f"  [{i:02d}] HTTP {exc.code}: {exc.read().decode()}")
            err += 1
        except Exception as exc:
            print(f"  [{i:02d}] ERROR: {exc}")
            err += 1
        time.sleep(0.05)   # tiny delay to avoid hammering the DB

    print(f"\nDone – {ok} inserted, {err} failed.")


if __name__ == "__main__":
    main()
