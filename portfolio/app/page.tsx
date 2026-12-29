"use client";
import { useState } from "react";
import {
  Bike,
  Building2,
  ChartColumn,
  MapPin,
  Sparkles,
  Route,
} from "lucide-react";
import { Workspace, Data } from "./workspace";
const choices = [
  {
    name: "Partner",
    icon: Bike,
    description:
      "Compare take-home pay, explore pickups and optimise your daily plan.",
  },
  {
    name: "Company",
    icon: Building2,
    description:
      "Explore workforce availability, staffing scenarios and delivery forecasts.",
  },
  {
    name: "Models",
    icon: ChartColumn,
    description:
      "Review prediction errors and compare open positions across Pune.",
  },
];
export default function Home() {
  const [view, setView] = useState(0),
    [data, setData] = useState<Data | null>(null),
    [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  async function load(role: string) {
    setBusy(true);
    setError("");
    try {
      const response = await fetch("/" + role + ".json");
      if (!response.ok) throw Error();
      setData(await response.json());
      window.scrollTo(0, 0);
    } catch {
      setError("Could not load the demo. Please retry.");
    } finally {
      setBusy(false);
    }
  }
  return (
    <main>
      <header>
        <div className="brand">
          <img src="/brand.svg" alt="" />
          <span>
            Gig<b>Route</b>
          </span>
        </div>
        <div className="place">
          <MapPin size={15} /> Pune / Simulation
        </div>
        <div className="ml-auto">
          {data ? (
            <button
              onClick={() => {
                setData(null);
                setView(0);
                window.scrollTo(0, 0);
              }}
            >
              Exit demo
            </button>
          ) : (
            <small>Portfolio demo</small>
          )}
        </div>
      </header>
      {!data ? (
        <>
          <section className="hero">
            <div className="intro">
              <small>
                <Sparkles size={17} />
                AI for local delivery
              </small>
              <h1>
                Find your shift.
                <br />
                <em>Plan your team.</em>
              </h1>
              <p>
                See what a shift could pay after travel costs, or predict how
                many delivery partners will be available across Pune.
              </p>
              <div className="switch">
                {["Overview", "Trip map", "Workforce map"].map((t, i) => (
                  <button
                    key={t}
                    aria-pressed={view === i}
                    onClick={() => setView(i)}
                  >
                    {t}
                  </button>
                ))}
              </div>
            </div>
            <div className={"art art" + view}>
              <img
                src={
                  ["/courier.png", "/hide-supply.svg", "/hide-trip.svg"][view]
                }
                alt={
                  [
                    "Delivery rider in Pune",
                    "Sample pickup route",
                    "Sample workforce forecast",
                  ][view]
                }
              />
              {view > 0 && (
                <div className="maptag">
                  <small>
                    {view === 1
                      ? "Sample pickup route"
                      : "Sample morning forecast"}
                  </small>
                  {view === 1
                    ? "Kothrud → Deccan · 4.8 km"
                    : "Available partners by area"}
                </div>
              )}
              <i>GR / 0{view + 1}</i>
            </div>
          </section>

          <div className="sectionhead">
            <h2>Choose your workspace</h2>
            <span>Simulated data / No sign-in</span>
          </div>
          {error && <p role="alert">{error}</p>}
          {busy && <p role="status">Loading simulation...</p>}
          <div className="cards">
            {choices.map(({ name, icon: Icon, description }, i) => (
              <button
                className={"card c" + i}
                key={name}
                disabled={busy}
                onClick={() => load(["partner", "company", "admin"][i])}
              >
                <div className="badge">
                  <Icon size={25} />
                </div>
                <h3>{name}</h3>
                <p>{description}</p>
                <span>
                  {i === 2
                    ? "Explore model results"
                    : "Explore " + name.toLowerCase() + " demo"}
                </span>
                <Icon className="ghost" />
              </button>
            ))}
          </div>
        </>
      ) : (
        <Workspace data={data} />
      )}
      <footer>
        <span>
          <Route size={16} />
          GigRoute / Pune simulation
        </span>
        <span>Precomputed ML estimates from simulated records</span>
      </footer>
    </main>
  );
}
