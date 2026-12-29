"""Daily planning in local minutes and integer paise."""
from bisect import bisect_right
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Shift:
    oid: str
    company: str
    site: str
    start: int
    end: int
    pay: int
    status: str = "Suggested"

    @property
    def minutes(self):
        return self.end - self.start


def shift(row, status="Suggested"):
    start = datetime.fromisoformat(str(row["start_datetime"]))
    end = datetime.fromisoformat(str(row["end_datetime"]))
    minute = start.hour * 60 + start.minute
    return Shift(row["opportunity_id"], row["company_name"], row["warehouse_name"],
                 minute, minute + int((end-start).total_seconds() // 60),
                 round(row["estimated_take_home"] * 100), status)


def optimise(fixed, offers, target, limit, earliest, latest, gap):
    """Maximise pay per feasible duration, then choose the shortest successful day."""
    fixed = sorted(fixed, key=lambda s: s.start)
    used = sum(s.minutes for s in fixed)
    if (used > limit or any(s.start < earliest or s.end > latest for s in fixed)
            or any(a.end + gap > b.start for a, b in zip(fixed, fixed[1:]))):
        return fixed, "Accepted work conflicts with your limits. Adjust hours, window or break to add shifts."
    slots = {}
    for s in offers:
        if (earliest <= s.start < s.end <= latest and s.minutes + used <= limit
                and all(s.end + gap <= f.start or f.end + gap <= s.start for f in fixed)):
            key = s.end, s.start
            if key not in slots or s.pay > slots[key].pay:
                slots[key] = s

    # Each prefix maps worked minutes to its best compatible plan.
    history = [{used: (sum(s.pay for s in fixed), fixed)}]
    ends = []
    for key in sorted(slots):
        s = slots[key]
        best = history[-1].copy()
        for minutes, (pay, plan) in history[bisect_right(ends, s.start-gap)].items():
            duration = minutes + s.minutes
            if duration <= limit and (duration not in best or pay+s.pay > best[duration][0]):
                best[duration] = pay+s.pay, plan + [s]
        history.append(best)
        ends.append(s.end)

    def priority(minutes):
        pay = history[-1][minutes][0]
        return (0, minutes, -pay) if pay >= target else (1, -pay, minutes)

    duration = min(history[-1], key=priority)
    return sorted(history[-1][duration][1], key=lambda s: s.start), None
