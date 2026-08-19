/**
 * Aegis Loop — Case Investigation (T22)
 *
 * Single-transaction deep dive — static, on-click, no polling.
 * Answers: "Why did the defense decide what it decided, for this one transaction."
 *
 * Data source: exclusively GET /api/cases/{transaction_id} (T16).
 * Receives only transaction_id from T20's row click — never reuses
 * any field from the Attack Lab row object.
 *
 * States:
 *  - No transaction selected: clean empty state
 *  - Loading: honest loading indicator
 *  - 404 (unknown transaction_id): clear "case not found"
 *  - Error (fetch failure): T17-style resilience message
 *  - Success: full case detail
 */

import { useEffect, useState, useRef } from 'react';
import { api } from '../api/client';
import type { CaseDetailResponse } from '../api/client';

export interface CaseInvestigationProps {
  transactionId: string | null;
}

/** Human-readable labels for the 6 pipeline features */
const FEATURE_LABELS: Record<string, string> = {
  amount_vs_median_ratio: 'Amount vs. Cardholder Median Ratio',
  time_delta_vs_median_cadence: 'Inter-Txn Time Delta vs. Median Cadence',
  mcc_match_top5: 'Merchant Category in Top-5 Historical MCCs',
  device_seen_before: 'Device Previously Seen for Cardholder',
  rolling_24h_count: 'Rolling 24h Transaction Count',
  rolling_24h_amount: 'Rolling 24h Total Amount',
};

/** Canonical order of the 6 features */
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
    return value.toFixed(2);
  }
  return value.toFixed(4);
}

function decisionClass(decision: string): string {
  if (decision === 'block') return 'decision-block';
  if (decision === 'review') return 'decision-review';
  return 'decision-allow';
}

