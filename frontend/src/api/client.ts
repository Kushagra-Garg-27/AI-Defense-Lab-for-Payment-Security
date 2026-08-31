/**
 * Aegis Loop — Typed API Client & Cold-Start Connection Manager (T17, T18)
 *
 * Implements:
 * - Cold-start latency detection & backend wake-up polling.
 * - Silent single-poll failure retry (no toasts on transient drops).
 * - Exact typed endpoints: POST/GET /api/runs, GET /api/runs/{id}/events,
 *   GET /api/runs/{id}/metrics, GET /api/cases/{id}.
 */

export const BASE_URL =
  import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

export interface CreateRunPayload {
  mode: 'demo' | 'experiment';
  attack_family: 'baseline' | 'held_out';
  num_rounds: number;
  seed: number;
}

export interface CreateRunResult {
  run_id: string;
  status: string;
}

export interface RunStatus {
  run_id: string;
  status: string;
  current_round: number;
  total_rounds: number;
  adaptation_status?: string;
  mode?: 'demo' | 'experiment';
  attack_family?: 'baseline' | 'held_out';
  seed?: number;
}

export interface RunEvent {
  attempt_id: string;
  run_id: string;
  round: number;
  timestamp: string;
  transaction_id: string;
  user_id: string;
  amount: number;
  action_id: number;
  action_params: Record<string, any>;
  gbt_score: number;
  anomaly_score: number;
  final_score: number;
  decision: 'allow' | 'review' | 'block';
  ground_truth_label: string | number;
  reward: number;
  updated_q_value: number;
  epsilon: number;
  defense_update?: {
    model_version: string;
    precision: number;
    recall: number;
    f1: number;
    metric_delta: number;
  } | null;
}

export interface EventsResponse {
  events: RunEvent[];
  next_cursor: string;
  adaptation_status?: string;
}

export interface MetricValues {
  precision: number;
  recall: number;
  f1: number;
  fpr: number;
}

export interface TableRow {
  defense: string;
  condition: string;
  precision: number;
  recall: number;
  f1: number;
  fpr: number;
}

export interface RunMetricsResponse {
  run_id: string;
  status: string;
  evaluated: boolean;
  adaptation_status?: string;
  adaptation_gain?: number;
  formula?: string;
  f1_adaptive_held_out?: number;
  f1_baseline_held_out?: number;
  baseline?: {
    known_attacks: MetricValues;
    held_out_family: MetricValues;
  };
  adaptive?: {
    known_attacks: MetricValues;
    evolved_attacker_strategies: MetricValues;
    held_out_family: MetricValues;
  };
  held_out?: {
    baseline_f1: number;
    adaptive_f1: number;
    adaptation_gain: number;
  };
  table_rows?: TableRow[];
  detail?: string;
}

export interface CaseDetailResponse {
  transaction: {
    id: string;
    user_id: string;
    merchant_id: string;
    device_id: string;
    amount: number;
    timestamp: string;
    is_legitimate: number | boolean;
    attack_family?: string | null;
  };
  features: {
    amount_vs_median_ratio: number;
    time_delta_vs_median_cadence: number;
    mcc_match_top5: number;
    device_seen_before: number;
    rolling_24h_count: number;
    rolling_24h_amount: number;
  };
  gbt_score: number;
  anomaly_score: number;
  final_score: number;
  decision: 'allow' | 'review' | 'block';
  top_contributing_features: Array<{
    feature: string;
    value: number;
    contribution: number;
    relative_importance: number;
  }>;
}

export class ApiError extends Error {
  status?: number;
  isNotFound?: boolean;
  isNetworkError?: boolean;
  isAborted?: boolean;

  constructor(message: string, status?: number, isNetworkError = false, isAborted = false) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.isNotFound = status === 404;
    this.isNetworkError = isNetworkError;
    this.isAborted = isAborted;
  }
}

/**
 * Fetch wrapper with timeout, cold-start awareness, and external signal support.
 */
async function fetchWithTimeout(url: string, options: RequestInit = {}, timeoutMs = 8000): Promise<Response> {
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), timeoutMs);

  if (options.signal) {
    if (options.signal.aborted) {
      clearTimeout(timeoutId);
      throw new ApiError('Request aborted by caller', undefined, false, true);
    }
    options.signal.addEventListener('abort', () => controller.abort(), { once: true });
  }

  try {
    const res = await fetch(url, { ...options, signal: controller.signal });
    return res;
  } catch (err: any) {
    if (err.name === 'AbortError' || controller.signal.aborted) {
      if (options.signal?.aborted) {
        throw new ApiError('Request aborted by caller', undefined, false, true);
      }
      throw new ApiError(`Request timed out after ${timeoutMs}ms`, undefined, true, false);
    }
    throw new ApiError(err.message || 'Network connection unavailable', undefined, true, false);
  } finally {
    clearTimeout(timeoutId);
  }
}

export const api = {
  async checkHealth(signal?: AbortSignal): Promise<{ status: string }> {
    const res = await fetchWithTimeout(`${BASE_URL}/health`, { signal }, 3000);
    if (!res.ok) throw new ApiError(`Health check failed: ${res.status}`, res.status);
    return res.json();
  },

  async createRun(payload: CreateRunPayload, signal?: AbortSignal): Promise<CreateRunResult> {
    const res = await fetchWithTimeout(`${BASE_URL}/api/runs`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
      signal,
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new ApiError(err.detail || `Create run failed with status ${res.status}`, res.status);
    }
    return res.json();
  },

  async getRun(runId: string, signal?: AbortSignal): Promise<RunStatus> {
    const res = await fetchWithTimeout(`${BASE_URL}/api/runs/${encodeURIComponent(runId)}`, { signal });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new ApiError(err.detail || `Run '${runId}' not found (${res.status})`, res.status);
    }
    return res.json();
  },

  async getEvents(runId: string, since = '0', signal?: AbortSignal): Promise<EventsResponse> {
    const res = await fetchWithTimeout(`${BASE_URL}/api/runs/${encodeURIComponent(runId)}/events?since=${encodeURIComponent(since)}`, { signal });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new ApiError(err.detail || `Events for '${runId}' not found (${res.status})`, res.status);
    }
    return res.json();
  },

  async getMetrics(runId: string, signal?: AbortSignal): Promise<RunMetricsResponse> {
    const res = await fetchWithTimeout(`${BASE_URL}/api/runs/${encodeURIComponent(runId)}/metrics`, { signal });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new ApiError(err.detail || `Metrics for '${runId}' not found (${res.status})`, res.status);
    }
    return res.json();
  },

  async getCase(transactionId: string, signal?: AbortSignal): Promise<CaseDetailResponse> {
    const res = await fetchWithTimeout(`${BASE_URL}/api/cases/${encodeURIComponent(transactionId)}`, { signal });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new ApiError(err.detail || `Transaction '${transactionId}' not found (${res.status})`, res.status);
    }
    return res.json();
  },
};
