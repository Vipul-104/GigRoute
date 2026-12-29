"use client";
import { useState } from "react";
import { roadPath } from "./planner";
import dynamic from "next/dynamic";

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
export function Trip({ data: d }: Props) {
  const [manual, setManual] = useState(""),
    [route, setRoute] = useState<Route>(),
    [error, setError] = useState(""),
    [loading, setLoading] = useState(false);
  const [oid, setOid] = useState(""),
    [sort, setSort] = useState("Marketplace rank");
  const start = d.areas[manual] || d.start;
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

                setManual(e.target.value);
              }}
            >
              <option value="">{d.source}</option>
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
            className="primary"
            onClick={async () => {
              reset();
              setLoading(true);
              try {
                setRoute(await roadPath(start, o.point));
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
    </>
  );
}
