CREATE TABLE verification (
    user_id INTEGER PRIMARY KEY REFERENCES users,
    google_id TEXT NOT NULL UNIQUE,
    address TEXT NOT NULL,
    latitude REAL NOT NULL,
    longitude REAL NOT NULL,
    gstin TEXT,
    licence_number TEXT,
    licence BLOB,
    registration TEXT,
    vehicle_age INTEGER,
    photo BLOB,
    partner_status TEXT CHECK(partner_status IN ('Pending','Approved','Rejected'))
);
