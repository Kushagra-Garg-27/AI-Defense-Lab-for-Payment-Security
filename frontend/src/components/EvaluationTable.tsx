/**
 * Aegis Loop — Shared Evaluation Table Component
 *
 * Authoritative 5-row benchmark comparison table from T12 Harness (T15 API).
 * Reused identically across Defense Center (T21) and Evaluation & Metrics (T23)
 * to guarantee zero formatting or data drift.
 */

import React from 'react';
import type { TableRow } from '../api/client';

export interface EvaluationTableProps {
  rows: TableRow[];
}

export const EvaluationTable: React.FC<EvaluationTableProps> = ({ rows }) => {
  if (!rows || rows.length === 0) {
    return (
      <div className="eval-table-empty mono">
        No evaluation table rows available.
      </div>
    );
  }

  return (
    <div className="dds-table-container">
      <table className="dds-table">
        <thead>
          <tr>
            <th>Defense</th>
            <th>Condition</th>
            <th>Precision</th>
            <th>Recall</th>
            <th>F1</th>
            <th>FPR</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row, idx) => (
            <tr
              key={idx}
              className={`dds-row ${row.defense === 'Adaptive' ? 'adaptive-row' : 'baseline-row'}`}
            >
              <td className="mono">{row.defense}</td>
              <td>{row.condition}</td>
              <td className="mono">{row.precision.toFixed(4)}</td>
              <td className="mono">{row.recall.toFixed(4)}</td>
              <td
                className={`mono ${row.condition === 'Held-out family' ? 'highlight-f1' : ''}`}
              >
                {row.f1.toFixed(4)}
              </td>
              <td className="mono">{row.fpr.toFixed(4)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
};
