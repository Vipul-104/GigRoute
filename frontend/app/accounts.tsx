"use client";
import { useState, FormEvent } from "react";
import { api } from "./api";
import type { Data, Props } from "./workspace";

type Point = [number, number];
type Profile = {
  home_area: string;
  preferred_working_area: string;
  preferred_shift: string;
  vehicle_type: string;
  experience_months: number;
  location_consent: boolean;
  company_type: string;
};
type Candidate = {
  user_id: number;
  company_id: string;
  name: string;
  email: string;
  category: string;
  address: string;
  latitude: number;
  longitude: number;
  gstin: string;
  vehicle_age: number;
  registration: string;
  licence_number: string;
  has_photo: number;
  has_licence: number;
};
type Account = {
  user_id: number;
  company_id: string;
  company_name: string;
  partner_id: string;
  partner_name: string;
  active: number;
  area: string;
  home_area: string;
};
type Managed = {
  company_id: string;
  company_name: string;
  email: string;
  manager_id: number;
  pending: number;
  password_set: number;
};
export type Extra = {
  profile?: Profile;
  managed?: string;
  choices?: Managed[];
  managers?: Record<string, string>;
  pending?: Candidate[];
  partners?: Account[];
  companies?: Account[];
};
const vehicles = ["Bicycle", "Motorcycle", "Scooter", "Electric scooter"];
const categories = ["Grocery", "Food", "Courier"];
const shifts = ["Morning", "Afternoon", "Evening"];
export function Pick({
  label,
  name,
  options,
  value,
}: {
  label: string;
  name: string;
  options: string[];
  value?: string;
}) {
  return (
    <label>
      {label}
      <select name={name} defaultValue={value}>
        {options.map((o) => (
          <option key={o}>{o}</option>
        ))}
      </select>
    </label>
  );
}
export function Field({
  label,
  name,
  value,
  min = 0,
  step = 0.01,
}: {
  label: string;
  name: string;
  value: number;
  min?: number;
  step?: number;
}) {
  return (
    <label>
      {label}
      <input
        type="number"
        name={name}
        defaultValue={value}
        min={min}
        step={step}
        required
      />
    </label>
  );
}
export function locate(): Promise<Point> {
  return new Promise((resolve, reject) => {
    if (!navigator.geolocation) {
      reject(new Error("Location is unavailable in this browser."));
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (p) => resolve([p.coords.latitude, p.coords.longitude]),
      () => reject(new Error("Allow location access and retry.")),
      { timeout: 12000, enableHighAccuracy: true },
    );
  });
}
export function Registration({
  data: d,
  submit,
  busy,
}: {
  data: Data;
  submit: (f: FormData) => void;
  busy: boolean;
}) {
  const [role, setRole] = useState("partner"),
    [vehicle, setVehicle] = useState("Bicycle"),
    [point, setPoint] = useState<Point>(),
    [error, setError] = useState("");
  const areas = Object.keys(d.areas);
  return (
    <section className="panel">
      <small>Verified Google account · {d.name}</small>
      <h2>Apply for an account</h2>
      <p>
        This is a simulation. Use sample documents. Your address, captured
        coordinates and uploads are stored for admin review.
      </p>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          const f = new FormData(e.currentTarget);
          if (point) {
            f.set("lat", String(point[0]));
            f.set("lon", String(point[1]));
            submit(f);
          }
        }}
      >
        <div className="fields">
          <label>
            Account type
            <select
              name="role"
              value={role}
              onChange={(e) => setRole(e.target.value)}
            >
              <option value="partner">Partner</option>
              <option value="company">Company or local shop</option>
            </select>
          </label>
          <label>
            {role === "partner" ? "Display name" : "Business name"}
            <input name="name" maxLength={80} required />
          </label>
          <label>
            Address
            <input name="address" maxLength={300} required />
          </label>
          {role === "company" ? (
            <>
              <Pick name="company_type" label="Category" options={categories} />
              <label>
                GSTIN
                <input name="gstin" minLength={15} maxLength={15} required />
              </label>
            </>
          ) : (
            <>
              <Pick name="home_area" label="Home area" options={areas} />
              <Pick
                name="preferred_working_area"
                label="Preferred area"
                options={areas}
              />
              <Pick
                name="preferred_shift"
                label="Preferred shift"
                options={shifts}
              />
              <label>
                Vehicle
                <select
                  name="vehicle_type"
                  value={vehicle}
                  onChange={(e) => setVehicle(e.target.value)}
                >
                  {vehicles.map((v) => (
                    <option key={v}>{v}</option>
                  ))}
                </select>
              </label>
              <Field
                name="vehicle_age"
                label="Vehicle age (years)"
                step={1}
                value={1}
              />
              <Field
                name="minimum_expected_earnings"
                label="Minimum net per shift ₹"
                value={500}
                min={0.01}
              />
              <Field
                name="maximum_travel_distance_km"
                label="Travel limit (km)"
                value={10}
                min={0.01}
              />
              <Field
                key={vehicle}
                name="fuel_cost_per_km"
                label="Fuel or charging ₹/km"
                value={vehicle === "Bicycle" ? 0 : 2}
              />
              <label>
                Vehicle photo · JPEG or PNG, up to 5 MB
                <input
                  name="photo"
                  type="file"
                  accept="image/jpeg,image/png"
                  required
                />
              </label>
              {vehicle !== "Bicycle" && (
                <>
                  <label>
                    Driving licence number
                    <input name="licence_number" maxLength={32} required />
                  </label>
                  <label>
                    Vehicle registration
                    <input name="registration" maxLength={32} required />
                  </label>
                  <label>
                    Licence · JPEG, PNG or PDF, up to 5 MB
                    <input
                      type="file"
                      name="licence"
                      accept="image/jpeg,image/png,application/pdf"
                      required
                    />
                  </label>
                </>
              )}
            </>
          )}
        </div>
        <div className="actions">
          <button
            type="button"
            onClick={async () => {
              try {
                setPoint(await locate());
                setError("");
              } catch (e) {
                setError((e as Error).message);
              }
            }}
          >
            {point ? "Refresh location" : "Capture location"}
          </button>
          {point && <span>{point.map((n) => n.toFixed(5)).join(", ")}</span>}
          <button className="primary" disabled={!point || busy}>
            Submit for review
          </button>
        </div>
        {error && <p role="alert">{error}</p>}
      </form>
    </section>
  );
}
export function formValues(e: FormEvent<HTMLFormElement>) {
  e.preventDefault();
  const result: Record<string, number | string> = {};
  for (const item of Array.from(e.currentTarget.elements)) {
    if (
      (item instanceof HTMLInputElement || item instanceof HTMLSelectElement) &&
      item.name
    )
      result[item.name] =
        item.type === "number" ? item.valueAsNumber : item.value;
  }
  return result;
}
export function Profile({ data: d, busy, act }: Props) {
  const [error, setError] = useState("");
  const p = d.profile!,
    areas = Object.keys(d.areas);
  return (
    <>
      <h2>Profile & preferences</h2>
      <form
        onSubmit={(e) =>
          act({
            ...formValues(e),
            action: d.role === "company" ? "business" : "profile",
          })
        }
      >
        <div className="fields">
          <label>
            Name
            <input name="name" defaultValue={d.name} maxLength={80} required />
          </label>
          {d.role === "company" ? (
            <Pick
              name="category"
              label="Category"
              options={categories}
              value={p.company_type}
            />
          ) : (
            <>
              <Pick
                name="home"
                label="Home area"
                options={areas}
                value={p.home_area}
              />
              <Pick
                name="area"
                label="Preferred area"
                options={areas}
                value={p.preferred_working_area}
              />
              <Pick
                name="shift"
                label="Preferred shift"
                options={shifts}
                value={p.preferred_shift}
              />
              <Pick
                name="vehicle"
                label="Vehicle"
                options={vehicles}
                value={p.vehicle_type}
              />
              <Field
                name="months"
                label="Experience in months"
                value={p.experience_months}
                step={1}
              />
              <Field
                name="minimum"
                label="Minimum per shift ₹"
                value={d.minimum}
                min={0.01}
              />
              <Field
                name="limit"
                label="Travel limit (km)"
                value={d.limit}
                min={0.01}
              />
              <Field name="rate" label="Fuel or charging ₹/km" value={d.rate} />
            </>
          )}
        </div>
        <button disabled={busy} className="primary">
          Save profile
        </button>
      </form>
      {d.role === "partner" && (
        <>
          <h3>Location sharing</h3>
          <p>
            Current pickup origin · {d.source}. Save your Pune location for
            pickup distances and nearby staffing counts. Turning sharing off
            removes saved locations.
          </p>
          <div className="actions">
            <button
              disabled={busy}
              onClick={async () => {
                try {
                  setError("");
                  const [lat, lon] = await locate();
                  await act({ action: "location", consent: true, lat, lon });
                } catch (e) {
                  setError((e as Error).message);
                }
              }}
            >
              Share current location
            </button>
            {p.location_consent && (
              <button
                disabled={busy}
                onClick={() => act({ action: "location", consent: false })}
              >
                Stop sharing and remove location
              </button>
            )}
          </div>
          {error && <p role="alert">{error}</p>}
        </>
      )}
    </>
  );
}
export function Accounts({ data: d, busy, act, tab }: Props & { tab: string }) {
  const [query, setQuery] = useState(""),
    [group, setGroup] = useState("Companies");
  if (tab === "Registrations")
    return (
      <>
        <h2>Registration review</h2>
        {!d.pending?.length && <p>No pending applications.</p>}
        {d.pending?.map((a) => (
          <article key={a.user_id}>
            <small>{a.category}</small>
            <h3>{a.name}</h3>
            <p>
              {a.email} · {a.address || "Legacy application"}
            </p>
            {a.address && (
              <p>
                GPS {a.latitude}, {a.longitude} ·{" "}
                {a.company_id
                  ? "GSTIN " + a.gstin
                  : "Vehicle age " + a.vehicle_age + " years"}{" "}
                {a.licence_number &&
                  " · Licence " +
                    a.licence_number +
                    " · Registration " +
                    a.registration}
              </p>
            )}
            <div className="actions">
              {!!a.has_photo && (
                <a href={"/api/evidence/" + a.user_id + "/photo"} download>
                  Vehicle photo
                </a>
              )}
              {!!a.has_licence && (
                <a href={"/api/evidence/" + a.user_id + "/licence"} download>
                  Licence file
                </a>
              )}
              {["Approved", "Rejected"].map((decision) => (
                <button
                  disabled={busy}
                  key={decision}
                  onClick={() =>
                    confirm("Set " + a.name + " to " + decision + "?") &&
                    act({
                      action: "review",
                      decision,
                      cid: a.company_id || "",
                      target: a.user_id,
                    })
                  }
                >
                  {decision === "Approved" ? "Approve" : "Reject"}
                </button>
              ))}
            </div>
          </article>
        ))}
      </>
    );
  if (tab === "Demo companies")
    return (
      <>
        <h2>Managed demo companies</h2>
        <button disabled={busy} onClick={() => act({ action: "provision" })}>
          Provision unowned demo accounts
        </button>
        {d.choices?.map((c) => (
          <article key={c.company_id}>
            <h3>{c.company_name}</h3>
            <p>
              {c.email} · {c.pending} pending
            </p>
            <form
              onSubmit={(e) => {
                const v = formValues(e);
                act({
                  action: "link",
                  cid: c.company_id,
                  target: Number(v.manager) || null,
                });
              }}
            >
              <label>
                Assigned manager
                <select name="manager" defaultValue={c.manager_id || ""}>
                  <option value="">Unassigned</option>
                  {Object.entries(d.managers || {}).map(([id, name]) => (
                    <option value={id} key={id}>
                      {name}
                    </option>
                  ))}
                </select>
              </label>
              <button disabled={busy}>Save manager</button>
            </form>
            <details>
              <summary>
                {c.password_set ? "Reset" : "Set"} demo password
              </summary>
              <form
                onSubmit={(e) => {
                  const v = formValues(e);
                  e.currentTarget.reset();
                  act({
                    action: "password",
                    password: v.password,
                    cid: c.company_id,
                  });
                }}
              >
                <label>
                  New password
                  <input
                    name="password"
                    type="password"
                    autoComplete="new-password"
                    minLength={15}
                    required
                    maxLength={128}
                  />
                </label>
                <button disabled={busy}>Save password</button>
              </form>
            </details>
          </article>
        ))}
      </>
    );
  const people = (group === "Companies" ? d.companies : d.partners) || [];
  return (
    <>
      <h2>Account management</h2>
      <div className="fields">
        <label>
          Role
          <select value={group} onChange={(e) => setGroup(e.target.value)}>
            <option>Companies</option>
            <option>Partners</option>
          </select>
        </label>
        <label>
          Search by name or ID
          <input value={query} onChange={(e) => setQuery(e.target.value)} />
        </label>
      </div>
      {people
        .filter((r) =>
          [r.company_name, r.partner_name, r.partner_id, r.company_id]
            .join(" ")
            .toLowerCase()
            .includes(query.toLowerCase()),
        )
        .map((a) => (
          <article className="row" key={a.company_id || a.partner_id}>
            <div>
              <h3>{a.company_name || a.partner_name}</h3>
              <p>
                {a.company_id || a.partner_id} ·{" "}
                {a.user_id
                  ? a.active
                    ? "Active"
                    : "Suspended"
                  : "Imported profile"}
              </p>
            </div>
            {!!a.user_id && (
              <button
                disabled={busy}
                onClick={() =>
                  confirm(
                    "Change access for " +
                      (a.company_name || a.partner_name) +
                      "?",
                  ) &&
                  act({
                    action: "account",
                    target: a.user_id,
                    available: !a.active,
                  })
                }
              >
                {a.active ? "Suspend" : "Reactivate"}
              </button>
            )}
          </article>
        ))}
    </>
  );
}
