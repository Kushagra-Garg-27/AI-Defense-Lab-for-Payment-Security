import { useEffect, useRef, useState, useCallback } from 'react';
import { api, ApiError } from './client';
import type { RunEvent } from './client';

export interface UseEventsPollOptions {
  runId: string | null;
  isActive: boolean;
  intervalMs?: number;
  isRunCompleted?: boolean;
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
 * Custom hook for resilient live simulation event polling (T14, T17).
 *
 * Architecture:
 * - Single in-flight request guarantee (isFetchingRef mutex).
 * - Chained sequential polling with setTimeout (prevents interval overlap & socket collision).
 * - Full AbortSignal cancellation on unmount and navigation.
 * - T17 Fallback #4: Silently retries on single transient poll failures.
 * - Stops high-frequency polling once the run is complete.
 */
export function useEventsPoll({
  runId,
  isActive,
  intervalMs = 500,
  isRunCompleted = false,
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

  const isFetchingRef = useRef<boolean>(false);
  const abortControllerRef = useRef<AbortController | null>(null);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const clearEvents = useCallback(() => {
    setEvents([]);
    setCursor('0');
    cursorRef.current = '0';
    setConnectionWarning(null);
    consecutiveFailuresRef.current = 0;
  }, []);

  useEffect(() => {
    // If no run or not active on a live screen, stop polling cleanly
    if (!runId || !isActive) {
      setIsPolling(false);
      if (timerRef.current) {
        clearTimeout(timerRef.current);
        timerRef.current = null;
      }
      if (abortControllerRef.current) {
        abortControllerRef.current.abort();
        abortControllerRef.current = null;
      }
      isFetchingRef.current = false;
      return;
    }

    let isMounted = true;
    setIsPolling(true);

    const poll = async () => {
      if (!isMounted) return;
      if (isFetchingRef.current) return; // Prevent concurrent requests

      isFetchingRef.current = true;
      abortControllerRef.current = new AbortController();
      const currentSignal = abortControllerRef.current.signal;

      try {
        const response = await api.getEvents(runId, cursorRef.current, currentSignal);
        if (!isMounted) return;

        // Reset transient failure tracking on successful response
        consecutiveFailuresRef.current = 0;
        setConnectionWarning(null);

        if (response.adaptation_status) {
          setAdaptationStatus(response.adaptation_status);
        }

        let newEventsCount = 0;
        if (response.events && response.events.length > 0) {
          newEventsCount = response.events.length;
          setEvents((prev) => {
            const existingIds = new Set(prev.map((e) => e.attempt_id));
            const newUnique = response.events.filter((e) => !existingIds.has(e.attempt_id));
            return [...prev, ...newUnique];
          });
          setCursor(response.next_cursor);
          cursorRef.current = response.next_cursor;
        }

        // If run is completed and no new events arrived, stop high-frequency polling
        if (isRunCompleted && newEventsCount === 0) {
          setIsPolling(false);
          isFetchingRef.current = false;
          return;
        }
      } catch (err: any) {
        if (!isMounted) return;

        // If the request was intentionally aborted (e.g. navigation or unmount), do not log error
        if (err instanceof ApiError && err.isAborted) {
          isFetchingRef.current = false;
          return;
        }

        // If run ID does not exist in DB (404), stop polling permanently for this run
        if (err instanceof ApiError && err.isNotFound) {
          setIsPolling(false);
          setConnectionWarning(`Run '${runId}' not found in database.`);
          isFetchingRef.current = false;
          return;
        }

        // Increment consecutive failure counter
        consecutiveFailuresRef.current += 1;
        const fails = consecutiveFailuresRef.current;

        // T17 Rule #4: Single failure is silent (no toast, no warning)
        if (fails >= 3) {
          const warningMsg = `Connection to simulation feed interrupted (Attempt #${fails}). Reconnecting...`;
          setConnectionWarning(warningMsg);
          onPersistentError?.(warningMsg);
        }
      } finally {
        isFetchingRef.current = false;

        // Schedule NEXT poll only if still mounted, active, and not completed
        if (isMounted && isActive && (!isRunCompleted || consecutiveFailuresRef.current > 0)) {
          timerRef.current = setTimeout(poll, intervalMs);
        } else if (isMounted && isRunCompleted) {
          setIsPolling(false);
        }
      }
    };

    // Execute first poll immediately, then schedule subsequent polls sequentially
    poll();

    return () => {
      isMounted = false;
      if (timerRef.current) {
        clearTimeout(timerRef.current);
        timerRef.current = null;
      }
      if (abortControllerRef.current) {
        abortControllerRef.current.abort();
        abortControllerRef.current = null;
      }
      isFetchingRef.current = false;
      setIsPolling(false);
    };
  }, [runId, isActive, intervalMs, isRunCompleted, onPersistentError]);

  return {
    events,
    cursor,
    isPolling,
    adaptationStatus,
    connectionWarning,
    clearEvents,
  };
}
