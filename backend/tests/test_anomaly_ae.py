"""
Unit and integration tests for Anomaly Autoencoder defense module.
"""

import numpy as np
import pytest
import torch

from backend.app.anomaly import (
    AnomalyDetector,
    Autoencoder,
    predict_anomaly_score,
    predict_anomaly_score_batch,
)
from backend.app.features import FEATURE_NAMES


def test_autoencoder_architecture():
    """Verify 6 -> 3 -> 6 architecture."""
    model = Autoencoder(input_dim=6, hidden_dim=3)
    dummy_input = torch.randn(5, 6)
    output = model(dummy_input)
    assert output.shape == (5, 6)


def test_detector_normalization_and_scoring(tmp_path):
    """Verify detector calibration, score bounding in [0, 1], and persistence."""
    model = Autoencoder(input_dim=6, hidden_dim=3)
    scaler_mean = np.zeros(6)
    scaler_scale = np.ones(6)
    detector = AnomalyDetector(
        model=model,
        scaler_mean=scaler_mean,
        scaler_scale=scaler_scale,
        err_min=0.1,
        err_max=2.0,
    )

    # Test batch prediction
    X_normal = np.zeros((4, 6))
    scores_normal = detector.predict_score_batch(X_normal)
    assert len(scores_normal) == 4
    assert np.all((scores_normal >= 0.0) & (scores_normal <= 1.0))

    # Test extreme anomaly bounds
    X_extreme = np.ones((2, 6)) * 100.0
    scores_extreme = detector.predict_score_batch(X_extreme)
    assert np.all(scores_extreme == 1.0)

    # Test serialization
    save_path = tmp_path / "test_ae.pt"
    detector.save(save_path)
    loaded_detector = AnomalyDetector.load(save_path)
    scores_reloaded = loaded_detector.predict_score_batch(X_normal)
    np.testing.assert_allclose(scores_normal, scores_reloaded, rtol=1e-5)


def test_anomaly_inference_functions():
    """Verify high-level prediction functions work on real loaded model."""
    dummy_X = np.zeros((3, 6))
    scores = predict_anomaly_score_batch(dummy_X)
    assert len(scores) == 3
    assert np.all((scores >= 0.0) & (scores <= 1.0))
