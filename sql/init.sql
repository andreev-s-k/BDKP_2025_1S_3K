
DROP TRIGGER IF EXISTS trg_audit_data_changes_guests ON guests;
DROP TRIGGER IF EXISTS trg_audit_data_changes_bookings ON bookings;
DROP TRIGGER IF EXISTS trg_audit_data_changes_bills ON bills;
DROP TRIGGER IF EXISTS trg_audit_data_changes_rooms ON rooms;
DROP TRIGGER IF EXISTS trg_audit_data_changes_stays ON stays;
DROP TRIGGER IF EXISTS trg_before_booking_insert ON bookings;
DROP TRIGGER IF EXISTS trg_after_bill_update ON bills;

DROP PROCEDURE IF EXISTS sp_check_in_guest(INTEGER);
DROP PROCEDURE IF EXISTS sp_check_out_guest(INTEGER);
DROP PROCEDURE IF EXISTS sp_create_bill(INTEGER);

DROP FUNCTION IF EXISTS fn_calc_bill_total(INTEGER);
DROP FUNCTION IF EXISTS fn_check_room_availability(INTEGER, DATE, DATE);
DROP FUNCTION IF EXISTS fn_hash_password(TEXT);
DROP FUNCTION IF EXISTS trg_audit_function();
DROP FUNCTION IF EXISTS trg_validate_booking();
DROP FUNCTION IF EXISTS trg_update_paid_at();

DROP VIEW IF EXISTS v_occupancy_report;
DROP VIEW IF EXISTS v_unpaid_bills;
DROP VIEW IF EXISTS v_current_guests;
DROP VIEW IF EXISTS v_free_rooms;

DROP TABLE IF EXISTS audit_log CASCADE;
DROP TABLE IF EXISTS bill_items CASCADE;
DROP TABLE IF EXISTS bills CASCADE;
DROP TABLE IF EXISTS services CASCADE;
DROP TABLE IF EXISTS stays CASCADE;
DROP TABLE IF EXISTS bookings CASCADE;
DROP TABLE IF EXISTS guests CASCADE;
DROP TABLE IF EXISTS rooms CASCADE;
DROP TABLE IF EXISTS room_types CASCADE;
DROP TABLE IF EXISTS employees CASCADE;
DROP TABLE IF EXISTS service_categories CASCADE;
DROP TABLE IF EXISTS scheduled_events CASCADE;
DROP FUNCTION IF EXISTS fn_process_scheduled_events();

DROP TRIGGER IF EXISTS trg_update_room_after_booking ON bookings;
DROP VIEW IF EXISTS v_daily_occupancy, v_monthly_revenue, v_guest_statistics, v_room_performance;
DROP FUNCTION IF EXISTS
    fn_get_guests_with_active_bookings(),
    fn_get_room_ranking_by_revenue(),
    fn_get_high_revenue_months(NUMERIC),
    fn_get_all_users_summary(),
    fn_get_guest_communication_list(),
    fn_get_service_hierarchy(),
    fn_get_monthly_revenue_pivot();

