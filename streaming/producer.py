"""
producer.py
-----------
Kafka producer that continuously publishes simulated patient vitals
to the "patient_vitals" topic.

Usage:
    python kafka/producer.py

Dependencies:
    pip install kafka-python
"""

import json
import sys
import os
import time
import logging

from kafka import KafkaProducer
from kafka.errors import NoBrokersAvailable

# Allow imports from project root
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils.data_simulator import stream_vitals

# ─── Configuration ────────────────────────────────────────────────────────────
KAFKA_BROKER    = os.getenv("KAFKA_BROKER", "localhost:9092")
KAFKA_TOPIC     = os.getenv("KAFKA_TOPIC",  "patient_vitals")
INTERVAL        = float(os.getenv("PRODUCER_INTERVAL", "1.0"))   # seconds between events
ANOMALY_PROB    = float(os.getenv("ANOMALY_PROB",      "0.08"))  # 8 % anomalous records

# ─── Logging ─────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [PRODUCER] %(levelname)s  %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger(__name__)


def build_producer(retries: int = 10, retry_delay: float = 3.0) -> KafkaProducer:
    """
    Build and return a KafkaProducer, retrying if the broker is not yet available.

    Parameters
    ----------
    retries : int
        How many times to retry before raising.
    retry_delay : float
        Seconds to wait between attempts.
    """
    for attempt in range(1, retries + 1):
        try:
            producer = KafkaProducer(
                bootstrap_servers=KAFKA_BROKER,
                value_serializer=lambda v: json.dumps(v).encode("utf-8"),
                acks="all",                    # wait for all ISR replicas
                retries=5,
                max_block_ms=10_000,
            )
            log.info("Connected to Kafka broker at %s", KAFKA_BROKER)
            return producer
        except NoBrokersAvailable:
            log.warning("Broker not available – attempt %d/%d. Retrying in %.1fs …", attempt, retries, retry_delay)
            time.sleep(retry_delay)

    raise RuntimeError(f"Could not connect to Kafka broker at {KAFKA_BROKER} after {retries} attempts.")


def run():
    """Main producer loop – send vitals to Kafka indefinitely."""
    producer = build_producer()
    log.info("Publishing to topic '%s'  interval=%.1fs  anomaly_prob=%.0f%%",
             KAFKA_TOPIC, INTERVAL, ANOMALY_PROB * 100)

    sent = 0
    try:
        for vitals in stream_vitals(interval_seconds=INTERVAL, anomaly_prob=ANOMALY_PROB):
            future = producer.send(KAFKA_TOPIC, value=vitals)
            future.get(timeout=10)   # block until confirmed
            sent += 1
            log.info("[%d] Sent  patient=%s  hr=%.1f  spo2=%.1f  temp=%.2f  bp=%.1f",
                     sent,
                     vitals["patient_id"],
                     vitals["heart_rate"],
                     vitals["spo2"],
                     vitals["temperature"],
                     vitals["blood_pressure"])
    except KeyboardInterrupt:
        log.info("Producer stopped by user after %d messages.", sent)
    finally:
        producer.flush()
        producer.close()
        log.info("Producer closed.")


if __name__ == "__main__":
    run()
