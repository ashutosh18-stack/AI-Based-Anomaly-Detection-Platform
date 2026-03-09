-- =============================================================================
-- schema.sql
-- Healthcare AI Anomaly Detection System – PostgreSQL schema
-- =============================================================================

-- Drop existing tables so the script is idempotent during development.
DROP TABLE IF EXISTS patient_monitoring CASCADE;
DROP TABLE IF EXISTS model_performance  CASCADE;

-- ---------------------------------------------------------------------------
-- patient_monitoring
-- Core table that stores every vital-sign reading along with its ML result.
-- ---------------------------------------------------------------------------
CREATE TABLE patient_monitoring (
    id              SERIAL PRIMARY KEY,
    patient_id      VARCHAR(20)      NOT NULL DEFAULT 'UNKNOWN',
    timestamp       TIMESTAMPTZ      NOT NULL DEFAULT NOW(),
    heart_rate      NUMERIC(6, 2)    NOT NULL,   -- beats per minute
    spo2            NUMERIC(5, 2)    NOT NULL,   -- oxygen saturation  (%)
    temperature     NUMERIC(5, 2)    NOT NULL,   -- body temperature   (°C)
    blood_pressure  NUMERIC(6, 2)    NOT NULL,   -- systolic BP        (mmHg)
    anomaly_score   NUMERIC(10, 6)   NOT NULL DEFAULT 0,
    severity        VARCHAR(10)      NOT NULL DEFAULT 'LOW'
                    CHECK (severity IN ('LOW', 'MEDIUM', 'HIGH')),
    created_at      TIMESTAMPTZ      NOT NULL DEFAULT NOW()
);

-- Frequently queried columns
CREATE INDEX idx_pm_timestamp  ON patient_monitoring (timestamp DESC);
CREATE INDEX idx_pm_patient    ON patient_monitoring (patient_id);
CREATE INDEX idx_pm_severity   ON patient_monitoring (severity);

-- ---------------------------------------------------------------------------
-- model_performance
-- Tracks ML model evaluation metrics over time.
-- ---------------------------------------------------------------------------
CREATE TABLE model_performance (
    id              SERIAL PRIMARY KEY,
    model_name      VARCHAR(50)     NOT NULL,
    evaluated_at    TIMESTAMPTZ     NOT NULL DEFAULT NOW(),
    accuracy        NUMERIC(6, 4),
    precision_score NUMERIC(6, 4),
    recall_score    NUMERIC(6, 4),
    f1_score        NUMERIC(6, 4),
    notes           TEXT
);

-- ---------------------------------------------------------------------------
-- Seed data – a small baseline set so the dashboard isn't empty on first run.
-- ---------------------------------------------------------------------------
INSERT INTO patient_monitoring
    (patient_id, timestamp, heart_rate, spo2, temperature, blood_pressure, anomaly_score, severity)
VALUES
    ('P001', NOW() - INTERVAL '10 minutes', 72.0,  98.0, 36.8, 120.0, 0.012345, 'LOW'),
    ('P002', NOW() - INTERVAL '9 minutes',  85.0,  96.5, 37.1, 125.0, 0.023456, 'LOW'),
    ('P003', NOW() - INTERVAL '8 minutes',  110.0, 91.0, 38.9, 145.0, 0.356789, 'MEDIUM'),
    ('P004', NOW() - INTERVAL '7 minutes',  140.0, 82.0, 40.2, 175.0, 0.876543, 'HIGH'),
    ('P005', NOW() - INTERVAL '6 minutes',  68.0,  99.0, 36.5, 118.0, 0.008901, 'LOW'),
    ('P001', NOW() - INTERVAL '5 minutes',  74.0,  97.5, 36.9, 122.0, 0.014567, 'LOW'),
    ('P002', NOW() - INTERVAL '4 minutes',  88.0,  95.0, 37.3, 128.0, 0.034567, 'LOW'),
    ('P003', NOW() - INTERVAL '3 minutes',  115.0, 89.0, 39.1, 150.0, 0.412345, 'MEDIUM'),
    ('P004', NOW() - INTERVAL '2 minutes',  145.0, 80.0, 40.5, 180.0, 0.923456, 'HIGH'),
    ('P005', NOW() - INTERVAL '1 minute',   70.0,  98.5, 36.6, 119.0, 0.010234, 'LOW');
