/**
 * Aegis Loop — Case Investigation (T22)
 *
 * Single-transaction deep dive — static, on-click, no polling.
 * Answers: "Why did the defense decide what it decided, for this one transaction."
 *
 * Light Enterprise Intelligence Design System:
 * - Forensic transaction card with 6 pipeline features.
 * - Local tree contribution attribution bars.
 * - Case Investigation Semantics:
 *     BLOCK = Red (Flagged fraud transaction)
 *     ALLOW = Green (Legitimate cleared spend)
 *     REVIEW = Amber (Boundary probe)
 */

import React, { useEffect, useState, useRef } from 'react';
import { api, ApiError } from '../api/client';
import type { CaseDetailResponse } from '../api/client';
import { StatusNotice } from '../components/StatusNotice';

export interface CaseInvestigationProps {
  transactionId: string | null;
}

const FEATURE_LABELS: Record<string, string> = {
  amount_vs_median_ratio: 'Amount vs. Cardholder Median Ratio',
  time_delta_vs_median_cadence: 'Inter-Txn Time Delta vs. Median Cadence',
  mcc_match_top5: 'Merchant Category in Top-5 Historical MCCs',
  device_seen_before: 'Device Previously Seen for Cardholder',
  rolling_24h_count: 'Rolling 24h Transaction Count',
  rolling_24h_amount: 'Rolling 24h Total Amount',
};

const FEATURE_ORDER: string[] = [
  'amount_vs_median_ratio',
  'time_delta_vs_median_cadence',
  'mcc_match_top5',
  'device_seen_before',
  'rolling_24h_count',
  'rolling_24h_amount',
];

function formatFeatureValue(key: string, value: number): string {
  if (key === 'mcc_match_top5' || key === 'device_seen_before') {
    return value === 1 ? 'Yes (1)' : 'No (0)';
  }
  if (key === 'rolling_24h_count') {
    return String(Math.round(value));
  }
  if (key === 'rolling_24h_amount') {
    return `$${value.toFixed(2)}`;
  }
  return value.toFixed(4);
}

