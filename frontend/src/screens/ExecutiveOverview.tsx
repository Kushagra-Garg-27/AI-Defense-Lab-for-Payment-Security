/**
 * Aegis Loop — Executive Overview (Light Enterprise Intelligence Workspace)
 *
 * Professional payment-security intelligence surface:
 * 1. Operational Command Strip (Inline parameters, execution controls, run status).
 * 2. Closed-Loop Narrative Matrix (ATTACK -> EVADE -> LEARN -> ADAPT -> DETECT).
 * 3. Adversarial Trajectory Console (Round-by-round chart with retrain milestones).
 * 4. Recent Execution Ledger (Tabular cycle logs).
 * 5. Headline Adaptation Gain Panel (Sourced DIRECTLY from GET /api/runs/{id}/metrics).
 * 6. Model Evolution Ledger (Checkpoint version history).
 * 7. Red Team Exploitation Telemetry.
 */

import React, { useEffect, useState, useMemo } from 'react';
import { api } from '../api/client';
import type { RunEvent, RunMetricsResponse, RunStatus, CreateRunPayload } from '../api/client';
import { AdversarialChart } from '../components/AdversarialChart';
import { LoopPipeline } from '../components/LoopPipeline';
import type { LoopStage } from '../components/LoopPipeline';
import { WakingUpState } from '../components/WakingUpState';

export interface ExecutiveOverviewProps {
  activeRunId: string | null;
  onSelectRun: (runId: string) => void;
  events: RunEvent[];
  isPolling: boolean;
  adaptationStatus: string;
  connectionWarning: string | null;
  clearEvents: () => void;
}

