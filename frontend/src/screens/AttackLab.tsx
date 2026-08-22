/**
 * Aegis Loop — Attack Lab / Live Simulation (T20)
 *
 * Real-time Adversarial Event Stream & Live Testing Workspace.
 * Answering the single core question at a glance:
 * "Is the attacker currently getting through the defense?"
 *
 * Light Enterprise Intelligence Design System:
 * - Clean white surface with 1px neutral borders and subtle claymorphic depth.
 * - Semantic coloring: Block/Caught = Blue/Green (Defense Intercepted), Allow/Evaded = Red (Attacker Slipped Through).
 * - Monospace strictly for IDs, timestamps, scores, and technical telemetry.
 * - Append-only chronological stream with smart auto-scroll retention.
 */

import React, { useState, useEffect, useRef, useMemo } from 'react';
import { api, ApiError } from '../api/client';
import type { RunEvent, RunStatus, CreateRunPayload } from '../api/client';
import { StatusNotice } from '../components/StatusNotice';

export interface AttackLabProps {
  activeRunId: string | null;
  onSelectRun: (runId: string) => void;
  events: RunEvent[];
  isPolling: boolean;
  adaptationStatus: string;
  connectionWarning: string | null;
  clearEvents: () => void;
  onSelectTransaction: (transactionId: string) => void;
}

