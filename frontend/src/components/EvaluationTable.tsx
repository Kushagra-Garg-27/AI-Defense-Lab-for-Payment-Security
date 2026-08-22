/**
 * Aegis Loop — Shared Evaluation Table Component
 *
 * Authoritative 5-row benchmark comparison table from T12 Harness (T15 API).
 * Reused identically across Defense Center (T21) and Evaluation & Metrics (T23)
 * to guarantee zero formatting or data drift.
 */

import React from 'react';
import type { TableRow, RunMetricsResponse } from '../api/client';

export interface EvaluationTableProps {
  rows?: TableRow[];
  metrics?: RunMetricsResponse | null;
}

export const EvaluationTable: React.FC<EvaluationTableProps> = ({ rows, metrics }) => {
  const tableRows: TableRow[] = rows || metrics?.table_rows || [];

  if (!tableRows || tableRows.length === 0) {
    return (
      <div style={{ textAlign: 'center', padding: '30px', color: 'var(--text-muted)' }} className="mono">
        No evaluation table rows available. Execute or load a completed run to view benchmark metrics.
      </div>
    );
  }

  return (
    <div style={{ overflowX: 'auto' }}>
      <table className="data-table mono">
        <thead>
          <tr>
            <th>DEFENSE MODEL</th>
            <th>EVALUATION CONDITION</th>
            <th>PRECISION</th>
            <th>RECALL</th>
            <th>F1 SCORE</th>
            <th>FALSE POSITIVE RATE (FPR)</th>
          </tr>
        </thead>
        <tbody>
          {tableRows.map((row, idx) => {
            const isAdaptive = row.defense === 'Adaptive';
            const isHeldOut = row.condition.toLowerCase().includes('held-out') || row.condition.toLowerCase().includes('held_out');

            return (
              <tr
                key={idx}
                style={{
                  background: isHeldOut ? (isAdaptive ? 'var(--color-adapt-bg)' : 'var(--bg-canvas)') : undefined,
                  fontWeight: isHeldOut ? 600 : undefined,
                }}
              >
                <td>
                  <strong className={isAdaptive ? 'text-defense' : 'text-primary'}>
                    {row.defense}
                  </strong>
                </td>
                <td style={{ fontFamily: 'var(--font-sans)', color: isHeldOut ? 'var(--text-primary)' : 'var(--text-secondary)' }}>
                  {row.condition}
                  {isHeldOut && <span className="decision-badge mono attack-blocked" style={{ marginLeft: '8px', fontSize: '9px' }}>HELD-OUT</span>}
                </td>
                <td>{row.precision.toFixed(4)}</td>
                <td>{row.recall.toFixed(4)}</td>
                <td>
                  <strong className={isHeldOut && isAdaptive ? 'text-adapt' : isAdaptive ? 'text-defense' : 'text-primary'}>
                    {row.f1.toFixed(4)}
                  </strong>
                </td>
                <td>{row.fpr.toFixed(4)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
};
