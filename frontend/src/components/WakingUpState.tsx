import React from 'react';

interface WakingUpStateProps {
  retryCount?: number;
  message?: string;
}

export const WakingUpState: React.FC<WakingUpStateProps> = ({
  retryCount = 1,
  message = 'Connecting to Aegis Loop backend instance...',
}) => {
  return (
    <div className="waking-up-card">
      <div className="waking-up-spinner" />
      <h3 className="waking-up-title">{message}</h3>
      <p className="waking-up-desc">
        Backend service is initializing. Connection probe active (Attempt #{retryCount}).
      </p>
      <div className="waking-up-probe mono">
        <span className="probe-dot" />
        <span>Live Heartbeat Active</span>
      </div>
    </div>
  );
};
