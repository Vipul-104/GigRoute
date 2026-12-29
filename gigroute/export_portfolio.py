"""Rebuild the public demo from simulated inputs only. Does not open the app database."""
import json
from unittest.mock import patch
import pandas as pd
from . import web, recommendation, database, company
from .config import AREA_CENTERS, DEMO_DATE, OPEN_END


def export():
    dest = database.ROOT / "portfolio/public"
    people, listings = recommendation.load_data()
    assert people.is_simulated.all() and listings.is_simulated.all()
    with patch.object(database, "connect", side_effect=AssertionError("No database access")):
        partner = web.partner_data(None, None)
        _, _, sites = web.sample()
        cid = listings.iloc[0].company_id
        own = listings[listings.company_id == cid]
        business = dict(name=own.iloc[0].company_name,sites=web.records(sites.loc[sites.company_id==cid,["area","warehouse_id","warehouse_name","required_radius_km","latitude","longitude"]]),
                        offers=web.records(own),apps=[],logs=[])
        business["staffing"] = company.staffing_counts(None,business["sites"],business["offers"],demo=True)
        business["supplyGrid"] = web.market_grid(None,cid,True)
        for site in business["sites"]:
            del site["latitude"], site["longitude"]
        scores = pd.read_csv(database.ROOT/"docs/intelligence/evaluation.csv").set_index(["task","version"])
        outlook = web.outlook()
        admin = dict(name="Model performance", pay=float(scores.loc[("pay","selected"),"MAE"]),
                     supply=float(scores.loc[("supply","deployed"),"MAE"]),
                     counts={"Areas":len(AREA_CENTERS),"Simulated partners":len(people),"Eligible shifts":len(listings)},
                     offers=web.records(listings[["area","status","available_vacancies"]]),apps=[],logs=[])
        for role, data in (("partner",partner),("company",business),("admin",admin)):
            data.update(role=role,demo=True,first=str(DEMO_DATE),last=str(OPEN_END),
                        areas=AREA_CENTERS,error=outlook["error"],capacity=outlook["capacity"])
            if role!="admin":
                data["forecast"]=outlook["forecast"]
                for offer in data["offers"]:
                    for key in ["latitude","longitude","partner_id","user_id"]:
                        offer.pop(key,None)
            raw=json.dumps(data,allow_nan=False,separators=(",",":"))
            assert not any(t in raw.lower() for t in ["@","password","google_id","licence","latitude","longitude","address","user_id","partner_id"])
            (dest/(role+".json")).write_text(raw,encoding="utf8")
            print(role,len(data["offers"]),len(raw))


if __name__ == "__main__":
    export()
