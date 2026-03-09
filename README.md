# AI-Driven Healthcare Anomaly Detection System

> Real-time patient vital-sign monitoring, ML-powered anomaly detection, and an interactive web dashboard — all in one production-ready Python project.

---

## Table of Contents

1. [System Architecture](#system-architecture)
2. [Project Structure](#project-structure)
3. [Prerequisites](#prerequisites)
4. [Quick Start](#quick-start)
5. [Step-by-Step Setup](#step-by-step-setup)
   - [1. Clone & Virtual Environment](#1-clone--virtual-environment)
   - [2. Install Dependencies](#2-install-dependencies)
   - [3. Configure PostgreSQL](#3-configure-postgresql)
   - [4. Configure Environment Variables](#4-configure-environment-variables)
   - [5. Run Apache Kafka](#5-run-apache-kafka)
   - [6. Train ML Models](#6-train-ml-models)
   - [7. Start the Flask API](#7-start-the-flask-api)
   - [8. Start the Kafka Producer](#8-start-the-kafka-producer)
   - [9. Start the Kafka Consumer](#9-start-the-kafka-consumer)
6. [API Reference](#api-reference)
7. [Dashboard](#dashboard)
8. [Email Alerts](#email-alerts)
9. [ML Model Details](#ml-model-details)
10. [Troubleshooting](#troubleshooting)

---

## System Architecture

```
Patient (Simulated)
       │
       ▼
 Kafka Producer  ──────►  Kafka Topic "patient_vitals"
                                       │
                                       ▼
                              Kafka Consumer
                                       │
                              ┌────────┴────────┐
                              │   ML Pipeline   │
                              │  ┌────────────┐ │
                              │  │ Isolation  │ │
                              │  │  Forest    │ │
                              │  └─────┬──────┘ │
                              │  ┌─────▼──────┐ │
                              │  │Autoencoder │ │
                              │  └─────┬──────┘ │
                              │  Ensemble Score  │
                              │  Severity Class  │
                              └────────┬─────────┘
                                       │
                              PostgreSQL Database
                                       │
                              ┌────────┴────────┐
                              │                 │
                         Flask API         Email Alert
                              │             (HIGH only)
                              ▼
                        Web Dashboard
                    (Chart.js + SSE feed)
```

---

## Project Structure

```
healthcare-ai-anomaly-system/
├── data/
│   └── patient_vitals.csv          # Sample training dataset
├── kafka/
│   ├── producer.py                 # Kafka producer (generates vitals)
│   └── consumer.py                 # Kafka consumer (ML + DB + alerts)
├── ml/
│   ├── train_model.py              # One-shot training script
│   ├── isolation_forest_model.py   # Isolation Forest wrapper
│   ├── autoencoder_model.py        # Keras Autoencoder wrapper
│   ├── anomaly_detection.py        # Unified AnomalyDetector class
│   └── saved_models/               # Auto-created after training
├── backend/
│   ├── app.py                      # Flask application factory
│   └── api_routes.py               # REST API Blueprint
├── database/
│   ├── db_config.py                # DB connection + helpers
│   └── schema.sql                  # PostgreSQL DDL + seed data
├── dashboard/
│   ├── templates/
│   │   └── index.html              # Dashboard HTML
│   └── static/
│       ├── style.css               # Dark-mode premium CSS
│       └── dashboard.js            # Chart.js + SSE real-time logic
├── alerts/
│   └── email_alert.py              # SMTP email alert module
├── utils/
│   └── data_simulator.py           # Patient vitals data generator
├── requirements.txt
└── README.md
```

---

## Prerequisites

| Requirement | Version | Notes |
|---|---|---|
| Python | 3.9 – 3.11 | 3.12 is not yet supported by TensorFlow |
| PostgreSQL | 14+ | Create a database called `healthcare_db` |
| Apache Kafka | 3.x | With Zookeeper or KRaft mode |
| Java | 11+ | Required by Kafka |

---

## Quick Start

```bash
# 1. Create & activate virtual environment
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # macOS/Linux

# 2. Install dependencies
pip install -r requirements.txt

# 3. Copy and edit env file
copy .env.example .env         # Windows
# cp .env.example .env         # macOS/Linux

# 4. Apply DB schema
psql -U postgres -d healthcare_db -f database/schema.sql

# 5. Train ML models
python ml/train_model.py

# 6. Start Flask API
python backend/app.py

# 7-8. Open two more terminals:
python kafka/producer.py
python kafka/consumer.py

# 9. Open dashboard
#    http://localhost:5000
```

---

## Step-by-Step Setup

### 1. Clone & Virtual Environment

```bash
cd healthcare-ai-anomaly-system
python -m venv venv

# Activate:
venv\Scripts\activate          # Windows PowerShell
# .\venv\Scripts\Activate.ps1  # Windows (if above fails)
# source venv/bin/activate     # macOS / Linux
```

### 2. Install Dependencies

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

> **Windows / TensorFlow note:**
> If TensorFlow fails to install, try the CPU-only build:
> ```bash
> pip install tensorflow-cpu==2.16.1
> ```

### 3. Configure PostgreSQL

```sql
-- Run in psql or pgAdmin:
CREATE DATABASE healthcare_db;
```

Then apply the schema:

```bash
psql -U postgres -d healthcare_db -f database/schema.sql
```

### 4. Configure Environment Variables

Create a `.env` file in the project root:

```env
# ── Database ─────────────────────────────────────────────
DB_HOST=localhost
DB_PORT=5432
DB_NAME=healthcare_db
DB_USER=postgres
DB_PASSWORD=your_postgres_password

# ── Kafka ────────────────────────────────────────────────
KAFKA_BROKER=localhost:9092
KAFKA_TOPIC=patient_vitals

# ── Flask ────────────────────────────────────────────────
FLASK_HOST=0.0.0.0
FLASK_PORT=5000
FLASK_DEBUG=true

# ── Email Alerts ─────────────────────────────────────────
ALERT_EMAIL_FROM=your_email@gmail.com
ALERT_EMAIL_TO=admin@hospital.com
ALERT_EMAIL_PASSWORD=your_app_specific_password
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
```

> **Gmail note:** Enable 2-Step Verification and create an **App Password** at  
> https://myaccount.google.com/apppasswords — use that 16-character code as `ALERT_EMAIL_PASSWORD`.

### 5. Run Apache Kafka

**Download:** https://kafka.apache.org/downloads  
Extract to `C:\kafka\` (Windows) or `/opt/kafka/` (Linux).

**Terminal A – Start Zookeeper:**
```bash
# Windows
C:\kafka\bin\windows\zookeeper-server-start.bat C:\kafka\config\zookeeper.properties

# Linux / macOS
/opt/kafka/bin/zookeeper-server-start.sh /opt/kafka/config/zookeeper.properties
```

**Terminal B – Start Kafka broker:**
```bash
# Windows
C:\kafka\bin\windows\kafka-server-start.bat C:\kafka\config\server.properties

# Linux / macOS
/opt/kafka/bin/kafka-server-start.sh /opt/kafka/config/server.properties
```

**Create the topic (first time only):**
```bash
# Windows
C:\kafka\bin\windows\kafka-topics.bat --create --topic patient_vitals --bootstrap-server localhost:9092 --partitions 3 --replication-factor 1

# Linux / macOS
/opt/kafka/bin/kafka-topics.sh --create --topic patient_vitals --bootstrap-server localhost:9092 --partitions 3 --replication-factor 1
```

### 6. Train ML Models

```bash
python ml/train_model.py
```

This will:
- Load (or synthetically generate) training data
- Fit an Isolation Forest (200 estimators, contamination=0.05)
- Train a Keras Autoencoder (encoder-bottleneck-decoder, 50 epochs)
- Save models to `ml/saved_models/`

Expected output:
```
[TRAIN] INFO  Loading training data from data/patient_vitals.csv
[TRAIN] INFO  Training set shape: (100, 4)
[TRAIN] INFO  --- Training Isolation Forest ---
[TRAIN] INFO  IsolationForest trained  n_estimators=200  contamination=0.05
[TRAIN] INFO  --- Training Autoencoder ---
...
[TRAIN] INFO  === Training complete – models saved to ml/saved_models/ ===
```

### 7. Start the Flask API

```bash
python backend/app.py
```

Server starts at **http://localhost:5000**

### 8. Start the Kafka Producer

Open a new terminal (with venv activated):

```bash
python kafka/producer.py
```

Generates and publishes one patient vitals record per second.

### 9. Start the Kafka Consumer

Open another terminal (with venv activated):

```bash
python kafka/consumer.py
```

Reads from Kafka, runs ML inference, stores results in PostgreSQL, and sends email alerts for HIGH severity anomalies.

---

## API Reference

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/latest` | Most recent monitoring record |
| GET | `/api/anomalies` | MEDIUM + HIGH anomaly records |
| GET | `/api/history` | Paginated historical records |
| GET | `/api/stats` | Aggregate statistics |
| GET | `/api/patients` | List of known patient IDs |
| GET | `/api/stream` | Server-Sent Events live feed |
| POST | `/api/ingest` | Manual vitals ingestion (no Kafka) |
| GET | `/health` | Service health check |

### Query Parameters

```
GET /api/history?limit=100&patient_id=P001
GET /api/anomalies?severity=HIGH&limit=20
GET /api/latest?limit=5
```

### POST /api/ingest

```json
{
  "patient_id": "P001",
  "heart_rate": 145.0,
  "spo2": 82.0,
  "temperature": 40.2,
  "blood_pressure": 175.0
}
```

---

## Dashboard

Open **http://localhost:5000** in a browser.

Features:
- **6 stat cards** – live heart rate, SpO₂, temperature, blood pressure, anomaly score, severity badge
- **Aggregate bar** – total HIGH / MEDIUM / LOW counts
- **5 rolling line charts** – HR, SpO₂, temperature, blood pressure, anomaly score (last 60 points)
- **Live alerts panel** – scrollable list of all MEDIUM + HIGH anomaly events
- **Severity donut chart** – real-time proportion of severity levels
- **History table** – filterable by patient ID, shows last 100 records

Data updates via **Server-Sent Events** (SSE) every second with a 5-second polling fallback.

---

## Email Alerts

When the ML pipeline classifies a reading as **HIGH** severity:

1. `consumer.py` calls `send_high_severity_alert(vitals, score)`
2. An HTML email is composed with the full vitals table, anomaly score, and a HIGH severity badge
3. The email is sent via SMTP (Gmail by default) to all addresses in `ALERT_EMAIL_TO`

To test email without Kafka, POST to `/api/ingest` with anomalous values and verify the email arrives.

---

## ML Model Details

### Isolation Forest

- **Algorithm:** Randomly partitions the feature space; anomalies require fewer splits
- **Contamination:** 5% (5% of training data treated as outliers)
- **Estimators:** 200 trees
- **Score:** Decision function mapped to [0, 1] — higher = more anomalous

### Autoencoder (Keras)

```
Input(4) → Dense(16, ReLU) → Dense(8, ReLU) → Dense(4, ReLU)  [Encoder]
         ← Dense(8, ReLU) ← Dense(16, ReLU) ← Dense(4, Sigmoid) [Decoder]
```

- Trained to reconstruct normal vitals; high reconstruction error → anomaly
- **Score:** MSE reconstruction error clipped and normalised to [0, 1]

### Ensemble Scoring

```
combined_score = 0.5 × iso_score + 0.5 × ae_score
```

### Severity Classification

| Combined Score | Severity |
|---|---|
| ≥ 0.75 | **HIGH** |
| 0.40 – 0.74 | **MEDIUM** |
| < 0.40 | **LOW** |

---

## Troubleshooting

| Problem | Solution |
|---|---|
| `NoBrokersAvailable` | Ensure Kafka and Zookeeper are running |
| `psycopg2.OperationalError` | Check `DB_*` env vars and that PostgreSQL is running |
| TensorFlow install fails (Windows) | Use `pip install tensorflow-cpu==2.16.1` |
| Dashboard shows no data | Run `train_model.py` first, then start consumer + producer |
| Email not sent | Check Gmail App Password; ensure 2FA is enabled |
| Models not found on consumer start | Run `python ml/train_model.py` to generate `ml/saved_models/` |

---

## License

MIT License – free for personal, academic, and commercial use.