export const ExecutiveOverview: React.FC<ExecutiveOverviewProps> = ({
  activeRunId,
  onSelectRun,
  events,
  isPolling,
  adaptationStatus,
  connectionWarning,
  clearEvents,
}) => {
  // Default to benchmark run_234bbd1b on mount if none selected
  useEffect(() => {
    if (!activeRunId) {
      onSelectRun('run_234bbd1b');
    }
  }, [activeRunId, onSelectRun]);

  // Run status from GET /api/runs/{id}
  const [runStatus, setRunStatus] = useState<RunStatus | null>(null);
  const [isLoadingStatus, setIsLoadingStatus] = useState<boolean>(false);
  const [statusError, setStatusError] = useState<string | null>(null);

  // Metrics from GET /api/runs/{id}/metrics
  const [metrics, setMetrics] = useState<RunMetricsResponse | null>(null);
  const [isLoadingMetrics, setIsLoadingMetrics] = useState<boolean>(false);
  const [metricsError, setMetricsError] = useState<string | null>(null);

  // Simulation launch form state
  const [isLaunching, setIsLaunching] = useState<boolean>(false);
  const [launchError, setLaunchError] = useState<string | null>(null);
  const [selectedMode, setSelectedMode] = useState<'demo' | 'experiment'>('experiment');
  const [selectedFamily, setSelectedFamily] = useState<'baseline' | 'held_out'>('baseline');
  const [customRounds, setCustomRounds] = useState<number>(30);
  const [customSeed, setCustomSeed] = useState<number>(42);
  const [manualRunInput, setManualRunInput] = useState<string>('');

  // ─── Fetch Run Status ───────────────────────────────────────────────────
  useEffect(() => {
    if (!activeRunId) {
      setRunStatus(null);
      setMetrics(null);
      return;
    }

    let isMounted = true;
    setIsLoadingStatus(true);
    setStatusError(null);

    const fetchStatus = async () => {
      try {
        const data = await api.getRun(activeRunId);
        if (!isMounted) return;
        setRunStatus(data);
        setIsLoadingStatus(false);
      } catch (err: any) {
        if (!isMounted) return;
        setStatusError(err.message || 'Failed to fetch run status');
        setIsLoadingStatus(false);
      }
    };

    fetchStatus();

    const timer = setInterval(() => {
      if (runStatus?.status === 'running' || runStatus?.status === 'queued') {
        fetchStatus();
      }
    }, 2000);

    return () => {
      isMounted = false;
      clearInterval(timer);
    };
  }, [activeRunId, runStatus?.status]);

  // ─── Fetch Metrics directly from T12 harness endpoint ────────────────────
  useEffect(() => {
    if (!activeRunId) {
      setMetrics(null);
      return;
    }

    let isMounted = true;
    setIsLoadingMetrics(true);
    setMetricsError(null);

    const fetchMetrics = async () => {
      try {
        const data = await api.getMetrics(activeRunId);
        if (!isMounted) return;
        setMetrics(data);
        setIsLoadingMetrics(false);
      } catch (err: any) {
        if (!isMounted) return;
        setMetricsError(err.message || 'Metrics unavailable');
        setIsLoadingMetrics(false);
      }
    };

    fetchMetrics();

    if (runStatus?.status === 'completed' || events.length > 0) {
      fetchMetrics();
    }
  }, [activeRunId, runStatus?.status, events.length]);

  // ─── Launch a new simulation run (POST /api/runs) ─────────────────────────
  const handleLaunchRun = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsLaunching(true);
    setLaunchError(null);
    clearEvents();

    try {
      const payload: CreateRunPayload = {
        mode: selectedMode,
        attack_family: selectedFamily,
        num_rounds: selectedMode === 'demo' ? 10 : customRounds,
        seed: customSeed,
      };

      const result = await api.createRun(payload);
      onSelectRun(result.run_id);
      setIsLaunching(false);
    } catch (err: any) {
      setLaunchError(err.message || 'Failed to initialize simulation run');
      setIsLaunching(false);
    }
  };

  // ─── Derive active loop stage based on latest event ──────────────────────
  const latestEvent = events.length > 0 ? events[events.length - 1] : null;
  const currentStage: LoopStage = useMemo(() => {
    if (!activeRunId || events.length === 0) return 'ATTACK';
    if (runStatus?.status === 'completed') return 'DETECT';
    if (latestEvent?.defense_update) return 'ADAPT';
    if (latestEvent?.decision === 'block') return 'DETECT';
    if (latestEvent?.reward && latestEvent.reward > 0) return 'LEARN';
    return 'EVADE';
  }, [activeRunId, events.length, runStatus?.status, latestEvent]);

  // ─── Telemetry summary calculations from real events ─────────────────────
  const totalEvents = events.length;
  const totalRounds = runStatus?.total_rounds || (selectedMode === 'demo' ? 10 : 30);
  const currentRound = runStatus?.current_round || (latestEvent ? latestEvent.round : 0);

  const blockedCount = useMemo(() => {
    return events.filter((e) => e.decision === 'block').length;
  }, [events]);

  const evadedCount = useMemo(() => {
    return events.filter((e) => e.decision !== 'block').length;
  }, [events]);

  const latestModelVersion = useMemo(() => {
    for (let i = events.length - 1; i >= 0; i--) {
      if (events[i].defense_update?.model_version) {
        return events[i].defense_update!.model_version;
      }
    }
    return 'v_base';
  }, [events]);

  // Checkpoints history from events & metrics
  const checkpointHistory = useMemo(() => {
    const list: Array<{ round: number; version: string; f1: number; delta: number }> = [];
    if (metrics?.baseline?.known_attacks?.f1 !== undefined) {
      list.push({
        round: 0,
        version: 'v_base (Initial)',
        f1: metrics.baseline.known_attacks.f1,
        delta: 0.0,
      });
    }
    events.forEach((e) => {
      if (e.defense_update) {
        list.push({
          round: e.round,
          version: e.defense_update.model_version,
          f1: e.defense_update.f1,
          delta: e.defense_update.metric_delta,
        });
      }
    });
    return list;
  }, [events, metrics]);

  const progressPercent = totalRounds > 0 ? Math.min(100, (currentRound / totalRounds) * 100) : 0;

  return (
    <div className="executive-surface">
      {/* ═══ Top Command & Parameter Surface ═══ */}
      <header className="workspace-command-panel">
        <div className="panel-identity-row">
          <div className="identity-title-unit">
            <span className="unit-label mono">SECURITY INTELLIGENCE CONSOLE</span>
            <span className="unit-status-badge mono">
              <span className={`status-indicator ${runStatus?.status || 'idle'}`} />
              {isLoadingStatus && !runStatus
                ? 'SYNCHRONIZING...'
                : runStatus?.status === 'completed'
                ? 'EXECUTED // FROZEN'
                : runStatus?.status === 'running'
                ? 'SIMULATING // LIVE'
                : runStatus?.status === 'queued'
                ? 'QUEUED'
                : 'SYNCHRONIZED'}
            </span>
          </div>

          <div className="identity-telemetry-strip mono">
            <span className="strip-item">RUN: <strong className="text-dark">{activeRunId || 'NONE'}</strong></span>
            <span className="strip-sep">/</span>
            <span className="strip-item">CYCLE: <strong className="text-dark">R{currentRound}/{totalRounds}</strong> ({progressPercent.toFixed(0)}%)</span>
            <span className="strip-sep">/</span>
            <span className="strip-item">MODEL: <strong className="text-defense">{latestModelVersion}</strong></span>
            <span className="strip-sep">/</span>
            <span className="strip-item">ADAPTATION: <strong className={adaptationStatus === 'active' ? 'text-adapt' : 'text-review'}>{adaptationStatus.toUpperCase()}</strong></span>
          </div>
        </div>

        {/* Compact Parameter Controls */}
        <form className="panel-controls-row" onSubmit={handleLaunchRun}>
          <div className="control-cell">
            <label className="mono">MODE</label>
            <select
              value={selectedMode}
              onChange={(e) => {
                const val = e.target.value as 'demo' | 'experiment';
                setSelectedMode(val);
                if (val === 'demo') setCustomRounds(10);
                else setCustomRounds(30);
              }}
              disabled={isLaunching || isPolling}
              className="mono"
            >
              <option value="experiment">Experiment (30R)</option>
              <option value="demo">Demo (10R)</option>
            </select>
          </div>

          <div className="control-cell">
            <label className="mono">ZONE</label>
            <select
              value={selectedFamily}
              onChange={(e) => setSelectedFamily(e.target.value as 'baseline' | 'held_out')}
              disabled={isLaunching || isPolling}
              className="mono"
            >
              <option value="baseline">Trainable Attack Space (85 actions)</option>
              <option value="held_out">Held-Out Attack Family (15 actions)</option>
            </select>
          </div>

          <div className="control-cell seed-cell">
            <label className="mono">SEED</label>
            <input
              type="number"
              value={customSeed}
              onChange={(e) => setCustomSeed(parseInt(e.target.value) || 42)}
              disabled={isLaunching || isPolling}
              className="mono"
            />
          </div>

          <button
            type="submit"
            className="btn-action-primary mono"
            disabled={isLaunching || isPolling}
          >
            {isLaunching ? 'INITIALIZING...' : 'EXECUTE SIMULATION'}
          </button>

          <button
            type="button"
            className={`btn-action-secondary mono ${activeRunId === 'run_234bbd1b' ? 'active' : ''}`}
            onClick={() => {
              clearEvents();
              onSelectRun('run_234bbd1b');
            }}
          >
            BENCHMARK (N=30)
          </button>

          <div className="manual-load-unit">
            <input
              type="text"
              placeholder="Run ID..."
              value={manualRunInput}
              onChange={(e) => setManualRunInput(e.target.value)}
              className="mono"
            />
            <button
              type="button"
              className="btn-load-inline mono"
              onClick={() => {
                if (manualRunInput.trim()) {
                  clearEvents();
                  onSelectRun(manualRunInput.trim());
                }
              }}
            >
              LOAD
            </button>
          </div>
        </form>
      </header>

      {/* Progress Hairline */}
      <div className="workspace-progress-track">
        <div className="workspace-progress-bar" style={{ width: `${progressPercent}%` }} />
      </div>

      {/* Alerts */}
      {launchError && (
        <div className="light-alert error mono">
          [ERROR // RUN_INIT] {launchError}
        </div>
      )}
      {statusError && (
        <div className="light-alert error mono">
          [ERROR // STATUS_POLL] {statusError}
        </div>
      )}
      {metricsError && (
        <div className="light-alert notice mono">
          [NOTICE // METRICS] {metricsError}
        </div>
      )}
      {connectionWarning && (
        <div style={{ margin: '8px 0' }}>
          <WakingUpState message={connectionWarning} />
        </div>
      )}

      {/* ═══ Closed-Loop Narrative Process Diagram ═══ */}
      <LoopPipeline
        currentStage={currentStage}
        latestEvent={latestEvent}
        totalRounds={totalRounds}
        currentRound={currentRound}
        modelVersion={latestModelVersion}
        isRunActive={runStatus?.status === 'running' || isPolling}
      />

      {/* ═══ Main 2-Column Analytical Workbench Surface ═══ */}
      <main className="workspace-grid-surface">
        {/* ─── Left Column (60%): Adversarial Dynamics & Execution Ledger ─── */}
        <div className="surface-col-left">
          {/* 1. Adversarial Trajectory Console */}
          <AdversarialChart
            events={events}
            totalRounds={totalRounds}
            isRunActive={runStatus?.status === 'running' || isPolling}
            status={runStatus?.status || 'running'}
          />

          {/* 2. Recent Telemetry Execution Ledger */}
          <div className="execution-ledger-card">
            <div className="card-header-bar">
              <div className="card-title-group">
                <span className="card-type-tag mono">TELEMETRY LOG</span>
                <span className="card-main-title">Adversarial Transaction Execution Ledger</span>
              </div>
              <span className="ledger-total-count mono">{totalEvents} Cycles Recorded</span>
            </div>

            <div className="ledger-table-box">
              <table className="light-ledger-table mono">
                <thead>
                  <tr>
                    <th>CYCLE</th>
                    <th>ACTION</th>
                    <th>GBT RISK</th>
                    <th>AE ANOMALY</th>
                    <th>COMBINED RISK</th>
                    <th>DECISION</th>
                    <th>REWARD</th>
                    <th>RETRAIN</th>
                  </tr>
                </thead>
                <tbody>
                  {events.slice(-6).reverse().map((ev) => (
                    <tr key={ev.attempt_id}>
                      <td className="cell-cycle">R{ev.round}</td>
                      <td>A#{ev.action_id}</td>
                      <td>{ev.gbt_score.toFixed(4)}</td>
                      <td>{ev.anomaly_score.toFixed(4)}</td>
                      <td className="cell-score">{ev.final_score.toFixed(4)}</td>
                      <td>
                        <span className={`decision-badge ${ev.decision}`}>
                          {ev.decision.toUpperCase()}
                        </span>
                      </td>
                      <td className={ev.reward === 1.0 ? 'text-threat' : 'text-muted'}>
                        {ev.reward === 1.0 ? '+1.0' : '0.0'}
                      </td>
                      <td>
                        {ev.defense_update ? (
                          <span className="checkpoint-badge">{ev.defense_update.model_version}</span>
                        ) : (
                          '—'
                        )}
                      </td>
                    </tr>
                  ))}
                  {events.length === 0 && (
                    <tr>
                      <td colSpan={8} className="empty-row-text">
                        No execution events recorded for this session.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>

        {/* ─── Right Column (40%): Primary Outcome & Checkpoint Ledger ─── */}
        <div className="surface-col-right">
          {/* 1. Headline Adaptation Gain Panel */}
          <div className="adaptation-gain-card">
            <div className="card-header-bar">
              <div className="card-title-group">
                <span className="card-type-tag mono text-adapt">PRIMARY OUTCOME</span>
                <span className="card-main-title">Zero-Shot Generalization Gain (ΔF₁)</span>
              </div>
              <span className="harness-tag mono">T12 VERIFIED</span>
            </div>

            <div className="gain-card-body">
              {metrics?.evaluated && metrics.adaptation_gain !== undefined ? (
                <div className="gain-lead-row">
                  <div className="gain-numeric-readout mono">
                    <span className="lead-sign">{metrics.adaptation_gain > 0 ? '+' : ''}</span>
                    <span className="lead-value">{(metrics.adaptation_gain * 100).toFixed(2)}%</span>
                  </div>
                  <div className="gain-context-stat mono">
                    <span className="context-delta">Δ = {metrics.adaptation_gain > 0 ? '+' : ''}{metrics.adaptation_gain.toFixed(4)}</span>
                    <span className="context-label">Held-Out Zero-Shot Shift</span>
                  </div>
                </div>
              ) : (
                <div className="gain-pending-state mono">
                  <span className="pending-beacon">⟳</span>
                  <span>{runStatus?.status === 'completed' && isLoadingMetrics ? 'COMPUTING HARNESS EVALUATION...' : `EVALUATION PENDING RUN COMPLETION (R${currentRound}/${totalRounds})`}</span>
                </div>
              )}

              <div className="gain-formula-strip mono">
                <span className="formula-k">MATHEMATICAL FORMULA:</span>
                <code className="formula-v">
                  {metrics?.formula || 'F1(Adaptive, Held-Out) - F1(Baseline, Held-Out)'}
                </code>
              </div>

              {/* Exact 3-Point Evaluation Breakdown */}
              <div className="gain-breakdown-surface mono">
                <div className="breakdown-line">
                  <span className="breakdown-k">BASELINE (STATIC HELD-OUT):</span>
                  <span className="breakdown-v">
                    {metrics?.held_out?.baseline_f1 !== undefined
                      ? (metrics.held_out.baseline_f1 * 100).toFixed(2) + '%'
                      : metrics?.f1_baseline_held_out !== undefined
                      ? (metrics.f1_baseline_held_out * 100).toFixed(2) + '%'
                      : '—'}
                  </span>
                </div>
                <div className="breakdown-line">
                  <span className="breakdown-k">ADAPTIVE (EVOLVED HELD-OUT):</span>
                  <span className="breakdown-v text-defense">
                    {metrics?.held_out?.adaptive_f1 !== undefined
                      ? (metrics.held_out.adaptive_f1 * 100).toFixed(2) + '%'
                      : metrics?.f1_adaptive_held_out !== undefined
                      ? (metrics.f1_adaptive_held_out * 100).toFixed(2) + '%'
                      : '—'}
                  </span>
                </div>
                <div className="breakdown-line net-gain-line">
                  <span className="breakdown-k">NET GENERALIZATION GAIN (ΔF₁):</span>
                  <span className="breakdown-v text-adapt">
                    {metrics?.adaptation_gain !== undefined
                      ? `${metrics.adaptation_gain > 0 ? '+' : ''}${(metrics.adaptation_gain * 100).toFixed(2)}%`
                      : '—'}
                  </span>
                </div>
              </div>
            </div>
          </div>

          {/* 2. Model Evolution Checkpoint Ledger */}
          <div className="checkpoint-evolution-card">
            <div className="card-header-bar">
              <div className="card-title-group">
                <span className="card-type-tag mono">MODEL EVOLUTION</span>
                <span className="card-main-title">Automated Retraining Ledger</span>
              </div>
              <span className="checkpoint-total-count mono">{checkpointHistory.length} Checkpoints</span>
            </div>

            <div className="checkpoint-entries-list mono">
              {checkpointHistory.map((cp) => (
                <div key={cp.version} className="checkpoint-row">
                  <div className="row-left">
                    <span className="version-id text-adapt">{cp.version}</span>
                    <span className="version-cycle">{cp.round === 0 ? 'Baseline' : `Cycle R${cp.round}`}</span>
                  </div>
                  <div className="row-right">
                    <span className="version-f1">F1: {cp.f1.toFixed(4)}</span>
                    {cp.delta !== 0 && (
                      <span className={`version-delta ${cp.delta >= 0 ? 'text-adapt' : 'text-threat'}`}>
                        {cp.delta > 0 ? '+' : ''}{cp.delta.toFixed(4)}
                      </span>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* 3. Adversarial Q-Bandit Telemetry */}
          <div className="bandit-telemetry-card">
            <div className="card-header-bar">
              <div className="card-title-group">
                <span className="card-type-tag mono text-threat">RED TEAM BANDIT</span>
                <span className="card-main-title">Exploitation Policy Telemetry</span>
              </div>
            </div>

            <div className="bandit-stats-matrix mono">
              <div className="stat-quad-cell">
                <span className="quad-k">TOTAL ATTACKS</span>
                <span className="quad-v text-dark">{totalEvents}</span>
              </div>
              <div className="stat-quad-cell">
                <span className="quad-k">EVADED (ALLOW)</span>
                <span className="quad-v text-threat">
                  {evadedCount} <span className="quad-sub">({totalEvents > 0 ? ((evadedCount / totalEvents) * 100).toFixed(1) : 0}%)</span>
                </span>
              </div>
              <div className="stat-quad-cell">
                <span className="quad-k">INTERCEPTED (BLOCK)</span>
                <span className="quad-v text-defense">
                  {blockedCount} <span className="quad-sub">({totalEvents > 0 ? ((blockedCount / totalEvents) * 100).toFixed(1) : 0}%)</span>
                </span>
              </div>
              <div className="stat-quad-cell">
                <span className="quad-k">EXPLORATION (ε)</span>
                <span className="quad-v text-review">
                  {latestEvent ? latestEvent.epsilon.toFixed(3) : '—'}
                </span>
              </div>
            </div>
          </div>
        </div>
      </main>
    </div>
  );
};
