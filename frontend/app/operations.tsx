"use client";
import { useState } from "react";
import dynamic from "next/dynamic";
import { api } from "./api";
import { Field, Pick, formValues, locate } from "./accounts";
import type { Data, Offer, Props } from "./workspace";
const Map = dynamic(() => import("./map"), { ssr: false });
type Point = [number, number];
type Route = { path: Point[]; minutes: number; km: number };
type Nearby = {
  total: number;
  area_center: number;
  by_shift: Record<string, number>;
};
const shifts = ["Morning", "Afternoon", "Evening"];
export function Trip({ data: d, act, busy }: Props) {
  const [manual, setManual] = useState(""),
    [gps, setGps] = useState<Point>(),
    [route, setRoute] = useState<Route>(),
    [error, setError] = useState(""),
    [loading, setLoading] = useState(false);
  const [oid, setOid] = useState(""),
    [sort, setSort] = useState("Marketplace rank");
  const start = gps || d.areas[manual] || d.start;
  const distance = (pt: Point) => {
    const r = Math.PI / 180;
    const a =
      Math.sin(((start[0] - pt[0]) * r) / 2) ** 2 +
      Math.cos(start[0] * r) *
        Math.cos(pt[0] * r) *
        Math.sin(((start[1] - pt[1]) * r) / 2) ** 2;
    return 12742 * Math.asin(Math.sqrt(a));
  };
  const list = d.offers.map((o) => {
    const km = distance(o.point),
      net = o.estimated_take_home - km * d.rate;
    return { ...o, km, net, hour: net / o.shift_hours };
  });
  if (sort === "Nearest pickup") list.sort((a, b) => a.km - b.km);
  if (sort === "Net after pickup") list.sort((a, b) => b.net - a.net);
  if (sort === "Net per work hour") list.sort((a, b) => b.hour - a.hour);
  const o = list.find((x) => x.opportunity_id === oid) || list[0];
  if (!o)
    return (
      <p>
        No available matches. Check availability and your travel limit in
        Profile.
      </p>
    );
  function reset() {
    setError("");
    setRoute(undefined);
  }
  const km = route?.km ?? o.km;
  const net = o.estimated_take_home - km * d.rate;
  return (
    <>
      <h2>Trip map</h2>
      <p>
        Preview your eligible shifts from a different start. This does not
        change your saved location or eligibility.
      </p>
      <fieldset disabled={loading}>
        <div className="fields">
          <label>
            Starting point
            <select
              value={manual}
              onChange={(e) => {
                reset();
                setGps(undefined);
                setManual(e.target.value);
              }}
            >
              <option value="">{gps ? "Temporary GPS" : d.source}</option>
              {Object.keys(d.areas).map((a) => (
                <option key={a}>{a}</option>
              ))}
            </select>
          </label>
          <label>
            Order by
            <select
              value={sort}
              onChange={(e) => {
                reset();
                setOid("");
                setSort(e.target.value);
              }}
            >
              {[
                "Marketplace rank",
                "Nearest pickup",
                "Net after pickup",
                "Net per work hour",
              ].map((s) => (
                <option key={s}>{s}</option>
              ))}
            </select>
          </label>
          <label>
            Pickup
            <select
              value={o.opportunity_id}
              onChange={(e) => {
                reset();
                setOid(e.target.value);
              }}
            >
              {list.map((x) => (
                <option key={x.opportunity_id} value={x.opportunity_id}>
                  {x.company_name} · {x.area} · {x.start_datetime} ·{" "}
                  {x.km.toFixed(1)} km
                </option>
              ))}
            </select>
          </label>
        </div>
        <div className="actions">
          <button
            onClick={async () => {
              reset();
              setLoading(true);
              try {
                setGps(await locate());
                setManual("");
              } catch (e) {
                setError((e as Error).message);
              } finally {
                setLoading(false);
              }
            }}
          >
            Use GPS for preview
          </button>
          <button
            className="primary"
            onClick={async () => {
              reset();
              setLoading(true);
              try {
                setRoute(await api("route", { start, end: o.point }));
              } catch (e) {
                setError((e as Error).message);
              } finally {
                setLoading(false);
              }
            }}
          >
            {loading ? "Please wait…" : "Show road route"}
          </button>
        </div>
      </fieldset>
      <p>
        Road requests send both coordinates to public OSRM. Ranking uses
        straight-line distance.
      </p>
      {error && <p role="alert">{error}</p>}
      <small>
        {route ? "Road distance" : "Straight line"} · {km.toFixed(1)} km{" "}
        {route && " · " + Math.ceil(route.minutes) + " min"}
      </small>
      <h3>
        {o.warehouse_name} · ₹{net.toFixed(2)} after pickup
      </h3>
      <p>
        Travel ₹{(km * d.rate).toFixed(2)} · ₹
        {(net / (o.shift_hours + (route?.minutes || 0) / 60)).toFixed(2)} per
        hour {route ? "including pickup time" : "before travel time"}
      </p>
      <Map
        trip
        path={route?.path}
        pins={[
          { point: start, label: "Start" },
          { point: o.point, label: o.warehouse_name },
        ]}
      />
      {!d.demo && (
        <button
          disabled={busy}
          onClick={() => act({ action: "apply", oid: o.opportunity_id })}
        >
          Apply for shift
        </button>
      )}
    </>
  );
}
export function Workforce({ data: d }: Props) {
  const [wid, setWid] = useState(d.sites[0]?.warehouse_id),
    [day, setDay] = useState(d.first),
    [shift, setShift] = useState("Morning"),
    [result, setResult] = useState<Nearby>(),
    [error, setError] = useState(""),
    [low, setLow] = useState(false);
  const site = d.sites.find((s) => s.warehouse_id === wid) ?? d.sites[0];
  const [extra, setExtra] = useState(0);
  const rows = d.supplyGrid
    .filter((f) => f.date === day && f.shift === shift)
    .map((f) => {
      const required = f.own + f.others;
      const supply = low ? f.low_supply : f.predicted_available;
      return { ...f, required, supply, short: Math.max(0, required - supply) };
    });
  return (
    <>
      <h2>Supply map</h2>
      <p>14-day staffing forecast for simulated Pune shifts.</p>
      <div className="fields">
        <label>
          Day
          <input
            type="date"
            value={day}
            min={d.first}
            max={d.supplyGrid[d.supplyGrid.length - 1].date}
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
        <label className="check">
          <input
            type="checkbox"
            checked={low}
            onChange={(e) => setLow(e.target.checked)}
          />
          Use lower supply estimate
        </label>
      </div>
      <Map
        pins={rows.map((r) => ({
          point: d.areas[r.area],
          value: r.supply,
          label:
            r.area + " · " + r.supply + " available · " + r.short + " short",
        }))}
      />
      <aside className="forecast-note">
        <strong>Could local partners cover all posted shifts?</strong>
        <p><b>Available</b> estimates partners by home area for the selected day and shift. <b>Range</b> shows low and high estimates based on past prediction errors. {low ? "Available uses the low end of the range." : "Available uses the main estimate."}</p>
        <p><b>Required</b> = positions posted by your company (<b>Yours</b>) + positions posted by other companies (<b>Others</b>), including filled positions. <b>Shortfall</b> = Required minus Available, with a minimum of zero.</p>
        {rows.slice(0, 1).map((r) => (
          <p key={r.area}><b>{r.area}</b> &middot; Required = {r.own} + {r.others} = {r.required}. With {r.supply} available, the shortfall is {r.short}.</p>
        ))}
        <p>A zero shortfall means estimated supply covers the area demand. Your shifts can still have vacancies. Check <b>Still required</b> in Overview for open positions.</p>
      </aside>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Area</th>
              <th>Available</th>
              <th>Range</th>
              <th>Yours</th>
              <th>Others</th>
              <th>Required</th>
              <th>Shortfall</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.area}>
                <td data-label="Area">{r.area}</td>
                <td data-label="Available">{r.supply}</td>
                <td data-label="Range">
                  {r.low_supply} – {r.high_supply}
                </td>
                <td data-label="Yours">{r.own}</td>
                <td data-label="Others">{r.others}</td>
                <td data-label="Required">{r.required}</td>
                <td data-label="Shortfall">{r.short}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {site && (
        <article>
          <h3>Staffing scenario</h3>
          <div className="fields">
            <label>
              Pickup
              <select
                value={wid}
                onChange={(e) => {
                  setWid(e.target.value);
                  setResult(undefined);
                }}
              >
                {d.sites.map((s) => (
                  <option key={s.warehouse_id} value={s.warehouse_id}>
                    {s.warehouse_name}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Additional positions
              <input
                type="number"
                min={0}
                value={extra}
                onChange={(e) =>
                  setExtra(Math.max(0, Math.floor(Number(e.target.value))))
                }
              />
            </label>
          </div>
          {rows
            .filter((r) => r.area === site.area)
            .map((r) => (
              <p key={r.area}>
                {r.area} / {shift} / Expected shortfall{" "}
                {Math.max(0, r.required + extra - r.predicted_available)} / Low
                supply shortfall{" "}
                {Math.max(0, r.required + extra - r.low_supply)}
              </p>
            ))}
        </article>
      )}
      {!d.demo && site && (
        <>
          <h3>Available near a warehouse now</h3>
          <form
            key={wid}
            onChange={() => setResult(undefined)}
            onSubmit={async (e) => {
              e.preventDefault();
              const f = new FormData(e.currentTarget);
              setError("");
              try {
                setResult(
                  await api(
                    "nearby?" +
                      new URLSearchParams({
                        wid: site.warehouse_id,
                        radius: String(f.get("radius")),
                        preferred: String(f.has("preferred")),
                        managed: d.managed || "",
                      }),
                  ),
                );
              } catch (e) {
                setError((e as Error).message);
              }
            }}
          >
            <div className="fields">
              <label>
                Warehouse
                <select value={wid} onChange={(e) => setWid(e.target.value)}>
                  {d.sites.map((s) => (
                    <option key={s.warehouse_id} value={s.warehouse_id}>
                      {s.warehouse_name}
                    </option>
                  ))}
                </select>
              </label>
              <Field
                name="radius"
                label="Radius km"
                value={site.required_radius_km}
                min={0.01}
              />
              <label className="check">
                <input type="checkbox" name="preferred" />
                Prefers this area
              </label>
            </div>
            <button>Check nearby workforce</button>
          </form>
          {error && <p role="alert">{error}</p>}
          {result && (
            <article>
              <h3>
                {result.total} available · {result.area_center} estimated from
                home area
              </h3>
              <p>
                {Object.entries(result.by_shift)
                  .map(([s, n]) => s + " " + n)
                  .join(" · ")}
              </p>
            </article>
          )}
        </>
      )}
    </>
  );
}
export function EditSite({
  p,
  site: s,
}: {
  p: Props;
  site: Data["sites"][number];
}) {
  return (
    <details>
      <summary>Edit {s.warehouse_name}</summary>
      <form
        onSubmit={(e) =>
          p.act({ ...formValues(e), action: "site", wid: s.warehouse_id })
        }
      >
        <div className="fields">
          <label>
            Warehouse name
            <input name="site" defaultValue={s.warehouse_name} required />
          </label>
          <Pick
            name="area"
            label="Area"
            value={s.area}
            options={Object.keys(p.data.areas)}
          />
          <Field
            label="Latitude"
            name="lat"
            step={0.000001}
            value={s.latitude}
          />
          <Field
            label="Longitude"
            name="lon"
            step={0.000001}
            value={s.longitude}
          />
          <Field
            label="Radius km"
            name="radius"
            value={s.required_radius_km}
            min={0.01}
          />
        </div>
        <button disabled={p.busy}>Save changes</button>
      </form>
    </details>
  );
}
export function ListingForm({ p, o }: { p: Props; o?: Offer }) {
  return (
    <details className="w-full">
      <summary>{o ? "Edit listing" : "Publish a shift"}</summary>
      <form
        onSubmit={(e) =>
          p.act({
            ...formValues(e),
            action: "publish",
            oid: o?.opportunity_id || "",
          })
        }
      >
        <div className="fields">
          <label>
            Warehouse
            <select name="site" defaultValue={o?.warehouse_id}>
              {p.data.sites.map((s) => (
                <option value={s.warehouse_id} key={s.warehouse_id}>
                  {s.warehouse_name}
                </option>
              ))}
            </select>
          </label>
          <label>
            Simulation date
            <input
              type="date"
              name="day"
              required
              min={p.data.first}
              defaultValue={o?.start_datetime.slice(0, 10) || p.data.first}
            />
          </label>
          <Pick name="shift" label="Shift" value={o?.shift} options={shifts} />
          <label>
            Hours
            <select name="hours" defaultValue={o?.shift_hours || 6}>
              <option>4</option>
              <option>5</option>
              <option>6</option>
            </select>
          </label>
          <Field
            name="pay"
            label="₹ per delivery"
            value={o?.payment_per_delivery ?? 35}
          />
          <Field
            name="fixed"
            label="Fixed pay ₹"
            value={o?.shift_payment ?? 0}
          />
          <Field
            name="orders"
            label="Orders per hour"
            value={o?.estimated_orders_per_hour ?? 3}
            min={0.01}
          />
          <Field
            name="distance"
            label="Km per delivery"
            value={o?.average_delivery_distance_km ?? 3}
            min={0.01}
          />
          <Field
            name="bonus"
            label="Bonus ₹"
            value={o?.incentive_amount ?? 0}
          />
          <Field
            name="threshold"
            label="Bonus threshold"
            value={o?.incentive_threshold_orders ?? 0}
            step={1}
          />
          <Field
            name="required"
            label="Required"
            value={o?.required_partners ?? 1}
            min={1}
            step={1}
          />
          <Field
            name="vacancies"
            label="Open positions"
            value={o?.available_vacancies ?? 1}
            min={1}
            step={1}
          />
        </div>
        <button className="primary" disabled={p.busy}>
          {o ? "Save changes" : "Publish shift"}
        </button>
      </form>
    </details>
  );
}
