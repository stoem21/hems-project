import { useState, useEffect, useMemo } from "react";
import {
  ComposedChart,
  Bar,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
  Legend,
  Cell,
  ReferenceLine,
  ReferenceArea,
} from "recharts";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { BACKEND_URL } from "../config";
import { useBackendHealth } from "../hooks/useBackendHealth";
import {
  TRAIN_HOUSEHOLDS,
  TEST_HOUSEHOLDS,
  ALL_HOUSEHOLDS,
  HH_META,
  SIM_ALGOS,
  ERROR_TYPES,
  DATE_DATASET_START,
  DATE_TRAIN_END,
  DATE_VAL_END,
} from "../data/dashboardData";

const SEEDS = [1, 2, 3, 4, 5];
const flat = (obj) => Object.values(obj).flat();
const TEST_FLAT = flat(TEST_HOUSEHOLDS);
const TRAIN_FLAT = flat(TRAIN_HOUSEHOLDS);
const OTHER_FLAT = ALL_HOUSEHOLDS.filter(
  (id) => !TEST_FLAT.includes(id) && !TRAIN_FLAT.includes(id),
);

const UVICORN_CMD =
  "cd hems-backend && uvicorn main:app --host 0.0.0.0 --port 8000";

// ── Time-of-use classification (NSW Ausgrid style) by hour of day ──
function touPeriod(hour) {
  if (hour >= 14 && hour < 20) return "peak";
  if ((hour >= 7 && hour < 14) || (hour >= 20 && hour < 22)) return "shoulder";
  return "offpeak";
}
const TOU_FILL = { peak: "#D85A30", shoulder: "#E3B23C", offpeak: "#888780" };
const TOU_OPACITY = { peak: 0.08, shoulder: 0.05, offpeak: 0.04 };

function buildTouAreas(nSteps, startDate) {
  if (!nSteps) return [];
  const start = new Date(`${startDate}T00:00:00`);
  const areas = [];
  let curStart = 0;
  let curPeriod = touPeriod(start.getHours());
  for (let i = 1; i <= nSteps; i++) {
    const t = new Date(start.getTime() + i * 30 * 60 * 1000);
    const p = i < nSteps ? touPeriod(t.getHours()) : null;
    if (p !== curPeriod) {
      areas.push({ x1: curStart, x2: i, period: curPeriod });
      curStart = i;
      curPeriod = p;
    }
  }
  return areas;
}

function periodBadge(dateStr) {
  if (!dateStr) return null;
  if (dateStr < DATE_TRAIN_END)
    return {
      cls: "amber",
      text: "⚠ Training period — agent has seen this data, results may be optimistic",
    };
  if (dateStr < DATE_VAL_END)
    return {
      cls: "amber",
      text: "⚠ Validation period — agent was tuned on this data",
    };
  return {
    cls: "green",
    text: "✓ Test period — held-out data, results are unbiased",
  };
}

function householdBadge(id) {
  const role = HH_META[id]?.role;
  if (role === "train")
    return {
      cls: "blue",
      text: "Training household — agent was trained on households from this cluster",
    };
  if (role === "unused")
    return { cls: "gray", text: "Unseen household — not used in any phase" };
  return null; // test households: expected use case, no badge
}

