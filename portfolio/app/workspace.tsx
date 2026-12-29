"use client";
import { useState, FormEvent } from "react";

import { Trip, Workforce } from "./operations";
import { optimise } from "./planner";
import dynamic from "next/dynamic";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from "recharts";
import { Sparkles } from "lucide-react";

const PuneMap = dynamic(() => import("./map"), { ssr: false });
type Point = [number, number];
export type Offer = {
  company_id: string;
  linked_account?: boolean;
  warehouse_id: string;
  shift_hours: number;
  payment_per_delivery: number;
  shift_payment: number;
  estimated_orders_per_hour: number;
  average_delivery_distance_km: number;
  incentive_amount: number;
  incentive_threshold_orders: number;
  opportunity_id: string;
  company_name: string;
  warehouse_name: string;
  area: string;
  shift: string;
  start_datetime: string;
  end_datetime: string;
  estimated_take_home: number;
  distance_km: number;
  point: Point;
  pay_low: number;
  pay_high: number;
  available_vacancies: number;
  status: string;
  required_partners: number;
  limited_history: boolean;
  downside: boolean;
};
type Application = Offer & {
  started_at?: string;
  application_id: number;
  partner_name: string;
  earning_record_id?: string;
};
type Forecast = {
  low_supply: number;
  high_supply: number;
  area: string;
  date: string;
  shift: string;
  volume: number;
  partners: number;
  predicted_available: number;
  gap: number;
  active_days: number;
};
export type Data = {
  limit: number;
  name: string;
  role: string;
  demo: boolean;
  status?: string;
  first: string;
  last: string;
  areas: Record<string, Point>;
  available: boolean;
  minimum: number;
  rate: number;
  start: Point;
  source: string;
  offers: Offer[];
  apps: Application[];
  logs: {
    earning_date: string;
    total_net_earnings: number;
    company_name: string;
    completed_deliveries: number;
    gross_earnings: number;
    fuel_expense: number;
    other_expenses: number;
    shift_payment: number;
  }[];
  forecast: Forecast[];
  staffing: {
    site: string;
    date: string;
    shift: string;
    available: number;
    required: number;
  }[];
  supplyGrid: (Forecast & {
    own: number;
    others: number;
    ownOpen: number;
    available_vacancies: number;
  })[];
  error: number;
  capacity: number;
  sites: {
    latitude: number;
    longitude: number;
    required_radius_km: number;
    warehouse_id: string;
    warehouse_name: string;
    area: string;
  }[];
  counts: Record<string, number>;
  reports: Record<string, string | number>[];
  pay: number;
  supply: number;
};
export type Props = {
  data: Data;
};
const money = (n: number) =>
  "₹" + n.toLocaleString("en-IN", { maximumFractionDigits: 2 });
