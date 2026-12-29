import type { Data } from "./workspace";
type Point = [number, number];
type Leg = { km: number; minutes: number };
const coords = (points: Point[]) =>
  points.map(([lat, lon]) => lon.toFixed(6) + "," + lat.toFixed(6)).join(";");
const cache = new Map<string, any>();
let nextRequest = 0;
async function osrm(path: string) {
  if (cache.has(path)) return cache.get(path);
  if (Date.now() < nextRequest)
    throw Error("Please wait a moment before comparing another route.");
  nextRequest = Date.now() + 1200;
  try {
    const r = await fetch("https://router.project-osrm.org/" + path, {
      signal: AbortSignal.timeout(9000),
      credentials: "omit",
    });
    const data = await r.json();
    if (!r.ok || data.code !== "Ok") throw Error();
    cache.set(path, data);
    return data;
  } catch {
    throw Error(
      "Road estimates unavailable. Use straight-line pickup distances or a shift-only plan.",
    );
  }
}
export async function roadPath(start: Point, end: Point) {
  const data = await osrm(
    "route/v1/driving/" +
      coords([start, end]) +
      "?overview=full&geometries=geojson",
  );
  const r = data.routes[0];
  return {
    km: r.distance / 1000,
    minutes: r.duration / 60,
    path: r.geometry.coordinates.map(([a, b]: Point) => [b, a] as Point),
  };
}
export async function optimise(
  d: Data,
  body: Record<string, number | string>,
  exclude: string[],
  road: boolean,
) {
  const target = Number(body.target) * 100,
    gap = Number(body.gap),
    limit = Number(body.hours) * 60;
  const candidates = d.offers
    .filter(
      (o) =>
        o.start_datetime.startsWith(String(body.day)) &&
        !exclude.includes(o.opportunity_id),
    )
    .map((o) => {
      const start = Number(o.start_datetime.slice(11, 13)) * 60;
      return {
        oid: o.opportunity_id,
        company: o.company_name,
        site: o.warehouse_name,
        status: "Suggested",
        start,
        end: start + o.shift_hours * 60,
        pay: Math.round(o.estimated_take_home * 100),
        point: o.point,
      };
    })
    .filter(
      (s) =>
        s.start >= Number(body.start) * 60 &&
        s.end <= Number(body.end) * 60 &&
        s.end - s.start <= limit,
    )
    .sort((a, b) => a.start - b.start);
  const points = [d.start, ...candidates.map((o) => o.point)];
  const matrix =
    road && candidates.length
      ? await osrm(
          "table/v1/driving/" +
            coords(points) +
            "?annotations=distance,duration",
        )
      : null;
  function leg(i: number, j: number) {
    if (!matrix) return { km: 0, minutes: 0 };
    const m = matrix.distances[i][j],
      s = matrix.durations[i][j];
    if (!Number.isFinite(m) || !Number.isFinite(s)) return null;
    return { km: m / 1000, minutes: Math.ceil(s / 60) };
  }
  const cost = (l: Leg) => Math.round(l.km * d.rate * 100);
  const comparisons = matrix
    ? candidates.flatMap((s, i) => {
        const l = leg(0, i + 1);
        return l ? [{ ...s, ...l, net: (s.pay - cost(l)) / 100 }] : [];
      })
    : [];
  // Three daily shift windows bound the search. Compare every feasible itinerary.
  let best = {
    shifts: [] as typeof candidates,
    legs: [] as Leg[],
    elapsed: 0,
    net: 0,
    travel: 0,
  };
  function visit(
    prev: number,
    chosen: typeof candidates,
    legs: Leg[],
    work: number,
    net: number,
    travel: number,
  ) {
    const last = chosen[chosen.length - 1];
    const elapsed = last ? last.end - chosen[0].start + legs[0].minutes : 0;
    const duration = road ? elapsed : work;
    const bestDuration = road
      ? best.elapsed
      : best.shifts.reduce((n, s) => n + s.end - s.start, 0);
    if (
      net >= target
        ? best.net < target ||
          duration < bestDuration ||
          (duration === bestDuration && net > best.net)
        : best.net < target &&
          (net > best.net || (net === best.net && duration < bestDuration))
    )
      best = { shifts: chosen, legs, elapsed, net, travel };
    for (let i = prev; i < candidates.length; i++) {
      const s = candidates[i],
        l = leg(prev, i + 1);
      if (
        !l ||
        work + s.end - s.start > limit ||
        (last && last.end + gap + l.minutes > s.start)
      )
        continue;
      visit(
        i + 1,
        [...chosen, s],
        [...legs, l],
        work + s.end - s.start,
        net + s.pay - cost(l),
        travel + cost(l),
      );
    }
  }
  visit(0, [], [], 0, 0, 0);
  return {
    ...best,
    legs: road ? best.legs : [],
    points: [d.start, ...best.shifts.map((s) => s.point)],
    total: best.net / 100,
    cost: best.travel / 100,
    warning:
      best.net < target && best.shifts.length
        ? "Target out of reach. Showing the highest feasible net pay."
        : "",
    comparisons,
  };
}
