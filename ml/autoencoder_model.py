"""
autoencoder_model.py
---------------------
Autoencoder for anomaly detection implemented with scikit-learn's
MLPRegressor.  This version is pure Python / NumPy and does NOT
require TensorFlow, avoiding known TF 2.16 crashes on Windows with
Python 3.12.

Architecture equivalent:
  Input(4) → Dense(16) → Dense(8) → Dense(4) [bottleneck]
           → Dense(8)  → Dense(16) → Dense(4)  [reconstructed output]

Reconstruction error (MSE per sample) is the anomaly score.
"""

import os
import logging

import numpy as np
import joblib

log = logging.getLogger(__name__)

MODEL_FILENAME = "autoencoder.pkl"   # joblib-serialised MLPRegressor


def build_autoencoder(n_features: int = 4):
    """
    Build an MLPRegressor configured as an autoencoder.
    The network learns to reconstruct its input; high MSE → anomaly.
    """
    from sklearn.neural_network import MLPRegressor

    model = MLPRegressor(
        hidden_layer_sizes=(16, 8, 4, 8, 16),   # bottleneck at 4 neurons
        activation="relu",
        solver="adam",
        alpha=1e-4,                              # L2 regularisation
        learning_rate="adaptive",
        max_iter=200,
        tol=1e-4,
        random_state=42,
        verbose=False,
    )
    log.info("Autoencoder (MLPRegressor) built  hidden=%s", model.hidden_layer_sizes)
    return model


def train_autoencoder(
    X: np.ndarray,
    n_features: int = 4,
    **kwargs,                # absorb ignored kwargs (epochs, batch_size) from old API
) -> object:
    """
    Fit the autoencoder on (scaled) training data.

    Parameters
    ----------
    X : shape (n_samples, n_features) – MinMax-scaled to [0, 1]

    Returns
    -------
    Fitted MLPRegressor
    """
    model = build_autoencoder(n_features)
    model.fit(X, X)          # autoencoder: target == input
    log.info("Autoencoder training complete  n_iter=%d  loss=%.6f",
             model.n_iter_, model.loss_)
    return model


def save_autoencoder(model, model_dir: str) -> str:
    """Save model to disk with joblib."""
    path = os.path.join(model_dir, MODEL_FILENAME)
    joblib.dump(model, path)
    log.info("Autoencoder saved → %s", path)
    return path


def load_autoencoder(model_dir: str):
    """Load a previously saved autoencoder."""
    path = os.path.join(model_dir, MODEL_FILENAME)
    model = joblib.load(path)
    log.info("Autoencoder loaded ← %s", path)
    return model


def reconstruction_error(model, X: np.ndarray) -> np.ndarray:
    """
    Per-sample mean squared reconstruction error.

    Returns
    -------
    np.ndarray of shape (n_samples,)
    """
    X_pred = model.predict(X)
    return np.mean(np.power(X - X_pred, 2), axis=1)


def score(model, X: np.ndarray, threshold: float = 0.05) -> np.ndarray:
    """
    Return anomaly scores in [0, 1].
    Reconstruction error is clipped and normalised so values above
    `threshold` map toward 1.0.
    """
    errors = reconstruction_error(model, X)
    normalised = np.clip(errors / (threshold * 2), 0.0, 1.0)
    return normalised