CREATE TABLE employees (
    id SERIAL PRIMARY KEY,
    full_name VARCHAR(200) NOT NULL,
    position VARCHAR(100),
    login VARCHAR(50) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    access_level VARCHAR(20) DEFAULT 'user',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE room_types (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    category VARCHAR(50),
    beds_count INTEGER DEFAULT 1,
    amenities JSONB DEFAULT '[]'::jsonb,
    description TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE rooms (
    id SERIAL PRIMARY KEY,
    room_number VARCHAR(10) NOT NULL UNIQUE,
    type_id INTEGER REFERENCES room_types(id) ON DELETE SET NULL,
    price NUMERIC(10, 2) NOT NULL DEFAULT 0,
    status VARCHAR(20) DEFAULT 'free',
    floor INTEGER DEFAULT 1,
    description TEXT,
    max_capacity INTEGER DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE guests (
    id SERIAL PRIMARY KEY,
    full_name VARCHAR(200) NOT NULL,
    passport_data VARCHAR(50),
    birth_date DATE,
    citizenship VARCHAR(50),
    phone VARCHAR(20),
    email VARCHAR(100) UNIQUE,
    login VARCHAR(50) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE bookings (
    id SERIAL PRIMARY KEY,
    guest_id INTEGER REFERENCES guests(id) ON DELETE CASCADE,
    room_id INTEGER REFERENCES rooms(id) ON DELETE CASCADE,
    check_in_date DATE NOT NULL,
    check_out_date DATE NOT NULL,
    status VARCHAR(20) DEFAULT 'confirmed',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    guests_count INTEGER DEFAULT 1,
    CONSTRAINT check_dates CHECK (check_out_date > check_in_date)
);

CREATE TABLE stays (
    id SERIAL PRIMARY KEY,
    booking_id INTEGER REFERENCES bookings(id) ON DELETE CASCADE,
    room_id INTEGER REFERENCES rooms(id) ON DELETE CASCADE,
    actual_check_in TIMESTAMP,
    planned_check_out TIMESTAMP,
    actual_check_out TIMESTAMP,
    status VARCHAR(20) DEFAULT 'active',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE services (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    description TEXT,
    cost NUMERIC(10, 2) NOT NULL DEFAULT 0,
    responsible_employee_id INTEGER REFERENCES employees(id) ON DELETE SET NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE bills (
    id SERIAL PRIMARY KEY,
    stay_id INTEGER REFERENCES stays(id) ON DELETE CASCADE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    total_amount NUMERIC(10, 2) DEFAULT 0,
    status VARCHAR(20) DEFAULT 'unpaid',
    paid_at TIMESTAMP,
    due_date DATE
);

CREATE TABLE bill_items (
    id SERIAL PRIMARY KEY,
    bill_id INTEGER REFERENCES bills(id) ON DELETE CASCADE,
    service_id INTEGER REFERENCES services(id) ON DELETE SET NULL,
    amount INTEGER DEFAULT 1,
    cost NUMERIC(10, 2) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE audit_log (
    id SERIAL PRIMARY KEY,
    table_name VARCHAR(50) NOT NULL,
    record_id INTEGER,
    operation VARCHAR(10) NOT NULL,
    old_data JSONB,
    new_data JSONB,
    changed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    user_id INTEGER REFERENCES employees(id) ON DELETE SET NULL
);

CREATE INDEX idx_rooms_status ON rooms(status);
CREATE INDEX idx_rooms_type ON rooms(type_id);
CREATE INDEX idx_bookings_guest ON bookings(guest_id);
CREATE INDEX idx_bookings_room ON bookings(room_id);
CREATE INDEX idx_bookings_dates ON bookings(check_in_date, check_out_date);
CREATE INDEX idx_bookings_status ON bookings(status);
CREATE INDEX idx_stays_booking ON stays(booking_id);
CREATE INDEX idx_stays_room ON stays(room_id);
CREATE INDEX idx_stays_status ON stays(status);
CREATE INDEX idx_bills_stay ON bills(stay_id);
CREATE INDEX idx_bills_status ON bills(status);
CREATE INDEX idx_guests_email ON guests(email);
CREATE INDEX idx_guests_login ON guests(login);
CREATE INDEX idx_audit_log_table ON audit_log(table_name);
CREATE INDEX idx_audit_log_changed_at ON audit_log(changed_at);

CREATE OR REPLACE VIEW v_current_guests AS
SELECT g.id AS guest_id, g.full_name, g.phone, g.email, r.room_number,
       s.planned_check_out, s.actual_check_in, s.status AS stay_status
FROM stays s
JOIN bookings b ON s.booking_id = b.id
JOIN guests g ON b.guest_id = g.id
JOIN rooms r ON s.room_id = r.id
WHERE s.status = 'active';

CREATE OR REPLACE VIEW v_unpaid_bills AS
SELECT b.id AS bill_id, b.stay_id, b.total_amount, b.status, b.created_at, b.due_date,
       CASE WHEN b.due_date IS NOT NULL AND b.due_date < CURRENT_DATE THEN TRUE ELSE FALSE END AS is_overdue,
       g.full_name AS guest_name, r.room_number
FROM bills b
JOIN stays s ON b.stay_id = s.id
JOIN bookings bk ON s.booking_id = bk.id
JOIN guests g ON bk.guest_id = g.id
JOIN rooms r ON s.room_id = r.id
WHERE b.status = 'unpaid';

CREATE OR REPLACE VIEW v_occupancy_report AS
SELECT DATE_TRUNC('month', b.check_in_date) AS month,
       COUNT(DISTINCT b.room_id) AS rooms_booked,
       (SELECT COUNT(*) FROM rooms) AS total_rooms,
       ROUND(COUNT(DISTINCT b.room_id)::NUMERIC / NULLIF((SELECT COUNT(*) FROM rooms), 0)::NUMERIC * 100, 2) AS occupancy_rate,
       SUM(bk.total_amount) AS total_revenue
FROM bookings b
LEFT JOIN stays s ON b.id = s.booking_id
LEFT JOIN bills bk ON s.id = bk.stay_id
WHERE b.status IN ('confirmed', 'checked_in', 'checked_out')
GROUP BY DATE_TRUNC('month', b.check_in_date)
ORDER BY month DESC;

CREATE OR REPLACE FUNCTION fn_hash_password(raw_password TEXT)
RETURNS TEXT AS $$
BEGIN
    RETURN MD5(raw_password);
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION fn_check_room_availability(p_room_id INTEGER, p_start_date DATE, p_end_date DATE)
RETURNS BOOLEAN AS $$
DECLARE
    v_conflict_count INTEGER;
BEGIN
    SELECT COUNT(*) INTO v_conflict_count
    FROM bookings
    WHERE room_id = p_room_id
    AND status IN ('confirmed', 'checked_in')
    AND NOT (p_end_date <= check_in_date OR p_start_date >= check_out_date);

    RETURN v_conflict_count = 0;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION trg_audit_function()
RETURNS TRIGGER AS $$
BEGIN
    INSERT INTO audit_log (table_name, record_id, operation, old_data, new_data, user_id)
    VALUES (TG_TABLE_NAME, COALESCE(NEW.id, OLD.id), TG_OP,
            CASE WHEN TG_OP = 'DELETE' THEN to_jsonb(OLD) ELSE NULL END,
            CASE WHEN TG_OP = 'INSERT' THEN to_jsonb(NEW) ELSE to_jsonb(NEW) END, 1);
    IF TG_OP = 'DELETE' THEN RETURN OLD; ELSE RETURN NEW; END IF;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION trg_validate_booking()
RETURNS TRIGGER AS $$
BEGIN
    IF NOT fn_check_room_availability(NEW.room_id, NEW.check_in_date, NEW.check_out_date) THEN
        RAISE EXCEPTION 'Room not available for selected dates (room_id: %, check_in: %, check_out: %)',
            NEW.room_id, NEW.check_in_date, NEW.check_out_date;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION trg_update_paid_at()
RETURNS TRIGGER AS $$
BEGIN
    IF NEW.status = 'paid' AND OLD.status != 'paid' THEN
        NEW.paid_at := CURRENT_TIMESTAMP;
    ELSIF NEW.status != 'paid' THEN
        NEW.paid_at := NULL;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;


CREATE OR REPLACE FUNCTION fn_calc_bill_total(p_stay_id INTEGER)
RETURNS NUMERIC AS $$
DECLARE
    v_total NUMERIC := 0;
    v_room_price NUMERIC;
    v_days INTEGER;
    v_services_total NUMERIC;
BEGIN

    SELECT r.price INTO v_room_price
    FROM stays s
    JOIN rooms r ON s.room_id = r.id
    WHERE s.id = p_stay_id;


    SELECT COALESCE(
        DATE_PART('day', COALESCE(actual_check_out, CURRENT_TIMESTAMP) - actual_check_in),
        1
    ) INTO v_days
    FROM stays WHERE id = p_stay_id;

    v_total := COALESCE(v_room_price, 0) * v_days;


    SELECT COALESCE(SUM(bi.cost * bi.amount), 0) INTO v_services_total
    FROM bill_items bi
    JOIN bills b ON bi.bill_id = b.id
    WHERE b.stay_id = p_stay_id;

    v_total := v_total + v_services_total;

    RETURN v_total;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE PROCEDURE sp_check_in_guest(p_booking_id INTEGER)
LANGUAGE plpgsql AS $$
DECLARE
    v_room_id INTEGER;
    v_check_in DATE;
    v_check_out DATE;
    v_stay_id INTEGER;
BEGIN
    SELECT room_id, check_in_date, check_out_date
    INTO v_room_id, v_check_in, v_check_out
    FROM bookings WHERE id = p_booking_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Booking % not found', p_booking_id;
    END IF;

    SELECT id INTO v_stay_id FROM stays WHERE booking_id = p_booking_id AND status = 'active';
    IF FOUND THEN
        RAISE EXCEPTION 'Guest already checked in for booking %', p_booking_id;
    END IF;

    UPDATE bookings SET status = 'checked_in' WHERE id = p_booking_id;

    INSERT INTO stays (booking_id, room_id, actual_check_in, planned_check_out, status)
    VALUES (p_booking_id, v_room_id, CURRENT_TIMESTAMP, v_check_out::TIMESTAMP, 'active')
    RETURNING id INTO v_stay_id;

    UPDATE rooms SET status = 'occupied' WHERE id = v_room_id;


END;
$$;

CREATE OR REPLACE PROCEDURE sp_check_out_guest(p_stay_id INTEGER)
LANGUAGE plpgsql AS $$
DECLARE
    v_room_id INTEGER;
    v_booking_id INTEGER;
BEGIN
    SELECT room_id, booking_id INTO v_room_id, v_booking_id
    FROM stays WHERE id = p_stay_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Stay % not found', p_stay_id;
    END IF;

    UPDATE stays
    SET actual_check_out = CURRENT_TIMESTAMP, status = 'checked_out'
    WHERE id = p_stay_id;


    CALL sp_create_bill(p_stay_id);

    UPDATE rooms SET status = 'dirty' WHERE id = v_room_id;
    UPDATE bookings SET status = 'checked_out' WHERE id = v_booking_id;


END;
$$;


CREATE OR REPLACE PROCEDURE sp_create_bill(p_stay_id INTEGER)
LANGUAGE plpgsql AS $$
DECLARE
    v_total NUMERIC;
    v_bill_id INTEGER;
    v_exists INTEGER;
BEGIN
    SELECT id INTO v_exists FROM bills WHERE stay_id = p_stay_id;

    IF FOUND THEN
        v_total := fn_calc_bill_total(p_stay_id);
        UPDATE bills SET total_amount = v_total WHERE stay_id = p_stay_id;
    ELSE
        v_total := fn_calc_bill_total(p_stay_id);

        INSERT INTO bills (stay_id, total_amount, status, created_at, due_date)
        VALUES (p_stay_id, v_total, 'unpaid', CURRENT_TIMESTAMP, CURRENT_DATE + INTERVAL '7 days')
        RETURNING id INTO v_bill_id;
    END IF;

END;
$$;

CREATE OR REPLACE VIEW v_free_rooms AS
SELECT
    r.id,
    r.room_number,
    r.type_id,
    rt.name AS type_name,
    rt.category,
    r.price,
    r.floor,
    r.max_capacity,
    r.status,
    r.description
FROM rooms r
LEFT JOIN room_types rt ON r.type_id = rt.id
WHERE r.status = 'free'
AND r.id NOT IN (
    SELECT b.room_id
    FROM bookings b
    WHERE b.status IN ('confirmed', 'checked_in')
    AND CURRENT_DATE >= b.check_in_date
    AND CURRENT_DATE <= b.check_out_date
);


CREATE OR REPLACE VIEW v_daily_occupancy AS
SELECT
    CURRENT_DATE as report_date,
    COUNT(*) as total_rooms,
    COUNT(CASE WHEN status = 'occupied' THEN 1 END) as occupied_rooms,
    COUNT(CASE WHEN status = 'free' THEN 1 END) as free_rooms,
    COUNT(CASE WHEN status = 'dirty' THEN 1 END) as dirty_rooms,
    ROUND(COUNT(CASE WHEN status = 'occupied' THEN 1 END)::NUMERIC / COUNT(*)::NUMERIC * 100, 2) as occupancy_percent
FROM rooms;


CREATE OR REPLACE VIEW v_monthly_revenue AS
SELECT
    DATE_TRUNC('month', b.created_at) as month,
    COUNT(DISTINCT b.id) as total_bookings,
    COUNT(DISTINCT b.guest_id) as unique_guests,
    SUM(bl.total_amount) as total_revenue,
    AVG(bl.total_amount) as avg_bill_amount,
    COUNT(CASE WHEN bl.status = 'paid' THEN 1 END) as paid_bills,
    COUNT(CASE WHEN bl.status = 'unpaid' THEN 1 END) as unpaid_bills
FROM bookings b
JOIN stays s ON b.id = s.booking_id
JOIN bills bl ON s.id = bl.stay_id
GROUP BY DATE_TRUNC('month', b.created_at)
ORDER BY month DESC;


CREATE OR REPLACE VIEW v_guest_statistics AS
SELECT
    g.id,
    g.full_name,
    g.email,
    g.phone,
    COUNT(DISTINCT b.id) as total_bookings,
    SUM(CASE WHEN b.status = 'checked_out' THEN 1 ELSE 0 END) as completed_stays,
    SUM(CASE WHEN b.status IN ('confirmed', 'checked_in') THEN 1 ELSE 0 END) as active_bookings,
    MIN(b.check_in_date) as first_visit,
    MAX(b.check_in_date) as last_visit
FROM guests g
LEFT JOIN bookings b ON g.id = b.guest_id
GROUP BY g.id, g.full_name, g.email, g.phone;


CREATE OR REPLACE VIEW v_room_performance AS
SELECT
    r.id,
    r.room_number,
    r.floor,
    r.price,
    rt.name as type_name,
    COUNT(DISTINCT b.id) as total_bookings,
    SUM(CASE WHEN b.status = 'checked_out' THEN 1 ELSE 0 END) as completed_stays,
    ROUND(AVG(bl.total_amount), 2) as avg_revenue_per_stay,
    SUM(bl.total_amount) as total_revenue
FROM rooms r
LEFT JOIN room_types rt ON r.type_id = rt.id
LEFT JOIN bookings b ON r.id = b.room_id
LEFT JOIN stays s ON b.id = s.booking_id
LEFT JOIN bills bl ON s.id = bl.stay_id
GROUP BY r.id, r.room_number, r.floor, r.price, rt.name
ORDER BY total_revenue DESC NULLS LAST;



CREATE OR REPLACE FUNCTION fn_get_guests_with_active_bookings()
RETURNS TABLE (
    guest_id INTEGER,
    full_name VARCHAR,
    email VARCHAR,
    active_bookings BIGINT
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        g.id::INTEGER,
        g.full_name::VARCHAR,
        g.email::VARCHAR,
        COUNT(b.id)::BIGINT
    FROM guests g
    INNER JOIN bookings b ON g.id = b.guest_id
    WHERE b.status IN ('confirmed', 'checked_in')
    GROUP BY g.id, g.full_name, g.email;
END;
$$ LANGUAGE plpgsql;


CREATE OR REPLACE FUNCTION fn_get_rooms_more_expensive_than_all(type_category VARCHAR)
RETURNS TABLE (
    room_id INTEGER,
    room_number VARCHAR,
    price NUMERIC,
    type_name VARCHAR
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        r.id,
        r.room_number,
        r.price,
        rt.name
    FROM rooms r
    JOIN room_types rt ON r.type_id = rt.id
    WHERE r.price > ALL (
        SELECT r2.price
        FROM rooms r2
        JOIN room_types rt2 ON r2.type_id = rt2.id
        WHERE rt2.category = type_category
    );
END;
$$ LANGUAGE plpgsql;


CREATE OR REPLACE FUNCTION fn_get_booking_chain(p_guest_id INTEGER)
RETURNS TABLE (
    booking_id INTEGER,
    room_number VARCHAR,
    check_in DATE,
    check_out DATE,
    status VARCHAR,
    total_amount NUMERIC
) AS $$
BEGIN
    RETURN QUERY
    WITH booking_details AS (
        SELECT
            b.id,
            b.room_id,
            b.check_in_date,
            b.check_out_date,
            b.status,
            r.room_number,
            bl.total_amount
        FROM bookings b
        JOIN rooms r ON b.room_id = r.id
        LEFT JOIN stays s ON b.id = s.booking_id
        LEFT JOIN bills bl ON s.id = bl.stay_id
        WHERE b.guest_id = p_guest_id
    )
    SELECT
        bd.id,
        bd.room_number,
        bd.check_in_date,
        bd.check_out_date,
        bd.status,
        bd.total_amount
    FROM booking_details bd
    ORDER BY bd.check_in_date DESC;
END;
$$ LANGUAGE plpgsql;


CREATE OR REPLACE FUNCTION fn_get_all_users_summary()
RETURNS TABLE (
    user_type VARCHAR,
    login VARCHAR,
    role VARCHAR,
    total_count BIGINT
) AS $$
BEGIN
    RETURN QUERY
    (
        SELECT 'staff'::VARCHAR, e.login, e.access_level::VARCHAR, COUNT(*)::BIGINT
        FROM employees e
        GROUP BY e.login, e.access_level

        UNION ALL

        SELECT 'guest'::VARCHAR, g.login, 'guest'::VARCHAR, COUNT(*)::BIGINT
        FROM guests g
        GROUP BY g.login
    ) AS subquery
    ORDER BY 1, 2;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION fn_get_high_revenue_months(min_revenue NUMERIC)
RETURNS TABLE (
    month DATE,
    total_bookings BIGINT,
    total_revenue NUMERIC,
    avg_bill NUMERIC
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        DATE_TRUNC('month', b.check_in_date)::DATE,
        COUNT(DISTINCT b.id)::BIGINT,
        SUM(COALESCE(bl.total_amount, 0)),
        AVG(COALESCE(bl.total_amount, 0))
    FROM bookings b
    LEFT JOIN stays s ON b.id = s.booking_id
    LEFT JOIN bills bl ON s.id = bl.stay_id
    GROUP BY DATE_TRUNC('month', b.check_in_date)
    HAVING SUM(COALESCE(bl.total_amount, 0)) > min_revenue
    ORDER BY month DESC;
END;
$$ LANGUAGE plpgsql;


CREATE OR REPLACE FUNCTION fn_get_room_ranking_by_revenue()
RETURNS TABLE (
    room_id INTEGER,
    room_number VARCHAR,
    floor INTEGER,
    total_revenue NUMERIC,
    revenue_rank BIGINT,
    revenue_percentile NUMERIC
) AS $$
BEGIN
    RETURN QUERY
    WITH room_revenue AS (
        SELECT
            r.id,
            r.room_number,
            r.floor,
            COALESCE(SUM(bl.total_amount), 0)::NUMERIC as total_revenue
        FROM rooms r
        LEFT JOIN bookings b ON r.id = b.room_id
        LEFT JOIN stays s ON b.id = s.booking_id
        LEFT JOIN bills bl ON s.id = bl.stay_id
        GROUP BY r.id, r.room_number, r.floor
    )
    SELECT
        rr.id,
        rr.room_number,
        rr.floor,
        rr.total_revenue,
        ROW_NUMBER() OVER (ORDER BY rr.total_revenue DESC)::BIGINT,
        (PERCENT_RANK() OVER (ORDER BY rr.total_revenue ASC) * 100)::NUMERIC
    FROM room_revenue rr
    ORDER BY revenue_rank;
END;
$$ LANGUAGE plpgsql;


CREATE TABLE IF NOT EXISTS service_categories (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100),
    parent_id INTEGER REFERENCES service_categories(id),
    level INTEGER DEFAULT 0
);

DELETE FROM service_categories;


INSERT INTO service_categories (name, parent_id, level) VALUES
('All Services', NULL, 0),
('Food & Beverage', 1, 1),
('Housekeeping', 1, 1),
('Transportation', 1, 1),
('Breakfast', 2, 2),
('Dinner', 2, 2),
('Room Cleaning', 3, 2),
('Laundry', 3, 2),
('Airport Transfer', 4, 2)
ON CONFLICT DO NOTHING;

CREATE OR REPLACE FUNCTION fn_get_service_hierarchy()
RETURNS TABLE (
    category_id INTEGER,
    category_name VARCHAR,
    parent_id INTEGER,
    level INTEGER,
    path TEXT
) AS $$
BEGIN
    RETURN QUERY
    WITH RECURSIVE category_tree AS (
        SELECT
            sc.id,
            sc.name,
            sc.parent_id,
            sc.level,
            sc.name::TEXT as path
        FROM service_categories sc
        WHERE sc.parent_id IS NULL

        UNION ALL

        SELECT
            sc.id,
            sc.name,
            sc.parent_id,
            sc.level,
            ct.path || ' > ' || sc.name
        FROM service_categories sc
        INNER JOIN category_tree ct ON sc.parent_id = ct.id
    )
    SELECT
        ct.id,
        ct.name,
        ct.parent_id,
        ct.level,
        ct.path
    FROM category_tree ct
    ORDER BY ct.path;
END;
$$ LANGUAGE plpgsql;


CREATE OR REPLACE FUNCTION fn_get_monthly_revenue_pivot()
RETURNS TABLE (
    year INTEGER,
    jan NUMERIC, feb NUMERIC, mar NUMERIC, apr NUMERIC,
    may NUMERIC, jun NUMERIC, jul NUMERIC, aug NUMERIC,
    sep NUMERIC, oct NUMERIC, nov NUMERIC, "dec" NUMERIC,
    total NUMERIC
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        EXTRACT(YEAR FROM month)::INTEGER,
        COALESCE(SUM(CASE WHEN EXTRACT(MONTH FROM month) = 1 THEN revenue END), 0),
        COALESCE(SUM(CASE WHEN EXTRACT(MONTH FROM month) = 2 THEN revenue END), 0),
        COALESCE(SUM(CASE WHEN EXTRACT(MONTH FROM month) = 3 THEN revenue END), 0),
        COALESCE(SUM(CASE WHEN EXTRACT(MONTH FROM month) = 4 THEN revenue END), 0),
        COALESCE(SUM(CASE WHEN EXTRACT(MONTH FROM month) = 5 THEN revenue END), 0),
        COALESCE(SUM(CASE WHEN EXTRACT(MONTH FROM month) = 6 THEN revenue END), 0),
        COALESCE(SUM(CASE WHEN EXTRACT(MONTH FROM month) = 7 THEN revenue END), 0),
        COALESCE(SUM(CASE WHEN EXTRACT(MONTH FROM month) = 8 THEN revenue END), 0),
        COALESCE(SUM(CASE WHEN EXTRACT(MONTH FROM month) = 9 THEN revenue END), 0),
        COALESCE(SUM(CASE WHEN EXTRACT(MONTH FROM month) = 10 THEN revenue END), 0),
        COALESCE(SUM(CASE WHEN EXTRACT(MONTH FROM month) = 11 THEN revenue END), 0),
        COALESCE(SUM(CASE WHEN EXTRACT(MONTH FROM month) = 12 THEN revenue END), 0),
        COALESCE(SUM(revenue), 0)
    FROM (
        SELECT
            DATE_TRUNC('month', b.check_in_date) as month,
            COALESCE(SUM(bl.total_amount), 0) as revenue
        FROM bookings b
        LEFT JOIN stays s ON b.id = s.booking_id
        LEFT JOIN bills bl ON s.id = bl.stay_id
        GROUP BY DATE_TRUNC('month', b.check_in_date)
    ) monthly_data
    GROUP BY EXTRACT(YEAR FROM month)
    ORDER BY year;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION fn_get_guest_communication_list()
RETURNS TABLE (
    guest_id INTEGER,
    full_name VARCHAR,
    formatted_phone VARCHAR,
    email_domain VARCHAR,
    days_since_last_visit BIGINT,
    greeting_message TEXT
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        g.id::INTEGER,
        g.full_name::VARCHAR,
        CASE
            WHEN LENGTH(g.phone) = 11 THEN
                '+' || SUBSTRING(g.phone FROM 1 FOR 1) ||
                '(' || SUBSTRING(g.phone FROM 2 FOR 3) || ')' ||
                SUBSTRING(g.phone FROM 5 FOR 3) || '-' ||
                SUBSTRING(g.phone FROM 8 FOR 2) || '-' ||
                SUBSTRING(g.phone FROM 10 FOR 2)
            ELSE g.phone::VARCHAR
        END::VARCHAR,
        SUBSTRING(g.email FROM POSITION('@' IN g.email) + 1)::VARCHAR,
        COALESCE(
            (CURRENT_DATE - MAX(b.check_in_date::DATE))::BIGINT,
            0::BIGINT
        ),
        ('Dear ' || SPLIT_PART(g.full_name, ' ', 1) || ', welcome back!')::TEXT
    FROM guests g
    LEFT JOIN bookings b ON g.id = b.guest_id
    GROUP BY g.id, g.full_name, g.phone, g.email
    ORDER BY g.full_name;
END;
$$ LANGUAGE plpgsql;


CREATE TABLE IF NOT EXISTS scheduled_events (
    id SERIAL PRIMARY KEY,
    event_name VARCHAR(100) NOT NULL,
    event_type VARCHAR(50) NOT NULL,
    scheduled_time TIMESTAMP NOT NULL,
    executed BOOLEAN DEFAULT FALSE,
    executed_at TIMESTAMP,
    result TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE OR REPLACE FUNCTION fn_process_scheduled_events()
RETURNS INTEGER AS $$
DECLARE
    v_count INTEGER := 0;
    v_event RECORD;
BEGIN
    FOR v_event IN
        SELECT * FROM scheduled_events
        WHERE executed = FALSE
        AND scheduled_time <= CURRENT_TIMESTAMP
        ORDER BY scheduled_time
    LOOP
        BEGIN
            IF v_event.event_type = 'ROOM_STATUS_UPDATE' THEN
                UPDATE rooms r
                SET status = 'dirty'
                FROM stays s
                WHERE r.id = s.room_id
                AND s.status = 'active'
                AND s.planned_check_out < CURRENT_DATE;

                v_count := v_count + 1;
            ELSIF v_event.event_type = 'BILL_OVERDUE_CHECK' THEN
                UPDATE bills
                SET status = 'overdue'
                WHERE status = 'unpaid'
                AND due_date < CURRENT_DATE;

                v_count := v_count + 1;
            END IF;

            UPDATE scheduled_events
            SET executed = TRUE, executed_at = CURRENT_TIMESTAMP, result = 'Success'
            WHERE id = v_event.id;

        EXCEPTION WHEN OTHERS THEN
            UPDATE scheduled_events
            SET executed = TRUE, executed_at = CURRENT_TIMESTAMP, result = SQLERRM
            WHERE id = v_event.id;
        END;
    END LOOP;

    RETURN v_count;
END;
$$ LANGUAGE plpgsql;

CREATE INDEX IF NOT EXISTS idx_scheduled_events_execute
ON scheduled_events(executed, scheduled_time);

CREATE OR REPLACE FUNCTION trg_update_room_after_booking()
RETURNS TRIGGER AS $$
BEGIN
    IF NEW.status IN ('confirmed', 'checked_in') THEN
        UPDATE rooms SET status = 'occupied' WHERE id = NEW.room_id;
    ELSIF NEW.status = 'cancelled' THEN
        IF NOT EXISTS (
            SELECT 1 FROM bookings
            WHERE room_id = NEW.room_id
            AND status IN ('confirmed', 'checked_in')
            AND id != NEW.id
        ) THEN
            UPDATE rooms SET status = 'free' WHERE id = NEW.room_id;
        END IF;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
CREATE TRIGGER trg_update_room_after_booking
AFTER UPDATE ON bookings
FOR EACH ROW
EXECUTE FUNCTION trg_update_room_after_booking();

CREATE TRIGGER trg_audit_data_changes_guests AFTER INSERT OR UPDATE OR DELETE ON guests
FOR EACH ROW EXECUTE FUNCTION trg_audit_function();

CREATE TRIGGER trg_audit_data_changes_bookings AFTER INSERT OR UPDATE OR DELETE ON bookings
FOR EACH ROW EXECUTE FUNCTION trg_audit_function();

CREATE TRIGGER trg_audit_data_changes_bills AFTER INSERT OR UPDATE OR DELETE ON bills
FOR EACH ROW EXECUTE FUNCTION trg_audit_function();

CREATE TRIGGER trg_audit_data_changes_rooms AFTER INSERT OR UPDATE OR DELETE ON rooms
FOR EACH ROW EXECUTE FUNCTION trg_audit_function();

CREATE TRIGGER trg_audit_data_changes_stays AFTER INSERT OR UPDATE OR DELETE ON stays
FOR EACH ROW EXECUTE FUNCTION trg_audit_function();

CREATE TRIGGER trg_before_booking_insert BEFORE INSERT ON bookings
FOR EACH ROW EXECUTE FUNCTION trg_validate_booking();

CREATE TRIGGER trg_after_bill_update BEFORE UPDATE ON bills
FOR EACH ROW EXECUTE FUNCTION trg_update_paid_at();


INSERT INTO employees (full_name, position, login, password_hash, access_level) VALUES
('System Administrator', 'Administrator', 'admin', MD5('admin'), 'admin'),
('Reception Manager', 'Reception', 'reception', MD5('123'), 'reception'),
('Accountant', 'Accounting', 'accountant', MD5('123'), 'accounting'),
('Service Staff', 'Service', 'service', MD5('123'), 'service'),
('IT Administrator', 'IT', 'it_admin', MD5('123'), 'it');

INSERT INTO room_types (name, category, beds_count, amenities, description) VALUES
('Standard Single', 'Economy', 1, '["wifi", "tv", "shower"]'::jsonb, 'Cozy room with single bed'),
('Standard Double', 'Economy', 2, '["wifi", "tv", "shower"]'::jsonb, 'Comfortable room with double bed'),
('Deluxe', 'Premium', 2, '["wifi", "tv", "minibar", "balcony"]'::jsonb, 'Spacious room with premium amenities'),
('Suite', 'Luxury', 3, '["wifi", "tv", "minibar", "jacuzzi", "balcony"]'::jsonb, 'Luxury suite with living area');


INSERT INTO rooms (room_number, type_id, price, status, floor, description, max_capacity) VALUES
('101', 1, 2500.00, 'free', 1, 'Standard single room on first floor', 1),
('102', 1, 2500.00, 'free', 1, 'Standard single room on first floor', 1),
('103', 2, 3500.00, 'free', 1, 'Standard double room on first floor', 2),
('201', 2, 3500.00, 'free', 2, 'Standard double room on second floor', 2),
('202', 3, 5000.00, 'free', 2, 'Deluxe room on second floor', 2),
('301', 3, 5000.00, 'occupied', 3, 'Deluxe room on third floor', 2),
('302', 4, 8000.00, 'free', 3, 'Luxury suite on third floor', 3),
('401', 4, 8000.00, 'dirty', 4, 'Luxury suite on fourth floor', 3);


INSERT INTO guests (full_name, passport_data, birth_date, citizenship, phone, email, login, password_hash) VALUES
('Ivanov Ivan Ivanovich', '4500 123456', '1985-08-15', 'Russia', '+79001234567', 'ivanov@mail.ru', 'ivanov', MD5('123')),
('Petrov Petr Petrovich', '4500 654321', '1990-03-22', 'Russia', '+79007654321', 'petrov@mail.ru', 'petrov', MD5('123')),
('Smith John', 'AB1234567', '1988-11-30', 'USA', '+12025551234', 'smith@email.com', 'smith', MD5('123')),
('Mueller Hans', 'DE9876543', '1975-06-10', 'Germany', '+49301234567', 'mueller@email.de', 'mueller', MD5('123'));


INSERT INTO bookings (guest_id, room_id, check_in_date, check_out_date, status, guests_count) VALUES
(1, 6, '2025-01-10', '2025-01-15', 'checked_in', 1),
(2, 1, '2025-01-20', '2025-01-25', 'confirmed', 2),
(3, 3, '2025-02-01', '2025-02-05', 'confirmed', 1);


INSERT INTO stays (booking_id, room_id, actual_check_in, planned_check_out, status) VALUES
(1, 6, '2025-01-10 14:30:00', '2025-01-15 12:00:00', 'active');


INSERT INTO services (name, description, cost, responsible_employee_id) VALUES
('Breakfast', 'Buffet breakfast 7:00-10:00', 500.00, 2),
('Extra Cleaning', 'Additional room cleaning', 300.00, 4),
('Airport Transfer', 'Transfer to/from airport', 1500.00, 4),
('Late Checkout', 'Checkout after 12:00', 1000.00, 2),
('Mini Bar', 'Mini bar refreshment', 800.00, 4);


INSERT INTO bills (stay_id, total_amount, status, created_at, due_date) VALUES
(1, 25000.00, 'unpaid', CURRENT_TIMESTAMP, CURRENT_DATE + INTERVAL '7 days');

-- Сводка по таблицам
SELECT table_name FROM information_schema.tables WHERE table_schema = 'public' ORDER BY table_name;

-- Счётчик строк в основных таблицах
SELECT 'employees' AS table_name, COUNT(*) AS row_count FROM employees
UNION ALL SELECT 'guests', COUNT(*) FROM guests
UNION ALL SELECT 'rooms', COUNT(*) FROM rooms
UNION ALL SELECT 'bookings', COUNT(*) FROM bookings;

-- Статистика объектов БД
SELECT 'Tables' as object_type, COUNT(*) as count FROM information_schema.tables WHERE table_schema = 'public'
UNION ALL
SELECT 'Views', COUNT(*) FROM information_schema.views WHERE table_schema = 'public'
UNION ALL
SELECT 'Functions', COUNT(*) FROM pg_proc p
JOIN pg_namespace n ON p.pronamespace = n.oid
WHERE n.nspname = 'public' AND p.prokind = 'f'
UNION ALL
SELECT 'Procedures', COUNT(*) FROM pg_proc p
JOIN pg_namespace n ON p.pronamespace = n.oid
WHERE n.nspname = 'public' AND p.prokind = 'p'
UNION ALL
SELECT 'Triggers', COUNT(*) FROM information_schema.triggers WHERE trigger_schema = 'public';

-- Список функций
SELECT routine_name, routine_type
FROM information_schema.routines
WHERE routine_schema = 'public' AND routine_name LIKE 'fn_%'
ORDER BY routine_name;

-- Список процедур
SELECT routine_name, routine_type
FROM information_schema.routines
WHERE routine_schema = 'public' AND routine_name LIKE 'sp_%'
ORDER BY routine_name;

-- Список представлений
SELECT table_name FROM information_schema.views WHERE table_schema = 'public' ORDER BY table_name;

-- Альтернативный список функций/процедур через pg_proc
SELECT
    p.proname as function_name,
    CASE p.prokind
        WHEN 'f' THEN 'FUNCTION'
        WHEN 'p' THEN 'PROCEDURE'
        WHEN 'a' THEN 'AGGREGATE'
        WHEN 'w' THEN 'WINDOW'
    END as type
FROM pg_proc p
JOIN pg_namespace n ON p.pronamespace = n.oid
WHERE n.nspname = 'public'
  AND (p.proname LIKE 'fn_%' OR p.proname LIKE 'sp_%')
ORDER BY p.proname;

-- Список view через pg_views
SELECT schemaname, viewname FROM pg_views WHERE schemaname = 'public' ORDER BY viewname;

-- Список триггеров
SELECT trigger_name, event_manipulation, event_object_table, action_statement
FROM information_schema.triggers WHERE trigger_schema = 'public';

-- Тестовые вызовы функций
SELECT * FROM fn_get_guests_with_active_bookings() LIMIT 5;
SELECT * FROM fn_get_room_ranking_by_revenue() LIMIT 10;
SELECT * FROM fn_get_service_hierarchy();
SELECT * FROM fn_get_monthly_revenue_pivot();
SELECT * FROM fn_get_all_users_summary();
SELECT * FROM fn_get_high_revenue_months(1000);
SELECT * FROM fn_get_guest_communication_list() LIMIT 5;