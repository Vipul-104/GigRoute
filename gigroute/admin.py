"""Administrator queries and transactional moderation for the simulated marketplace."""
import pandas as pd

from . import auth, company


QUERIES = {
    "Companies": """SELECT company_id,company_name,company_type,registration_status,
        created_date,c.user_id,u.active FROM companies c LEFT JOIN users u USING(user_id)
        ORDER BY c.user_id IS NULL, company_id""",
    "Partners": """SELECT partner_id,partner_name,home_area,preferred_shift,
        available_now,p.user_id,u.active FROM partners p JOIN partner_availability USING(partner_id)
        LEFT JOIN users u USING(user_id) ORDER BY p.user_id IS NULL,partner_id""",
    "Opportunities": """SELECT opportunity_id,company_id,company_name,area,shift,start_datetime,
        opportunity_period,status,available_vacancies,payment_per_delivery,shift_payment,
        incentive_amount,warehouse_id FROM opportunities JOIN companies USING(company_id)
        ORDER BY start_datetime DESC,opportunity_id""",
    "Applications": """SELECT application_id,partner_id,opportunity_id,company_id,
        area,shift,start_datetime,a.status,applied_at FROM applications a
        JOIN opportunities USING(opportunity_id) ORDER BY application_id DESC""",
}


def records(db, uid, section):
    auth.require_role(db, uid, "admin")
    return pd.read_sql_query(QUERIES[section], db)


def pay_errors(db, uid):
    auth.require_role(db, uid, "admin")
    return pd.read_sql_query("""SELECT e.earning_date AS Day, f.model_name AS Model,
        COUNT(*) AS Reports, ROUND(AVG(ABS(f.take_home-e.total_net_earnings)),2) AS MAE,
        ROUND(AVG(f.take_home-e.total_net_earnings),2) AS Bias
        FROM pay_forecasts f JOIN applications a USING(application_id)
        JOIN earnings_logs e ON e.partner_id=a.partner_id AND e.opportunity_id=a.opportunity_id
        WHERE e.source='self_reported' AND a.status='Accepted'
        GROUP BY e.earning_date,f.model_name ORDER BY e.earning_date DESC""", db)


def overview(db, uid):
    auth.require_role(db, uid, "admin")
    return dict(db.execute("""SELECT
        (SELECT count(*) FROM companies) companies,
        (SELECT count(*) FROM partners) partners,
        (SELECT count(*) FROM opportunities WHERE status='Published'
            AND opportunity_period='Upcoming') published,
        (SELECT count(*) FROM applications) applications,
        (SELECT count(*) FROM users WHERE active=0) suspended""").fetchone())


def set_active(db, uid, target, active):
    if type(active) is not bool:
        raise ValueError("Choose an account action.")
    with db:
        db.execute("BEGIN IMMEDIATE")
        auth.require_role(db, uid, "admin")
        changed = db.execute("""UPDATE users SET active=? WHERE user_id=?
            AND role IN ('partner','company') AND active<>?""", (active,target,active))
        if not changed.rowcount:
            raise ValueError("Account unavailable or already updated.")


def moderate(db, uid, oid):
    with db:
        db.execute("BEGIN IMMEDIATE")
        auth.require_role(db, uid, "admin")
        changed = db.execute("""UPDATE opportunities SET status='Closed',available_vacancies=0
            WHERE opportunity_id=? AND status='Published' AND opportunity_period='Upcoming'""", (oid,))
        if not changed.rowcount:
            raise ValueError("Only upcoming published opportunities can be closed.")
        company._reject_pending(db, oid)