export function CaseInvestigation({ transactionId }: CaseInvestigationProps) {
  const [activeTxnId, setActiveTxnId] = useState<string | null>(transactionId);
  const [manualInput, setManualInput] = useState<string>('');
  const [caseData, setCaseData] = useState<CaseDetailResponse | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [errorDiag, setErrorDiag] = useState<string | null>(null);
  const [is404, setIs404] = useState(false);

  useEffect(() => {
    setActiveTxnId(transactionId);
  }, [transactionId]);

  const lastFetchedIdRef = useRef<string | null>(null);

  useEffect(() => {
    if (!activeTxnId) {
      setCaseData(null);
      setError(null);
      setErrorDiag(null);
      setIs404(false);
      lastFetchedIdRef.current = null;
      return;
    }

    if (activeTxnId === lastFetchedIdRef.current && caseData !== null) {
      return;
    }

    let cancelled = false;
    setCaseData(null);
    setError(null);
    setErrorDiag(null);
    setIs404(false);
    setIsLoading(true);

    api.getCase(activeTxnId)
      .then((res) => {
        if (!cancelled) {
          setCaseData(res);
          lastFetchedIdRef.current = activeTxnId;
        }
      })
      .catch((err: any) => {
        if (!cancelled) {
          if ((err instanceof ApiError && err.isNotFound) || String(err).includes('404')) {
            setIs404(true);
          } else {
            setError('Unable to fetch transaction case details.');
            setErrorDiag(err.message || String(err));
          }
        }
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false);
      });

    return () => { cancelled = true; };
  }, [activeTxnId, caseData]);

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = manualInput.trim();
    if (trimmed) {
      setActiveTxnId(trimmed);
    }
  };

  return (
    <div className="workspace-container">
      {/* ═══ Top Search / Lookup Bar ═══ */}
      <header className="command-bar">
        <div className="command-bar-header">
          <div className="command-bar-title">
            <span className="dot-live" />
            <span>TRANSACTION FORENSIC INVESTIGATION</span>
          </div>
          <span style={{ fontSize: '11px', color: 'var(--text-muted)' }} className="mono">
            GET /api/cases/&#123;transaction_id&#125;
          </span>
        </div>

        <form onSubmit={handleSearch} style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
          <input
            type="text"
            className="mono"
            placeholder="Enter transaction UUID (or click from Attack Lab feed)..."
            value={manualInput}
            onChange={(e) => setManualInput(e.target.value)}
            style={{
              flex: 1,
              background: 'var(--bg-input)',
              border: '1px solid var(--border-line)',
              padding: '10px 14px',
              borderRadius: 'var(--radius-md)',
              fontSize: '13px',
              color: 'var(--text-primary)',
              outline: 'none',
            }}
          />
          <button type="submit" className="btn-action-primary mono">
            LOOKUP CASE
          </button>
        </form>
      </header>

      {/* ═══ State Feedback Handling ═══ */}
      {isLoading && (
        <StatusNotice
          type="initializing"
          title="Loading Forensic Case Details"
          message={`Retrieving multi-feature attribution for transaction ${activeTxnId}...`}
        />
      )}

      {is404 && (
        <StatusNotice
          type="empty"
          title="Transaction Case Not Found"
          message={`No transaction with ID '${activeTxnId}' was found in the database. Ensure the run has executed and the transaction was recorded.`}
        />
      )}

      {error && (
        <StatusNotice
          type="reconnecting"
          title="Forensic Data Unavailable"
          message={error}
          diagnostics={errorDiag}
          onRetry={() => {
            if (activeTxnId) {
              lastFetchedIdRef.current = null;
              setActiveTxnId(activeTxnId);
            }
          }}
        />
      )}

      {!activeTxnId && !isLoading && (
        <StatusNotice
          type="empty"
          title="No Transaction Selected"
          message="Enter a transaction UUID in the lookup bar above or click any transaction row in the Attack Lab live feed to inspect its 6-feature attribution breakdown."
        />
      )}

      {/* ═══ Case Details View ═══ */}
      {caseData && !isLoading && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--sp-6)' }}>
          {/* Header Summary Card */}
          <div className="clay-card" style={{ padding: 'var(--sp-6)' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '16px' }}>
              <div>
                <span style={{ fontSize: '10px', fontWeight: 700, color: 'var(--text-muted)', textTransform: 'uppercase' }} className="mono">
                  TRANSACTION UUID
                </span>
                <h3 style={{ fontFamily: 'var(--font-mono)', fontSize: '18px', fontWeight: 700, color: 'var(--text-primary)', marginTop: '2px' }}>
                  {caseData.transaction.id}
                </h3>
                <div style={{ fontSize: '11px', color: 'var(--text-muted)', marginTop: '4px' }}>
                  Timestamp: {caseData.transaction.timestamp} &bull; User: {caseData.transaction.user_id} &bull; Merchant: {caseData.transaction.merchant_id}
                </div>
              </div>

              {/* Case Investigation Perspective Semantics: Block = Red, Allow = Green */}
              <div>
                <span className={`decision-badge mono case-${caseData.decision}`} style={{ fontSize: '14px', padding: '6px 14px' }}>
                  {caseData.decision === 'block' ? 'FLAGGED // BLOCKED' : caseData.decision === 'allow' ? 'CLEARED // ALLOWED' : 'MANUAL REVIEW'}
                </span>
              </div>
            </div>

            {/* Score Breakdown Bar */}
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '12px', background: 'var(--bg-input)', padding: '14px', borderRadius: 'var(--radius-md)', marginTop: '16px' }} className="mono">
              <div>
                <span style={{ fontSize: '10px', fontWeight: 700, color: 'var(--text-muted)' }}>AMOUNT</span>
                <div style={{ fontSize: '18px', fontWeight: 700, color: 'var(--text-primary)' }}>
                  ${caseData.transaction.amount.toFixed(2)}
                </div>
              </div>
              <div>
                <span style={{ fontSize: '10px', fontWeight: 700, color: 'var(--text-muted)' }}>GBT PROBABILITY</span>
                <div style={{ fontSize: '18px', fontWeight: 700, color: 'var(--text-primary)' }}>
                  {caseData.gbt_score.toFixed(4)}
                </div>
              </div>
              <div>
                <span style={{ fontSize: '10px', fontWeight: 700, color: 'var(--text-muted)' }}>AE ANOMALY</span>
                <div style={{ fontSize: '18px', fontWeight: 700, color: 'var(--text-primary)' }}>
                  {caseData.anomaly_score.toFixed(4)}
                </div>
              </div>
              <div>
                <span style={{ fontSize: '10px', fontWeight: 700, color: 'var(--text-muted)' }}>COMPOSITE RISK</span>
                <div style={{ fontSize: '18px', fontWeight: 700, color: caseData.final_score >= 0.75 ? 'var(--color-threat)' : caseData.final_score >= 0.4 ? 'var(--color-review)' : 'var(--color-adapt)' }}>
                  {caseData.final_score.toFixed(4)}
                </div>
              </div>
            </div>
          </div>

          {/* ═══ Forensic 2-Column Grid (6 Pipeline Features + Tree Attribution) ═══ */}
          <div className="case-forensic-grid">
            {/* Left: 6 Pipeline Features */}
            <div className="clay-card" style={{ padding: 'var(--sp-6)' }}>
              <div style={{ marginBottom: '16px' }}>
                <h4 style={{ fontFamily: 'var(--font-heading)', fontSize: '15px', fontWeight: 600, color: 'var(--text-primary)' }}>
                  Pipeline Feature Vector (6 Inputs)
                </h4>
                <span style={{ fontSize: '11px', color: 'var(--text-muted)' }}>
                  Exact numerical and categorical features fed into GBT &amp; Autoencoder
                </span>
              </div>

              <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                {FEATURE_ORDER.map((fKey) => {
                  const val = caseData.features[fKey as keyof typeof caseData.features];
                  const label = FEATURE_LABELS[fKey] || fKey;

                  return (
                    <div
                      key={fKey}
                      style={{
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'center',
                        padding: '10px 14px',
                        background: 'var(--bg-input)',
                        border: '1px solid var(--border-subtle)',
                        borderRadius: 'var(--radius-md)',
                      }}
                      className="mono"
                    >
                      <div>
                        <div style={{ fontSize: '12px', fontWeight: 600, color: 'var(--text-primary)' }}>{label}</div>
                        <span style={{ fontSize: '10px', color: 'var(--text-muted)' }}>{fKey}</span>
                      </div>
                      <strong style={{ fontSize: '13px', color: 'var(--color-accent)' }}>
                        {val !== undefined ? formatFeatureValue(fKey, val) : '—'}
                      </strong>
                    </div>
                  );
                })}
              </div>
            </div>

            {/* Right: Local Tree Attribution Contribution Bars */}
            <div className="clay-card" style={{ padding: 'var(--sp-6)' }}>
              <div style={{ marginBottom: '16px' }}>
                <h4 style={{ fontFamily: 'var(--font-heading)', fontSize: '15px', fontWeight: 600, color: 'var(--text-primary)' }}>
                  Local Tree Contribution Attribution
                </h4>
                <span style={{ fontSize: '11px', color: 'var(--text-muted)' }}>
                  Per-sample decision-path traversal explaining risk drivers
                </span>
              </div>

              <div style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
                {caseData.top_contributing_features.map((feat) => {
                  const isRiskDriver = feat.contribution > 0;
                  const absPct = Math.min(100, Math.abs(feat.relative_importance) * 100);

                  return (
                    <div key={feat.feature} className="attribution-bar-row">
                      <div className="attribution-bar-label mono">
                        <span style={{ fontWeight: 600 }}>{FEATURE_LABELS[feat.feature] || feat.feature}</span>
                        <span className={isRiskDriver ? 'text-threat' : 'text-adapt'}>
                          {isRiskDriver ? '+' : ''}{feat.contribution.toFixed(4)} ({absPct.toFixed(0)}%)
                        </span>
                      </div>
                      <div className="attribution-bar-track">
                        <div
                          className={`attribution-bar-fill ${isRiskDriver ? 'positive' : 'negative'}`}
                          style={{ width: `${absPct}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
