CREATE TABLE users (
    user_id INTEGER PRIMARY KEY,
    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('partner','company','admin')),
    active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)),
    failed_attempts INTEGER NOT NULL DEFAULT 0,
    locked_until INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE companies (
    company_id TEXT PRIMARY KEY NOT NULL,
    user_id INTEGER UNIQUE REFERENCES users,
    company_name TEXT NOT NULL,
    company_type TEXT NOT NULL,
    registration_status TEXT NOT NULL DEFAULT 'Pending'
        CHECK(registration_status IN ('Pending','Approved','Rejected','Suspended')),
    created_date TEXT NOT NULL DEFAULT CURRENT_DATE,
    is_simulated INTEGER NOT NULL DEFAULT 1 CHECK(is_simulated IN (0,1))
);

CREATE TABLE warehouses (
    warehouse_id TEXT PRIMARY KEY NOT NULL,
    company_id TEXT NOT NULL REFERENCES companies,
    warehouse_name TEXT NOT NULL,
    area TEXT NOT NULL,
    latitude REAL NOT NULL CHECK(latitude BETWEEN -90 AND 90),
    longitude REAL NOT NULL CHECK(longitude BETWEEN -180 AND 180),
    required_radius_km REAL NOT NULL CHECK(required_radius_km > 0),
    created_date TEXT NOT NULL DEFAULT CURRENT_DATE,
    is_simulated INTEGER NOT NULL DEFAULT 1 CHECK(is_simulated IN (0,1)),
    UNIQUE(warehouse_id, company_id, area)
);

CREATE TABLE partners (
    partner_id TEXT PRIMARY KEY NOT NULL,
    user_id INTEGER UNIQUE REFERENCES users,
    partner_name TEXT NOT NULL,
    home_area TEXT NOT NULL,
    preferred_working_area TEXT NOT NULL,
    vehicle_type TEXT NOT NULL,
    preferred_shift TEXT NOT NULL CHECK(preferred_shift IN ('Morning','Afternoon','Evening')),
    minimum_expected_earnings REAL NOT NULL CHECK(minimum_expected_earnings > 0),
    maximum_travel_distance_km REAL NOT NULL CHECK(maximum_travel_distance_km > 0),
    fuel_cost_per_km REAL NOT NULL CHECK(fuel_cost_per_km >= 0),
    experience_months INTEGER NOT NULL DEFAULT 0 CHECK(experience_months >= 0),
    location_consent INTEGER NOT NULL DEFAULT 0 CHECK(location_consent IN (0,1)),
    registration_date TEXT NOT NULL DEFAULT CURRENT_DATE,
    is_simulated INTEGER NOT NULL DEFAULT 1 CHECK(is_simulated IN (0,1))
);

CREATE TABLE partner_availability (
    partner_id TEXT PRIMARY KEY NOT NULL REFERENCES partners,
    available_now INTEGER NOT NULL DEFAULT 0 CHECK(available_now IN (0,1)),
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE opportunities (
    opportunity_id TEXT PRIMARY KEY NOT NULL,
    company_id TEXT NOT NULL,
    warehouse_id TEXT NOT NULL,
    area TEXT NOT NULL,
    shift TEXT NOT NULL CHECK(shift IN ('Morning','Afternoon','Evening')),
    start_datetime TEXT NOT NULL,
    end_datetime TEXT NOT NULL CHECK(end_datetime > start_datetime),
    shift_hours INTEGER NOT NULL CHECK(shift_hours > 0),
    payment_per_delivery REAL NOT NULL CHECK(payment_per_delivery >= 0),
    shift_payment REAL NOT NULL CHECK(shift_payment >= 0),
    estimated_orders_per_hour REAL NOT NULL CHECK(estimated_orders_per_hour >= 0),
    incentive_amount REAL NOT NULL CHECK(incentive_amount >= 0),
    incentive_threshold_orders INTEGER NOT NULL CHECK(incentive_threshold_orders >= 0),
    required_partners INTEGER NOT NULL CHECK(required_partners > 0),
    available_vacancies INTEGER NOT NULL CHECK(available_vacancies BETWEEN 0 AND required_partners),
    average_delivery_distance_km REAL NOT NULL CHECK(average_delivery_distance_km >= 0),
    opportunity_period TEXT NOT NULL CHECK(opportunity_period IN ('Upcoming','Historical')),
    status TEXT NOT NULL CHECK(status IN ('Published','Filled','Closed')),
    is_simulated INTEGER NOT NULL DEFAULT 1 CHECK(is_simulated IN (0,1)),
    CHECK((status='Published') = (available_vacancies > 0)),
    FOREIGN KEY(warehouse_id,company_id,area) REFERENCES warehouses(warehouse_id,company_id,area)
);

CREATE TABLE applications (
    application_id INTEGER PRIMARY KEY,
    opportunity_id TEXT NOT NULL REFERENCES opportunities,
    partner_id TEXT NOT NULL REFERENCES partners,
    status TEXT NOT NULL DEFAULT 'Pending'
        CHECK(status IN ('Pending','Accepted','Rejected','Withdrawn')),
    applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(opportunity_id,partner_id)
);

CREATE TABLE earnings_logs (
    earning_record_id TEXT PRIMARY KEY NOT NULL,
    partner_id TEXT NOT NULL REFERENCES partners,
    opportunity_id TEXT NOT NULL REFERENCES opportunities,
    earning_date TEXT NOT NULL,
    source TEXT NOT NULL CHECK(source IN ('simulated_history','self_reported')),
    completed_deliveries INTEGER CHECK(completed_deliveries >= 0),
    incentive_earned REAL CHECK(incentive_earned >= 0),
    total_distance_km REAL CHECK(total_distance_km >= 0),
    gross_earnings REAL NOT NULL,
    fuel_expense REAL NOT NULL CHECK(fuel_expense >= 0),
    other_expenses REAL NOT NULL CHECK(other_expenses >= 0),
    net_earnings REAL NOT NULL,
    total_net_earnings REAL NOT NULL,
    is_simulated INTEGER NOT NULL CHECK(is_simulated IN (0,1)),
    UNIQUE(partner_id,opportunity_id)
);

CREATE TABLE location_updates (
    location_id INTEGER PRIMARY KEY,
    partner_id TEXT NOT NULL REFERENCES partners,
    latitude REAL NOT NULL CHECK(latitude BETWEEN -90 AND 90),
    longitude REAL NOT NULL CHECK(longitude BETWEEN -180 AND 180),
    recorded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    is_simulated INTEGER NOT NULL CHECK(is_simulated IN (0,1))
);
CREATE TRIGGER consent_required BEFORE INSERT ON location_updates
WHEN NOT EXISTS (SELECT 1 FROM partners WHERE partner_id=NEW.partner_id AND location_consent=1)
BEGIN SELECT RAISE(ABORT,'Location consent required'); END;
CREATE TRIGGER immutable_location BEFORE UPDATE ON location_updates
BEGIN SELECT RAISE(ABORT,'Append a new location instead'); END;
CREATE TRIGGER revoke_consent AFTER UPDATE OF location_consent ON partners
WHEN NEW.location_consent=0
BEGIN DELETE FROM location_updates WHERE partner_id=NEW.partner_id; END;
CREATE INDEX locations_by_partner ON location_updates(partner_id, location_id);
CREATE INDEX offers_by_owner ON opportunities(company_id,status);
CREATE INDEX applications_by_partner ON applications(partner_id);
CREATE INDEX earnings_by_partner ON earnings_logs(partner_id,earning_date);
