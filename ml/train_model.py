"""
train_model.py
--------------
One-off training script for both ML anomaly-detection models.
Run once from the PROJECT ROOT directory:

    python ml/train_model.py

Models are saved to  ml/saved_models/
"""

import os
import sys
import logging
import numpy as np
import joblib

os.environ["TF_CPP_MIN_LOG_LEVEL"] = "2"   # suppress TF INFO spam

# ── Make project root importable ─────────────────────────────────────────────
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [TRAIN] %(levelname)s  %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger(__name__)

# ── Paths ─────────────────────────────────────────────────────────────────────
MODEL_DIR   = os.path.join(_ROOT, "ml", "saved_models")
DATA_PATH   = os.path.join(_ROOT, "data", "patient_vitals.csv")
SCALER_PATH = os.path.join(MODEL_DIR, "scaler.pkl")
ISO_PATH    = os.path.join(MODEL_DIR, "isolation_forest.pkl")
AE_PATH     = os.path.join(MODEL_DIR, "autoencoder.keras")

FEATURE_COLS = ["heart_rate", "spo2", "temperature", "blood_pressure"]


# ─── Data ─────────────────────────────────────────────────────────────────────
def load_or_generate_data() -> np.ndarray:
    """Load CSV or generate synthetic training samples."""
    try:
        import pandas as pd
        if os.path.exists(DATA_PATH):
            df = pd.read_csv(DATA_PATH)
            missing = [c for c in FEATURE_COLS if c not in df.columns]
            if not missing:
                log.info("Loaded CSV  shape=%s", df.shape)
                return df[FEATURE_COLS].dropna().values.astype(np.float32)
            log.warning("CSV missing columns %s – generating synthetic data.", missing)
    except Exception as exc:
        log.warning("CSV load failed (%s) – generating synthetic data.", exc)

    np.random.seed(42)
    n_norm = 4750
    n_anom = 250
    X_norm = np.column_stack([
        np.random.uniform(60,   100,  n_norm),
        np.random.uniform(95,   100,  n_norm),
        np.random.uniform(36.1, 37.5, n_norm),
        np.random.uniform(110,  130,  n_norm),
    ])
    X_anom = np.column_stack([
        np.random.uniform(30,  160,  n_anom),
        np.random.uniform(75,   89,  n_anom),
        np.random.uniform(34.0, 41.5,n_anom),
        np.random.uniform(60,  200,  n_anom),
    ])
    X = np.vstack([X_norm, X_anom]).astype(np.float32)
    np.random.shuffle(X)
    log.info("Generated synthetic data  shape=%s", X.shape)
    return X


# ─── Scaler ───────────────────────────────────────────────────────────────────
def fit_scaler(X: np.ndarray):
    from sklearn.preprocessing import MinMaxScaler
    scaler = MinMaxScaler()
    X_scaled = scaler.fit_transform(X)
    joblib.dump(scaler, SCALER_PATH)
    log.info("Scaler saved → %s", SCALER_PATH)
    return X_scaled, scaler


# ─── Isolation Forest ─────────────────────────────────────────────────────────
def train_iso(X_scaled: np.ndarray):
    from sklearn.ensemble import IsolationForest
    model = IsolationForest(n_estimators=200, contamination=0.05, random_state=42, n_jobs=-1)
    model.fit(X_scaled)
    joblib.dump(model, ISO_PATH)
    log.info("Isolation Forest saved → %s", ISO_PATH)
    return model


# ─── Autoencoder ──────────────────────────────────────────────────────────────
def train_ae(X_scaled: np.ndarray, n_features: int = 4):
    from ml.autoencoder_model import train_autoencoder, save_autoencoder
    model = train_autoencoder(X_scaled, n_features=n_features)
    save_autoencoder(model, MODEL_DIR)
    return model


# ─── Main ─────────────────────────────────────────────────────────────────────
def main():
    os.makedirs(MODEL_DIR, exist_ok=True)
    log.info("=== Healthcare AI – Model Training ===")

    X_raw = load_or_generate_data()
    log.info("Training set shape: %s", X_raw.shape)

    X_scaled, _ = fit_scaler(X_raw)

    log.info("--- Training Isolation Forest ---")
    train_iso(X_scaled)
    log.info("Isolation Forest done.")

    log.info("--- Training Autoencoder (this may take ~30 s) ---")
    train_ae(X_scaled, n_features=X_scaled.shape[1])
    log.info("Autoencoder done.")

    log.info("=== Training complete – all models saved to %s ===", MODEL_DIR)


if __name__ == "__main__":
    main()
