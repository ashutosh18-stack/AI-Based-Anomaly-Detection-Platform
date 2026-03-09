"""
consumer.py
-----------
Kafka consumer that reads patient vitals from the "patient_vitals" topic,
runs ML anomaly detection, stores results in PostgreSQL, and optionally
triggers email alerts for HIGH severity anomalies.

Usage:
    python kafka/consumer.py

Dependencies:
    pip install kafka-python psycopg2-binary scikit-learn tensorflow
"""

import json
import os
import sys
import logging
import time

from kafka import KafkaConsumer
from kafka.errors import NoBrokersAvailable

# Allow imports from project root
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ml.anomaly_detection import AnomalyDetector
from database.db_config import get_db_connection, insert_vitals_record
from alerts.email_alert import send_high_severity_alert

# ─── Configuration ────────────────────────────────────────────────────────────
KAFKA_BROKER   = os.getenv("KAFKA_BROKER",   "localhost:9092")
KAFKA_TOPIC    = os.getenv("KAFKA_TOPIC",    "patient_vitals")
KAFKA_GROUP    = os.getenv("KAFKA_GROUP",    "anomaly-detector-group")
MODEL_DIR      = os.getenv("MODEL_DIR",      os.path.join(os.path.dirname(__file__), "..", "ml", "saved_models"))

# ─── Logging ─────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [CONSUMER] %(levelname)s  %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger(__name__)


def build_consumer(retries: int = 10, retry_delay: float = 3.0) -> KafkaConsumer:
    """Build and return a KafkaConsumer with retry logic."""
    for attempt in range(1, retries + 1):
        try:
            consumer = KafkaConsumer(
                KAFKA_TOPIC,
                bootstrap_servers=KAFKA_BROKER,
                group_id=KAFKA_GROUP,
                auto_offset_reset="latest",
                enable_auto_commit=True,
                value_deserializer=lambda m: json.loads(m.decode("utf-8")),
                consumer_timeout_ms=1_000,   # keeps the loop responsive to KeyboardInterrupt
            )
            log.info("Connected to Kafka broker at %s  topic='%s'", KAFKA_BROKER, KAFKA_TOPIC)
            return consumer
        except NoBrokersAvailable:
            log.warning("Broker not available – attempt %d/%d. Retrying in %.1fs …", attempt, retries, retry_delay)
            time.sleep(retry_delay)

    raise RuntimeError(f"Could not connect to Kafka broker at {KAFKA_BROKER} after {retries} attempts.")


def process_message(vitals: dict, detector: AnomalyDetector, db_conn) -> None:
    """
    Full pipeline for a single vitals message:
      1. Run anomaly detection
      2. Store result in PostgreSQL
      3. Send email alert if severity is HIGH
    """
    result = detector.detect(vitals)

    anomaly_score  = result["anomaly_score"]
    severity       = result["severity"]
    patient_id     = vitals.get("patient_id", "UNKNOWN")

    log.info("patient=%-5s  hr=%.1f  spo2=%.1f  temp=%.2f  bp=%.1f  score=%.4f  severity=%s",
             patient_id,
             vitals["heart_rate"],
             vitals["spo2"],
             vitals["temperature"],
             vitals["blood_pressure"],
             anomaly_score,
             severity)

    # ── Persist to database ──────────────────────────────────────────────────
    insert_vitals_record(db_conn, vitals, anomaly_score, severity)

    # ── Email alert for HIGH severity ─────────────────────────────────────────
    if severity == "HIGH":
        log.warning("HIGH severity detected for patient %s – sending email alert.", patient_id)
        send_high_severity_alert(vitals, anomaly_score)


def run():
    """Main consumer loop."""
    # Load ML models (trains from scratch if saved_models not found)
    detector = AnomalyDetector(model_dir=MODEL_DIR)
    detector.load_or_train()

    consumer = build_consumer()
    db_conn  = get_db_connection()

    log.info("Consumer ready – listening for messages …")
    processed = 0
    try:
        while True:
            for message in consumer:
                vitals = message.value
                try:
                    process_message(vitals, detector, db_conn)
                    processed += 1
                except Exception as exc:
                    log.error("Error processing message: %s  data=%s", exc, vitals)
    except KeyboardInterrupt:
        log.info("Consumer stopped by user after %d messages.", processed)
    finally:
        consumer.close()
        if db_conn and not db_conn.closed:
            db_conn.close()
        log.info("Consumer closed.")


if __name__ == "__main__":
    run()
