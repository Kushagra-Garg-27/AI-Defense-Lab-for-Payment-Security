"""
Aegis Loop — Anomaly Defense (Autoencoder)

Dense Autoencoder (6 input -> 3 hidden -> 6 output) trained ONLY on legitimate
transaction feature vectors.

Outputs:
  anomaly_score: normalized reconstruction error in [0.0, 1.0]

Normalization Method
────────────────────
1. Features are standardized via StandardScaler (fitted only on legitimate training data).
2. Reconstruction error is computed as Mean Squared Error across all 6 features:
      E = (1 / 6) * sum((x_i - x_hat_i)^2)
3. Normalized anomaly score is computed via calibrated Min-Max scaling with clipping:
      anomaly_score = clip((E - E_min) / (E_p99 - E_min), 0.0, 1.0)
   where E_min and E_p99 are the minimum and 99th percentile reconstruction errors
   observed on the legitimate training baseline.
"""

from __future__ import annotations

import pathlib
from typing import Any

import numpy as np
import torch
import torch.nn as nn

from backend.app.features import FEATURE_NAMES, compute_features

_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
_MODEL_PATH = _ROOT / "backend" / "models" / "anomaly_ae.pt"


class Autoencoder(nn.Module):
    """Small dense autoencoder: 6 input -> 3 hidden -> 6 output."""

    def __init__(self, input_dim: int = 6, hidden_dim: int = 3):
        super().__init__()
        self.encoder = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.Tanh(),
        )
        self.decoder = nn.Sequential(
            nn.Linear(hidden_dim, input_dim),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.decoder(self.encoder(x))


class AnomalyDetector:
    """Wrapper encapsulating the trained Autoencoder, scaler, and calibration parameters."""

    def __init__(
        self,
        model: Autoencoder,
        scaler_mean: np.ndarray,
        scaler_scale: np.ndarray,
        err_min: float,
        err_max: float,
    ):
        self.model = model
        self.model.eval()
        self.scaler_mean = np.array(scaler_mean, dtype=np.float64)
        self.scaler_scale = np.array(scaler_scale, dtype=np.float64)
        self.err_min = float(err_min)
        self.err_max = float(err_max)

    def scale_features(self, X: np.ndarray) -> np.ndarray:
        return (X - self.scaler_mean) / (self.scaler_scale + 1e-8)

    def compute_raw_error(self, X: np.ndarray) -> np.ndarray:
        """Compute MSE reconstruction error per row."""
        X_scaled = self.scale_features(X)
        with torch.no_grad():
            t = torch.tensor(X_scaled, dtype=torch.float32)
            rec = self.model(t)
            err = torch.mean((t - rec) ** 2, dim=1).cpu().numpy()
        return err

    def normalize_error(self, errors: np.ndarray) -> np.ndarray:
        """Normalize raw errors to [0.0, 1.0] using calibration parameters."""
        denom = max(self.err_max - self.err_min, 1e-8)
        norm = (errors - self.err_min) / denom
        return np.clip(norm, 0.0, 1.0)

    def predict_score_batch(self, X: np.ndarray) -> np.ndarray:
        """Compute normalized anomaly scores for a batch of feature vectors."""
        errors = self.compute_raw_error(X)
        return self.normalize_error(errors)

    def predict_score(self, feature_dict: dict[str, float]) -> float:
        """Compute normalized anomaly score for a single feature dictionary."""
        X = np.array([[feature_dict[name] for name in FEATURE_NAMES]], dtype=np.float64)
        return float(self.predict_score_batch(X)[0])

    def save(self, path: str | pathlib.Path) -> None:
        """Serialize detector bundle to disk."""
        target_path = pathlib.Path(path)
        target_path.parent.mkdir(parents=True, exist_ok=True)
        torch.save(
            {
                "state_dict": self.model.state_dict(),
                "scaler_mean": self.scaler_mean,
                "scaler_scale": self.scaler_scale,
                "err_min": self.err_min,
                "err_max": self.err_max,
                "feature_names": FEATURE_NAMES,
            },
            target_path,
        )

    @classmethod
    def load(cls, path: str | pathlib.Path) -> AnomalyDetector:
        """Load detector bundle from disk."""
        checkpoint = torch.load(path, weights_only=False, map_location="cpu")
        model = Autoencoder()
        model.load_state_dict(checkpoint["state_dict"])
        model.eval()
        return cls(
            model=model,
            scaler_mean=checkpoint["scaler_mean"],
            scaler_scale=checkpoint["scaler_scale"],
            err_min=checkpoint["err_min"],
            err_max=checkpoint["err_max"],
        )


# Singleton lazy loader
_detector: AnomalyDetector | None = None


def _load_detector() -> AnomalyDetector:
    global _detector
    if _detector is None:
        if not _MODEL_PATH.exists():
            raise FileNotFoundError(
                f"Anomaly Autoencoder model not found at {_MODEL_PATH}. "
                "Run `python scripts/train_anomaly_ae.py` first."
            )
        _detector = AnomalyDetector.load(_MODEL_PATH)
    return _detector


def predict_anomaly_score(
    txn: dict[str, Any],
    history: list[dict[str, Any]],
    merchant_mcc_map: dict[str, str],
) -> float:
    """
    Score a single transaction using the anomaly autoencoder.

    Returns
    -------
    float
        anomaly_score in [0.0, 1.0].
    """
    detector = _load_detector()
    feats = compute_features(txn, history, merchant_mcc_map)
    return detector.predict_score(feats)


def predict_anomaly_score_batch(
    feature_matrix: np.ndarray,
) -> np.ndarray:
    """
    Score a batch of pre-computed feature vectors.

    Returns
    -------
    np.ndarray of shape (n_samples,) in [0.0, 1.0].
    """
    detector = _load_detector()
    return detector.predict_score_batch(feature_matrix)
