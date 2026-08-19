/**
 * Aegis Loop — Defense Center (T21)
 *
 * Model-state screen. Answers: "What is the defense doing right now,
 * and how well is it working against each attack family?"
 *
 * Data sources:
 *  - Model version, precision/recall/f1, metric_delta: derived from the
 *    most recent DefenseUpdate in the event stream (same pattern T20 uses).
 *  - Detection rate by attack family: GET /api/runs/{run_id}/metrics (T15).
 *  - Decision thresholds: literal fixed T8 constants (0.4 / 0.75).
 *  - Global feature importances: NOT available from any existing endpoint.
 *    T16's top_contributing_features is per-transaction local attribution,
 *    NOT global model-level importances. Displayed honestly as unavailable.
 *
 * Refresh: driven by detecting a new model_version in the event stream
 * (not a fixed-interval timer independent of run state).
 */

import React, { useEffect, useState, useMemo, useRef } from 'react';
import { api } from '../api/client';
import type { RunEvent, RunMetricsResponse, RunStatus } from '../api/client';
import { EvaluationTable } from '../components/EvaluationTable';

export interface DefenseCenterProps {
  activeRunId: string | null;
  events: RunEvent[];
}

/** Shape of a DefenseUpdate extracted from events */
interface ModelState {
  model_version: string;
  round: number;
  precision: number;
  recall: number;
  f1: number;
  metric_delta: number;
}

/** All defense updates for the run, in chronological order */
function extractDefenseUpdates(events: RunEvent[]): ModelState[] {
  const updates: ModelState[] = [];
  const seen = new Set<string>();
  for (const e of events) {
    if (e.defense_update && e.defense_update.model_version) {
      const key = e.defense_update.model_version;
      if (!seen.has(key)) {
        seen.add(key);
        updates.push({
          model_version: e.defense_update.model_version,
          round: e.round,
          precision: e.defense_update.precision,
          recall: e.defense_update.recall,
          f1: e.defense_update.f1,
          metric_delta: e.defense_update.metric_delta,
        });
      }
    }
  }
  return updates;
}

