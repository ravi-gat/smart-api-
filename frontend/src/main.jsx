import React, { useEffect, useMemo, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { Activity, BarChart3, Gauge, Play, RefreshCw, ShieldAlert, SlidersHorizontal, Zap } from 'lucide-react';
import './styles.css';

const API_BASE = import.meta.env.VITE_API_BASE || 'http://localhost:8000';

const routeOptions = [
  { label: 'Login', path: '/api/login', method: 'POST', priority: 'critical' },
  { label: 'Search', path: '/api/search', method: 'GET', priority: 'normal' },
  { label: 'Analytics', path: '/api/analytics', method: 'POST', priority: 'low' },
  { label: 'Payment', path: '/api/payment', method: 'POST', priority: 'critical' }
];

function App() {
  const [metrics, setMetrics] = useState({ counters: {}, recent: [], active_users: [] });
  const [load, setLoad] = useState({ cpu: 0, memory: 0 });
  const [route, setRoute] = useState(routeOptions[1]);
  const [userId, setUserId] = useState('alice');
  const [userType, setUserType] = useState('free');
  const [burstCount, setBurstCount] = useState(12);
  const [lastResult, setLastResult] = useState(null);
  const [busy, setBusy] = useState(false);

  const counters = metrics.counters || {};
  const blocked = Number(counters.blocked || 0);
  const allowed = Number(counters.allowed || 0);
  const total = Number(counters.total || 0);
  const blockRate = total ? Math.round((blocked / total) * 100) : 0;

  const recentBlocked = useMemo(
    () => (metrics.recent || []).filter((item) => item.status === 'blocked').slice(0, 8),
    [metrics]
  );

  async function refresh() {
    const [metricsRes, loadRes] = await Promise.all([
      fetch(`${API_BASE}/admin/metrics`),
      fetch(`${API_BASE}/admin/load`)
    ]);
    setMetrics(await metricsRes.json());
    setLoad(await loadRes.json());
  }

  async function setServerLoad(nextLoad) {
    const res = await fetch(`${API_BASE}/admin/load`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(nextLoad)
    });
    setLoad(await res.json());
    await refresh();
  }

  async function sendOne(selectedRoute = route, selectedUserId = userId, selectedUserType = userType) {
    const res = await fetch(`${API_BASE}${selectedRoute.path}`, {
      method: selectedRoute.method,
      headers: {
        'X-User-Id': selectedUserId,
        'X-User-Type': selectedUserType
      }
    });
    const body = await res.json();
    const result = {
      status: res.status,
      retryAfter: res.headers.get('Retry-After'),
      body
    };
    setLastResult(result);
    return result;
  }

  async function runBurst() {
    setBusy(true);
    try {
      const results = [];
      for (let i = 0; i < burstCount; i += 1) {
        results.push(await sendOne());
      }
      setLastResult({
        status: 'burst complete',
        retryAfter: results.find((result) => result.retryAfter)?.retryAfter || null,
        body: {
          sent: results.length,
          allowed: results.filter((result) => result.status < 400).length,
          blocked: results.filter((result) => result.status === 429).length
        }
      });
      await refresh();
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    refresh();
    const timer = setInterval(refresh, 2000);
    return () => clearInterval(timer);
  }, []);

  return (
    <div className="app">
      <aside className="sidebar">
        <div className="brand">
          <Gauge size={24} />
          <div>
            <strong>Smart API</strong>
            <span>Dynamic allocation</span>
          </div>
        </div>
        <nav>
          <a href="#overview"><Activity size={18} /> Overview</a>
          <a href="#simulator"><Play size={18} /> Simulator</a>
          <a href="#load"><SlidersHorizontal size={18} /> Load</a>
          <a href="#events"><ShieldAlert size={18} /> Throttles</a>
        </nav>
      </aside>

      <main>
        <header className="topbar">
          <div>
            <p>Production rate allocation console</p>
            <h1>Priority-aware API traffic control</h1>
          </div>
          <button className="iconButton" onClick={refresh} title="Refresh">
            <RefreshCw size={18} />
          </button>
        </header>

        <section id="overview" className="metricsGrid">
          <Metric icon={<BarChart3 />} label="Total requests" value={total} />
          <Metric icon={<Zap />} label="Allowed" value={allowed} tone="good" />
          <Metric icon={<ShieldAlert />} label="Blocked" value={blocked} tone="bad" />
          <Metric icon={<Activity />} label="Block rate" value={`${blockRate}%`} />
        </section>

        <section className="contentGrid">
          <div id="simulator" className="panel">
            <div className="panelHeader">
              <h2>Request Simulator</h2>
              <span>{route.priority}</span>
            </div>

            <div className="formGrid">
              <label>
                User ID
                <input value={userId} onChange={(event) => setUserId(event.target.value)} />
              </label>
              <label>
                User Type
                <select value={userType} onChange={(event) => setUserType(event.target.value)}>
                  <option value="free">free</option>
                  <option value="premium">premium</option>
                  <option value="admin">admin</option>
                </select>
              </label>
              <label>
                Route
                <select
                  value={route.path}
                  onChange={(event) => setRoute(routeOptions.find((item) => item.path === event.target.value))}
                >
                  {routeOptions.map((item) => (
                    <option key={item.path} value={item.path}>{item.label} - {item.priority}</option>
                  ))}
                </select>
              </label>
              <label>
                Burst Count
                <input
                  type="number"
                  min="1"
                  max="100"
                  value={burstCount}
                  onChange={(event) => setBurstCount(Number(event.target.value))}
                />
              </label>
            </div>

            <div className="actions">
              <button onClick={async () => { setBusy(true); await sendOne(); await refresh(); setBusy(false); }} disabled={busy}>
                <Play size={16} /> Send One
              </button>
              <button className="secondary" onClick={runBurst} disabled={busy}>
                <Zap size={16} /> Run Burst
              </button>
            </div>

            <pre className="result">{JSON.stringify(lastResult || { status: 'ready' }, null, 2)}</pre>
          </div>

          <div id="load" className="panel">
            <div className="panelHeader">
              <h2>System Load</h2>
              <span>simulated</span>
            </div>
            <LoadSlider label="CPU" value={load.cpu} onChange={(value) => setServerLoad({ ...load, cpu: value })} />
            <LoadSlider label="Memory" value={load.memory} onChange={(value) => setServerLoad({ ...load, memory: value })} />
            <div className="loadPresets">
              <button className="secondary" onClick={() => setServerLoad({ cpu: 0.25, memory: 0.25 })}>Normal</button>
              <button className="secondary" onClick={() => setServerLoad({ cpu: 0.74, memory: 0.68 })}>Warm</button>
              <button className="secondary" onClick={() => setServerLoad({ cpu: 0.92, memory: 0.88 })}>High</button>
            </div>
          </div>
        </section>

        <section id="events" className="panel">
          <div className="panelHeader">
            <h2>Recent Throttled Requests</h2>
            <span>{recentBlocked.length} visible</span>
          </div>
          <div className="table">
            <div className="row head">
              <span>User</span><span>Route</span><span>Reason</span><span>Tokens</span><span>Load</span>
            </div>
            {recentBlocked.length === 0 && <div className="empty">No blocked requests yet.</div>}
            {recentBlocked.map((item, index) => (
              <div className="row" key={`${item.ts}-${index}`}>
                <span>{item.user_id}</span>
                <span>{item.route}</span>
                <span>{item.reason}</span>
                <span>{item.tokens_remaining}</span>
                <span>{Math.round(Math.max(item.load.cpu, item.load.memory) * 100)}%</span>
              </div>
            ))}
          </div>
        </section>
      </main>
    </div>
  );
}

function Metric({ icon, label, value, tone = 'neutral' }) {
  return (
    <div className={`metric ${tone}`}>
      <div className="metricIcon">{icon}</div>
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}

function LoadSlider({ label, value, onChange }) {
  const percent = Math.round((value || 0) * 100);
  return (
    <label className="slider">
      <div><span>{label}</span><strong>{percent}%</strong></div>
      <input
        type="range"
        min="0"
        max="1"
        step="0.01"
        value={value || 0}
        onChange={(event) => onChange(Number(event.target.value))}
      />
    </label>
  );
}

createRoot(document.getElementById('root')).render(<App />);
