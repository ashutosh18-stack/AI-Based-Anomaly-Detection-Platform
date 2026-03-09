"""
data_simulator.py
-----------------
Simulates realistic patient vital signs for testing the anomaly detection system.
Generates both normal and anomalous vitals using controlled randomness.
"""

import random
import time
import json
from datetime import datetime


# ─── Vital Sign Ranges ───────────────────────────────────────────────────────
NORMAL_RANGES = {
    "heart_rate":     (60, 100),    # bpm
    "spo2":           (95, 100),    # %
    "temperature":    (36.1, 37.5), # °C
    "blood_pressure": (110, 130),   # mmHg systolic
}

ANOMALOUS_RANGES = {
    "heart_rate":     [(30, 55), (115, 160)],    # bradycardia / tachycardia
    "spo2":           [(75, 89)],                 # hypoxia
    "temperature":    [(34.0, 35.5), (38.5, 41.5)], # hypothermia / hyperthermia
    "blood_pressure": [(60, 85), (150, 200)],     # hypotension / hypertension
}

# Patient pool – simulate 5 concurrent patients
PATIENT_IDS = ["P001", "P002", "P003", "P004", "P005"]


def generate_normal_vitals(patient_id: str) -> dict:
    """Return a randomly generated set of normal patient vitals."""
    return {
        "patient_id":     patient_id,
        "timestamp":      datetime.utcnow().isoformat(),
        "heart_rate":     round(random.uniform(*NORMAL_RANGES["heart_rate"]), 1),
        "spo2":           round(random.uniform(*NORMAL_RANGES["spo2"]), 1),
        "temperature":    round(random.uniform(*NORMAL_RANGES["temperature"]), 2),
        "blood_pressure": round(random.uniform(*NORMAL_RANGES["blood_pressure"]), 1),
    }


def generate_anomalous_vitals(patient_id: str) -> dict:
    """Return a randomly generated set of anomalous patient vitals."""
    vitals = {"patient_id": patient_id, "timestamp": datetime.utcnow().isoformat()}
    for key, ranges in ANOMALOUS_RANGES.items():
        chosen_range = random.choice(ranges)
        vitals[key] = round(random.uniform(*chosen_range), 2)
    return vitals


def generate_vitals(anomaly_probability: float = 0.05) -> dict:
    """
    Generate patient vitals for a random patient.

    Parameters
    ----------
    anomaly_probability : float
        Probability (0–1) that the generated record is anomalous.
    """
    patient_id = random.choice(PATIENT_IDS)
    if random.random() < anomaly_probability:
        return generate_anomalous_vitals(patient_id)
    return generate_normal_vitals(patient_id)


def stream_vitals(interval_seconds: float = 1.0, anomaly_prob: float = 0.05):
    """
    Generator that yields patient vital records at a fixed interval.

    Parameters
    ----------
    interval_seconds : float
        How often a new record is produced (seconds).
    anomaly_prob : float
        Fraction of records that should be anomalous.
    """
    print(f"[DataSimulator] Starting vitals stream  interval={interval_seconds}s  anomaly_prob={anomaly_prob}")
    while True:
        record = generate_vitals(anomaly_prob)
        yield record
        time.sleep(interval_seconds)


# ─── Quick smoke-test ─────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("=== Simulated Patient Vitals (5 samples) ===")
    for _ in range(5):
        record = generate_vitals(anomaly_probability=0.3)
        print(json.dumps(record, indent=2))
        time.sleep(0.5)
