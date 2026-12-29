"use client";
import { useState, useEffect, useRef, FormEvent } from "react";
import {
  ArrowUpRight,
  ArrowRight,
  Bike,
  Building2,
  ShieldCheck,
  MapPin,
  Sparkles,
  LogIn,
  LogOut,
  X,
  Route,
  RefreshCw,
} from "lucide-react";
import { Registration } from "./accounts";
import { Workspace, Data } from "./workspace";

import { api } from "./api";
const choices = [
  {
    name: "Partner",
    icon: Bike,
    description: "Compare take-home pay, plan pickups and apply for shifts.",
    cta: "Explore partner demo",
  },
  {
    name: "Company",
    icon: Building2,
    description: "Forecast local demand, plan staffing and publish shifts.",
    cta: "Explore company demo",
  },
  {
    name: "Admin",
    icon: ShieldCheck,
    description:
      "Monitor model accuracy, applications and marketplace activity.",
    cta: "Admin sign in",
  },
];
export default function Home() {
  const [view, setView] = useState(0),
    [data, setData] = useState<Data | null>(null),
    [busy, setBusy] = useState(false);
  const [error, setError] = useState(""),
    [notice, setNotice] = useState(""),
    [admin, setAdmin] = useState(false);
  const modal = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    let live = true;
    const access = new URLSearchParams(location.search).get("access");
    if (access) {
      const messages: Record<string, string> = {
        inactive: "This account is suspended.",
        existing: "Use your existing password for this email.",
        setup: "Google sign-in needs local configuration.",
        failed: "Google sign-in failed. Retry with a verified Gmail account.",
      };
      setError(messages[access] || "Sign-in failed.");
      history.replaceState(null, "", "/");
    }
    api("workspace")
      .then((d) => {
        if (live) setData(d);
      })
      .catch((e) => {
        if (live && e.message !== "Sign in to continue.") setError(e.message);
      });
    return () => {
      live = false;
    };
  }, []);
  useEffect(() => {
    if (busy || data?.role !== "partner" || data.demo || data.status) return;
    const previous = JSON.stringify(
      data.apps.map((a) => [
        a.application_id,
        a.status,
        a.started_at,
        a.earning_record_id,
      ]),
    );
    let active = true,
      checking = false;
    async function check() {
      if (checking || document.hidden) return;
      checking = true;
      try {
        const current = await api("deliveries");
        if (active && JSON.stringify(current) !== previous) {
          const updated = await api("workspace");
          if (active) setData(updated);
        }
      } catch (e) {
        if (active) setError((e as Error).message);
      } finally {
        checking = false;
      }
    }
    const timer = window.setInterval(check, 10000);
    document.addEventListener("visibilitychange", check);
    return () => {
      active = false;
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", check);
    };
  }, [data, busy]);
  async function run(fn: () => Promise<void>) {
    setError("");
    setNotice("");
    setBusy(true);
    try {
      await fn();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function load(role = "", managed = "") {
    const d = await api(
      "workspace" +
        (role
          ? "?demo=" + role
          : managed
            ? "?managed=" + encodeURIComponent(managed)
            : ""),
    );
    setData(d);
    modal.current?.close();
    window.scrollTo(0, 0);
  }
  function login(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    run(async () => {
      await api("login", Object.fromEntries(form));
      await load();
    });
  }
  function signIn(isAdmin = false) {
    setAdmin(isAdmin);
    setError("");
    modal.current?.showModal();
  }
  function exit() {
    run(async () => {
      if (!data?.demo) await api("logout", {});
      setData(null);
      setView(0);
    });
  }
  const feedback = error ? (
    <p role="alert">{error}</p>
  ) : notice ? (
    <p role="status">{notice}</p>
  ) : null;
  return (
    <main>
      <header>
        <button className="brand" onClick={() => window.scrollTo(0, 0)}>
          <img src="/brand.svg" alt="" />
          <span>
            Gig<b>Route</b>
          </span>
        </button>
        <div className="place">
          <MapPin size={15} /> Pune <span>/</span> Simulation
        </div>
        <div className="flex gap-2 items-center ml-auto">
          {data && !data.demo && (
            <button
              title="Refresh"
              onClick={() => run(() => load("", data.managed))}
            >
              <RefreshCw size={16} />
            </button>
          )}
          {data ? (
            <button onClick={exit}>
              <LogOut size={16} />
              {data.demo ? "Exit demo" : "Sign out"}
            </button>
          ) : (
            <button onClick={() => signIn()}>
              <LogIn size={16} />
              Sign in
            </button>
          )}
        </div>
      </header>
      {busy && (
        <div className="loading" role="status">
          Loading…
        </div>
      )}
      {!modal.current?.open && feedback}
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
            <a href="/api/google">
              Register with Google <ArrowUpRight size={16} />
            </a>
          </div>
          <div className="cards">
            {choices.map(({ name, icon: Icon, description, cta }, i) => (
              <button
                disabled={busy}
                className={"card c" + i}
                key={name}
                onClick={() =>
                  i === 2 ? signIn(true) : run(() => load(name.toLowerCase()))
                }
              >
                <div className="badge">
                  <Icon size={25} />
                </div>
                <h3>{name}</h3>
                <p>{description}</p>
                <span>
                  {cta}
                  <ArrowRight size={16} />
                </span>
                <Icon className="ghost" />
              </button>
            ))}
          </div>
        </>
      ) : data.role === "registration" ? (
        <Registration
          data={data}
          busy={busy}
          submit={(form) =>
            run(async () => {
              await api("register", form);
              await load();
            })
          }
        />
      ) : data.status ? (
        <section className="panel">Registration status · {data.status}</section>
      ) : (
        <>
          {" "}
          {data.role === "company" && !!data.choices?.length && (
            <label>
              Manage company
              <select
                disabled={busy}
                value={data.managed || ""}
                onChange={(e) => run(() => load("", e.target.value))}
              >
                <option value="">My business</option>
                {data.choices.map((c) => (
                  <option key={c.company_id} value={c.company_id}>
                    {c.company_name} / {c.pending} pending
                  </option>
                ))}
              </select>
            </label>
          )}{" "}
          <Workspace
            key={data.managed || data.role}
            data={data}
            busy={busy}
            act={(body) =>
              run(async () => {
                await api("action", { managed: data.managed || "", ...body });
                await load("", data.managed);
                setNotice("Changes saved.");
              })
            }
          />
        </>
      )}
      <footer>
        <span>
          <Route size={16} /> GigRoute · Pune simulation
        </span>
        <span>Local workspace</span>
      </footer>
      <dialog
        ref={modal}
        onClose={() => {
          setError("");
          modal.current?.querySelector("form")?.reset();
        }}
      >
        <button
          className="close"
          aria-label="Close"
          onClick={() => modal.current?.close()}
        >
          <X size={18} />
        </button>
        <small>GigRoute / Account access</small>
        <h2>{admin ? "Administrator sign in" : "Welcome back"}</h2>
        <form onSubmit={login}>
          <label>
            Email
            <input name="email" type="email" autoComplete="username" required />
          </label>
          <label>
            Password
            <input
              name="password"
              type="password"
              maxLength={128}
              autoComplete="current-password"
              required
            />
          </label>
          {feedback}
          <button disabled={busy} className="primary">
            Sign in <ArrowRight size={17} />
          </button>
        </form>
        <a href="/api/google">
          Google sign-in and registration <ArrowUpRight size={15} />
        </a>
      </dialog>
    </main>
  );
}
