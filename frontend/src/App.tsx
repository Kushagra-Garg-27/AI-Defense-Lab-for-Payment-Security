/**
 * Aegis Loop — Application Shell (T18, T25)
 *
 * 6-screen navigation shell with sidebar.
 * Includes dedicated Experiment Mode (T25) with persistent "NOT THE JUDGED WALKTHROUGH" isolation.
 *
 * The polling hook (useEventsPoll) is instantiated HERE and its data is
 * passed down to live screens:
 *   1. Executive Overview
 *   2. Attack Lab / Live Simulation
 *   3. Defense Center
 *   4. Experiment Mode
 */

import { useState, useCallback, useEffect, useRef, lazy, Suspense } from 'react';
import './index.css';

import { useEventsPoll } from './api/useEventsPoll';
import { api } from './api/client';
import type { RunStatus } from './api/client';

import { ExecutiveOverview } from './screens/ExecutiveOverview';
import { AttackLab } from './screens/AttackLab';
import { DefenseCenter } from './screens/DefenseCenter';
import { CaseInvestigation } from './screens/CaseInvestigation';
import { EvaluationMetrics } from './screens/EvaluationMetrics';
import { ExperimentMode } from './screens/ExperimentMode';
import { fadeInUp } from './lib/animations';

// Lazy-load Three.js to avoid blocking initial render
const ThreeBackground = lazy(() =>
  import('./components/three/ThreeBackground').then(m => ({ default: m.ThreeBackground }))
);

export type ScreenId =
  | 'executive-overview'
  | 'attack-lab'
  | 'defense-center'
  | 'case-investigation'
  | 'evaluation-metrics'
  | 'experiment-mode';

interface NavItem {
  id: ScreenId;
  code: string;
  label: string;
  live: boolean;
  category?: 'primary' | 'experiment';
  icon: string;
}

const NAV_ITEMS: NavItem[] = [
  { id: 'executive-overview',  code: '01', label: 'Executive Overview',           live: true,  category: 'primary', icon: '◉' },
  { id: 'attack-lab',          code: '02', label: 'Attack Lab / Live Simulation', live: true,  category: 'primary', icon: '⚔' },
  { id: 'defense-center',      code: '03', label: 'Defense Center',               live: false, category: 'primary', icon: '⛊' },
  { id: 'case-investigation',  code: '04', label: 'Case Investigation',           live: false, category: 'primary', icon: '⊡' },
  { id: 'evaluation-metrics',  code: '05', label: 'Evaluation & Metrics',         live: false, category: 'primary', icon: '⊞' },
  { id: 'experiment-mode',     code: '06', label: 'Experiment Mode',             live: true,  category: 'experiment', icon: '⚗' },
];

const THREE_VARIANTS: Record<ScreenId, 'default' | 'attack' | 'defense' | 'subtle'> = {
  'executive-overview': 'default',
  'attack-lab': 'attack',
  'defense-center': 'defense',
  'case-investigation': 'subtle',
  'evaluation-metrics': 'subtle',
  'experiment-mode': 'default',
};