const date = (s: string) => s.slice(0, 10);
function time(n: number) {
  const minutes = ((n % 1440) + 1440) % 1440;
  const hour = Math.floor(minutes / 60);
  return `${hour % 12 || 12}:${String(minutes % 60).padStart(2, "0")} ${hour < 12 ? "AM" : "PM"}`;
}
function WorkTime({ name }: { name: "start" | "end" }) {
  const start = name === "start";
  return (
    <label>
      {start ? "Start time" : "End time"}
      <select name={name} defaultValue={start ? 6 : 24}>
        {Array.from({ length: 24 }, (_, i) => {
          const hour = start ? i : i + 1;
          return (
            <option key={hour} value={hour}>
              {time(hour * 60)}
              {hour === 24 ? " (end of day)" : ""}
            </option>
          );
        })}
      </select>
    </label>
  );
}
const shifts = ["Morning", "Afternoon", "Evening"];
function Stats({ items }: { items: Record<string, string | number> }) {
  return (
    <div className="stats">
      {Object.entries(items).map(([k, v]) => (
        <div key={k}>
          <span>{k}</span>
          <strong>{v}</strong>
        </div>
      ))}
    </div>
  );
}
function Chart({ rows, fields }: { rows: object[]; fields: string[] }) {
  return (
    <ResponsiveContainer width="100%" height={275}>
      <BarChart data={rows}>
        <XAxis dataKey="day" stroke="#c5bdcf" fontSize={12} />
        <YAxis stroke="#c5bdcf" width={48} fontSize={12} />
        <Tooltip
          cursor={{ fill: "#ffffff09" }}
          contentStyle={{
            background: "#211b2b",
            border: "1px solid #4a4057",
            borderRadius: 10,
          }}
        />
        <Legend />
        {fields.map((f, i) => (
          <Bar
            key={f}
            dataKey={f}
            fill={["#ff792e", "#b78afc", "#45d4bc"][i]}
            radius={[5, 5, 0, 0]}
          />
        ))}
      </BarChart>
    </ResponsiveContainer>
  );
}
function Table({ rows }: { rows: Record<string, string | number>[] }) {
  return !rows.length ? (
    <p>No matching records yet.</p>
  ) : (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            {Object.keys(rows[0]).map((k) => (
              <th key={k}>{k}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>
              {Object.entries(r).map(([k, v]) => (
                <td key={k} data-label={k}>
                  {v}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
function NumberBox({
  title,
  name,
  value = 0,
  min = 0,
  max = 100000,
  step = 1,
}: {
  title: string;
  name: string;
  value?: number;
  min?: number;
  max?: number;
  step?: number;
}) {
  return (
    <label>
      {title}
      <input
        required
        type="number"
        name={name}
        defaultValue={value}
        min={min}
        max={max}
        step={step}
      />
    </label>
  );
}
function Day({ d }: { d: Data }) {
  return (
    <label>
      Simulation date
      <input
        type="date"
        name="day"
        min={d.first}
        max={d.last}
        defaultValue={d.first}
        required
      />
    </label>
  );
}
function values(e: FormEvent<HTMLFormElement>) {
  e.preventDefault();
  const obj: Record<string, string | number> = {};
  for (const el of Array.from(e.currentTarget.elements)) {
    if (el instanceof HTMLInputElement || el instanceof HTMLSelectElement)
      obj[el.name] = el.type === "number" ? Number(el.value) : el.value;
  }
  return obj;
}
function Shift({ p, o }: { p: Props; o: Offer }) {
  const [map, setMap] = useState(false);
  return (
    <article>
      <div className="row">
        <div>
          <small>
            {date(o.start_datetime)} · {o.shift}
          </small>
          <h3>{o.company_name}</h3>
          <p>
            {o.warehouse_name} · {o.area} · {o.distance_km.toFixed(1)} km
          </p>
        </div>
        <div>
          <h3>{money(o.estimated_take_home)}</h3>
          <p>
            Range {money(o.pay_low)} – {money(o.pay_high)}
          </p>
        </div>
      </div>
      {o.downside && (
        <p role="alert">There is a risk of losing money on this shift.</p>
      )}
      <details>
        <summary>Shift terms and costs</summary>
        <p>
          {o.start_datetime} to {o.end_datetime} / {o.available_vacancies} open
          positions
        </p>
        <p>
          {money(o.payment_per_delivery)} per delivery +{" "}
          {money(o.shift_payment)} fixed / {money(o.incentive_amount)} incentive
          at {o.incentive_threshold_orders} orders
        </p>
        <p>
          Estimated delivery fuel{" "}
          {money(
            o.estimated_orders_per_hour *
              o.shift_hours *
              o.average_delivery_distance_km *
              p.data.rate,
          )}
          . The model already estimates operating costs.
        </p>
      </details>
      {o.limited_history && <p>Limited historical data for this estimate.</p>}
      <div className="actions">
        <button onClick={() => setMap(!map)}>
          {map ? "Hide pickup" : "View pickup"}
        </button>
      </div>
      {map && (
        <>
          <p>
            Straight-line pickup from {p.data.source}. Open Daily plan for road
            costs.
          </p>
          <PuneMap
            trip
            pins={[
              { label: p.data.source, point: p.data.start },
              { label: o.warehouse_name, point: o.point },
            ]}
          />
        </>
      )}
    </article>
  );
}
type Plan = {
  total: number;
  cost: number;
  elapsed: number;
  warning: string;
  points: Point[];
  shifts: {
    oid: string;
    company: string;
    site: string;
    status: string;
    start: number;
    end: number;
    pay: number;
  }[];
  legs: { km: number; minutes: number }[];
  comparisons: {
    company: string;
    site: string;
    start: number;
    km: number;
    minutes: number;
    net: number;
  }[];
};
function Planner({ p }: { p: Props }) {
  const d = p.data;
  const [plan, setPlan] = useState<Plan>(),
    [target, setTarget] = useState(1000),
    [error, setError] = useState(""),
    [loading, setLoading] = useState(false);
  const [exclude, setExclude] = useState<string[]>([]);
  async function submit(e: FormEvent<HTMLFormElement>) {
    const body = values(e);
    body.start = Number(body.start);
    body.end = Number(body.end);
    if (body.end <= body.start) {
      setError("Choose an end time after your start time on the same day.");
      return;
    }
    setTarget(Number(body.target));
    setError("");
    setPlan(undefined);
    setLoading(true);
    try {
      setPlan(
        await optimise(
          d,
          body,
          exclude,
          !!e.currentTarget.querySelector<HTMLInputElement>("[name=road]")
            ?.checked,
        ),
      );
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }
  return (
    <>
      <h2>Build your daily plan</h2>
      <form onSubmit={submit} onChange={() => setPlan(undefined)}>
        <fieldset disabled={loading} className="fields">
          <Day d={d} />
          <NumberBox title="Target ₹" name="target" min={1} value={1000} />
          <NumberBox
            title="Max work hours"
            name="hours"
            min={1}
            max={24}
            value={12}
          />
          <WorkTime name="start" />
          <WorkTime name="end" />
          <NumberBox title="Break (min)" name="gap" max={180} value={30} />
        </fieldset>
        <label className="check">
          <input type="checkbox" disabled={loading} name="road" />
          Compare road costs · sends {d.source} and pickup coordinates to public
          OSRM
        </label>
        <p>
          Shifts use local time. Road mode assumes warehouse departures and
          excludes return travel and live traffic. Pending shifts are excluded.
        </p>
        <div className="actions">
          <button className="primary" disabled={loading}>
            {loading ? "Planning…" : "Optimise my day"}
          </button>
          {!!exclude.length && (
            <button
              type="button"
              onClick={() => {
                setExclude([]);
                setPlan(undefined);
              }}
            >
              Restore {exclude.length} excluded
            </button>
          )}
        </div>
      </form>
      {error && <p role="alert">{error}</p>}
      {plan && (
        <>
          <Stats
            items={{
              "Projected net": money(plan.total),
              "Still needed": money(Math.max(0, target - plan.total)),
              "Travel deducted": money(plan.cost),
              "Net per hour": plan.elapsed
                ? money((plan.total * 60) / plan.elapsed)
                : "—",
            }}
          />
          {plan.warning && <p role="alert">{plan.warning}</p>}
          {!plan.shifts.length && (
            <p>No shifts fit. Try another day or adjust the break.</p>
          )}
          {plan.shifts.map((s, i) => {
            const leg = plan.legs[i],
              depart = s.start - (leg?.minutes || 0);
            return (
              <article key={s.oid}>
                {i > 0 && <p>Break · {depart - plan.shifts[i - 1].end} min</p>}
                {leg && (
                  <p>
                    Leave at {time(depart)} · {leg.km.toFixed(1)} km ·{" "}
                    {leg.minutes} min
                  </p>
                )}
                <small>
                  {s.status} · {time(s.start)} – {time(s.end)}
                </small>
                <h3>
                  {s.company} · {money(s.pay / 100)}
                </h3>
                <p>{s.site}</p>
                {s.status === "Suggested" && (
                  <div className="actions">
                    <button
                      onClick={() => {
                        setExclude([...exclude, s.oid]);
                        setPlan(undefined);
                      }}
                    >
                      Exclude shift
                    </button>
                  </div>
                )}
              </article>
            );
          })}
          {plan.shifts.length > 0 && (
            <>
              <p>Pickup sequence · straight lines between stops</p>
              <PuneMap
                trip
                pins={plan.points.map((point, i) => ({
                  point,
                  label: i ? plan.shifts[i - 1].site : d.source,
                }))}
              />
            </>
          )}
          {!!plan.comparisons.length && (
            <details>
              <summary>Road comparisons from starting point</summary>
              <Table
                rows={plan.comparisons.map((x) => ({
                  Company: x.company,
                  Pickup: x.site,
                  Start: time(x.start),
                  Km: x.km.toFixed(1),
                  Minutes: x.minutes,
                  Net: money(x.net),
                }))}
              />
            </details>
          )}
        </>
      )}
    </>
  );
}
function Partner(p: Props & { tab: string }) {
  const { data: d, tab } = p;
  const [area, setArea] = useState(""),
    [minimum, setMinimum] = useState(false);
  const [company, setCompany] = useState(""),
    [shift, setShift] = useState(""),
    [linked, setLinked] = useState(false);
  const matches = d.offers.filter(
    (o) =>
      (!area || o.area === area) &&
      (!company || o.company_name === company) &&
      (!shift || o.shift === shift) &&
      (!linked || o.linked_account) &&
      (!minimum || o.estimated_take_home >= d.minimum),
  );
  const top =
    matches.find((o) => o.estimated_take_home >= d.minimum) || matches[0];
  const local = d.forecast.find(
    (f) =>
      top &&
      f.area === top.area &&
      f.shift === top.shift &&
      f.date === date(top.start_datetime),
  );

  if (tab === "Daily plan")
    return <Planner key={JSON.stringify(d.apps)} p={p} />;
  return (
    <>
      {tab === "Overview" && (
        <Stats
          items={{
            "Eligible shifts": d.offers.length,
            "Travel limit": d.limit + " km",
            "Meet minimum": matches.filter(
              (o) => o.estimated_take_home >= d.minimum,
            ).length,
            "Per-shift minimum": money(d.minimum),
          }}
        />
      )}
      {tab !== "Earnings" && (
        <>
          <div className="row">
            <h2>{tab === "Overview" ? "Your top match" : "Marketplace"}</h2>
          </div>
          {tab === "Marketplace" && (
            <div className="actions">
              <select
                aria-label="Area"
                onChange={(e) => setArea(e.target.value)}
              >
                <option value="">All areas</option>
                {Object.keys(d.areas).map((a) => (
                  <option key={a}>{a}</option>
                ))}
              </select>
              <select
                aria-label="Company"
                onChange={(e) => setCompany(e.target.value)}
              >
                <option value="">All companies</option>
                {Array.from(new Set(d.offers.map((o) => o.company_name))).map(
                  (c) => (
                    <option key={c}>{c}</option>
                  ),
                )}
              </select>
              <select
                aria-label="Shift"
                onChange={(e) => setShift(e.target.value)}
              >
                <option value="">All shifts</option>
                {shifts.map((s) => (
                  <option key={s}>{s}</option>
                ))}
              </select>

              <label className="check">
                <input
                  type="checkbox"
                  onChange={(e) => setMinimum(e.target.checked)}
                />
                Meets my minimum
              </label>
            </div>
          )}
          <p>Estimated take-home before commuting · straight-line distances</p>
          {!top ? (
            <p>
              {d.available
                ? "No eligible matches. Review your filters."
                : "Turn on availability to see matches."}
            </p>
          ) : (
            (tab === "Overview" ? [top] : matches).map((o) => (
              <Shift key={o.opportunity_id} o={o} p={p} />
            ))
          )}
        </>
      )}
      {tab === "Overview" && local && (
        <p>
          Area forecast · {Math.round(local.volume)} recorded deliveries across
          companies during this shift. Average test error · {d.error.toFixed(1)}{" "}
          deliveries.
        </p>
      )}
    </>
  );
}
function Company(p: Props & { tab: string }) {
  const { data: d, tab } = p;

  const [site, setSite] = useState(d.sites[0]?.warehouse_id),
    [shift, setShift] = useState("Morning"),
    [day, setDay] = useState(d.first),
    [cap, setCap] = useState(d.capacity);
  if (tab === "Overview") {
    if (!d.sites.length)
      return <p>Add a pickup in Warehouses to see staffing counts.</p>;
    const selected = d.staffing.find(
      (r) => r.site === site && r.date === day && r.shift === shift,
    );
    return (
      <>
        <h2>Shift staffing</h2>
        <div className="fields">
          <label>
            Pickup
            <select value={site} onChange={(e) => setSite(e.target.value)}>
              {d.sites.map((s) => (
                <option key={s.warehouse_id} value={s.warehouse_id}>
                  {s.warehouse_name}
                </option>
              ))}
            </select>
          </label>
          <label>
            Day
            <input
              type="date"
              min={d.first}
              max={d.last}
              value={day}
              onChange={(e) => setDay(e.target.value)}
            />
          </label>
          <label>
            Shift
            <select value={shift} onChange={(e) => setShift(e.target.value)}>
              {shifts.map((s) => (
                <option key={s}>{s}</option>
              ))}
            </select>
          </label>
        </div>
        {selected ? (
          <Stats
            items={{
              "Available now": selected.available,
              "Still required": selected.required,
            }}
          />
        ) : (
          <p>Select a date in the simulation week.</p>
        )}
        <p>
          Available now counts nearby partners who prefer this shift and have no
          booking for it. Future availability is unconfirmed. Still required
          counts your open positions.
        </p>
      </>
    );
  }
  const daily = d.forecast
    .filter((f) => f.date === day && f.shift === shift)
    .sort((a, b) => b.volume - a.volume);
  if (tab === "Warehouses")
    return (
      <>
        <h2>Pickup sites</h2>
        <Table
          rows={d.sites.map((s) => ({
            Warehouse: s.warehouse_name,
            Area: s.area,
          }))}
        />
      </>
    );
  return (
    <>
      <h2>Delivery demand</h2>
      <div className="fields">
        <label>
          Date
          <input
            type="date"
            min={d.first}
            max={d.last}
            value={day}
            onChange={(e) => setDay(e.target.value || d.first)}
          />
        </label>
        <label>
          Shift
          <select value={shift} onChange={(e) => setShift(e.target.value)}>
            {shifts.map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
        </label>
        <label>
          Deliveries per partner
          <input
            type="number"
            min={1}
            value={cap}
            onChange={(e) =>
              setCap(Math.max(1, Math.round(Number(e.target.value))))
            }
          />
        </label>
      </div>
      <PuneMap
        pins={daily.map((f) => ({
          point: d.areas[f.area],
          label: f.area + " · " + Math.round(f.volume) + " deliveries",
          value: f.volume,
        }))}
      />
      <aside className="forecast-note">
        <strong>How many partners might the workload need?</strong>
        <p><b>Deliveries</b> estimates completed deliveries across all companies in each area for the selected shift. <b>Reporting days / 28</b> counts days with records in the 28-day sample. Missing records can make demand look too low.</p>
        <p><b>Suggested</b> = predicted deliveries &divide; {cap} deliveries per partner, rounded up. We use the full estimate before rounding deliveries for display. <b>Available</b> estimates partners by home area. <b>Gap</b> = Suggested minus Available, or zero if enough partners are expected.</p>
        {daily.slice(0, 1).map((f) => {
          const needed = Math.ceil(f.volume / cap);
          return <p key={f.area}><b>{f.area}</b> &middot; About {f.volume.toFixed(2)} &divide; {cap} gives {needed} suggested. With {f.predicted_available} available, the gap is {Math.max(0, needed - f.predicted_available)}.</p>;
        })}
        <p>These estimates use simulated history and exclude posted shift requirements. Average test error is {d.error.toFixed(1)} deliveries per area and shift.</p>
      </aside>
      <Table
        rows={daily.map((f) => ({
          Area: f.area,
          Deliveries: Math.round(f.volume),
          Suggested: Math.ceil(f.volume / cap),
          Available: f.predicted_available,
          Gap: Math.max(0, Math.ceil(f.volume / cap) - f.predicted_available),
          "Reporting days / 28": f.active_days,
        }))}
      />
    </>
  );
}
function Admin({ data: d }: Props) {
  return (
    <>
      <Stats items={d.counts} />
      <h2>Marketplace activity</h2>
      <Chart
        fields={["Open positions"]}
        rows={Object.keys(d.areas).map((area) => ({
          day: area,
          "Open positions": d.offers
            .filter((o) => o.status === "Published" && o.area === area)
            .reduce((n, o) => n + o.available_vacancies, 0),
        }))}
      />
      <h2>Model performance</h2>
      <p>Mean absolute errors on simulated holdout data</p>
      <Stats
        items={{
          "Pay per shift": money(d.pay),
          "Available partners": d.supply.toFixed(2),
          "Recorded deliveries": d.error.toFixed(2),
        }}
      />
      <p>
        Average absolute errors compare model estimates with held-out simulated
        records. Pay uses 1,996 shifts. Supply uses 420 area and shift
        observations. Delivery volume uses 210 observations from the last test
        week.
      </p>
      <p>
        Delivery volume counts recorded completions. The dataset does not
        include unfulfilled orders. These forecasts are for demonstration only.
      </p>
    </>
  );
}
export function Workspace(p: Props) {
  const d = p.data,
    [tab, setTab] = useState("Overview");
  const tabs =
    d.role === "partner"
      ? ["Overview", "Daily plan", "Trip map", "Marketplace"]
      : d.role === "company"
        ? [
            "Overview",
            "Demand forecast",
            "Supply map",
            "Warehouses",
            "Listings",
          ]
        : ["Overview"];
  return (
    <>
      <section className={"banner " + d.role}>
        <small>
          <Sparkles size={16} />
          {d.role === "admin" ? "Models" : d.role} / Read-only demo
        </small>
        <h2>{d.name}</h2>
        <p>Pune / Simulated week starting 28 Dec 2026</p>
      </section>
      {tabs.length > 1 && (
        <nav>
          {tabs.map((t) => (
            <button key={t} aria-pressed={t === tab} onClick={() => setTab(t)}>
              {t}
            </button>
          ))}
        </nav>
      )}
      <section className="panel" key={tab}>
        {tab === "Trip map" ? (
          <Trip data={d} />
        ) : tab === "Supply map" ? (
          <Workforce data={d} />
        ) : tab === "Listings" ? (
          <>
            <h2>Published shifts</h2>
            <Table
              rows={d.offers.map((o) => ({
                Warehouse: o.warehouse_name,
                Day: o.start_datetime.slice(0, 10),
                Shift: o.shift,
                Required: o.required_partners,
                Open: o.available_vacancies,
              }))}
            />
          </>
        ) : d.role === "partner" ? (
          <Partner {...p} tab={tab} />
        ) : d.role === "company" ? (
          <Company {...p} tab={tab} />
        ) : (
          <Admin {...p} />
        )}
      </section>
    </>
  );
}
