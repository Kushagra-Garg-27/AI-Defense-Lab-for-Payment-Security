import { useEffect, useRef, useState, useCallback } from 'react';
import { api } from './client';
import type { RunEvent } from './client';

export interface UseEventsPollOptions {
  runId: string | null;
  isActive: boolean;
  intervalMs?: number;
  onPersistentError?: (message: string) => void;
}

export interface UseEventsPollResult {
  events: RunEvent[];
  cursor: string;
  isPolling: boolean;
  adaptationStatus: string;
  connectionWarning: string | null;
  clearEvents: () => void;
}

/**
 * Custom hook for live simulation event polling (T14, T17).
 *
 * Implements T17 Fallback #4:
 * - Silently retries on single transient poll failures (no error toasts or flashes).
 * - Only flags a warning if failures persist for >= 3 consecutive intervals.
 */
export function useEventsPoll({
  runId,
  isActive,
  intervalMs = 500,
  onPersistentError,
}: UseEventsPollOptions): UseEventsPollResult {
  const [events, setEvents] = useState<RunEvent[]>([]);
  const [cursor, setCursor] = useState<string>('0');
  const [isPolling, setIsPolling] = useState<boolean>(false);
  const [adaptationStatus, setAdaptationStatus] = useState<string>('active');
  const [connectionWarning, setConnectionWarning] = useState<string | null>(null);

  const consecutiveFailuresRef = useRef<number>(0);
  const cursorRef = useRef<string>('0');
  cursorRef.current = cursor;

  const clearEvents = useCallback(() => {
    setEvents([]);
    setCursor('0');
    cursorRef.current = '0';
    setConnectionWarning(null);
    consecutiveFailuresRef.current = 0;
  }, []);

  useEffect(() => {
    if (!runId || !isActive) {
      setIsPolling(false);
      return;
    }

    let isMounted = true;
    setIsPolling(true);

    const poll = async () => {
      if (!isMounted) return;

      try {
        const response = await api.getEvents(runId, cursorRef.current);
        if (!isMounted) return;

        // On successful poll: reset failure counter and clear any warning
        consecutiveFailuresRef.current = 0;
        setConnectionWarning(null);

        if (response.adaptation_status) {
          setAdaptationStatus(response.adaptation_status);
        }

        if (response.events && response.events.length > 0) {
          setEvents((prev) => {
            const existingIds = new Set(prev.map((e) => e.attempt_id));
            const newUnique = response.events.filter((e) => !existingIds.has(e.attempt_id));
            return [...prev, ...newUnique];
          });
          setCursor(response.next_cursor);
          cursorRef.current = response.next_cursor;
        }
      } catch (err: any) {
        if (!isMounted) return;

        // Increment consecutive failure counter
        consecutiveFailuresRef.current += 1;
        const fails = consecutiveFailuresRef.current;

        // T17 Rule #4: Single failure is silent (no error toast, no warning)
        if (fails === 1) {
          console.debug(`[Aegis Polling] Single poll dropped for run ${runId} - silently retrying.`);
        } else if (fails >= 3) {
          const warningMsg = 'Connection to simulation feed interrupted. Retrying...';
          setConnectionWarning(warningMsg);
          onPersistentError?.(warningMsg);
        }
      }
    };

    // Initial poll immediately, then every intervalMs
    poll();
    const timer = setInterval(poll, intervalMs);

    return () => {
      isMounted = false;
      clearInterval(timer);
      setIsPolling(false);
    };
  }, [runId, isActive, intervalMs, onPersistentError]);

  return {
    events,
    cursor,
    isPolling,
    adaptationStatus,
    connectionWarning,
    clearEvents,
  };
}
