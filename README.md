# HEMS Dashboard

A hybrid Home Energy Management System (HEMS) research dashboard. A Vite + React
frontend (recharts) is served by a FastAPI backend that also exposes a live
battery-dispatch simulation API. Everything runs on one port (8000) and is
exposed publicly via a single Cloudflare Tunnel.

```
hems-project/
├── hems-frontend/      Vite + React app (built into hems-backend/dist)
├── hems-backend/       FastAPI: /health /household-range /simulate /explain + static dist/
│   ├── main.py
│   ├── data_config.py
│   ├── agent_loader.py     checkpoint loading + inference (Tianshou v1.2.0)
│   ├── hems_env.py         Gymnasium environment
│   ├── agents/  -> ../agent       45 forecast-aware checkpoints ({AGENT}-{seed}.pt)
│   ├── data/    -> ../data        full_dataset.csv (Ausgrid, 30-min intervals)
│   └── dist/               built React app (created by `npm run build`)
├── setup_tunnel.sh
└── README.md
```

> Node note: the frontend build needs Node 18+. This machine has it via nvm
> (`nvm use 22`). The system default `node` is v16, which Vite will reject.

## First-time setup

### 1. Build the frontend
```bash
cd hems-frontend
nvm use 22          # or any Node >= 18
npm install
npm run build       # outputs to ../hems-backend/dist/
```

### 2. Install Python dependencies
```bash
cd hems-backend
pip install -r requirements.txt
```

### 3. (Optional) enable model-generated explanations
The `/explain` endpoint streams a natural-language summary of each simulation.
Without a key it returns a deterministic fallback summary.
```bash
echo 'ANTHROPIC_API_KEY=sk-ant-...' > hems-backend/.env
# optional: ANTHROPIC_MODEL=claude-sonnet-4-6   (default)
```

### 4. Set up the Cloudflare Tunnel (once only)
```bash
chmod +x setup_tunnel.sh
./setup_tunnel.sh
```

## Running locally (dev mode with hot reload)
```bash
cd hems-frontend && nvm use 22 && npm run dev    # React dev server on :5173, proxies API to :8000
cd hems-backend  && uvicorn main:app --reload --port 8000
```

## Running for public access
```bash
cd hems-frontend && npm run build                # rebuild after any frontend change
cd hems-backend  && uvicorn main:app --host 0.0.0.0 --port 8000
cloudflared tunnel run hems-twin                 # in a separate terminal
```

## Rebuild after frontend changes
```bash
cd hems-frontend && npm run build
# No need to restart uvicorn — FastAPI serves dist/ directly.
```

## Notes
- API routes are declared before the StaticFiles mount, so they take priority.
- During `npm run dev` the Vite proxy handles `/simulate`, `/health`, `/explain`,
  `/household-range` — no CORS config needed. After build everything is same-origin.
- The 962 MB Ausgrid CSV is loaded into memory once on the first `/household-range`
  or `/simulate` call (`get_df()`), then cached.
- Forecast style is per-agent: `I-*` agents use interval observations (obs_dim 168),
  `V-*` and `N-*` use point observations (obs_dim 104). `agent_loader.py` handles this.
- Loaded policies are cached in `agent_loader._policy_cache` to avoid reloading
  checkpoints on every request.
- All dashboard chart data (Overview/Household/Clusters/Robustness) is baked into
  `hems-frontend/src/data/dashboardData.js`; the frontend never reads CSVs at runtime.
  Only the Digital Twin tab calls the backend.
```
