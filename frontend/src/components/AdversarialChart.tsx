/**
 * Aegis Loop — Adversarial Trajectory Console (Light Enterprise Theme)
 *
 * Precision analytical visualization comparing:
 * - Attacker Cumulative Evasion Rate (%) [Left Y-Axis, Restrained Crimson]
 * - Defense Validation F1 Performance [Right Y-Axis, Cobalt Blue]
 * - Retraining Milestones (R5, R10... Checkpoints) [Vertical Stems, Forest Green]
 *
 * Clean light styling with crisp gray gridlines, high contrast typography,
 * and integrated inline telemetry inspector. Zero hardcoding.
 */

import React, { useState, useMemo } from 'react';
import type { RunEvent } from '../api/client';

interface AdversarialChartProps {
  events: RunEvent[];
  totalRounds: number;
  isRunActive: boolean;
  status: string;
}

export interface TrajectoryPoint {
  round: number;
  decision: 'allow' | 'review' | 'block';
  isEvaded: boolean;
  cumulativeEvaded: number;
  cumulativeAttempts: number;
  evasionRate: number;
  defenseF1: number | null;
  modelVersion: string | null;
  actionId: number;
  reward: number;
  finalScore: number;
  anomalyScore: number;
  gbtScore: number;
}

export const AdversarialChart: React.FC<AdversarialChartProps> = ({
  events,
  totalRounds,
  isRunActive,
  status,
}) => {
  // Derive real data points from events
  const dataPoints = useMemo<TrajectoryPoint[]>(() => {
    let evadedCount = 0;
    let latestF1: number | null = null;

    return events.map((ev, index) => {
      const isEvaded = ev.decision !== 'block';
      if (isEvaded) {
        evadedCount += 1;
      }
      const attempts = index + 1;
      const evasionRate = attempts > 0 ? evadedCount / attempts : 0;

      let defenseF1: number | null = null;
      let modelVersion: string | null = null;

      if (ev.defense_update && ev.defense_update.f1 !== undefined) {
        defenseF1 = ev.defense_update.f1;
        latestF1 = ev.defense_update.f1;
        modelVersion = ev.defense_update.model_version;
      } else {
        defenseF1 = latestF1;
      }

      return {
        round: ev.round,
        decision: ev.decision,
        isEvaded,
        cumulativeEvaded: evadedCount,
        cumulativeAttempts: attempts,
        evasionRate,
        defenseF1,
        modelVersion,
        actionId: ev.action_id,
        reward: ev.reward,
        finalScore: ev.final_score,
        anomalyScore: ev.anomaly_score,
        gbtScore: ev.gbt_score,
      };
    });
  }, [events]);

  const [hoveredPoint, setHoveredPoint] = useState<TrajectoryPoint | null>(null);

  // Active inspected point defaults to hovered point or latest event
  const activeInspection = hoveredPoint || (dataPoints.length > 0 ? dataPoints[dataPoints.length - 1] : null);

  // Chart dimensions & layout
  const width = 760;
  const height = 280;
  const padLeft = 48;
  const padRight = 48;
  const padTop = 26;
  const padBottom = 32;

  const chartWidth = width - padLeft - padRight;
  const chartHeight = height - padTop - padBottom;
  const maxRounds = Math.max(totalRounds || 10, dataPoints.length, 10);

  const getX = (round: number) => {
    if (maxRounds <= 1) return padLeft;
    return padLeft + ((round - 1) / (maxRounds - 1)) * chartWidth;
  };

  const getY = (val: number) => {
    const clamped = Math.max(0, Math.min(1, val));
    return padTop + (1 - clamped) * chartHeight;
  };

  // Evasion SVG Path
  const evasionPath = useMemo(() => {
    if (dataPoints.length === 0) return '';
    return dataPoints
      .map((pt, i) => `${i === 0 ? 'M' : 'L'} ${getX(pt.round).toFixed(1)} ${getY(pt.evasionRate).toFixed(1)}`)
      .join(' ');
  }, [dataPoints, maxRounds]);

  // Defense F1 SVG Path (only plotted when real evaluations exist)
  const defensePath = useMemo(() => {
    const validPoints = dataPoints.filter((pt) => pt.defenseF1 !== null);
    if (validPoints.length === 0) return '';
    return validPoints
      .map((pt, i) => `${i === 0 ? 'M' : 'L'} ${getX(pt.round).toFixed(1)} ${getY(pt.defenseF1!).toFixed(1)}`)
      .join(' ');
  }, [dataPoints, maxRounds]);

  // Retrain milestones
  const retrainMilestones = useMemo(() => {
    return dataPoints.filter((pt) => pt.modelVersion !== null);
  }, [dataPoints]);

  if (events.length === 0) {
    return (
      <div className="chart-empty-state-light mono">
        <span className="empty-tag">[TELEMETRY_STREAM]</span>
        <span>{isRunActive ? 'Awaiting initial round telemetry from simulation orchestrator...' : 'No simulation run loaded. Select a benchmark or execute a run.'}</span>
      </div>
    );
  }

  return (
    <div className="adversarial-chart-card">
      {/* Technical Header */}
      <div className="chart-header-bar">
        <div className="chart-title-group">
          <span className="chart-type-tag mono">ADVERSARIAL TRAJECTORY</span>
          <span className="chart-main-title">Evasion Rate vs. Defense Generalization (Round-by-Round)</span>
        </div>

        <div className="chart-legend-strip mono">
          <span className="legend-item">
            <span className="legend-swatch swatch-threat" />
            Evasion Rate (%)
          </span>
          <span className="legend-item">
            <span className="legend-swatch swatch-defense" />
            Defense F1 Score
          </span>
          <span className="legend-item">
            <span className="legend-marker marker-adapt">◆</span>
            Retrain Checkpoint
          </span>
        </div>
      </div>

      {/* SVG Canvas */}
      <div className="chart-svg-surface">
        <svg
          viewBox={`0 0 ${width} ${height}`}
          className="light-trajectory-svg"
          preserveAspectRatio="xMidYMid meet"
          role="img"
          aria-label="Adversarial Evasion vs Defense F1 Trajectory"
        >
          {/* Horizontal Grid lines */}
          {[0, 0.25, 0.5, 0.75, 1.0].map((tick) => {
            const yPos = getY(tick);
            return (
              <g key={`y-grid-${tick}`} className="grid-h-group">
                <line x1={padLeft} y1={yPos} x2={width - padRight} y2={yPos} className="light-grid-h" />
                <text x={padLeft - 6} y={yPos + 3.5} textAnchor="end" className="axis-text axis-threat mono">
                  {(tick * 100).toFixed(0)}%
                </text>
                <text x={width - padRight + 6} y={yPos + 3.5} textAnchor="start" className="axis-text axis-defense mono">
                  {tick.toFixed(2)}
                </text>
              </g>
            );
          })}

          {/* Vertical Round Markers */}
          {Array.from({ length: maxRounds }, (_, i) => i + 1).map((r) => {
            if (maxRounds > 15 && r % 5 !== 0 && r !== 1 && r !== maxRounds) return null;
            const xPos = getX(r);
            return (
              <g key={`x-grid-${r}`} className="grid-v-group">
                <line x1={xPos} y1={padTop} x2={xPos} y2={height - padBottom} className="light-grid-v" />
                <text x={xPos} y={height - padBottom + 14} textAnchor="middle" className="axis-text-x mono">
                  R{r}
                </text>
              </g>
            );
          })}

          {/* Retrain Milestone Stems & Diamond Markers */}
          {retrainMilestones.map((m) => {
            const xPos = getX(m.round);
            return (
              <g key={`milestone-${m.round}`} className="milestone-group">
                <line x1={xPos} y1={padTop} x2={xPos} y2={height - padBottom} className="milestone-stem" />
                <polygon
                  points={`${xPos},${padTop - 4} ${xPos + 4},${padTop} ${xPos},${padTop + 4} ${xPos - 4},${padTop}`}
                  className="milestone-diamond"
                />
                <text x={xPos} y={padTop - 8} textAnchor="middle" className="milestone-text mono">
                  {m.modelVersion}
                </text>
              </g>
            );
          })}

          {/* Lines */}
          {evasionPath && <path d={evasionPath} className="svg-line threat-line" fill="none" />}
          {defensePath && <path d={defensePath} className="svg-line defense-line" fill="none" />}

          {/* Hover Crosshair */}
          {hoveredPoint && (
            <line
              x1={getX(hoveredPoint.round)}
              y1={padTop}
              x2={getX(hoveredPoint.round)}
              y2={height - padBottom}
              className="light-crosshair"
            />
          )}

          {/* Interactive Data Dots */}
          {dataPoints.map((pt) => {
            const x = getX(pt.round);
            const yEvasion = getY(pt.evasionRate);
            const isSelected = activeInspection?.round === pt.round;

            return (
              <g key={`node-${pt.round}`} className="interactive-node-group">
                <circle
                  cx={x}
                  cy={yEvasion}
                  r={isSelected ? 4.5 : 2.5}
                  className={`node-circle threat-circle ${pt.isEvaded ? 'evaded' : 'blocked'}`}
                  onMouseEnter={() => setHoveredPoint(pt)}
                  onMouseLeave={() => setHoveredPoint(null)}
                />
                {pt.defenseF1 !== null && (
                  <circle
                    cx={x}
                    cy={getY(pt.defenseF1)}
                    r={isSelected ? 4 : 2}
                    className="node-circle defense-circle"
                    onMouseEnter={() => setHoveredPoint(pt)}
                    onMouseLeave={() => setHoveredPoint(null)}
                  />
                )}
              </g>
            );
          })}
        </svg>
      </div>

      {/* Integrated Inline Telemetry Inspector Bar */}
      {activeInspection && (
        <div className="chart-inspector-bar mono">
          <div className="inspector-item">
            <span className="inspector-k">CYCLE:</span>
            <span className="inspector-v highlight">R{activeInspection.round}</span>
          </div>
          <div className="inspector-item">
            <span className="inspector-k">DECISION:</span>
            <span className={`decision-pill ${activeInspection.decision}`}>{activeInspection.decision.toUpperCase()}</span>
          </div>
          <div className="inspector-item">
            <span className="inspector-k">EVASION RATE:</span>
            <span className="inspector-v" style={{ color: 'var(--color-threat)' }}>
              {(activeInspection.evasionRate * 100).toFixed(1)}% ({activeInspection.cumulativeEvaded}/{activeInspection.cumulativeAttempts})
            </span>
          </div>
          <div className="inspector-item">
            <span className="inspector-k">DEFENSE F1:</span>
            <span className="inspector-v" style={{ color: 'var(--color-defense)' }}>
              {activeInspection.defenseF1 !== null ? activeInspection.defenseF1.toFixed(4) : '—'}
            </span>
          </div>
          <div className="inspector-item">
            <span className="inspector-k">ACTION ID:</span>
            <span className="inspector-v">A#{activeInspection.actionId}</span>
          </div>
          <div className="inspector-item">
            <span className="inspector-k">RISK SCORE:</span>
            <span className="inspector-v">{activeInspection.finalScore.toFixed(4)}</span>
          </div>
          {activeInspection.modelVersion && (
            <div className="inspector-item">
              <span className="inspector-k">CHECKPOINT:</span>
              <span className="inspector-v" style={{ color: 'var(--color-adapt)' }}>{activeInspection.modelVersion}</span>
            </div>
          )}
          <div className="inspector-item status-item">
            <span className="inspector-status-badge">{status === 'completed' ? 'FROZEN' : 'STREAMING'}</span>
          </div>
        </div>
      )}
    </div>
  );
};
