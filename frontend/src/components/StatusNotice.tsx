import React, { useState } from 'react';

export type StatusNoticeType = 'initializing' | 'reconnecting' | 'failed' | 'empty' | 'info';

export interface StatusNoticeProps {
  type: StatusNoticeType;
  title: string;
  message: string;
  retryCount?: number;
  onRetry?: () => void;
  diagnostics?: string | null;
  className?: string;
}

export const StatusNotice: React.FC<StatusNoticeProps> = ({
  type,
  title,
  message,
  retryCount,
  onRetry,
  diagnostics,
  className = '',
}) => {
  const [showDiagnostics, setShowDiagnostics] = useState(false);

  const getIcon = () => {
    switch (type) {
      case 'initializing':
        return (
          <span className="status-notice-spinner" aria-hidden="true">
            <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="2.5">
              <circle cx="12" cy="12" r="10" strokeDasharray="32" strokeDashoffset="12" />
            </svg>
          </span>
        );
      case 'reconnecting':
        return (
          <span className="status-notice-pulse" aria-hidden="true">
            <span className="pulse-ring" />
            <span className="pulse-dot" />
          </span>
        );
      case 'failed':
        return <span className="status-notice-icon-error" aria-hidden="true">⚠</span>;
      case 'empty':
        return <span className="status-notice-icon-empty" aria-hidden="true">ℹ</span>;
      default:
        return <span className="status-notice-icon-info" aria-hidden="true">●</span>;
    }
  };

  return (
    <div className={`status-notice-card status-notice-${type} ${className}`} role={type === 'failed' ? 'alert' : 'status'}>
      <div className="status-notice-main">
        <div className="status-notice-icon-wrapper">{getIcon()}</div>
        <div className="status-notice-content">
          <div className="status-notice-header">
            <span className="status-notice-title">{title}</span>
            {retryCount !== undefined && retryCount > 0 && (
              <span className="status-notice-retry-tag mono">Attempt #{retryCount}</span>
            )}
          </div>
          <p className="status-notice-message">{message}</p>
        </div>
        {onRetry && (
          <button
            type="button"
            className="status-notice-retry-btn mono"
            onClick={onRetry}
          >
            RETRY
          </button>
        )}
      </div>

      {diagnostics && (
        <div className="status-notice-diagnostics-wrapper">
          <button
            type="button"
            className="status-notice-toggle-diag mono"
            onClick={() => setShowDiagnostics((prev) => !prev)}
            aria-expanded={showDiagnostics}
          >
            {showDiagnostics ? '▾ HIDE DIAGNOSTICS' : '▸ VIEW TECHNICAL DIAGNOSTICS'}
          </button>
          {showDiagnostics && (
            <pre className="status-notice-diag-content mono">
              {diagnostics}
            </pre>
          )}
        </div>
      )}
    </div>
  );
};
