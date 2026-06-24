"""HEMS hybrid dashboard backend.

Serves the built React app (dist/) and the simulation API on a single port.
API routes are declared BEFORE the StaticFiles mount so they take priority.
"""

import json
import logging
import os
import time
from datetime import datetime, timedelta

import pandas as pd
from fastapi import FastAPI, Query, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from data_config import (
    DATE_DATASET_START, hh_role, hh_cluster, date_period,
)

# Configure logging once. Prefer `logger.info(...)` over print() — it shows in the
# uvicorn terminal with timestamps and respects --log-level / redirect to a file.
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("hems")

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

app = FastAPI(title="HEMS Digital Twin")


@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Log every API request: method, path, status code and duration."""
    t0 = time.perf_counter()
    logger.info("→ %s %s", request.method, request.url.path)
    response = await call_next(request)
    dt_ms = (time.perf_counter() - t0) * 1000
    logger.info("← %s %s %s (%.1f ms)", request.method, request.url.path,
                response.status_code, dt_ms)
    return response


DATA_PATH = os.path.join(os.path.dirname(__file__), "data", "full_dataset.csv")
HORIZON_STEPS = 32          # 16h forecast horizon at 30-min steps
STEPS_PER_DAY = 48
DT_HOURS = 0.5

# Cache the dataset in memory on first load.
_df: pd.DataFrame | None = None
logger.info("backend initialised")


def get_df() -> pd.DataFrame:
    """Load the Ausgrid dataset once. Columns: customer_id, dt, load, pv, price."""
    global _df
    if _df is None:
        df = pd.read_csv(
            DATA_PATH,
            usecols=["customer_id", "dt", "load", "pv", "price"],
            parse_dates=["dt"],
        )
        df["customer_id"] = pd.to_numeric(df["customer_id"], errors="coerce").astype("Int64")
        df = df.dropna(subset=["customer_id"]).copy()
        df["customer_id"] = df["customer_id"].astype(int)
        _df = df
    return _df


# ── API routes (defined BEFORE the static mount) ──

@app.get("/health")
async def health():
    return {"status": "ok", "timestamp": datetime.utcnow().isoformat()}


@app.get("/household-range")
async def household_range(id: int = Query(...)):
    """Return the available date range for a given household."""
    df = get_df()
    hh = df[df["customer_id"] == id]
    if hh.empty:
        return {"min_date": DATE_DATASET_START, "max_date": DATE_DATASET_START}
    return {
        "min_date": hh["dt"].min().strftime("%Y-%m-%d"),
        "max_date": hh["dt"].max().strftime("%Y-%m-%d"),
        "role": hh_role(id),
        "cluster": hh_cluster(id),
    }


class SimulateRequest(BaseModel):
    household_id: int
    start_date: str          # YYYY-MM-DD
    n_days: int = 1          # 1–30
    agent: str = "I-TD3"
    seed: int = 1            # 1–5
    error_type: str = "none"
    error_pct: float = 0.0


def summarise_habit(load, pv, dispatch, rates):
    """Compact 'usage habit + battery action' summary from the rollout timelines,
    so /explain can describe THIS household concretely. Energy in kWh (each step is
    DT_HOURS long); TOU tier inferred from the per-step price."""
    total_load = sum(load) * DT_HOURS
    if total_load <= 0:
        return {"peak_load_pct": 0.0, "solar_cover_pct": 0.0,
                "charge_offpeak_kwh": 0.0, "discharge_peak_kwh": 0.0, "total_load_kwh": 0.0}
    peak_load = sum(l for l, r in zip(load, rates) if r >= 0.45) * DT_HOURS
    solar = sum(pv) * DT_HOURS
    charge_off = sum(d for d, r in zip(dispatch, rates) if d > 0 and r <= 0.27) * DT_HOURS
    discharge_pk = sum(-d for d, r in zip(dispatch, rates) if d < 0 and r >= 0.45) * DT_HOURS
    return {
        "peak_load_pct":      round(peak_load / total_load * 100, 1),
        "solar_cover_pct":    round(solar / total_load * 100, 1),
        "charge_offpeak_kwh": round(charge_off, 2),
        "discharge_peak_kwh": round(discharge_pk, 2),
        "total_load_kwh":     round(total_load, 2),
    }


@app.post("/simulate")
async def simulate(req: SimulateRequest):
    df = get_df()

    # ── 1. Filter household + take a window from start_date with forecast lookahead ──
    start = pd.Timestamp(req.start_date)
    hh = (
        df[df["customer_id"] == req.household_id]
        .sort_values("dt")
        .reset_index(drop=True)
    )
    if hh.empty:
        return {"error": f"No data found for household {req.household_id}"}

    pos = hh["dt"].searchsorted(start, side="left")
    window = hh.iloc[pos:].reset_index(drop=True)

    max_episode = len(window) - (HORIZON_STEPS + 1)
    if max_episode <= 0:
        return {"error": f"Not enough data after {req.start_date} for household {req.household_id}"}

    episode_len = min(req.n_days * STEPS_PER_DAY, max_episode)

    # ── 2. Build env (correct forecast style for the agent) + load checkpoint ──
    # Heavy imports (torch/tianshou) are deferred to here so /health and
    # /household-range stay importable without the ML stack installed.
    from agent_loader import build_sim_env, load_policy, get_action

    try:
        policy = load_policy(req.agent, req.seed)
    except Exception as exc:  # noqa: BLE001
        return {"error": f"Failed to load agent {req.agent} seed {req.seed}: {exc}"}

    env = build_sim_env(
        df=window,
        agent=req.agent,
        customer_id=req.household_id,
        error_type=req.error_type,
        error_pct=req.error_pct,
        episode_len_steps=episode_len,
    )
    obs, _ = env.reset()

    # ── 3. Run the rollout ──
    soc_timeline, dispatch_timeline, tou_rates = [], [], []
    load_timeline, pv_timeline = [], []
    grid_costs, baseline_costs = [], []

    for step_idx in range(episode_len):
        action = get_action(policy, obs)
        obs, reward, terminated, truncated, info = env.step(action)

        soc_timeline.append(round(float(info["soc"]), 4))
        # action_mapped_kw: + = charge, - = discharge
        logger.debug("step %d info=%s", step_idx, info)
        dispatch_timeline.append(round(float(info["action_mapped_kw"]), 3))
        tou_rates.append(round(float(info["price"]), 4))
        load_timeline.append(round(float(info["load_kw"]), 3))
        pv_timeline.append(round(float(info["pv_kw"]), 3))
        grid_costs.append(float(info["cost"]))

        # No-battery baseline: pay for net import at the spot price, no battery.
        net = float(info["load_kw"]) - float(info["pv_kw"])
        baseline_costs.append(max(0.0, net) * float(info["price"]) * DT_HOURS)

        if terminated or truncated:
            break

    # ── 4. Costs ──
    n_steps = len(soc_timeline)
    actual_days = max(n_steps / STEPS_PER_DAY, 1e-9)
    annual_factor = 365.0 / actual_days

    period_cost = round(sum(grid_costs), 4)
    baseline_period = round(sum(baseline_costs), 4)
    annual_cost = round(period_cost * annual_factor, 2)
    baseline_annual = round(baseline_period * annual_factor, 2)
    saving_pct = (
        round((baseline_annual - annual_cost) / baseline_annual * 100, 2)
        if baseline_annual > 0 else 0.0
    )

    return {
        "household_id": req.household_id,
        "household_role": hh_role(req.household_id),
        "household_cluster": hh_cluster(req.household_id),
        "start_date": req.start_date,
        "n_days": req.n_days,
        "period": date_period(req.start_date),
        "agent": req.agent,
        "seed": req.seed,
        "error_type": req.error_type,
        "error_pct": req.error_pct,
        "n_steps": n_steps,
        "period_cost": period_cost,
        "annual_cost": annual_cost,
        "baseline_annual": baseline_annual,
        "saving_pct": saving_pct,
        "soc_timeline": soc_timeline,
        "dispatch_timeline": dispatch_timeline,
        "tou_rates": tou_rates,
        "load_timeline": load_timeline,
        "pv_timeline": pv_timeline,
        "habit": summarise_habit(load_timeline, pv_timeline, dispatch_timeline, tou_rates),
    }


class ExplainRequest(BaseModel):
    household_id: int
    household_role: str
    period: str
    agent: str
    seed: int
    annual_cost: float
    saving_pct: float
    error_type: str
    error_pct: float
    n_days: int
    start_date: str
    # Usage-habit summary from /simulate (defaulted so older callers still work).
    peak_load_pct: float = 0.0
    solar_cover_pct: float = 0.0
    charge_offpeak_kwh: float = 0.0
    discharge_peak_kwh: float = 0.0
    total_load_kwh: float = 0.0
    # Which explanation engine to use: "ollama" | "claude" | "" (auto/priority).
    engine: str = ""
    # For engine="ollama": which local model (must be in OLLAMA_MODEL_CHOICES).
    model: str = ""


EXPLAIN_SYSTEM = (
    "You are an energy-systems research assistant explaining the result of a "
    "home battery (HEMS) reinforcement-learning simulation to a researcher.\n\n"
    "Key domain vocabulary:\n"
    "- TOU pricing: time-of-use tariff — peak (15:30–21:00, ~0.50 AUD/kWh) costs most; "
    "the battery should charge during cheap off-peak hours (10:30–14:00, ~0.23 AUD/kWh) "
    "and discharge at peak to cut the bill.\n"
    "- Agents: R-* = reactive (no forecast); V-* = vanilla point forecast; "
    "N-* = noise-robust point forecast; I-* = interval forecast (highest information). "
    "TD3 / SAC / DDPG are the RL algorithms.\n"
    "- Saving % = (no-battery cost − agent cost) / no-battery cost × 100.\n"
    "- Train/val period results may be optimistic because the agent was trained on that data.\n"
    "- Forecast error (noise/bias/drift at X%) degrades point-forecast agents more than "
    "R-* (no forecast) or I-* (interval forecast).\n\n"
    "Rules: In 3-5 sentences for a researcher, (1) characterise this household's usage habit from "
    "the peak-load share and solar-coverage figures, (2) explain how the agent cut the bill by "
    "charging the battery in cheap off-peak hours and discharging during the expensive peak, citing "
    "the kWh shifted, and (3) end with one actionable takeaway (e.g. whether a higher-information "
    "agent or more solar self-use would help). Stay grounded in the given numbers; do not invent "
    "figures. Flag if the household is 'train' set or the period is 'train'/'val'."
)

# Optional local LLM via Ollama (used when ANTHROPIC_API_KEY is not set).
OLLAMA_URL = os.environ.get("OLLAMA_URL", "").rstrip("/")
# Local models offered in the explanation selector (first = default). Note: the
# name is OLLAMA_MODEL_CHOICES, not OLLAMA_MODELS — the latter is reserved by
# Ollama for the model storage directory.
OLLAMA_MODEL_CHOICES = [
    m.strip()
    for m in os.environ.get("OLLAMA_MODEL_CHOICES", "qwen2.5:7b,qwen3.5:9b").split(",")
    if m.strip()
]
OLLAMA_DEFAULT_MODEL = OLLAMA_MODEL_CHOICES[0] if OLLAMA_MODEL_CHOICES else "qwen2.5:7b"


def _source_headers(source: str) -> dict[str, str]:
    """Header telling the frontend which engine produced the explanation.
    Exposed for CORS so it stays readable behind a cross-origin tunnel."""
    return {
        "X-Explain-Source": source,
        "Access-Control-Expose-Headers": "X-Explain-Source",
    }


def _fallback_stream(req: ExplainRequest):
    msg = (
        f"Household {req.household_id} ({req.household_role} set) simulated with "
        f"{req.agent} seed {req.seed} over {req.n_days} day(s) from {req.start_date} "
        f"({req.period} period): annualised cost AUD {req.annual_cost:.0f}, "
        f"saving {req.saving_pct:.1f}% vs no-battery. "
        f"Forecast error: {req.error_type} at {req.error_pct}%. "
    )
    if req.household_role == "train" or req.period in ("train", "val"):
        msg += "Note: this configuration overlaps training/validation data, so the saving may be optimistic. "
    msg += "(Set ANTHROPIC_API_KEY or OLLAMA_URL to enable a model-generated explanation.)"
    for word in msg.split():
        yield word + " "


def _ollama_stream(user_msg: str, model: str):
    """Stream tokens from a locally running Ollama model."""
    import httpx
    url = f"{OLLAMA_URL}/api/chat"
    payload = {
        "model": model,
        "stream": True,
        # Disable chain-of-thought for thinking models (e.g. Qwen3.x) so the panel
        # gets the answer, not <think> traces. Ignored by non-thinking models.
        "think": False,
        "messages": [
            {"role": "system", "content": EXPLAIN_SYSTEM},
            {"role": "user",   "content": user_msg},
        ],
        "options": {"num_predict": 400},
    }
    try:
        # Generous read timeout: on CPU the first token can take >60 s for a 7B model
        # (prompt eval, plus model load if it was evicted); inter-token gaps are small.
        timeout = httpx.Timeout(300.0, connect=10.0)
        with httpx.Client(timeout=timeout) as client:
            with client.stream("POST", url, json=payload) as resp:
                for line in resp.iter_lines():
                    if not line:
                        continue
                    chunk = json.loads(line)
                    if chunk.get("error"):
                        yield f"(Ollama: {chunk['error']})"
                        break
                    token = chunk.get("message", {}).get("content", "")
                    if token:
                        yield token
                    if chunk.get("done"):
                        break
    except Exception as exc:  # noqa: BLE001
        yield f"(Ollama unavailable: {exc})"


@app.get("/models")
async def models():
    """List the explanation engines the frontend selector can offer. Default is the
    local Ollama model when available (free), otherwise Claude."""
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    engines = []
    if OLLAMA_URL:
        for m in OLLAMA_MODEL_CHOICES:
            engines.append({"id": f"ollama:{m}", "label": f"Local — {m}",
                            "engine": "ollama", "model": m})
    if api_key:
        cmodel = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-6")
        engines.append({"id": "claude", "label": f"Claude — {cmodel}",
                        "engine": "claude", "model": cmodel})
    if OLLAMA_URL and OLLAMA_MODEL_CHOICES:
        default = f"ollama:{OLLAMA_DEFAULT_MODEL}"
    elif api_key:
        default = "claude"
    else:
        default = "fallback"
    return {"engines": engines, "default": default}


@app.post("/explain")
async def explain(req: ExplainRequest):
    user_msg = (
        f"Simulation result:\n"
        f"- Household: {req.household_id} ({req.household_role} set)\n"
        f"- Agent: {req.agent}, seed {req.seed}\n"
        f"- Window: {req.n_days} day(s) from {req.start_date} ({req.period} period)\n"
        f"- Annualised cost: AUD {req.annual_cost:.0f}\n"
        f"- Saving vs no-battery: {req.saving_pct:.1f}%\n"
        f"- Forecast error injected: {req.error_type} at {req.error_pct}%\n"
    )
    if req.total_load_kwh > 0:
        user_msg += (
            f"- Usage habit: {req.peak_load_pct:.0f}% of demand falls in the expensive peak window; "
            f"rooftop solar covers ~{req.solar_cover_pct:.0f}% of total consumption.\n"
            f"- Battery action: charged {req.charge_offpeak_kwh:.1f} kWh in cheap off-peak hours and "
            f"discharged {req.discharge_peak_kwh:.1f} kWh during peak (the load-shifting that cuts the bill).\n"
        )
    user_msg += "Explain what this means for the researcher."

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    model = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-6")

    # Resolve the engine: an explicit request wins; empty falls back to the
    # availability-based priority (Claude → Ollama → template).
    engine = req.engine or ("claude" if api_key else ("ollama" if OLLAMA_URL else "fallback"))

    if engine == "claude" and api_key:
        def generate():
            try:
                import anthropic
                client = anthropic.Anthropic(api_key=api_key)
                with client.messages.stream(
                    model=model,
                    max_tokens=800,
                    system=EXPLAIN_SYSTEM,
                    messages=[{"role": "user", "content": user_msg}],
                ) as stream:
                    for text in stream.text_stream:
                        yield text
            except Exception as exc:  # noqa: BLE001
                yield f"(explanation unavailable: {exc})"

        return StreamingResponse(
            generate(),
            media_type="text/plain",
            headers=_source_headers(f"Claude ({model})"),
        )

    if engine == "ollama" and OLLAMA_URL:
        omodel = req.model if req.model in OLLAMA_MODEL_CHOICES else OLLAMA_DEFAULT_MODEL
        return StreamingResponse(
            _ollama_stream(user_msg, omodel),
            media_type="text/plain",
            headers=_source_headers(f"Ollama ({omodel})"),
        )

    return StreamingResponse(
        _fallback_stream(req),
        media_type="text/plain",
        headers=_source_headers("Built-in template"),
    )


# ── Serve the built React app (AFTER the API routes) ──
_DIST = os.path.join(os.path.dirname(__file__), "dist")
if os.path.isdir(_DIST):
    app.mount("/", StaticFiles(directory=_DIST, html=True), name="static")
else:
    @app.get("/")
    async def root():
        return {"message": "Run 'npm run build' in hems-frontend to build the React app"}
