from fastapi import APIRouter, Depends
from fastapi.responses import HTMLResponse

from app.dependencies import get_load_service, get_metrics_service
from app.models.admin import LoadUpdate
from app.models.rate_limit import LoadState
from app.services.load import LoadService
from app.services.metrics import MetricsService

router = APIRouter(tags=["admin"])


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/admin/load", response_model=LoadState)
async def get_load(load_service: LoadService = Depends(get_load_service)) -> LoadState:
    return await load_service.get_load()


@router.post("/admin/load", response_model=LoadState)
async def set_load(payload: LoadUpdate, load_service: LoadService = Depends(get_load_service)) -> LoadState:
    return await load_service.set_load(payload.cpu, payload.memory)


@router.post("/admin/load/jitter", response_model=LoadState)
async def jitter_load(load_service: LoadService = Depends(get_load_service)) -> LoadState:
    return await load_service.jitter()


@router.get("/admin/metrics")
async def metrics(metrics_service: MetricsService = Depends(get_metrics_service)) -> dict:
    return await metrics_service.snapshot()


@router.get("/dashboard", response_class=HTMLResponse)
async def dashboard() -> str:
    return """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Smart API Rate Limits</title>
  <style>
    body { margin: 0; font-family: system-ui, sans-serif; background: #f6f7f9; color: #111827; }
    header { padding: 18px 24px; background: #111827; color: #fff; }
    main { padding: 20px; display: grid; gap: 16px; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); }
    section { background: #fff; border: 1px solid #dde1e7; border-radius: 8px; padding: 16px; }
    h1 { margin: 0; font-size: 20px; }
    h2 { margin: 0 0 12px; font-size: 15px; }
    pre { white-space: pre-wrap; overflow: auto; font-size: 12px; }
    .metric { font-size: 30px; font-weight: 700; margin: 6px 0; }
    button { border: 0; border-radius: 6px; padding: 9px 12px; background: #2563eb; color: #fff; cursor: pointer; }
  </style>
</head>
<body>
  <header><h1>Smart API Rate Limit Allocation</h1></header>
  <main>
    <section><h2>Total Requests</h2><div id="total" class="metric">0</div></section>
    <section><h2>Allowed</h2><div id="allowed" class="metric">0</div></section>
    <section><h2>Blocked</h2><div id="blocked" class="metric">0</div></section>
    <section><h2>System Load</h2><pre id="load">{}</pre><button onclick="jitter()">Jitter Load</button></section>
    <section style="grid-column: 1 / -1"><h2>Recent Decisions</h2><pre id="recent">[]</pre></section>
  </main>
  <script>
    async function refresh() {
      const [metrics, load] = await Promise.all([fetch('/admin/metrics').then(r => r.json()), fetch('/admin/load').then(r => r.json())]);
      const counters = metrics.counters || {};
      document.getElementById('total').textContent = counters.total || 0;
      document.getElementById('allowed').textContent = counters.allowed || 0;
      document.getElementById('blocked').textContent = counters.blocked || 0;
      document.getElementById('load').textContent = JSON.stringify(load, null, 2);
      document.getElementById('recent').textContent = JSON.stringify(metrics.recent || [], null, 2);
    }
    async function jitter() { await fetch('/admin/load/jitter', { method: 'POST' }); refresh(); }
    refresh(); setInterval(refresh, 2000);
  </script>
</body>
</html>
"""
