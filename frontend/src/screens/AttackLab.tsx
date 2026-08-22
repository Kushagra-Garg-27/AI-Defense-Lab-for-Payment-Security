/**
 * Aegis Loop — Attack Lab / Live Simulation (T20)
 *
 * Real-time Adversarial Event Stream & Live Testing Workspace.
 * Answering the single core question at a glance:
 * "Is the attacker currently getting through the defense?"
 *
 * Light Enterprise Intelligence Design System:
 * - Clean white/near-white surface with 1px neutral borders.
 * - Semantic coloring: Block/Caught = Restrained Crimson, Allow/Review/Evaded = Restrained Green.
 * - Monospace strictly for IDs, timestamps, scores, and technical telemetry.
 * - Append-only chronological stream with smart auto-scroll retention.
 * - Zero hardcoding; strictly driven by existing T14 cursor polling.
 */

import React, { useState, useEffect, useRef, useMemo } from 'react';
import { api } from '../api/client';
import type { RunEvent, RunStatus, CreateRunPayload } from '../api/client';
import { WakingUpState } from '../components/WakingUpState';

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
  const [isLoadingStatus, setIsLoadingStatus] = useState<boolean>(false);
  const [statusError, setStatusError] = useState<string | null>(null);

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
  const lastEventIdRef = useRef<string | null>(null);

  // ─── Fetch Run Status ───────────────────────────────────────────────────
  useEffect(() => {
    if (!activeRunId) {
      setRunStatus(null);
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
  // Inherits T14 cursor guarantee, with a defensive set backstop for attempt_id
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

  // ─── Smart Auto-Scroll Behavior ──────────────────────────────────────────
  // Track scroll position so user scrolling up into history is not interrupted
  const handleScroll = () => {
    const el = feedContainerRef.current;
    if (!el) return;
    const distanceToBottom = el.scrollHeight - el.scrollTop - el.clientHeight;
    isAtBottomRef.current = distanceToBottom <= 60;
  };

  useEffect(() => {
    if (uniqueEvents.length === 0) return;
    const latestEvent = uniqueEvents[uniqueEvents.length - 1];
    lastEventIdRef.current = latestEvent.attempt_id;

    if (isAtBottomRef.current && feedContainerRef.current) {
      feedContainerRef.current.scrollTop = feedContainerRef.current.scrollHeight;
    }
  }, [uniqueEvents.length]);

  // ─── Summary Calculations (Pure Presentation) ────────────────────────────
  const totalAttempts = uniqueEvents.length;
  const totalRounds = runStatus?.total_rounds || (selectedMode === 'demo' ? 10 : 30);
  const currentRound = runStatus?.current_round || (uniqueEvents.length > 0 ? uniqueEvents[uniqueEvents.length - 1].round : 0);

  const blockedCount = useMemo(() => {
    return uniqueEvents.filter((e) => e.decision === 'block').length;
  }, [uniqueEvents]);

  const evadedCount = useMemo(() => {
    return uniqueEvents.filter((e) => e.decision !== 'block').length;
  }, [uniqueEvents]);

  const evasionRate = totalAttempts > 0 ? (evadedCount / totalAttempts) * 100 : 0;
  const blockRate = totalAttempts > 0 ? (blockedCount / totalAttempts) * 100 : 0;

  const latestModelVersion = useMemo(() => {
    for (let i = uniqueEvents.length - 1; i >= 0; i--) {
      if (uniqueEvents[i].defense_update?.model_version) {
        return uniqueEvents[i].defense_update!.model_version;
      }
    }
    return 'v_base';
  }, [uniqueEvents]);

  // Formatter for action parameter summary directly from real schema fields
  const formatActionParams = (ev: RunEvent) => {
    const params = ev.action_params;
    if (!params) return `A#${ev.action_id}`;

    const parts: string[] = [];

    if (params.amount_deviation !== undefined) {
      const pct = (params.amount_deviation * 100).toFixed(0);
      const sign = params.amount_deviation > 0 ? '+' : '';
      parts.push(`amt ${sign}${pct}%`);
    }

    if (params.interval_multiplier !== undefined) {
      parts.push(`${params.interval_multiplier}× int`);
    }

    if (params.merchant_strategy) {
      parts.push(params.merchant_strategy === 'rotate_across' ? 'rotate merch' : 'usual merch');
    }

    if (params.device_strategy) {
      parts.push(params.device_strategy === 'new_device' ? 'new dev' : 'same dev');
    }

    if (parts.length === 0) {
      return `A#${ev.action_id}`;
    }

    return `A#${ev.action_id} · ${parts.join(' · ')}`;
  };

  return (
    <div className="attack-lab-surface">
      {/* ═══ 1. Live Run Header & Operational Command Strip ═══ */}
      <header className="lab-header-panel">
        <div className="lab-header-top-row">
          <div className="lab-identity-block">
            <span className="lab-badge mono">ADVERSARIAL ATTACK LAB</span>
            <div className="lab-title-group">
              <h2>Live Simulation & Exploitation Feed</h2>
              <span className="run-status-pill mono">
                <span className={`status-beacon ${runStatus?.status || 'idle'}`} />
                {isLoadingStatus && !runStatus
                  ? 'CONNECTING...'
                  : runStatus?.status === 'completed'
                  ? 'FROZEN // RUN COMPLETED'
                  : runStatus?.status === 'running' || isPolling
                  ? 'LIVE STREAMING'
                  : runStatus?.status === 'queued'
                  ? 'QUEUED'
                  : 'SYNCHRONIZED'}
              </span>
            </div>
          </div>

          <div className="lab-meta-telemetry mono">
            <div className="meta-cell">
              <span className="meta-k">RUN ID</span>
              <span className="meta-v highlight">{activeRunId || 'NONE'}</span>
            </div>
            <div className="meta-cell">
              <span className="meta-k">PROGRESS</span>
              <span className="meta-v">R{currentRound} / {totalRounds}</span>
            </div>
            <div className="meta-cell">
              <span className="meta-k">ACTIVE DEFENSE</span>
              <span className="meta-v text-defense">{latestModelVersion}</span>
            </div>
            <div className="meta-cell">
              <span className="meta-k">ADAPTATION</span>
              <span className={`meta-v ${adaptationStatus === 'active' ? 'text-adapt' : 'text-review'}`}>
                {adaptationStatus.toUpperCase()}
              </span>
            </div>
          </div>
        </div>

        {/* ═══ 2. Key Signal Banner: "Is the Attacker Getting Through?" ═══ */}
        <div className="attacker-penetration-strip">
          <div className="penetration-card card-evasion">
            <div className="p-card-head mono">
              <span className="p-label">ATTACKER EVASION RATE</span>
              <span className="p-tag tag-evaded">GETTING THROUGH</span>
            </div>
            <div className="p-card-body">
              <span className="p-value text-threat mono">{evasionRate.toFixed(1)}%</span>
              <span className="p-sub mono">{evadedCount} / {totalAttempts} Attacks Allowed</span>
            </div>
            <div className="p-bar-track">
              <div className="p-bar-fill fill-threat" style={{ width: `${evasionRate}%` }} />
            </div>
          </div>

          <div className="penetration-card card-defense">
            <div className="p-card-head mono">
              <span className="p-label">DEFENSE INTERCEPT RATE</span>
              <span className="p-tag tag-blocked">INTERCEPTED</span>
            </div>
            <div className="p-card-body">
              <span className="p-value text-defense mono">{blockRate.toFixed(1)}%</span>
              <span className="p-sub mono">{blockedCount} / {totalAttempts} Attacks Blocked</span>
            </div>
            <div className="p-bar-track">
              <div className="p-bar-fill fill-defense" style={{ width: `${blockRate}%` }} />
            </div>
          </div>

          <div className="penetration-card card-action-space">
            <div className="p-card-head mono">
              <span className="p-label">RED TEAM BANDIT POLICY</span>
              <span className="p-tag tag-bandit">ADVERSARIAL LEARNER</span>
            </div>
            <div className="p-card-body">
              <span className="p-value text-dark mono">
                {uniqueEvents.length > 0 ? `ε = ${uniqueEvents[uniqueEvents.length - 1].epsilon.toFixed(3)}` : 'ε = 0.300'}
              </span>
              <span className="p-sub mono">
                {uniqueEvents.length > 0
                  ? `Last Reward: ${uniqueEvents[uniqueEvents.length - 1].reward === 1.0 ? '+1.0 (Evaded)' : '0.0 (Blocked)'}`
                  : 'Standby'}
              </span>
            </div>
            <div className="p-bar-track">
              <div
                className="p-bar-fill fill-review"
                style={{ width: `${uniqueEvents.length > 0 ? uniqueEvents[uniqueEvents.length - 1].epsilon * 100 : 30}%` }}
              />
            </div>
          </div>
        </div>

        {/* ═══ Inline Simulation Controls ═══ */}
        <form className="lab-controls-strip" onSubmit={handleLaunchRun}>
          <div className="ctrl-group">
            <label className="mono">MODE:</label>
            <select
              value={selectedMode}
              onChange={(e) => setSelectedMode(e.target.value as 'demo' | 'experiment')}
              disabled={isLaunching || isPolling}
              className="mono"
            >
              <option value="experiment">Experiment (30 Rounds)</option>
              <option value="demo">Demo (10 Rounds)</option>
            </select>
          </div>

          <div className="ctrl-group">
            <label className="mono">ATTACK ZONE:</label>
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

          <div className="ctrl-group">
            <label className="mono">SEED:</label>
            <input
              type="number"
              value={customSeed}
              onChange={(e) => setCustomSeed(parseInt(e.target.value) || 42)}
              disabled={isLaunching || isPolling}
              className="mono seed-input"
            />
          </div>

          <button
            type="submit"
            className="btn-lab-launch mono"
            disabled={isLaunching || isPolling}
          >
            {isLaunching ? 'INITIALIZING...' : 'START LIVE RUN'}
          </button>

          <button
            type="button"
            className={`btn-lab-benchmark mono ${activeRunId === 'run_234bbd1b' ? 'active' : ''}`}
            onClick={() => {
              clearEvents();
              onSelectRun('run_234bbd1b');
            }}
          >
            BENCHMARK RUN (30R)
          </button>

          <div className="manual-run-selector">
            <input
              type="text"
              placeholder="Load Run ID..."
              value={manualRunInput}
              onChange={(e) => setManualRunInput(e.target.value)}
              className="mono"
            />
            <button
              type="button"
              className="btn-load mono"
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

      {/* ═══ Alerts & Connection Diagnostics ═══ */}
      {launchError && (
        <div className="lab-alert error mono">
          [RUN_INIT_ERROR] {launchError}
        </div>
      )}
      {statusError && (
        <div className="lab-alert notice mono">
          [STATUS_NOTICE] {statusError}
        </div>
      )}
      {connectionWarning && (
        <div style={{ margin: '8px 0' }}>
          <WakingUpState message={connectionWarning} />
        </div>
      )}

      {/* ═══ 3. Dense Chronological Adversarial Event Stream ═══ */}
      <section className="adversarial-stream-section">
        <div className="stream-section-header">
          <div className="stream-title-block">
            <span className="section-tag mono">CHRONOLOGICAL EVENT STREAM</span>
            <span className="section-title">AttackAttempt ⨝ DetectionResult Ledger</span>
          </div>

          <div className="stream-stats mono">
            <span>SHOWING {uniqueEvents.length} RECORDED CYCLES</span>
            <span className="stream-legend-hint">CLICK ROW TO INVESTIGATE CASE ↗</span>
          </div>
        </div>

        {/* Scrollable Event Feed Table Container */}
        <div
          className="stream-feed-container"
          ref={feedContainerRef}
          onScroll={handleScroll}
        >
          <table className="dense-stream-table mono">
            <thead>
              <tr>
                <th className="col-decision">DECISION (PENETRATION)</th>
                <th className="col-round">CYCLE</th>
                <th className="col-action">ATTACK PATTERN</th>
                <th className="col-tx">TRANSACTION ID</th>
                <th className="col-score">GBT RISK</th>
                <th className="col-score">AE ANOMALY</th>
                <th className="col-score-combined">FINAL SCORE</th>
                <th className="col-reward">ATTACKER REWARD</th>
                <th className="col-model">DEFENSE MODEL</th>
              </tr>
            </thead>
            <tbody>
              {uniqueEvents.map((ev) => {
                const isBlocked = ev.decision === 'block';

                return (
                  <tr
                    key={ev.attempt_id}
                    className={`stream-row ${isBlocked ? 'row-blocked' : 'row-evaded'}`}
                    onClick={() => onSelectTransaction(ev.transaction_id)}
                    title={`Click to open Case Investigation for transaction ${ev.transaction_id}`}
                    role="button"
                    tabIndex={0}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter') onSelectTransaction(ev.transaction_id);
                    }}
                  >
                    {/* 1. DECISION (Highest Priority Visual Signal) */}
                    <td className="col-decision">
                      <div className={`decision-pill-dense ${isBlocked ? 'pill-blocked' : 'pill-evaded'}`}>
                        <span className="pill-dot" />
                        <span className="pill-text">
                          {isBlocked ? 'BLOCKED // CAUGHT' : ev.decision === 'review' ? 'REVIEW // EVADED' : 'ALLOWED // EVADED'}
                        </span>
                      </div>
                    </td>

                    {/* 2. CYCLE */}
                    <td className="col-round">
                      <span className="cycle-text">R{ev.round}</span>
                    </td>

                    {/* 3. ATTACK PATTERN */}
                    <td className="col-action">
                      <span className="action-tag" title={JSON.stringify(ev.action_params)}>
                        {formatActionParams(ev)}
                      </span>
                    </td>

                    {/* 4. TRANSACTION ID (Interactive) */}
                    <td className="col-tx">
                      <span className="tx-link">
                        {ev.transaction_id}
                        <span className="tx-arrow">↗</span>
                      </span>
                    </td>

                    {/* 5. GBT RISK SCORE */}
                    <td className="col-score">{ev.gbt_score.toFixed(4)}</td>

                    {/* 6. AE ANOMALY SCORE */}
                    <td className="col-score">{ev.anomaly_score.toFixed(4)}</td>

                    {/* 7. FINAL COMBINED SCORE */}
                    <td className="col-score-combined">
                      <span className={`final-score-val ${ev.final_score >= 0.75 ? 'text-threat' : ev.final_score >= 0.4 ? 'text-review' : 'text-dark'}`}>
                        {ev.final_score.toFixed(4)}
                      </span>
                    </td>

                    {/* 8. ATTACKER REWARD */}
                    <td className="col-reward">
                      <span className={`reward-val ${ev.reward === 1.0 ? 'text-threat' : 'text-muted'}`}>
                        {ev.reward === 1.0 ? '+1.0 (Evaded)' : '0.0 (Blocked)'}
                      </span>
                    </td>

                    {/* 9. DEFENSE MODEL */}
                    <td className="col-model">
                      {ev.defense_update ? (
                        <span className="model-retrain-badge">
                          {ev.defense_update.model_version} <span className="delta-pill">+{ev.defense_update.metric_delta.toFixed(4)}</span>
                        </span>
                      ) : (
                        <span className="model-name-text">
                          {latestModelVersion}
                        </span>
                      )}
                    </td>
                  </tr>
                );
              })}

              {uniqueEvents.length === 0 && (
                <tr>
                  <td colSpan={9} className="empty-stream-message">
                    <div className="empty-feed-card">
                      <span className="empty-icon">⚔️</span>
                      <h4>No Adversarial Events Streamed</h4>
                      <p>
                        Select the 30-round benchmark run above, or execute a new simulation to stream live attack-defense cycles.
                      </p>
                      <button
                        type="button"
                        className="btn-empty-benchmark mono"
                        onClick={() => {
                          clearEvents();
                          onSelectRun('run_234bbd1b');
                        }}
                      >
                        LOAD BENCHMARK (N=30)
                      </button>
                    </div>
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
};
