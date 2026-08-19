"""
Aegis Loop — Defense Scoring Module (inference only, NO training)

Loads the pre-trained baseline GBT model and provides a scoring function
that returns ``gbt_score`` (predicted probability of being an attack).

The baseline model is trained ONCE by ``scripts/train_baseline_gbt.py``
and is NEVER retrained here or anywhere else in the codebase.
"""

from __future__ import annotations

import pathlib
from typing import Any

import joblib
import numpy as np

from backend.app.anomaly import (
    predict_anomaly_score,
    predict_anomaly_score_batch,
)
from backend.app.features import FEATURE_NAMES, compute_features

_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
_BASELINE_MODEL_PATH = _ROOT / "backend" / "models" / "baseline_gbt.joblib"

# Lazy-loaded singleton — avoids loading the model until first use
_baseline_model = None


def _load_baseline_model():
    global _baseline_model
    if _baseline_model is None:
        if not _BASELINE_MODEL_PATH.exists():
            raise FileNotFoundError(
                f"Baseline GBT model not found at {_BASELINE_MODEL_PATH}. "
                "Run `python scripts/train_baseline_gbt.py` first."
            )
        _baseline_model = joblib.load(_BASELINE_MODEL_PATH)
    return _baseline_model


def predict_gbt_score(
    txn: dict[str, Any],
    history: list[dict[str, Any]],
    merchant_mcc_map: dict[str, str],
) -> float:
    """
    Score a single transaction using the baseline GBT model.

    Parameters
    ----------
    txn : dict
        Transaction to score (keys matching ``transactions`` table schema).
    history : list[dict]
        Prior transactions for the same cardholder, sorted ascending by
        timestamp.
    merchant_mcc_map : dict[str, str]
        Static merchant_id → MCC lookup.

    Returns
    -------
    float
        ``gbt_score``: predicted probability that the transaction is an attack,
        in the range [0.0, 1.0].
    """
    model = _load_baseline_model()
    feats = compute_features(txn, history, merchant_mcc_map)
    X = np.array([[feats[name] for name in FEATURE_NAMES]], dtype=np.float64)
    proba = model.predict_proba(X)[0, 1]
    return float(proba)


def predict_gbt_score_batch(
    feature_matrix: np.ndarray,
) -> np.ndarray:
    """
    Score a batch of pre-computed feature vectors.

    Parameters
    ----------
    feature_matrix : np.ndarray
        Shape (n_samples, 6) — features in FEATURE_NAMES order.

    Returns
    -------
    np.ndarray of shape (n_samples,) — gbt_score per transaction.
    """
    model = _load_baseline_model()
    return model.predict_proba(feature_matrix)[:, 1]


def explain_gbt_prediction(
    X_single: np.ndarray,
    model: Any = None,
    feature_names: list[str] = FEATURE_NAMES,
) -> list[dict[str, Any]]:
    """
    Compute real local feature contributions for a specific prediction
    by traversing decision paths across all trees in the GradientBoostingClassifier ensemble.

    Parameters
    ----------
    X_single : np.ndarray
        Shape (1, 6) or (6,) feature array.
    model : Any, optional
        Trained GradientBoostingClassifier instance. If None, uses baseline model.
    feature_names : list[str]
        Names of the 6 pipeline features.

    Returns
    -------
    list[dict[str, Any]]
        List of dicts sorted descending by absolute contribution:
        [{"feature": name, "value": val, "contribution": float, "relative_importance": float}, ...]
    """
    if model is None:
        model = _load_baseline_model()

    X_single = np.asarray(X_single, dtype=np.float32)
    if X_single.ndim == 1:
        X_single = X_single.reshape(1, -1)

    contributions = np.zeros(len(feature_names), dtype=np.float64)

    for stage in model.estimators_:
        tree = stage[0].tree_
        node_indicator = tree.decision_path(X_single)
        node_indices = node_indicator.indices

        for i in range(len(node_indices) - 1):
            curr_node = node_indices[i]
            next_node = node_indices[i + 1]
            feat_idx = tree.feature[curr_node]
            if feat_idx >= 0:
                diff = tree.value[next_node][0, 0] - tree.value[curr_node][0, 0]
                contributions[feat_idx] += diff

    abs_contributions = np.abs(contributions)
    total_abs = np.sum(abs_contributions)

    results = []
    for idx, name in enumerate(feature_names):
        raw_val = float(X_single[0, idx])
        local_contrib = float(contributions[idx])
        rel_weight = float(abs_contributions[idx] / total_abs) if total_abs > 0 else float(model.feature_importances_[idx])
        results.append({
            "feature": name,
            "value": raw_val,
            "contribution": round(local_contrib, 4),
            "relative_importance": round(rel_weight, 4),
        })

    # Sort descending by absolute contribution
    results.sort(key=lambda x: abs(x["contribution"]), reverse=True)
    return results