function App() {
  const [activeScreen, setActiveScreen] = useState<ScreenId>('executive-overview');
  const [activeRunId, setActiveRunId] = useState<string | null>(null);
  const [selectedTransactionId, setSelectedTransactionId] = useState<string | null>(null);
  const [activeRunStatus, setActiveRunStatus] = useState<RunStatus | null>(null);

  const screenBodyRef = useRef<HTMLDivElement>(null);

  // ─── Fetch Active Run Mode/Status (Only polls while running/queued) ────────
  useEffect(() => {
    if (!activeRunId) {
      setActiveRunStatus(null);
      return;
    }

    let isMounted = true;
    let timer: ReturnType<typeof setInterval> | null = null;
    const abortController = new AbortController();

    const fetchRunMeta = async () => {
      try {
        const meta = await api.getRun(activeRunId, abortController.signal);
        if (!isMounted) return;
        setActiveRunStatus(meta);

        if (meta.status === 'completed' || meta.status === 'failed') {
          if (timer) {
            clearInterval(timer);
            timer = null;
          }
        } else if (!timer) {
          timer = setInterval(fetchRunMeta, 2000);
        }
      } catch (err: any) {
        if (!isMounted || err.isAborted) return;
      }
    };

    fetchRunMeta();

    return () => {
      isMounted = false;
      if (timer) clearInterval(timer);
      abortController.abort();
    };
  }, [activeRunId]);

  // ─── Polling hook: instantiated once, used by live/monitoring screens ──────
  const isLiveScreen =
    activeScreen === 'executive-overview' ||
    activeScreen === 'attack-lab' ||
    activeScreen === 'defense-center' ||
    activeScreen === 'experiment-mode';
  const isRunActive = activeRunId !== null;
  const isRunCompleted = activeRunStatus?.status === 'completed' || activeRunStatus?.status === 'failed';

  const {
    events,
    isPolling,
    adaptationStatus,
    connectionWarning,
    clearEvents,
  } = useEventsPoll({
    runId: activeRunId,
    isActive: isLiveScreen && isRunActive,
    intervalMs: 500,
    isRunCompleted,
  });

  // ─── Transaction selection: Attack Lab → Case Investigation ──────
  const handleSelectTransaction = useCallback((transactionId: string) => {
    setSelectedTransactionId(transactionId);
    setActiveScreen('case-investigation');
  }, []);

  // ─── Run selection handler ─────────────────────────────────────────
  const handleSelectRun = useCallback((runId: string) => {
    setActiveRunId(runId);
  }, []);

  // ─── Page transition animation ──────
  useEffect(() => {
    if (screenBodyRef.current) {
      fadeInUp(screenBodyRef.current, 0.05);
    }
  }, [activeScreen]);

  // ─── Screen title for the header ──────
  const activeNavItem = NAV_ITEMS.find((n) => n.id === activeScreen)!;
  const isExperimentActive = activeScreen === 'experiment-mode' || activeRunStatus?.mode === 'experiment';

  return (
    <div className="app-layout">
      {/* ═══ Three.js Background ═══ */}
      <Suspense fallback={null}>
        <ThreeBackground variant={THREE_VARIANTS[activeScreen]} />
      </Suspense>

      {/* ═══ Sidebar Navigation ═══ */}
      <aside className="sidebar">
        <div className="sidebar-brand">
          <div className="brand-badge mono">AEGIS LOOP</div>
          <h1>Payment Defense</h1>
          <div className="subtitle mono">Adaptive Intelligence Infrastructure</div>
        </div>

        <nav className="sidebar-nav">
          <div className="nav-group-label mono">SYSTEM WORKSPACES</div>
          {NAV_ITEMS.map((item) => (
            <div
              key={item.id}
              className={`nav-item ${activeScreen === item.id ? 'active' : ''} ${item.category === 'experiment' ? 'nav-item-experiment' : ''}`}
              onClick={() => setActiveScreen(item.id)}
              role="button"
              tabIndex={0}
              onKeyDown={(e) => { if (e.key === 'Enter') setActiveScreen(item.id); }}
              aria-current={activeScreen === item.id ? 'page' : undefined}
            >
              <span className="nav-num mono">{item.code}</span>
              <span className="nav-label">{item.label}</span>
              {item.live && isPolling && <span className="nav-live-dot" title="Live streaming" />}
            </div>
          ))}
        </nav>

        <div className="sidebar-footer mono">
          <div className="footer-line">AEGIS LOOP // v0.1.0</div>
          <div className="footer-sub">Payment Network Defense</div>
        </div>
      </aside>

      {/* ═══ Main Content Area ═══ */}
      <main className="main-content">
        <header className="main-header">
          <div className="header-title-group">
            <h2>{activeNavItem.label}</h2>
            {/* ═══ T25 Persistent Disclaimer: Active in Experiment Mode & Runs ═══ */}
            {isExperimentActive && (
              <span className="experiment-badge-header mono" title="Non-judged parameter exploration mode">
                NOT THE JUDGED WALKTHROUGH
              </span>
            )}
          </div>

          <div className="header-status">
            {isPolling && (
              <>
                <span className="status-dot" />
                <span>Polling live</span>
              </>
            )}
            {connectionWarning && (
              <span style={{ color: 'var(--accent-amber)', fontSize: '0.75rem' }}>
                ⚠ {connectionWarning}
              </span>
            )}
            {!isPolling && !activeRunId && (
              <span>No active run</span>
            )}
          </div>
        </header>

        <div className="screen-body" ref={screenBodyRef} key={activeScreen}>
          {/* ═══ Live Screens (receive polling data) ═══ */}
          {activeScreen === 'executive-overview' && (
            <ExecutiveOverview
              activeRunId={activeRunId}
              onSelectRun={handleSelectRun}
              events={events}
              isPolling={isPolling}
              adaptationStatus={adaptationStatus}
              connectionWarning={connectionWarning}
              clearEvents={clearEvents}
            />
          )}

          {activeScreen === 'attack-lab' && (
            <AttackLab
              activeRunId={activeRunId}
              onSelectRun={handleSelectRun}
              events={events}
              isPolling={isPolling}
              adaptationStatus={adaptationStatus}
              connectionWarning={connectionWarning}
              clearEvents={clearEvents}
              onSelectTransaction={handleSelectTransaction}
            />
          )}

          {/* ═══ Static Screens (no polling) ═══ */}
          {activeScreen === 'defense-center' && (
            <DefenseCenter activeRunId={activeRunId} events={events} />
          )}

          {activeScreen === 'case-investigation' && (
            <CaseInvestigation transactionId={selectedTransactionId} />
          )}

          {activeScreen === 'evaluation-metrics' && (
            <EvaluationMetrics activeRunId={activeRunId} onSelectRun={handleSelectRun} />
          )}

          {/* ═══ T25: Dedicated Experiment Mode ═══ */}
          {activeScreen === 'experiment-mode' && (
            <ExperimentMode
              activeRunId={activeRunId}
              onSelectRun={handleSelectRun}
              events={events}
              isPolling={isPolling}
              adaptationStatus={adaptationStatus}
              connectionWarning={connectionWarning}
              clearEvents={clearEvents}
            />
          )}
        </div>
      </main>
    </div>
  );
}

export default App;
