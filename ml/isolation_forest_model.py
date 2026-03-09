"""
isolation_forest_model.py
--------------------------
Isolation Forest anomaly detection wrapper.

The Isolation Forest algorithm isolates observations by randomly selecting
a feature and then randomly selecting a split value between the maximum and
minimum values of that feature.  Anomalies are isolated in fewer steps,
yielding a lower (more negative) decision_function score.
"""

import os
import logging

import joblib
import numpy as np
from sklearn.ensemble import IsolationForest

log = logging.getLogger(__name__)

MODEL_FILENAME = "isolation_forest.pkl"


def train_isolation_forest(
    X: np.ndarray,
    contamination: float = 0.05,
    n_estimators: int = 200,
    random_state: int = 42,
) -> IsolationForest:
    """
    Fit an Isolation Forest on the provided (scaled) training data.

    Parameters
    ----------
    X             : shape (n_samples, n_features)
    contamination : expected fraction of outliers in the training set
    n_estimators  : number of base estimators
    random_state  : reproducibility seed

    Returns
    -------
    Fitted IsolationForest instance.
    """
    model = IsolationForest(
        n_estimators=n_estimators,
        contamination=contamination,
        random_state=random_state,
        n_jobs=-1,
    )
    model.fit(X)
    log.info("IsolationForest trained  n_estimators=%d  contamination=%.2f", n_estimators, contamination)
    return model


def save_isolation_forest(model: IsolationForest, model_dir: str) -> str:
    """Persist the fitted model to *model_dir* using joblib."""
    path = os.path.join(model_dir, MODEL_FILENAME)
    joblib.dump(model, path)
    log.info("IsolationForest saved → %s", path)
    return path


def load_isolation_forest(model_dir: str) -> IsolationForest:
    """Load and return a previously saved Isolation Forest model."""
    path = os.path.join(model_dir, MODEL_FILENAME)
    model = joblib.load(path)
    log.info("IsolationForest loaded ← %s", path)
    return model


def score(model: IsolationForest, X: np.ndarray) -> np.ndarray:
    """
    Return anomaly scores in the range [0, 1] where higher means more anomalous.

    sklearn's decision_function returns negative scores for inliers.
    We normalise to [0, 1]:
        raw  ∈ [–0.5, +0.5]  (typical range)
        transformed = 0.5 – raw   →  higher value = more anomalous
    """
    raw = model.decision_function(X)          # negative = outlier-like
    normalised = 0.5 - raw                    # flip sign, centre on 0.5
    # Clip to [0, 1] in case of extreme values
    return np.clip(normalised, 0.0, 1.0)