export const DefenseCenter: React.FC<DefenseCenterProps> = ({
  activeRunId,
  events,
}) => {
  // Default to benchmark run if none selected
  const [effectiveRunId, setEffectiveRunId] = useState<string | null>(activeRunId);
  useEffect(() => {
    setEffectiveRunId(activeRunId ?? 'run_234bbd1b');
  }, [activeRunId]);

  // Run status
  const [runStatus, setRunStatus] = useState<RunStatus | null>(null);
  const [statusLoading, setStatusLoading] = useState(false);
  const [statusError, setStatusError] = useState<string | null>(null);

  // Metrics from T15
  const [metrics, setMetrics] = useState<RunMetricsResponse | null>(null);
  const [metricsLoading, setMetricsLoading] = useState(false);
  const [metricsError, setMetricsError] = useState<string | null>(null);
  // Track the last model version we fetched for, to refetch when a new DefenseUpdate arrives
  const lastFetchedVersionRef = useRef<string | null>(null);

  // Fallback initial events if prop events is empty (e.g. cold load)
  const [fetchedEvents, setFetchedEvents] = useState<RunEvent[]>([]);

  useEffect(() => {
    if (!effectiveRunId || events.length > 0) return;
    let cancelled = false;
    api.getEvents(effectiveRunId)
      .then((res) => {
        if (!cancelled && res.events) {
          setFetchedEvents(res.events);
        }
      })
      .catch(() => {});
    return () => { cancelled = true; };
  }, [effectiveRunId, events.length]);

  const activeEvents = events.length > 0 ? events : fetchedEvents;

  // Extract defense updates from the active event stream
  const defenseUpdates = useMemo(() => extractDefenseUpdates(activeEvents), [activeEvents]);
  const latestUpdate = defenseUpdates.length > 0 ? defenseUpdates[defenseUpdates.length - 1] : null;

  // Fetch run status (on effectiveRunId change and on each defense update)
  useEffect(() => {
    if (!effectiveRunId) return;
    let cancelled = false;
    setStatusLoading(true);
    setStatusError(null);
    api.getRun(effectiveRunId)
      .then((res) => { if (!cancelled) setRunStatus(res); })
      .catch((err) => { if (!cancelled) setStatusError(err.message); })
      .finally(() => { if (!cancelled) setStatusLoading(false); });
    return () => { cancelled = true; };
  }, [effectiveRunId, latestUpdate?.model_version]);

  // Fetch metrics — refetch when:
  //  1. effectiveRunId changes
  //  2. A new DefenseUpdate model_version appears in the event stream
  useEffect(() => {
    if (!effectiveRunId) return;
    const currentVersion = latestUpdate?.model_version ?? null;
    // Skip if we already fetched for this exact version (and it hasn't changed)
    if (currentVersion === lastFetchedVersionRef.current && metrics !== null) return;

    let cancelled = false;
    setMetricsLoading(true);
    setMetricsError(null);
    api.getMetrics(effectiveRunId)
      .then((res) => {
        if (!cancelled) {
          setMetrics(res);
          lastFetchedVersionRef.current = currentVersion;
        }
      })
      .catch((err) => { if (!cancelled) setMetricsError(err.message); })
      .finally(() => { if (!cancelled) setMetricsLoading(false); });
    return () => { cancelled = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [effectiveRunId, latestUpdate?.model_version]);

  // ─── No run selected ──────────────────────────────────────────────
  if (!effectiveRunId) {
    return (
      <div className="defense-surface">
        <div className="defense-empty-state">
          <div className="defense-empty-icon">—</div>
          <h3>No Run Selected</h3>
          <p>Select or launch a simulation run from the Executive Overview to inspect the defense model state.</p>
        </div>
      </div>
    );
  }

  // Determine active model version display
  const activeVersion = latestUpdate?.model_version ?? 'v0_baseline';
  const activeRound = latestUpdate?.round ?? null;
  const hasDefenseUpdate = latestUpdate !== null;

  return (
    <div className="defense-surface">
      {/* ═══ 1. Model State Header ═══ */}
      <div className="defense-model-header">
        <div className="dmh-top-row">
          <div className="dmh-identity">
            <span className="dmh-eyebrow mono">DEFENSE MODEL STATE</span>
            <div className="dmh-title-row">
              <span className="dmh-version mono">{activeVersion}</span>
              {activeRound !== null && (
                <span className="dmh-round-tag mono">Checkpoint @ Round {activeRound}</span>
              )}
              {runStatus && (
                <span className={`dmh-status-pill`}>
                  <span className={`status-indicator ${runStatus.status}`} />
                  <span className="mono">{runStatus.status}</span>
                </span>
              )}
            </div>
          </div>
          <div className="dmh-run-info mono">
            <span className="dmh-run-label">RUN</span>
            <span className="dmh-run-id">{effectiveRunId}</span>
            {runStatus && (
              <span className="dmh-progress">
                {runStatus.current_round} / {runStatus.total_rounds}
              </span>
            )}
          </div>
        </div>

        {/* Model Performance Strip — only if we have a DefenseUpdate */}
        {hasDefenseUpdate && latestUpdate && (
          <div className="dmh-perf-strip">
            <div className="perf-cell">
              <span className="perf-k mono">PRECISION</span>
              <span className="perf-v mono">{latestUpdate.precision.toFixed(4)}</span>
            </div>
            <div className="perf-cell">
              <span className="perf-k mono">RECALL</span>
              <span className="perf-v mono">{latestUpdate.recall.toFixed(4)}</span>
            </div>
            <div className="perf-cell">
              <span className="perf-k mono">F1</span>
              <span className="perf-v mono">{latestUpdate.f1.toFixed(4)}</span>
            </div>
            <div className="perf-cell">
              <span className="perf-k mono">ΔF1</span>
              <span className={`perf-v mono ${latestUpdate.metric_delta >= 0 ? 'text-adapt' : 'text-threat'}`}>
                {latestUpdate.metric_delta >= 0 ? '+' : ''}{latestUpdate.metric_delta.toFixed(4)}
              </span>
            </div>
          </div>
        )}

        {/* Decision Threshold Constants */}
        <div className="dmh-threshold-strip">
          <span className="threshold-label mono">DECISION THRESHOLDS (FIXED)</span>
          <div className="threshold-zones">
            <div className="threshold-zone zone-allow">
              <span className="zone-range mono">&lt; 0.40</span>
              <span className="zone-name">Allow</span>
            </div>
            <div className="threshold-divider" />
            <div className="threshold-zone zone-review">
              <span className="zone-range mono">0.40 – 0.75</span>
              <span className="zone-name">Review</span>
            </div>
            <div className="threshold-divider" />
            <div className="threshold-zone zone-block">
              <span className="zone-range mono">≥ 0.75</span>
              <span className="zone-name">Block</span>
            </div>
          </div>
          <span className="threshold-note">
            Static policy constants from T8 — not tunable per model version
          </span>
        </div>
      </div>

      {/* ═══ 2. Feature Importances — Honest Unavailable State ═══ */}
      <div className="defense-feature-section">
        <div className="dfs-header">
          <div className="dfs-title-group">
            <span className="dfs-tag mono">GBT MODEL</span>
            <span className="dfs-title">Global Feature Importances</span>
          </div>
          <span className="dfs-version mono">{activeVersion}</span>
        </div>
        <div className="dfs-body">
          <div className="dfs-unavailable-state">
            <div className="dfs-unavailable-icon mono">⊘</div>
            <div className="dfs-unavailable-text">
              <h4>Global feature importances not yet exposed by any API endpoint</h4>
              <p>
                The GBT model's <code className="mono">feature_importances_</code> attribute contains
                real global importances for the 6 pipeline features, but no existing endpoint
                (T15 metrics or T16 case detail) currently serves this data.
              </p>
              <p>
                T16's <code className="mono">top_contributing_features</code> provides per-transaction
                local attribution (decision-path traversal), which is not equivalent to global model-level
                importances and must not be presented as such.
              </p>
              <div className="dfs-feature-list mono">
                <span>amount_vs_median_ratio</span>
                <span>time_delta_vs_median_cadence</span>
                <span>mcc_match_top5</span>
                <span>device_seen_before</span>
                <span>rolling_24h_count</span>
                <span>rolling_24h_amount</span>
              </div>
              <p className="dfs-action-note">
                A future backend task can expose <code className="mono">model.feature_importances_</code> via
                a dedicated endpoint or by extending GET /api/runs/&#123;id&#125;/metrics.
                The bar chart will render automatically once this data source exists.
              </p>
            </div>
          </div>
        </div>
      </div>

      {/* ═══ 3. Detection Rate by Attack Family ═══ */}
      <div className="defense-detection-section">
        <div className="dds-header">
          <div className="dds-title-group">
            <span className="dds-tag mono">T12 HARNESS</span>
            <span className="dds-title">Detection Rate by Attack Family</span>
          </div>
          {metricsLoading && <span className="dds-loading mono">Loading metrics…</span>}
        </div>

        {metricsError && (
          <div className="defense-alert error">
            Metrics unavailable: {metricsError}
          </div>
        )}

        {!metricsError && metrics && !metrics.evaluated && (
          <div className="dds-not-evaluated">
            <div className="dds-not-icon mono">⏳</div>
            <div className="dds-not-text">
              <h4>Evaluation not yet complete</h4>
              <p>
                Run <span className="mono">{effectiveRunId}</span> is currently{' '}
                <span className="mono">{metrics.status}</span>.
                Detection rate comparison requires a completed run with harness evaluation.
              </p>
              {metrics.detail && <p className="mono dds-detail-text">{metrics.detail}</p>}
            </div>
          </div>
        )}

        {!metricsError && metrics && metrics.evaluated && metrics.table_rows && (
          <div className="dds-table-container">
            <EvaluationTable rows={metrics.table_rows} />

            {/* Adaptation Gain Summary */}
            {metrics.held_out && (
              <div className="dds-gain-footer">
                <div className="dds-gain-row">
                  <span className="dds-gain-label">Baseline F1 (held-out)</span>
                  <span className="dds-gain-value mono">{metrics.held_out.baseline_f1.toFixed(4)}</span>
                </div>
                <div className="dds-gain-row">
                  <span className="dds-gain-label">Adaptive F1 (held-out)</span>
                  <span className="dds-gain-value mono">{metrics.held_out.adaptive_f1.toFixed(4)}</span>
                </div>
                <div className="dds-gain-row net-gain">
                  <span className="dds-gain-label">Adaptation Gain (ΔF1)</span>
                  <span className="dds-gain-value mono text-adapt">
                    {metrics.held_out.adaptation_gain >= 0 ? '+' : ''}
                    {metrics.held_out.adaptation_gain.toFixed(4)}
                  </span>
                </div>
              </div>
            )}

            {/* Formula */}
            {metrics.formula && (
              <div className="dds-formula-strip mono">
                <span className="dds-formula-k">FORMULA</span>
                <span className="dds-formula-v">{metrics.formula}</span>
              </div>
            )}
          </div>
        )}

        {/* Metrics not yet loaded and no error */}
        {!metricsError && !metrics && !metricsLoading && (
          <div className="dds-not-evaluated">
            <div className="dds-not-icon mono">—</div>
            <div className="dds-not-text">
              <h4>Select a run to view detection metrics</h4>
            </div>
          </div>
        )}
      </div>

      {/* ═══ 4. Model Evolution Timeline ═══ */}
      <div className="defense-evolution-section">
        <div className="des-header">
          <div className="des-title-group">
            <span className="des-tag mono">RETRAIN HISTORY</span>
            <span className="des-title">Model Checkpoint Evolution</span>
          </div>
          <span className="des-count mono">{defenseUpdates.length} checkpoint{defenseUpdates.length !== 1 ? 's' : ''}</span>
        </div>

        {defenseUpdates.length === 0 ? (
          <div className="des-empty">
            <span>No defense updates observed for this run yet.</span>
            <span className="mono" style={{ fontSize: '0.65rem', color: 'var(--text-dim)' }}>
              Retraining triggers every 5 rounds.
            </span>
          </div>
        ) : (
          <div className="des-timeline">
            {defenseUpdates.map((update, idx) => (
              <div
                key={update.model_version}
                className={`des-entry ${idx === defenseUpdates.length - 1 ? 'active' : ''}`}
              >
                <div className="des-entry-left">
                  <span className="des-version-badge mono">{update.model_version}</span>
                  <span className="des-round mono">Round {update.round}</span>
                </div>
                <div className="des-entry-right">
                  <span className="des-f1 mono">F1 {update.f1.toFixed(4)}</span>
                  <span className={`des-delta mono ${update.metric_delta >= 0 ? 'text-adapt' : 'text-threat'}`}>
                    {update.metric_delta >= 0 ? '+' : ''}{update.metric_delta.toFixed(4)}
                  </span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Status loading and error indicators */}
      {statusLoading && (
        <div className="defense-status-loading mono">Loading run status…</div>
      )}
      {statusError && (
        <div className="defense-alert error">
          Run status unavailable: {statusError}
        </div>
      )}
    </div>
  );
};
