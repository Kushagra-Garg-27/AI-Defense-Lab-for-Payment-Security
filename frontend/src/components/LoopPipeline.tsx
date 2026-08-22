/**
 * Aegis Loop — Closed-Loop Adversarial State Matrix
 *
 * Clean horizontal analytical process diagram:
 * ATTACK -> EVADE -> LEARN -> ADAPT -> DETECT
 *
 * Light enterprise intelligence theme: crisp dividers, precise typography,
 * semantic state indicators, zero decorative fluff.
 */

import React from 'react';
import type { RunEvent } from '../api/client';

export type LoopStage = 'ATTACK' | 'EVADE' | 'LEARN' | 'ADAPT' | 'DETECT';

interface LoopPipelineProps {
  currentStage: LoopStage;
  latestEvent: RunEvent | null;
  totalRounds: number;
  currentRound: number;
  modelVersion: string;
  isRunActive: boolean;
}

export const LoopPipeline: React.FC<LoopPipelineProps> = ({
  currentStage,
  latestEvent,
  totalRounds,
  currentRound,
  modelVersion,
  isRunActive,
}) => {
  const actionId = latestEvent ? `Action #${latestEvent.action_id}` : '85-Action Trainable Space';
  const epsilon = latestEvent ? latestEvent.epsilon.toFixed(3) : '—';
  const finalScore = latestEvent ? latestEvent.final_score.toFixed(4) : '—';
  const gbtScore = latestEvent ? latestEvent.gbt_score.toFixed(4) : '—';
  const reward = latestEvent
    ? latestEvent.reward === 1.0
      ? '+1.0 (Evaded)'
      : '0.0 (Blocked)'
    : '—';
  const qVal = latestEvent ? latestEvent.updated_q_value.toFixed(4) : '—';
  const decision = latestEvent ? latestEvent.decision.toUpperCase() : 'STANDBY';

  const stages = [
    {
      id: 'ATTACK' as LoopStage,
      step: '01',
      title: 'ATTACK',
      desc: 'Bandit Policy Probing',
      metricA: actionId,
      metricB: `ε-Greedy: ${epsilon}`,
      semanticColor: 'var(--color-threat)',
    },
    {
      id: 'EVADE' as LoopStage,
      step: '02',
      title: 'EVADE',
      desc: 'Boundary Scoring',
      metricA: `Score: ${finalScore}`,
      metricB: `GBT: ${gbtScore}`,
      semanticColor: 'var(--color-review)',
    },
    {
      id: 'LEARN' as LoopStage,
      step: '03',
      title: 'LEARN',
      desc: 'Feedback & Q-Update',
      metricA: `Reward: ${reward}`,
      metricB: `Q(s,a): ${qVal}`,
      semanticColor: 'var(--color-violet)',
    },
    {
      id: 'ADAPT' as LoopStage,
      step: '04',
      title: 'ADAPT',
      desc: 'Batch Retrain Checkpoint',
      metricA: modelVersion,
      metricB: `R${Math.floor(currentRound / 5) * 5 || 0} Model State`,
      semanticColor: 'var(--color-adapt)',
    },
    {
      id: 'DETECT' as LoopStage,
      step: '05',
      title: 'DETECT',
      desc: 'Ensemble Decision',
      metricA: decision,
      metricB: `${currentRound}/${totalRounds} Completed`,
      semanticColor: 'var(--color-defense)',
    },
  ];

  return (
    <section className="loop-process-diagram" aria-label="Adversarial Closed-Loop Process Diagram">
      <div className="process-header-bar">
        <div className="process-title-group">
          <span className="process-eyebrow mono">CLOSED-LOOP ADVERSARIAL WORKFLOW</span>
          <span className="process-main-title">Continuous Retraining Cycle</span>
        </div>
        <div className="process-meta-status mono">
          <span className={`status-beacon ${isRunActive ? 'live' : 'idle'}`} />
          <span>{isRunActive ? `CYCLE ACTIVE: R${currentRound} / ${totalRounds}` : `WORKFLOW SYNCHRONIZED: R${currentRound} / ${totalRounds}`}</span>
        </div>
      </div>

      <div className="process-steps-track">
        {stages.map((st, idx) => {
          const isActive = isRunActive && currentStage === st.id;
          return (
            <div
              key={st.id}
              className={`process-step-cell ${isActive ? 'active' : ''}`}
            >
              <div className="step-top-row">
                <span className="step-num mono">{st.step}</span>
                <span className="step-name mono" style={{ color: st.semanticColor }}>
                  {st.title}
                </span>
                {isActive && <span className="step-active-pip" style={{ background: st.semanticColor }} />}
              </div>

              <div className="step-desc-text">{st.desc}</div>

              <div className="step-telemetry-box mono">
                <div className="telemetry-line-primary">{st.metricA}</div>
                <div className="telemetry-line-sub">{st.metricB}</div>
              </div>

              {idx < stages.length - 1 && (
                <div className="step-track-divider" aria-hidden="true">
                  →
                </div>
              )}
            </div>
          );
        })}
      </div>
    </section>
  );
};
