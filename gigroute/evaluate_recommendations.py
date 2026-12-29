"""Run python -m gigroute.evaluate_recommendations to check all simulated profiles."""
from time import perf_counter

import joblib
import numpy as np
import pandas as pd

from .earnings_prediction import MODEL
from .recommendation import DATA, WEIGHTS, load_data, recommend

REPORT = DATA.parents[1] / "docs/day6"


def evaluate():
    partners, listings = load_data()
    model = joblib.load(MODEL)
    results = []
    top_ids = set()
    for _, p in partners.iterrows():
        start = perf_counter()
        ranked = recommend(p, listings, model=model)
        elapsed = (perf_counter() - start)*1000
        if not p.available_now:
            assert ranked.empty
            continue
        assert ranked.opportunity_id.is_unique and ranked.score.is_monotonic_decreasing
        assert ranked.distance_km.le(p.maximum_travel_distance_km).all()
        assert ranked.status.eq("Published").all() and ranked.available_vacancies.gt(0).all()
        assert ranked.distance_source.eq("Shared location").eq(p.location_consent).all()
        assert all(ranked[col].between(0,100).all() for col in [*WEIGHTS, "score"])
        expected = (.4*ranked.earnings_score + .25*ranked.location_score +
                    .2*ranked.time_score + .15*ranked.incentive_score)
        np.testing.assert_allclose(ranked.score, expected, atol=.000051)
        top_ids.update(ranked.opportunity_id.head(5))
        results.append(dict(count=len(ranked), ms=elapsed, any_target=ranked.meets_minimum.any(),
                            first_target=ranked.meets_minimum.head(1).any(),
                            shift=ranked.shift_match.head(1).any()))
    summary = pd.DataFrame(results)
    report = dict(profiles=len(partners), available=len(results), listings=len(listings),
                  covered=int(summary["count"].gt(0).sum()), min_results=int(summary["count"].min()),
                  median_results=summary["count"].median(), max_results=int(summary["count"].max()),
                  any_meets_target=summary.any_target.sum(), first_meets_target=summary.first_target.sum(),
                  first_matches_shift=summary["shift"].sum(), distinct_top_five=len(top_ids),
                  median_ms=round(summary.ms.median(),2), p95_ms=round(summary.ms.quantile(.95),2),
                  is_simulated=True)
    REPORT.mkdir(exist_ok=True, parents=True)
    pd.DataFrame([report]).to_csv(REPORT / "coverage.csv",index=False)
    print(pd.Series(report))


if __name__ == "__main__":
    evaluate()
