/**
 * Aegis Loop — Experiment Mode Screen (T25)
 *
 * Dedicated ad-hoc simulation and parameter experimentation workspace.
 * Allows users to customize simulation rounds, random seed, and attack family.
 *
 * Distinct from T24 Demo Mode:
 * - Displays prominent persistent label: "NOT THE JUDGED WALKTHROUGH"
 * - Dispatches POST /api/runs with mode: "experiment"
 * - Uses production simulation path without demo-specific seeds or scripts.
 */

import React, { useState, useEffect } from 'react';
import { api } from '../api/client';
import type { CreateRunPayload, RunEvent, RunStatus, RunMetricsResponse } from '../api/client';

interface ExperimentModeProps {
  activeRunId: string | null;
  onSelectRun: (runId: string) => void;
  events: RunEvent[];
  isPolling: boolean;
  clearEvents: () => void;
  adaptationStatus?: string;
  connectionWarning?: string | null;
}

export const ExperimentMode: React.FC<ExperimentModeProps> = ({
  activeRunId,
  onSelectRun,
  events,
  isPolling,
  clearEvents,
  adaptationStatus = 'active',
  connectionWarning = null,
}) => {
  // Configuration state
  const [numRounds, setNumRounds] = useState<number>(30);
  const [seed, setSeed] = useState<number>(42);
  const [attackFamily, setAttackFamily] = useState<'baseline' | 'held_out'>('baseline');
  const [isLaunching, setIsLaunching] = useState<boolean>(false);
  const [launchError, setLaunchError] = useState<string | null>(null);

  // Run status and metrics
  const [runStatus, setRunStatus] = useState<RunStatus | null>(null);
  const [metrics, setMetrics] = useState<RunMetricsResponse | null>(null);

  // Fetch run status
  useEffect(() => {
    if (!activeRunId) {
      setRunStatus(null);
      setMetrics(null);
      return;
    }

    let isMounted = true;
    const fetchStatus = async () => {
      try {
        const data = await api.getRun(activeRunId);
        if (isMounted) setRunStatus(data);
      } catch {
        // Handled silently
      }
    };

    fetchStatus();
    const interval = setInterval(fetchStatus, 2000);
    return () => {
      isMounted = false;
      clearInterval(interval);
    };
  }, [activeRunId]);

  // Fetch metrics when completed or events exist
  useEffect(() => {
    if (!activeRunId) return;

    let isMounted = true;
    const fetchMetrics = async () => {
      try {
        const data = await api.getMetrics(activeRunId);
        if (isMounted) {
          setMetrics(data);
        }
      } catch {
        // Handled silently
      }
    };

    fetchMetrics();
  }, [activeRunId, runStatus?.status, events.length]);

  const handleLaunch = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsLaunching(true);
    setLaunchError(null);
    clearEvents();

    try {
      const payload: CreateRunPayload = {
        mode: 'experiment',
        attack_family: attackFamily,
        num_rounds: Number(numRounds) || 30,
        seed: Number(seed) || 0,
      };

      const result = await api.createRun(payload);
      onSelectRun(result.run_id);
      setIsLaunching(false);
    } catch (err: any) {
      setLaunchError(err.message || 'Failed to start experiment run');
      setIsLaunching(false);
    }
  };

  const currentRound = runStatus?.current_round ?? events.length;
  const totalRounds = runStatus?.total_rounds ?? numRounds;
  const progressPercent = totalRounds > 0 ? Math.min(100, (currentRound / totalRounds) * 100) : 0;

  return (
    <div className="experiment-mode-screen">
      {/* ═══ Persistent "NOT THE JUDGED WALKTHROUGH" Banner ═══ */}
      <div className="experiment-disclaimer-banner" role="alert" aria-label="Experiment Mode Notice">
        <div className="disclaimer-badge mono">NOT THE JUDGED WALKTHROUGH</div>
        <div className="disclaimer-text">
          Live experimentation environment with user-configured parameters (seed, rounds, attack family).
          For the official judged walkthrough narrative, refer to Demo Mode.
        </div>
      </div>

      {connectionWarning && (
        <div className="light-alert warning mono">
          ⚠ {connectionWarning}
        </div>
      )}

      <div className="experiment-grid">
        {/* ─── Left Column: Parameter Configuration ─── */}
        <section className="experiment-panel config-panel">
          <div className="panel-header-simple">
            <h3 className="mono">EXPERIMENT CONFIGURATION</h3>
            <span className="panel-sub mono">POST /api/runs</span>
          </div>

          <form onSubmit={handleLaunch} className="config-form">
            <div className="form-group">
              <label className="form-label mono">
                SIMULATION ROUNDS (N)
                <span className="label-sub">Number of attack-defense cycles</span>
              </label>
              <div className="preset-row">
                {[10, 20, 30, 50].map((n) => (
                  <button
                    key={n}
                    type="button"
                    className={`btn-preset mono ${numRounds === n ? 'active' : ''}`}
                    onClick={() => setNumRounds(n)}
                    disabled={isLaunching}
                  >
                    {n}R
                  </button>
                ))}
              </div>
              <input
                type="number"
                min="1"
                max="100"
                value={numRounds}
                onChange={(e) => setNumRounds(Math.max(1, parseInt(e.target.value) || 1))}
                disabled={isLaunching}
                className="input-field mono"
              />
            </div>

            <div className="form-group">
              <label className="form-label mono">
                RANDOM SEED
                <span className="label-sub">Controls transaction randomness & Red Team exploration</span>
              </label>
              <div className="preset-row">
                {[1, 2, 42, 100].map((s) => (
                  <button
                    key={s}
                    type="button"
                    className={`btn-preset mono ${seed === s ? 'active' : ''}`}
                    onClick={() => setSeed(s)}
                    disabled={isLaunching}
                  >
                    Seed {s}
                  </button>
                ))}
              </div>
              <input
                type="number"
                value={seed}
                onChange={(e) => setSeed(parseInt(e.target.value) || 0)}
                disabled={isLaunching}
                className="input-field mono"
              />
            </div>

            <div className="form-group">
              <label className="form-label mono">
                ATTACK FAMILY / ACTION SPACE
                <span className="label-sub">Adversarial vector distribution</span>
              </label>
              <select
                value={attackFamily}
                onChange={(e) => setAttackFamily(e.target.value as 'baseline' | 'held_out')}
                disabled={isLaunching}
                className="select-field mono"
              >
                <option value="baseline">Trainable Actions (Bandit Exploration, A00-A99)</option>
                <option value="held_out">Held-Out Family (Generalization Stress Test)</option>
              </select>
            </div>

            {launchError && (
              <div className="light-alert error mono">
                [ERROR] {launchError}
              </div>
            )}

            <button
              type="submit"
              className="btn-launch-experiment mono"
              disabled={isLaunching}
            >
              {isLaunching ? 'INITIALIZING EXPERIMENT...' : 'LAUNCH EXPERIMENT SIMULATION'}
            </button>
          </form>

          {/* Active Telemetry Info */}
          <div className="active-run-meta mono">
            <div className="meta-row">
              <span className="meta-label">RUN ID:</span>
              <span className="meta-value">{activeRunId || 'None'}</span>
            </div>
            <div className="meta-row">
              <span className="meta-label">MODE:</span>
              <span className="meta-value">experiment</span>
            </div>
            <div className="meta-row">
              <span className="meta-label">ACTIVE SEED:</span>
              <span className="meta-value">{runStatus?.seed ?? seed}</span>
            </div>
            <div className="meta-row">
              <span className="meta-label">ADAPTATION:</span>
              <span className="meta-value">{adaptationStatus.toUpperCase()}</span>
            </div>
            <div className="meta-row">
              <span className="meta-label">STATUS:</span>
              <span className={`meta-value ${runStatus?.status || 'idle'}`}>
                {runStatus?.status?.toUpperCase() || (isPolling ? 'STREAMING' : 'IDLE')}
              </span>
            </div>
          </div>
        </section>

        {/* ─── Right Column: Live Telemetry & Event Stream ─── */}
        <section className="experiment-panel monitor-panel">
          <div className="panel-header-simple">
            <div className="header-left">
              <h3 className="mono">EXPERIMENT TELEMETRY & LOGS</h3>
              {isPolling && <span className="nav-live-dot" title="Live stream active" />}
            </div>
            <div className="header-right mono">
              CYCLE: <strong>R{currentRound}/{totalRounds}</strong> ({progressPercent.toFixed(0)}%)
            </div>
          </div>

          {/* Progress Bar */}
          <div className="progress-container">
            <div className="progress-bar-fill" style={{ width: `${progressPercent}%` }} />
          </div>

          {/* Metrics summary strip if evaluated */}
          {metrics?.evaluated && (
            <div className="experiment-metrics-strip mono">
              <div className="metric-box">
                <span className="lbl">ADAPTATION GAIN</span>
                <span className="val">
                  {metrics.adaptation_gain !== undefined
                    ? `${metrics.adaptation_gain >= 0 ? '+' : ''}${metrics.adaptation_gain.toFixed(4)}`
                    : 'N/A'}
                </span>
              </div>
              <div className="metric-box">
                <span className="lbl">BASELINE F1</span>
                <span className="val">
                  {metrics.held_out?.baseline_f1?.toFixed(4) ?? 'N/A'}
                </span>
              </div>
              <div className="metric-box">
                <span className="lbl">ADAPTIVE F1</span>
                <span className="val">
                  {metrics.held_out?.adaptive_f1?.toFixed(4) ?? 'N/A'}
                </span>
              </div>
            </div>
          )}

          {/* Live Events Table */}
          <div className="events-table-wrapper">
            <table className="experiment-events-table mono">
              <thead>
                <tr>
                  <th>R</th>
                  <th>ACTION</th>
                  <th>DECISION</th>
                  <th>SCORE</th>
                  <th>REWARD</th>
                  <th>Q-VAL</th>
                  <th>EPS</th>
                  <th>UPDATE</th>
                </tr>
              </thead>
              <tbody>
                {events.length === 0 ? (
                  <tr>
                    <td colSpan={8} className="empty-row">
                      {activeRunId ? 'Waiting for experiment events...' : 'Launch an experiment to observe live events.'}
                    </td>
                  </tr>
                ) : (
                  events.map((ev) => (
                    <tr key={ev.attempt_id || `${ev.round}-${ev.action_id}`}>
                      <td>R{ev.round}</td>
                      <td>A{ev.action_id}</td>
                      <td>
                        <span className={`badge-decision ${ev.decision}`}>
                          {ev.decision.toUpperCase()}
                        </span>
                      </td>
                      <td>{ev.final_score.toFixed(4)}</td>
                      <td>{ev.reward.toFixed(1)}</td>
                      <td>{ev.updated_q_value.toFixed(4)}</td>
                      <td>{ev.epsilon.toFixed(2)}</td>
                      <td>
                        {ev.defense_update ? (
                          <span className="update-tag">
                            RETRAIN: {ev.defense_update.model_version} (F1 {ev.defense_update.f1.toFixed(3)})
                          </span>
                        ) : (
                          '—'
                        )}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </section>
      </div>
    </div>
  );
};