export const AttackLab: React.FC<AttackLabProps> = ({
  activeRunId,
  onSelectRun,
  events,
  isPolling,
  adaptationStatus,
  connectionWarning,
  clearEvents,
  onSelectTransaction,
}) => {
  // Default to benchmark run if none selected
  useEffect(() => {
    if (!activeRunId) {
      onSelectRun('run_234bbd1b');
    }
  }, [activeRunId, onSelectRun]);

  // Run status from GET /api/runs/{id}
  const [runStatus, setRunStatus] = useState<RunStatus | null>(null);
  const [statusError, setStatusError] = useState<string | null>(null);
  const [statusErrorDiag, setStatusErrorDiag] = useState<string | null>(null);

  // Simulation launch form state
  const [isLaunching, setIsLaunching] = useState<boolean>(false);
  const [launchError, setLaunchError] = useState<string | null>(null);
  const [selectedMode, setSelectedMode] = useState<'demo' | 'experiment'>('experiment');
  const [selectedFamily, setSelectedFamily] = useState<'baseline' | 'held_out'>('baseline');
  const [customSeed, setCustomSeed] = useState<number>(42);
  const [manualRunInput, setManualRunInput] = useState<string>('');

  // Feed scroll container ref for smart auto-scrolling
  const feedContainerRef = useRef<HTMLDivElement>(null);
  const isAtBottomRef = useRef<boolean>(true);

  // ─── Fetch Run Status ───────────────────────────────────────────────────
  useEffect(() => {
    if (!activeRunId) {
      setRunStatus(null);
      return;
    }

    let isMounted = true;
    const abortController = new AbortController();
    setStatusError(null);
    setStatusErrorDiag(null);

    const fetchStatus = async () => {
      try {
        const data = await api.getRun(activeRunId, abortController.signal);
        if (!isMounted) return;
        setRunStatus(data);
      } catch (err: any) {
        if (!isMounted || (err instanceof ApiError && err.isAborted)) return;
        if (err instanceof ApiError && err.isNotFound) {
          setStatusError(`Run '${activeRunId}' not found in active database.`);
        } else {
          setStatusError('Unable to connect to live status service.');
        }
        setStatusErrorDiag(err.message || String(err));
      }
    };

    fetchStatus();

    return () => {
      isMounted = false;
      abortController.abort();
    };
  }, [activeRunId]);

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
        num_rounds: selectedMode === 'demo' ? 10 : 30,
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

  // ─── Defensive Event Deduplication & Ordering ─────────────────────────────
  const uniqueEvents = useMemo(() => {
    const seen = new Set<string>();
    const list: RunEvent[] = [];
    for (const ev of events) {
      if (!seen.has(ev.attempt_id)) {
        seen.add(ev.attempt_id);
        list.push(ev);
      }
    }
    return list;
  }, [events]);

  // ─── Scroll Management ───────────────────────────────────────────────────
  const handleScroll = () => {
    if (!feedContainerRef.current) return;
    const { scrollTop, scrollHeight, clientHeight } = feedContainerRef.current;
    isAtBottomRef.current = scrollHeight - (scrollTop + clientHeight) < 40;
  };

  useEffect(() => {
    if (isAtBottomRef.current && feedContainerRef.current) {
      feedContainerRef.current.scrollTop = feedContainerRef.current.scrollHeight;
    }
  }, [uniqueEvents.length]);

  // ─── Telemetry summary calculations ──────────────────────────────────────
  const totalAttempts = uniqueEvents.length;
  const blockedAttempts = useMemo(() => uniqueEvents.filter((e) => e.decision === 'block').length, [uniqueEvents]);
  const evadedAttempts = useMemo(() => uniqueEvents.filter((e) => e.decision !== 'block').length, [uniqueEvents]);

  const evasionRate = totalAttempts > 0 ? (evadedAttempts / totalAttempts) * 100 : 0;
  const interceptRate = totalAttempts > 0 ? (blockedAttempts / totalAttempts) * 100 : 0;

  // Windowed rates (last 10 events)
  const windowEvents = useMemo(() => uniqueEvents.slice(-10), [uniqueEvents]);
  const windowTotal = windowEvents.length;
  const windowBlocked = useMemo(() => windowEvents.filter((e) => e.decision === 'block').length, [windowEvents]);
  const windowInterceptRate = windowTotal > 0 ? (windowBlocked / windowTotal) * 100 : 0;
  const windowEvaded = windowTotal - windowBlocked;
  const windowEvasionRate = windowTotal > 0 ? (windowEvaded / windowTotal) * 100 : 0;

  const latestEvent = uniqueEvents.length > 0 ? uniqueEvents[uniqueEvents.length - 1] : null;
  const currentRound = runStatus?.current_round || (latestEvent ? latestEvent.round : 0);
  const totalRounds = runStatus?.total_rounds || (selectedMode === 'demo' ? 10 : 30);
  const progressPercent = totalRounds > 0 ? Math.min(100, (currentRound / totalRounds) * 100) : 0;

  const currentModelVersion = useMemo(() => {
    for (let i = uniqueEvents.length - 1; i >= 0; i--) {
      if (uniqueEvents[i].defense_update?.model_version) {
        return uniqueEvents[i].defense_update!.model_version;
      }
    }
    return 'v_base';
  }, [uniqueEvents]);

  return (
    <div className="workspace-container">
      {/* ═══ Operational Command Strip ═══ */}
      <header className="command-bar">
        <div className="command-bar-header">
          <div className="command-bar-title">
            <span className="dot-live" />
            <span>ADVERSARIAL ATTACK LAB</span>
            <span className="status-indicator-pill mono online">
              {isPolling ? 'STREAMING ACTIVE' : (runStatus?.status.toUpperCase() || 'STANDBY')}
            </span>
          </div>

          <div className="command-bar-status-track mono">
            <span>RUN: <strong className="text-dark">{activeRunId || 'NONE'}</strong></span>
            <span>/</span>
            <span>ROUND: <strong className="text-dark">R{currentRound}/{totalRounds}</strong> ({progressPercent.toFixed(0)}%)</span>
            <span>/</span>
            <span>ACTIVE MODEL: <strong className="text-defense">{currentModelVersion}</strong></span>
            <span>/</span>
            <span>ADAPTATION: <strong className={adaptationStatus === 'active' ? 'text-adapt' : 'text-review'}>{adaptationStatus.toUpperCase()}</strong></span>
          </div>
        </div>

        {/* Compact Launch Controls */}
        <form className="command-controls-row" onSubmit={handleLaunchRun}>
          <div className="control-cell">
            <label className="mono">MODE</label>
            <select
              value={selectedMode}
              onChange={(e) => setSelectedMode(e.target.value as 'demo' | 'experiment')}
              disabled={isLaunching || isPolling}
              className="mono"
            >
              <option value="experiment">Experiment (30R)</option>
              <option value="demo">Demo (10R)</option>
            </select>
          </div>

          <div className="control-cell">
            <label className="mono">ATTACK FAMILY</label>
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
            {isLaunching ? 'INITIALIZING...' : 'DISPATCH SIMULATION'}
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
      <div style={{ width: '100%', height: '3px', background: 'var(--bg-canvas)', borderRadius: 'var(--radius-pill)', overflow: 'hidden' }}>
        <div style={{ width: `${progressPercent}%`, height: '100%', background: 'var(--color-threat)', transition: 'width 0.3s ease' }} />
      </div>

      {/* Tiered Status Feedback Notices */}
      {launchError && (
        <StatusNotice
          type="failed"
          title="Dispatch Error"
          message={launchError}
          onRetry={() => setIsLaunching(false)}
        />
      )}
      {statusError && (
        <StatusNotice
          type="reconnecting"
          title="Session Status Information"
          message={statusError}
          diagnostics={statusErrorDiag}
        />
      )}
      {connectionWarning && (
        <StatusNotice
          type="reconnecting"
          title="Live Simulation Stream Reconnecting"
          message={connectionWarning}
        />
      )}

      {/* ═══ Penetration & Evasion Rate Metric Strips ═══ */}
      <div className="metrics-grid-2col">
        {/* Attacker Evasion Card */}
        <div className="clay-card" style={{ padding: 'var(--sp-6)', borderLeft: '4px solid var(--color-threat)' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '8px' }}>
            <span style={{ fontSize: '11px', fontWeight: 700, color: 'var(--text-muted)', textTransform: 'uppercase' }} className="mono">
              ATTACKER PENETRATION // SLIPPED THROUGH
            </span>
            <span className="decision-badge mono attack-allowed">
              {evadedAttempts} / {totalAttempts} EVADED
            </span>
          </div>

          <div style={{ display: 'flex', alignItems: 'baseline', gap: '12px' }}>
            <div style={{ fontFamily: 'var(--font-heading)', fontSize: '36px', fontWeight: 700, color: 'var(--color-threat)' }} className="mono">
              {evasionRate.toFixed(1)}%
            </div>
            <span style={{ fontSize: '12px', color: 'var(--text-muted)' }}>Cumulative Penetration Rate</span>
          </div>

          <div style={{ marginTop: '12px' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '11px', marginBottom: '4px' }} className="mono">
              <span className="text-muted">Windowed Rate (Last 10 cycles):</span>
              <strong className="text-threat">{windowEvasionRate.toFixed(1)}%</strong>
            </div>
            <div style={{ width: '100%', height: '6px', background: 'var(--bg-canvas)', borderRadius: 'var(--radius-pill)', overflow: 'hidden' }}>
              <div style={{ width: `${evasionRate}%`, height: '100%', background: 'var(--color-threat)', borderRadius: 'var(--radius-pill)' }} />
            </div>
          </div>
        </div>

        {/* Defense Intercept Card */}
        <div className="clay-card" style={{ padding: 'var(--sp-6)', borderLeft: '4px solid var(--color-defense)' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '8px' }}>
            <span style={{ fontSize: '11px', fontWeight: 700, color: 'var(--text-muted)', textTransform: 'uppercase' }} className="mono">
              DEFENSE INTERCEPT // BLOCKED &amp; CAUGHT
            </span>
            <span className="decision-badge mono attack-blocked">
              {blockedAttempts} / {totalAttempts} INTERCEPTED
            </span>
          </div>

          <div style={{ display: 'flex', alignItems: 'baseline', gap: '12px' }}>
            <div style={{ fontFamily: 'var(--font-heading)', fontSize: '36px', fontWeight: 700, color: 'var(--color-defense)' }} className="mono">
              {interceptRate.toFixed(1)}%
            </div>
            <span style={{ fontSize: '12px', color: 'var(--text-muted)' }}>Cumulative Defense Intercept Rate</span>
          </div>

          <div style={{ marginTop: '12px' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '11px', marginBottom: '4px' }} className="mono">
              <span className="text-muted">Windowed Rate (Last 10 cycles):</span>
              <strong className="text-defense">{windowInterceptRate.toFixed(1)}%</strong>
            </div>
            <div style={{ width: '100%', height: '6px', background: 'var(--bg-canvas)', borderRadius: 'var(--radius-pill)', overflow: 'hidden' }}>
              <div style={{ width: `${interceptRate}%`, height: '100%', background: 'var(--color-defense)', borderRadius: 'var(--radius-pill)' }} />
            </div>
          </div>
        </div>
      </div>

      {/* ═══ Real-time Adversarial Event Feed (Table View) ═══ */}
      <div className="data-table-container">
        <div className="data-table-header">
          <div>
            <h3>Chronological Simulation Event Stream</h3>
            <span style={{ fontSize: '11px', color: 'var(--text-muted)' }}>
              Live telemetry logged across AttackAttempt &rarr; DetectionResult &rarr; AttackerUpdate cycles
            </span>
          </div>
          <div style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
            <span className="decision-badge mono attack-blocked">
              {uniqueEvents.length} CYCLES STREAMED
            </span>
          </div>
        </div>

        <div
          ref={feedContainerRef}
          onScroll={handleScroll}
          style={{ maxHeight: '480px', overflowY: 'auto' }}
        >
          <table className="data-table mono">
            <thead style={{ position: 'sticky', top: 0, zIndex: 5 }}>
              <tr>
                <th>ROUND</th>
                <th>ACTION ID</th>
                <th>ATTACK STRATEGY PARAMS</th>
                <th>TXN UUID</th>
                <th>GBT SCORE</th>
                <th>AE ANOMALY</th>
                <th>FINAL RISK</th>
                <th>DECISION</th>
                <th>REWARD</th>
                <th>MODEL CHECKPOINT</th>
              </tr>
            </thead>
            <tbody>
              {uniqueEvents.length === 0 ? (
                <tr>
                  <td colSpan={10} style={{ textAlign: 'center', padding: '40px', color: 'var(--text-muted)' }}>
                    No events received yet. Dispatch or load a simulation run to begin live telemetry streaming.
                  </td>
                </tr>
              ) : (
                uniqueEvents.map((ev) => {
                  const isBlocked = ev.decision === 'block';
                  const params = ev.action_params || {};

                  return (
                    <tr
                      key={ev.attempt_id}
                      className="row-interactive"
                      onClick={() => onSelectTransaction(ev.transaction_id)}
                      title="Click to inspect case drilldown"
                    >
                      <td><strong>R{ev.round}</strong></td>
                      <td><span className="decision-badge mono attack-review">A#{ev.action_id}</span></td>
                      <td style={{ fontSize: '11px' }}>
                        amt {params.amount_deviation !== undefined ? `${params.amount_deviation >= 0 ? '+' : ''}${(params.amount_deviation * 100).toFixed(0)}%` : '—'} &bull;{' '}
                        {params.interval_multiplier !== undefined ? `${params.interval_multiplier}&times; int` : '—'} &bull;{' '}
                        {params.merchant_strategy || '—'} &bull;{' '}
                        {params.device_strategy || '—'}
                      </td>
                      <td>
                        <span style={{ color: 'var(--color-accent)', textDecoration: 'underline' }}>
                          {ev.transaction_id.slice(0, 8)}... &nearr;
                        </span>
                      </td>
                      <td>{ev.gbt_score.toFixed(4)}</td>
                      <td>{ev.anomaly_score.toFixed(4)}</td>
                      <td><strong>{ev.final_score.toFixed(4)}</strong></td>
                      <td>
                        <span className={`decision-badge mono ${isBlocked ? 'attack-blocked' : 'attack-allowed'}`}>
                          {isBlocked ? 'BLOCKED // CAUGHT' : `${ev.decision.toUpperCase()} // EVADED`}
                        </span>
                      </td>
                      <td>
                        <span className={ev.reward > 0 ? 'text-threat' : 'text-defense'}>
                          {ev.reward > 0 ? `+${ev.reward.toFixed(1)} (Evaded)` : '0.0 (Blocked)'}
                        </span>
                      </td>
                      <td>
                        <span className="text-secondary">
                          {ev.defense_update?.model_version ? <strong>{ev.defense_update.model_version} &bull; UPDATE</strong> : currentModelVersion}
                        </span>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
