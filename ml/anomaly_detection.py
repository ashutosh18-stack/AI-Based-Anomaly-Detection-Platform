import os
import logging
from typing import Dict, Any, Optional

import numpy as np
import joblib

log = logging.getLogger(__name__)


SEVERITY_HIGH   = 0.75
SEVERITY_MEDIUM = 0.40


FEATURE_COLS = ["heart_rate", "spo2", "temperature", "blood_pressure"]


def classify_severity(score: float) -> str:
    """Map a combined anomaly score (0–1) to a severity label."""
    if score >= SEVERITY_HIGH:
        return "HIGH"
    if score >= SEVERITY_MEDIUM:
        return "MEDIUM"
    return "LOW"


class AnomalyDetector:
    """
    Ensemble anomaly detector combining Isolation Forest and Autoencoder.

    Parameters
    ----------
    model_dir : path to directory containing saved_models/
    iso_weight : contribution weight of Isolation Forest score  (0–1)
    ae_weight  : contribution weight of Autoencoder score       (0–1)
    """

    def __init__(
        self,
        model_dir: str,
        iso_weight: float = 0.5,
        ae_weight:  float = 0.5,
    ):
        self.model_dir  = model_dir
        self.iso_weight = iso_weight
        self.ae_weight  = ae_weight

        self.iso_model  = None
        self.ae_model   = None
        self.scaler     = None


    def load_or_train(self) -> None:
        """
        Attempt to load saved models from *model_dir*.
        If they don't exist, train them from scratch and save.
        """
        scaler_path = os.path.join(self.model_dir, "scaler.pkl")
        iso_path    = os.path.join(self.model_dir, "isolation_forest.pkl")
        ae_path     = os.path.join(self.model_dir, "autoencoder.pkl")

        if all(os.path.exists(p) for p in [scaler_path, iso_path, ae_path]):
            log.info("Loading pre-trained models from %s", self.model_dir)
            self._load_models()
        else:
            log.warning("Saved models not found – training from scratch …")
            self._train_and_save()

    def _load_models(self) -> None:
        """Load persisted scaler, Isolation Forest, and Autoencoder."""
        from ml.isolation_forest_model import load_isolation_forest
        from ml.autoencoder_model      import load_autoencoder

        self.scaler    = joblib.load(os.path.join(self.model_dir, "scaler.pkl"))
        self.iso_model = load_isolation_forest(self.model_dir)
        self.ae_model  = load_autoencoder(self.model_dir)

    def _train_and_save(self) -> None:
        """Run the training pipeline inline (used when no saved models exist)."""
        # Lazy import to avoid circular dependencies
        import sys
        import importlib

        train_module = importlib.import_module("ml.train_model")
        train_module.main()
        self._load_models()


    def _extract_features(self, vitals: Dict[str, Any]) -> np.ndarray:
        """Extract and scale feature vector from a vitals dict."""
        raw = np.array([[vitals[col] for col in FEATURE_COLS]], dtype=np.float32)
        return self.scaler.transform(raw)

    def detect(self, vitals: Dict[str, Any]) -> Dict[str, Any]:
        """
        Run anomaly detection on a single vitals record.

        Parameters
        ----------
        vitals : dict containing heart_rate, spo2, temperature, blood_pressure

        Returns
        -------
        dict with keys:
            anomaly_score  – combined float score (0 = normal, 1 = anomalous)
            severity       – 'LOW' | 'MEDIUM' | 'HIGH'
            iso_score      – raw Isolation Forest component
            ae_score       – raw Autoencoder component
        """
        if self.iso_model is None or self.ae_model is None:
            raise RuntimeError("Models not loaded. Call load_or_train() first.")

        from ml.isolation_forest_model import score as iso_score_fn
        from ml.autoencoder_model      import score as ae_score_fn

        X_scaled = self._extract_features(vitals)

        iso_score = float(iso_score_fn(self.iso_model, X_scaled)[0])
        ae_score  = float(ae_score_fn(self.ae_model,   X_scaled)[0])

        combined  = self.iso_weight * iso_score + self.ae_weight * ae_score
        combined  = float(np.clip(combined, 0.0, 1.0))

        severity  = classify_severity(combined)

        return {
            "anomaly_score": combined,
            "severity":      severity,
            "iso_score":     iso_score,
            "ae_score":      ae_score,
        }

    def detect_batch(self, records: list) -> list:
        """Run detect() over a list of vitals dicts and return a list of result dicts."""
        return [self.detect(v) for v in records]
