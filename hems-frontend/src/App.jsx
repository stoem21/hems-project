import { useState } from "react";
import "./App.css";
import Overview from "./components/Overview";
import HouseholdDrilldown from "./components/HouseholdDrilldown";
import ClusterAnalysis from "./components/ClusterAnalysis";
import RobustnessHeatmap from "./components/RobustnessHeatmap";
import DigitalTwin from "./components/DigitalTwin";

const TABS = [
  { id: "overview", label: "Overview", Component: Overview },
  { id: "household", label: "Household", Component: HouseholdDrilldown },
  // { id: 'clusters',  label: 'Clusters',      Component: ClusterAnalysis },
  { id: "robust", label: "Robustness", Component: RobustnessHeatmap },
  { id: "twin", label: "Simulation", Component: DigitalTwin },
];

export default function App() {
  const [active, setActive] = useState("overview");
  const Active = TABS.find((t) => t.id === active).Component;

  return (
    <div className="app">
      <header className="topbar">
        <div className="topbar-inner">
          <h1>
            HEMS Research Dashboard{" "}
            <span>— PV + battery RL agents · Ausgrid</span>
          </h1>
          <nav className="tabs">
            {TABS.map((t) => (
              <button
                key={t.id}
                className={`tab ${active === t.id ? "active" : ""}`}
                onClick={() => setActive(t.id)}
              >
                {t.label}
              </button>
            ))}
          </nav>
        </div>
      </header>
      <main>
        <Active />
      </main>
    </div>
  );
}