export default function DigitalTwin() {
  const online = useBackendHealth();

  const [household, setHousehold] = useState(1);
  const [maxDate, setMaxDate] = useState("");
  const [startDate, setStartDate] = useState(DATE_VAL_END); // 2012-07-01 test start
  const [nDays, setNDays] = useState(1);
  const [agent, setAgent] = useState("I-TD3");
  const [seed, setSeed] = useState(1);
  const [errorType, setErrorType] = useState("none");
  const [errorPct, setErrorPct] = useState(10);

  const isNoForecast = agent.startsWith("R-");

  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const [explanation, setExplanation] = useState("");
  const [explainSource, setExplainSource] = useState("");
  const [explaining, setExplaining] = useState(false);
  const [engine, setEngine] = useState("");
  const [engines, setEngines] = useState([]);

  // Fetch the available date range whenever the household changes.
  useEffect(() => {
    if (!online) return;
    let cancelled = false;
    fetch(`${BACKEND_URL}/household-range?id=${household}`)
      .then((r) => r.json())
      .then((d) => {
        if (!cancelled && d.max_date) setMaxDate(d.max_date);
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [household, online]);

  // Load the available explanation engines once; default to the local model.
  useEffect(() => {
    if (!online) return;
    fetch(`${BACKEND_URL}/models`)
      .then((r) => r.json())
      .then((d) => {
        setEngines(d.engines || []);
        setEngine((cur) => cur || d.default || "");
      })
      .catch(() => {});
  }, [online]);

  const hhBadge = householdBadge(household);
  const dtBadge = periodBadge(startDate);

  const chartData = useMemo(() => {
    if (!result) return [];
    return result.soc_timeline.map((soc, i) => ({
      i,
      soc,
      dispatch: result.dispatch_timeline[i],
      load: result.load_timeline[i],
      pv: result.pv_timeline[i],
      price: result.tou_rates[i],
    }));
  }, [result]);

  const touAreas = useMemo(
    () => (result ? buildTouAreas(result.n_steps, result.start_date) : []),
    [result],
  );

  async function runSimulation(e) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setResult(null);
    setExplanation("");
    setExplainSource("");
    setExplaining(false);
    try {
      const body = {
        household_id: household,
        start_date: startDate,
        n_days: nDays,
        agent,
        seed,
        error_type: isNoForecast ? "none" : errorType,
        error_pct: isNoForecast || errorType === "none" ? 0 : errorPct,
      };
      const r = await fetch(`${BACKEND_URL}/simulate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const data = await r.json();
      if (data.error) {
        setError(data.error);
        return;
      }
      setResult(data);
      streamExplanation(data);
    } catch (err) {
      setError(String(err));
    } finally {
      setLoading(false);
    }
  }

  async function streamExplanation(data, engineId = engine) {
    const sel = engines.find((e) => e.id === engineId) || {};
    setExplaining(true);
    try {
      const r = await fetch(`${BACKEND_URL}/explain`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          household_id: data.household_id,
          household_role: data.household_role,
          period: data.period,
          agent: data.agent,
          seed: data.seed,
          annual_cost: data.annual_cost,
          saving_pct: data.saving_pct,
          error_type: data.error_type,
          error_pct: data.error_pct,
          n_days: data.n_days,
          start_date: data.start_date,
          ...(data.habit || {}),
          engine: sel.engine || "",
          model: sel.model || "",
        }),
      });
      setExplainSource(r.headers.get("X-Explain-Source") || "");
      if (!r.body) {
        setExplanation(await r.text());
        return;
      }
      const reader = r.body.getReader();
      const decoder = new TextDecoder();
      let acc = "";
      for (;;) {
        const { done, value } = await reader.read();
        if (done) break;
        acc += decoder.decode(value, { stream: true });
        setExplanation(acc);
      }
    } catch {
      setExplanation("(explanation unavailable)");
    } finally {
      setExplaining(false);
    }
  }

  if (!online) {
    return (
      <div className="page">
        <h2>
          Simulation <span className="status-offline">● Backend offline</span>
        </h2>
        <div className="card">
          <p>
            The simulation backend is not reachable. Start it locally, then this
            page will reconnect automatically.
          </p>
          <div className="code-block">
            <code>{UVICORN_CMD}</code>
            <button
              className="ghost"
              onClick={() => navigator.clipboard?.writeText(UVICORN_CMD)}
            >
              Copy
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="page">
      <h2>
        Simulation{" "}
        <span className="status-online" style={{ fontSize: "0.85rem" }}>
          ● Backend online
        </span>
      </h2>
      <p className="subtitle">
        Run a live battery-dispatch simulation against a trained agent
        checkpoint.
      </p>

      <form className="card" onSubmit={runSimulation}>
        <div className="controls">
          <div className="field">
            <label htmlFor="hhsel">Household</label>
            <select
              id="hhsel"
              value={household}
              onChange={(e) => setHousehold(Number(e.target.value))}
            >
              <optgroup label={`Test households (${TEST_FLAT.length})`}>
                {TEST_FLAT.map((id) => (
                  <option key={id} value={id}>
                    HH {id} · Cluster {HH_META[id].cluster} · TEST
                  </option>
                ))}
              </optgroup>
              <optgroup label={`Train households (${TRAIN_FLAT.length})`}>
                {TRAIN_FLAT.map((id) => (
                  <option key={id} value={id}>
                    HH {id} · Cluster {HH_META[id].cluster} · TRAIN
                  </option>
                ))}
              </optgroup>
              <optgroup label={`Other households (${OTHER_FLAT.length})`}>
                {OTHER_FLAT.map((id) => (
                  <option key={id} value={id}>
                    HH {id} · unused
                  </option>
                ))}
              </optgroup>
            </select>
          </div>

          <div className="field">
            <label htmlFor="date">Start date</label>
            <input
              id="date"
              type="date"
              value={startDate}
              min={DATE_DATASET_START}
              max={maxDate || undefined}
              onChange={(e) => setStartDate(e.target.value)}
            />
          </div>

          <div className="field">
            <label htmlFor="ndays">Number of days: {nDays}</label>
            <input
              id="ndays"
              type="range"
              min={1}
              max={30}
              value={nDays}
              onChange={(e) => setNDays(Number(e.target.value))}
            />
          </div>

          <div className="field">
            <label htmlFor="agentsel">Agent</label>
            <select
              id="agentsel"
              value={agent}
              onChange={(e) => setAgent(e.target.value)}
            >
              {SIM_ALGOS.map((a) => (
                <option key={a} value={a}>
                  {a}
                </option>
              ))}
            </select>
          </div>

          <div className="field">
            <label>Seed (run)</label>
            <div className="radio-row">
              {SEEDS.map((s) => (
                <label key={s}>
                  <input
                    type="radio"
                    name="seed"
                    value={s}
                    checked={seed === s}
                    onChange={() => setSeed(s)}
                  />
                  {s}
                </label>
              ))}
            </div>
          </div>

          <div className="field" style={isNoForecast ? { opacity: 0.4, pointerEvents: "none" } : undefined}>
            <label htmlFor="errtype">
              Forecast error type{isNoForecast && " (N/A — no-forecast agent)"}
            </label>
            <select
              id="errtype"
              value={isNoForecast ? "none" : errorType}
              disabled={isNoForecast}
              onChange={(e) => setErrorType(e.target.value)}
            >
              <option value="none">none</option>
              {ERROR_TYPES.map((et) => (
                <option key={et} value={et}>
                  {et}
                </option>
              ))}
            </select>
          </div>

          <div className="field" style={isNoForecast ? { opacity: 0.4, pointerEvents: "none" } : undefined}>
            <label htmlFor="errpct">
              Severity: {isNoForecast || errorType === "none" ? "—" : `${errorPct}%`}
            </label>
            <input
              id="errpct"
              type="range"
              min={0}
              max={20}
              value={errorPct}
              disabled={isNoForecast || errorType === "none"}
              onChange={(e) => setErrorPct(Number(e.target.value))}
            />
          </div>
        </div>

        {(hhBadge || dtBadge) && (
          <div style={{ marginTop: 16 }}>
            {hhBadge && (
              <span className={`badge ${hhBadge.cls}`}>{hhBadge.text}</span>
            )}
            {dtBadge && (
              <span className={`badge ${dtBadge.cls}`}>{dtBadge.text}</span>
            )}
          </div>
        )}

        <div style={{ marginTop: 16 }}>
          <button className="primary" type="submit" disabled={loading}>
            {loading ? (
              <>
                <span className="spinner" /> Simulating…
              </>
            ) : (
              "Run simulation"
            )}
          </button>
        </div>
      </form>

      {error && <div className="badge red">{error}</div>}

      {result && (
        <>
          <div className="card">
            <div className="result-grid">
              <div className="result-stat">
                <div className="k">Period cost</div>
                <div className="v">AUD {result.period_cost.toFixed(2)}</div>
              </div>
              <div className="result-stat">
                <div className="k">Annualised cost</div>
                <div className="v">AUD {result.annual_cost.toFixed(0)}</div>
              </div>
              <div className="result-stat">
                <div className="k">No-battery (annual)</div>
                <div className="v">AUD {result.baseline_annual.toFixed(0)}</div>
              </div>
              <div className="result-stat">
                <div className="k">Saving vs no battery</div>
                <div className="v">{result.saving_pct.toFixed(1)}%</div>
              </div>
            </div>
            <div className="period-label">
              Simulating HH {result.household_id} · {result.n_days} day(s) from{" "}
              {result.start_date} · {result.period} period · {result.agent} seed{" "}
              {result.seed}
              {result.error_type !== "none" &&
                ` · ${result.error_type} @ ${result.error_pct}%`}
            </div>

            <h3>Battery dispatch &amp; state of charge</h3>
            <ResponsiveContainer width="100%" height={380}>
              <ComposedChart
                data={chartData}
                margin={{ top: 10, right: 20, left: 10, bottom: 10 }}
              >
                <CartesianGrid
                  strokeDasharray="3 3"
                  stroke="rgba(0,0,0,0.06)"
                />
                {touAreas.map((a, k) => (
                  <ReferenceArea
                    key={k}
                    x1={a.x1}
                    x2={a.x2}
                    yAxisId="left"
                    fill={TOU_FILL[a.period]}
                    fillOpacity={TOU_OPACITY[a.period]}
                    stroke="none"
                  />
                ))}
                {result.n_days > 1 &&
                  Array.from({ length: result.n_days - 1 }, (_, k) => (
                    <ReferenceLine
                      key={`d${k}`}
                      x={(k + 1) * 48}
                      yAxisId="left"
                      stroke="rgba(0,0,0,0.25)"
                      strokeDasharray="4 3"
                      label={{
                        value: `Day ${k + 2}`,
                        fontSize: 10,
                        fill: "#73726c",
                      }}
                    />
                  ))}
                <XAxis
                  dataKey="i"
                  tick={{ fontSize: 11, fill: "#73726c" }}
                  label={{
                    value: "30-min interval",
                    position: "insideBottom",
                    offset: -2,
                    fontSize: 11,
                    fill: "#73726c",
                  }}
                />
                <YAxis
                  yAxisId="left"
                  tick={{ fontSize: 11, fill: "#73726c" }}
                  label={{
                    value: "Dispatch kW",
                    angle: -90,
                    position: "insideLeft",
                    fontSize: 11,
                    fill: "#73726c",
                  }}
                />
                <YAxis
                  yAxisId="right"
                  orientation="right"
                  domain={[0, 1]}
                  tick={{ fontSize: 11, fill: "#73726c" }}
                  label={{
                    value: "SoC",
                    angle: 90,
                    position: "insideRight",
                    fontSize: 11,
                    fill: "#73726c",
                  }}
                />
                <Tooltip />
                <Bar yAxisId="left" dataKey="dispatch" name="Dispatch kW">
                  {chartData.map((d, k) => (
                    <Cell
                      key={k}
                      fill={d.dispatch >= 0 ? "#1D9E75" : "#D85A30"}
                    />
                  ))}
                </Bar>
                <Line
                  yAxisId="right"
                  type="monotone"
                  dataKey="soc"
                  name="SoC"
                  stroke="#378ADD"
                  strokeWidth={2}
                  dot={false}
                />
              </ComposedChart>
            </ResponsiveContainer>
          </div>

          <div className="card">
            <h3>Load vs PV generation</h3>
            <ResponsiveContainer width="100%" height={260}>
              <ComposedChart
                data={chartData}
                margin={{ top: 10, right: 20, left: 10, bottom: 10 }}
              >
                <CartesianGrid
                  strokeDasharray="3 3"
                  stroke="rgba(0,0,0,0.06)"
                />
                <XAxis dataKey="i" tick={{ fontSize: 11, fill: "#73726c" }} />
                <YAxis
                  tick={{ fontSize: 11, fill: "#73726c" }}
                  label={{
                    value: "kW",
                    angle: -90,
                    position: "insideLeft",
                    fontSize: 11,
                    fill: "#73726c",
                  }}
                />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar dataKey="load" name="Load" fill="#888780" />
                <Bar dataKey="pv" name="PV" fill="#E3B23C" />
              </ComposedChart>
            </ResponsiveContainer>
          </div>

          <div className="card">
            <div className="explain-head">
              <h3>
                Explanation
                {explainSource && (
                  <span className="explain-source">{explainSource}</span>
                )}
              </h3>
              {engines.length > 0 && (
                <label className="explain-engine">
                  Model:{" "}
                  <select
                    value={engine}
                    disabled={explaining}
                    onChange={(e) => {
                      const v = e.target.value;
                      setEngine(v);
                      if (result) streamExplanation(result, v);
                    }}
                  >
                    {engines.map((m) => (
                      <option key={m.id} value={m.id}>
                        {m.label}
                      </option>
                    ))}
                  </select>
                </label>
              )}
            </div>
            {explaining && !explanation ? (
              <div className="explain-loading">
                <span className="spinner" />
                <span>
                  Generating explanation… the local model is still computing
                  (this can take a while on CPU).
                </span>
              </div>
            ) : (
              <div className="explain-md">
                <ReactMarkdown remarkPlugins={[remarkGfm]}>
                  {explanation || '…'}
                </ReactMarkdown>
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