export function CaseInvestigation({ transactionId }: CaseInvestigationProps) {
  const [activeTxnId, setActiveTxnId] = useState<string | null>(transactionId);
  const [manualInput, setManualInput] = useState<string>('');
  const [caseData, setCaseData] = useState<CaseDetailResponse | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [is404, setIs404] = useState(false);

  // Sync with prop changes from parent
  useEffect(() => {
    setActiveTxnId(transactionId);
  }, [transactionId]);

  // Track the last fetched ID to avoid redundant refetches
  const lastFetchedIdRef = useRef<string | null>(null);

  useEffect(() => {
    if (!activeTxnId) {
      setCaseData(null);
      setError(null);
      setIs404(false);
      lastFetchedIdRef.current = null;
      return;
    }

    // Don't refetch if we already have data for this exact ID
    if (activeTxnId === lastFetchedIdRef.current && caseData !== null) {
      return;
    }

    let cancelled = false;
    setCaseData(null);
    setError(null);
    setIs404(false);
    setIsLoading(true);

    api.getCase(activeTxnId)
      .then((res) => {
        if (!cancelled) {
          setCaseData(res);
          lastFetchedIdRef.current = activeTxnId;
        }
      })
      .catch((err: Error) => {
        if (!cancelled) {
          if (err.message.includes('404')) {
            setIs404(true);
          } else {
            setError(err.message);
          }
        }
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false);
      });

    return () => { cancelled = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeTxnId]);

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = manualInput.trim();
    if (trimmed) {
      setActiveTxnId(trimmed);
    }
  };

  // ─── Search / Lookup Bar (shared across states) ───────────────────
  const renderSearchBar = () => (
    <form className="case-search-bar" onSubmit={handleSearch}>
      <input
        type="text"
        className="case-search-input mono"
        placeholder="Enter transaction UUID to investigate..."
        value={manualInput}
        onChange={(e) => setManualInput(e.target.value)}
      />
      <button type="submit" className="case-search-btn mono">
        INVESTIGATE
      </button>
    </form>
  );

  // ─── State: No transaction selected ────────────────────────────────
  if (!activeTxnId) {
    return (
      <div className="case-surface">
        <div className="case-top-controls">
          {renderSearchBar()}
        </div>
        <div className="case-empty-state">
          <div className="case-empty-icon">—</div>
          <h3>No Transaction Selected</h3>
          <p>
            Select a transaction row from the Attack Lab event stream to investigate
            its feature values, score breakdown, and decision rationale, or enter a transaction UUID above.
          </p>
          <div className="case-empty-hint mono">
            02 Attack Lab → click any row → opens here
          </div>
        </div>
      </div>
    );
  }

  // ─── State: Loading ────────────────────────────────────────────────
  if (isLoading) {
    return (
      <div className="case-surface">
        <div className="case-top-controls">
          {renderSearchBar()}
        </div>
        <div className="case-identity-bar">
          <span className="cib-eyebrow mono">CASE INVESTIGATION</span>
          <div className="cib-title-row">
            <span className="cib-txn-id mono">{activeTxnId}</span>
          </div>
        </div>
        <div className="case-loading-state">
          <div className="case-loading-spinner" />
          <span>Loading case data from T16 endpoint…</span>
        </div>
      </div>
    );
  }

  // ─── State: 404 — Unknown transaction ──────────────────────────────
  if (is404) {
    return (
      <div className="case-surface">
        <div className="case-top-controls">
          {renderSearchBar()}
        </div>
        <div className="case-identity-bar">
          <span className="cib-eyebrow mono">CASE INVESTIGATION</span>
          <div className="cib-title-row">
            <span className="cib-txn-id mono">{activeTxnId}</span>
            <span className="cib-status-pill error-pill mono">404 NOT FOUND</span>
          </div>
        </div>
        <div className="case-404-state">
          <div className="case-404-icon mono">✕</div>
          <div className="case-404-text">
            <h4>Case Not Found</h4>
            <p>
              Transaction <code className="mono">{activeTxnId}</code> does not exist
              in the database. This may be an invalid ID or a transaction from a
              different run that has since been cleaned up.
            </p>
          </div>
        </div>
      </div>
    );
  }

  // ─── State: Fetch error ────────────────────────────────────────────
  if (error) {
    return (
      <div className="case-surface">
        <div className="case-top-controls">
          {renderSearchBar()}
        </div>
        <div className="case-identity-bar">
          <span className="cib-eyebrow mono">CASE INVESTIGATION</span>
          <div className="cib-title-row">
            <span className="cib-txn-id mono">{activeTxnId}</span>
          </div>
        </div>
        <div className="case-error-state">
          Case data unavailable: {error}
        </div>
      </div>
    );
  }

  // ─── State: No data (shouldn't happen, but safe) ───────────────────
  if (!caseData) return null;

  const { transaction, features, gbt_score, anomaly_score, final_score, decision, top_contributing_features } = caseData;

  return (
    <div className="case-surface">
      {/* ═══ Search / Switcher ═══ */}
      <div className="case-top-controls">
        {renderSearchBar()}
      </div>

      {/* ═══ 1. Transaction Identity Bar ═══ */}
      <div className="case-identity-bar">
        <div className="cib-top-row">
          <div className="cib-left">
            <span className="cib-eyebrow mono">CASE INVESTIGATION</span>
            <div className="cib-title-row">
              <span className="cib-txn-id mono">{transaction.id}</span>
              <span className={`cib-decision-badge ${decisionClass(decision)}`}>
                {decision.toUpperCase()}
              </span>
            </div>
          </div>
          <div className="cib-right mono">
            <div className="cib-meta-cell">
              <span className="cib-meta-k">TIMESTAMP</span>
              <span className="cib-meta-v">{transaction.timestamp}</span>
            </div>
            <div className="cib-meta-cell">
              <span className="cib-meta-k">USER</span>
              <span className="cib-meta-v">{transaction.user_id}</span>
            </div>
            <div className="cib-meta-cell">
              <span className="cib-meta-k">AMOUNT</span>
              <span className="cib-meta-v">${transaction.amount.toFixed(2)}</span>
            </div>
          </div>
        </div>
        <div className="cib-secondary-row mono">
          <span className="cib-detail">
            <span className="cib-detail-k">MERCHANT</span> {transaction.merchant_id}
          </span>
          <span className="cib-detail">
            <span className="cib-detail-k">DEVICE</span> {transaction.device_id}
          </span>
          {transaction.attack_family && (
            <span className="cib-detail">
              <span className="cib-detail-k">FAMILY</span> {transaction.attack_family}
            </span>
          )}
          <span className="cib-detail">
            <span className="cib-detail-k">GROUND TRUTH</span>{' '}
            {transaction.is_legitimate ? 'Legitimate' : 'Attack'}
          </span>
        </div>
      </div>

      {/* ═══ 2 & 3. Two-Column Grid: Features + Scores ═══ */}
      <div className="case-analysis-grid">
        {/* Left Column: Feature Values */}
        <div className="case-features-section">
          <div className="cfs-header">
            <div className="cfs-title-group">
              <span className="cfs-tag mono">T5 PIPELINE</span>
              <span className="cfs-title">Transaction Feature Values</span>
            </div>
            <span className="cfs-count mono">6 features</span>
          </div>
          <div className="cfs-feature-list">
            {FEATURE_ORDER.map((key) => {
              const value = features[key as keyof typeof features];
              const isBinary = key === 'mcc_match_top5' || key === 'device_seen_before';
              return (
                <div key={key} className="cfs-feature-row">
                  <div className="cfs-feature-left">
                    <span className="cfs-feature-name">{FEATURE_LABELS[key]}</span>
                    <span className="cfs-feature-key mono">{key}</span>
                  </div>
                  <div className="cfs-feature-right">
                    <span className={`cfs-feature-value mono ${isBinary ? (value === 1 ? 'val-yes' : 'val-no') : ''}`}>
                      {value !== undefined && value !== null
                        ? formatFeatureValue(key, value)
                        : '—'}
                    </span>
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* Right Column: Score Breakdown */}
        <div className="case-scores-section">
          <div className="css-header">
            <div className="css-title-group">
              <span className="css-tag mono">SCORING</span>
              <span className="css-title">Decision Breakdown</span>
            </div>
          </div>
          <div className="css-score-stack">
            <div className="css-score-row">
              <div className="css-score-label">
                <span className="css-score-name">GBT Score</span>
                <span className="css-score-desc">Gradient Boosted Trees attack probability</span>
              </div>
              <span className="css-score-value mono">{gbt_score.toFixed(4)}</span>
              <div className="css-score-bar">
                <div className="css-bar-fill" style={{ width: `${Math.min(gbt_score * 100, 100)}%`, background: 'var(--color-defense)' }} />
              </div>
            </div>

            <div className="css-score-row">
              <div className="css-score-label">
                <span className="css-score-name">Anomaly Score</span>
                <span className="css-score-desc">Autoencoder reconstruction anomaly</span>
              </div>
              <span className="css-score-value mono">{anomaly_score.toFixed(4)}</span>
              <div className="css-score-bar">
                <div className="css-bar-fill" style={{ width: `${Math.min(anomaly_score * 100, 100)}%`, background: 'var(--color-violet)' }} />
              </div>
            </div>

            <div className="css-score-row final-score-row">
              <div className="css-score-label">
                <span className="css-score-name">Final Score</span>
                <span className="css-score-desc">Combined weighted score</span>
              </div>
              <span className={`css-score-value mono ${final_score >= 0.75 ? 'text-threat' : final_score >= 0.4 ? 'text-review' : 'text-adapt'}`}>
                {final_score.toFixed(4)}
              </span>
              <div className="css-score-bar">
                <div
                  className="css-bar-fill"
                  style={{
                    width: `${Math.min(final_score * 100, 100)}%`,
                    background: final_score >= 0.75
                      ? 'var(--color-threat)'
                      : final_score >= 0.4
                        ? 'var(--color-review)'
                        : 'var(--color-adapt)',
                  }}
                />
              </div>
            </div>

            <div className={`css-decision-result ${decisionClass(decision)}`}>
              <span className="css-decision-label">DECISION</span>
              <span className="css-decision-value">{decision.toUpperCase()}</span>
            </div>
          </div>

          {/* Policy Reference */}
          <div className="css-policy-ref mono">
            <span className="css-policy-k">POLICY</span>
            <span className="css-policy-v">
              final = 0.6 × gbt + 0.4 × anomaly · Thresholds: 0.40 (review) / 0.75 (block)
            </span>
          </div>
        </div>
      </div>

      {/* ═══ 4. Top Contributing Features (Per-Transaction Local Attribution) ═══ */}
      <div className="case-attribution-section">
        <div className="cas-header">
          <div className="cas-title-group">
            <span className="cas-tag mono">LOCAL ATTRIBUTION</span>
            <span className="cas-title">Why This Transaction Scored This Way</span>
          </div>
          <span className="cas-note">
            Per-transaction decision-path attribution for this specific prediction — not global model importances
          </span>
        </div>
        <div className="cas-bar-chart">
          {top_contributing_features.map((feat, idx) => {
            const maxAbsContrib = Math.max(
              ...top_contributing_features.map((f) => Math.abs(f.contribution)),
              1,
            );
            const barWidthPct = Math.min((Math.abs(feat.contribution) / maxAbsContrib) * 100, 100);
            const isPositive = feat.contribution >= 0;

            return (
              <div key={feat.feature} className="cas-bar-row">
                <div className="cas-bar-label">
                  <span className="cas-bar-rank mono">{idx + 1}</span>
                  <div className="cas-bar-name-block">
                    <span className="cas-bar-name">{FEATURE_LABELS[feat.feature] ?? feat.feature}</span>
                    <span className="cas-bar-key mono">{feat.feature}</span>
                  </div>
                </div>
                <div className="cas-bar-viz">
                  <div className="cas-bar-track">
                    <div
                      className={`cas-bar-fill ${isPositive ? 'contrib-positive' : 'contrib-negative'}`}
                      style={{ width: `${barWidthPct}%` }}
                    />
                  </div>
                  <div className="cas-bar-values mono">
                    <span className={`cas-contrib ${isPositive ? 'text-threat' : 'text-defense'}`}>
                      {isPositive ? '+' : ''}{feat.contribution.toFixed(4)}
                    </span>
                    <span className="cas-rel-imp">
                      {(feat.relative_importance * 100).toFixed(1)}%
                    </span>
                    <span className="cas-raw-val">
                      val={feat.value.toFixed(4)}
                    </span>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
