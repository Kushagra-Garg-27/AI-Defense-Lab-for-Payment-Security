/**
 * Aegis Loop — Evaluation & Metrics (T23)
 *
 * Authoritative Results-of-Record Screen.
 * Presents:
 * 1. Headline Adaptation Gain value with literal formula text.
 * 2. 5-row baseline-vs-adaptive evaluation harness matrix (T12 Harness / T15 API).
 * 3. Factual evaluation methodology reference.
 *
 * Strict Design & Data Integrity Constraints:
 * - Data source: exclusively GET /api/runs/{run_id}/metrics (T15).
 * - Zero client-side recomputation or re-derivation.
 * - Shared <EvaluationTable /> component with Defense Center (T21) to prevent drift.
 * - Neutral framing: no celebratory badges, no interpretive commentary beyond what T15 returns.
 * - Monospace strictly for numbers, formulas, IDs.
 */

import React, { useEffect, useState } from 'react';
import { api } from '../api/client';
import type { RunMetricsResponse, RunStatus } from '../api/client';
import { EvaluationTable } from '../components/EvaluationTable';

export interface EvaluationMetricsProps {
  activeRunId: string | null;
  onSelectRun?: (runId: string) => void;
}

export const EvaluationMetrics: React.FC<EvaluationMetricsProps> = ({
  activeRunId,
  onSelectRun,
}) => {
  // Default to benchmark run if none selected
  const [effectiveRunId, setEffectiveRunId] = useState<string | null>(activeRunId);
  const [manualInput, setManualInput] = useState<string>('');

  useEffect(() => {
    setEffectiveRunId(activeRunId ?? 'run_234bbd1b');
  }, [activeRunId]);

  // Run status
  const [runStatus, setRunStatus] = useState<RunStatus | null>(null);

  // Metrics from T15
  const [metrics, setMetrics] = useState<RunMetricsResponse | null>(null);
  const [metricsLoading, setMetricsLoading] = useState(false);
  const [metricsError, setMetricsError] = useState<string | null>(null);

  // Fetch run status
  useEffect(() => {
    if (!effectiveRunId) {
      setRunStatus(null);
      return;
    }
    let cancelled = false;
    api.getRun(effectiveRunId)
      .then((res) => { if (!cancelled) setRunStatus(res); })
      .catch(() => {});
    return () => { cancelled = true; };
  }, [effectiveRunId]);

  // Fetch metrics
  useEffect(() => {
    if (!effectiveRunId) {
      setMetrics(null);
      setMetricsError(null);
      return;
    }
    let cancelled = false;
    setMetricsLoading(true);
    setMetricsError(null);

    api.getMetrics(effectiveRunId)
      .then((res) => {
        if (!cancelled) setMetrics(res);
      })
      .catch((err: Error) => {
        if (!cancelled) setMetricsError(err.message);
      })
      .finally(() => {
        if (!cancelled) setMetricsLoading(false);
      });

    return () => { cancelled = true; };
  }, [effectiveRunId]);

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = manualInput.trim();
    if (trimmed) {
      setEffectiveRunId(trimmed);
      onSelectRun?.(trimmed);
    }
  };

  const handleSelectBenchmark = () => {
    setEffectiveRunId('run_234bbd1b');
    onSelectRun?.('run_234bbd1b');
  };

  // ─── Header Controls Bar ───────────────────────────────────────────
  const renderControlsBar = () => (
    <div className="eval-controls-bar">
      <div className="eval-run-selector">
        <span className="eval-ctrl-label mono">EVALUATION TARGET:</span>
        <button
          type="button"
          className={`btn-eval-benchmark mono ${effectiveRunId === 'run_234bbd1b' ? 'active' : ''}`}
          onClick={handleSelectBenchmark}
        >
          BENCHMARK (run_234bbd1b)
        </button>
        <form className="eval-search-form" onSubmit={handleSearch}>
          <input
            type="text"
            className="eval-search-input mono"
            placeholder="Load Run ID..."
            value={manualInput}
            onChange={(e) => setManualInput(e.target.value)}
          />
          <button type="submit" className="eval-search-btn mono">
            LOAD
          </button>
        </form>
      </div>
      {effectiveRunId && (
        <div className="eval-run-badge mono">
          <span className="badge-k">ACTIVE RUN:</span>
          <span className="badge-v">{effectiveRunId}</span>
          {runStatus && (
            <span className="badge-status">
              ({runStatus.status} · R{runStatus.current_round}/{runStatus.total_rounds})
            </span>
          )}
        </div>
      )}
    </div>
  );

  // ─── State: No Run Selected ────────────────────────────────────────
  if (!effectiveRunId) {
    return (
      <div className="eval-surface">
        {renderControlsBar()}
        <div className="eval-empty-state">
          <div className="eval-empty-icon">—</div>
          <h3>No Run Selected</h3>
          <p>
            Select a benchmark run or load a specific simulation run ID above to view
            the authoritative evaluation harness results and Adaptation Gain metric.
          </p>
        </div>
      </div>
    );
  }

  // ─── State: Loading ────────────────────────────────────────────────
  if (metricsLoading && !metrics) {
    return (
      <div className="eval-surface">
        {renderControlsBar()}
        <div className="eval-loading-state">
          <div className="eval-loading-spinner" />
          <span className="mono">Loading evaluation harness metrics from T15 API…</span>
        </div>
      </div>
    );
  }

  // ─── State: Fetch Error ────────────────────────────────────────────
  if (metricsError) {
    return (
      <div className="eval-surface">
        {renderControlsBar()}
        <div className="eval-alert error">
          Metrics unavailable: {metricsError}
        </div>
      </div>
    );
  }

  // ─── State: Unevaluated / Incomplete Run ───────────────────────────
  if (metrics && !metrics.evaluated) {
    return (
      <div className="eval-surface">
        {renderControlsBar()}
        <div className="eval-not-evaluated">
          <div className="eval-not-icon mono">⏳</div>
          <div className="eval-not-text">
            <h4>Evaluation Not Yet Computed</h4>
            <p>
              Run <span className="mono">{effectiveRunId}</span> is currently{' '}
              <span className="mono">{metrics.status}</span>.
              The 5-row benchmark comparison matrix and Adaptation Gain are computed upon run completion.
            </p>
            {metrics.detail && <p className="mono eval-detail-text">{metrics.detail}</p>}
          </div>
        </div>
      </div>
    );
  }

  // ─── State: Evaluated Results of Record ─────────────────────────────
  const gain = metrics?.adaptation_gain ?? metrics?.held_out?.adaptation_gain ?? null;
  const baselineF1 = metrics?.held_out?.baseline_f1 ?? metrics?.f1_baseline_held_out ?? null;
  const adaptiveF1 = metrics?.held_out?.adaptive_f1 ?? metrics?.f1_adaptive_held_out ?? null;
  const formulaText = metrics?.formula ?? 'F1(Adaptive Defense, held-out family, round 30) - F1(Baseline Defense, held-out family)';

  return (
    <div className="eval-surface">
      {/* ═══ Top Controls / Run Selector ═══ */}
      {renderControlsBar()}

      {/* ═══ 1. Headline Adaptation Gain Panel (Results of Record) ═══ */}
      <div className="eval-headline-card">
        <div className="ehc-header">
          <div className="ehc-title-group">
            <span className="ehc-tag mono">HEADLINE METRIC</span>
            <span className="ehc-title">Adaptation Gain</span>
          </div>
          <span className="ehc-harness-tag mono">T12 OFFLINE HARNESS</span>
        </div>

        <div className="ehc-body">
          <div className="ehc-metric-row">
            <div className="ehc-main-stat">
              <span className="ehc-stat-label mono">NET ADAPTATION GAIN (ΔF1)</span>
              <span className="ehc-stat-number mono">
                {gain !== null ? (gain >= 0 ? `+${gain.toFixed(4)}` : gain.toFixed(4)) : '—'}
              </span>
            </div>

            <div className="ehc-context-stats">
              <div className="ehc-sub-stat">
                <span className="sub-stat-k mono">BASELINE HELD-OUT F1</span>
                <span className="sub-stat-v mono">{baselineF1 !== null ? baselineF1.toFixed(4) : '—'}</span>
              </div>
              <div className="ehc-sub-stat">
                <span className="sub-stat-k mono">ADAPTIVE HELD-OUT F1</span>
                <span className="sub-stat-v mono">{adaptiveF1 !== null ? adaptiveF1.toFixed(4) : '—'}</span>
              </div>
            </div>
          </div>

          {/* Literal Formula Display */}
          <div className="ehc-formula-strip">
            <span className="ehc-formula-k mono">FORMULA</span>
            <span className="ehc-formula-v mono">{formulaText}</span>
          </div>
        </div>
      </div>

      {/* ═══ 2. Authoritative 5-Row Comparison Table ═══ */}
      <div className="eval-table-section">
        <div className="ets-header">
          <div className="ets-title-group">
            <span className="ets-tag mono">BENCHMARK MATRIX</span>
            <span className="ets-title">Baseline vs. Adaptive Detection Performance</span>
          </div>
          <span className="ets-row-count mono">5 evaluation conditions</span>
        </div>

        {metrics?.table_rows && (
          <EvaluationTable rows={metrics.table_rows} />
        )}
      </div>

      {/* ═══ 3. Evaluation Methodology Reference ═══ */}
      <div className="eval-methodology-card">
        <div className="emc-header">
          <div className="emc-title-group">
            <span className="emc-tag mono">METHODOLOGY</span>
            <span className="emc-title">Evaluation Condition Definitions</span>
          </div>
        </div>
        <div className="emc-grid">
          <div className="emc-item">
            <span className="emc-condition-name mono">Known attacks</span>
            <p className="emc-condition-desc">
              Attack patterns from the baseline training distribution (A01–A35). Measures model retention and detection capability against familiar fraud topologies.
            </p>
          </div>
          <div className="emc-item">
            <span className="emc-condition-name mono">Evolved attacker strategies</span>
            <p className="emc-condition-desc">
              Adversarial policy shifts explored by the Q-learning bandit during live simulation rounds. Tests defense effectiveness against active evasive adaptations.
            </p>
          </div>
          <div className="emc-item">
            <span className="emc-condition-name mono">Held-out family</span>
            <p className="emc-condition-desc">
              Attack families (A36–A50) structurally withheld from both baseline training and periodic retraining datasets. The definitive test for zero-day generalization.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
};
