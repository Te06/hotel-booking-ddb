
-- =========================================================
-- HOTEL BOOKING DISTRIBUTED DATABASE
-- Site: Site 3
-- Schema: HOTEL_DDB
-- File: 01_create_tables.sql
-- Fragmentation: Hybrid Fragmentation
-- =========================================================

-- TABLE 1: HOTEL
-- Full Replication

SET SQLBLANKLINES ON

CREATE TABLE HOTEL (
    hotel_id NUMBER(5),
    hotel_name VARCHAR2(50 CHAR) NOT NULL,

    CONSTRAINT pk_hotel
        PRIMARY KEY (hotel_id)
);


-- TABLE 2: BOOKING_3A
-- Horizontal + Vertical Fragmentation

CREATE TABLE BOOKING_3A (
    booking_id NUMBER(10),
    hotel_id NUMBER(5) NOT NULL,
    arrival_year NUMBER(4) NOT NULL,
    country VARCHAR2(3 CHAR),
    customer_type VARCHAR2(20 CHAR) NOT NULL,

    CONSTRAINT pk_booking_3a
        PRIMARY KEY (booking_id),

    CONSTRAINT fk_booking_3a_hotel
        FOREIGN KEY (hotel_id)
        REFERENCES HOTEL(hotel_id),

    CONSTRAINT chk_booking_3a_country
        CHECK (
            country NOT IN (
                'PRT', 'GBR', 'FRA', 'ESP', 'DEU'
            )
            OR country IS NULL
        )
);


-- TABLE 3: BOOKING_3B
-- Vertical Fragmentation

CREATE TABLE BOOKING_3B (
    booking_id NUMBER(10),
    market_segment VARCHAR2(30 CHAR) NOT NULL,
    lead_time NUMBER(5) NOT NULL,
    adr NUMBER(10,2) NOT NULL,
    is_canceled NUMBER(1) NOT NULL,

    CONSTRAINT pk_booking_3b
        PRIMARY KEY (booking_id),

    CONSTRAINT fk_booking_3b_booking_3a
        FOREIGN KEY (booking_id)
        REFERENCES BOOKING_3A(booking_id),

    CONSTRAINT chk_booking_3b_lead_time
        CHECK (lead_time >= 0),

    CONSTRAINT chk_booking_3b_is_canceled
        CHECK (is_canceled IN (0, 1))
);


-- TABLE 4: STAY_DETAILS_3
-- Derived Horizontal Fragmentation

CREATE TABLE STAY_DETAILS_3 (
    booking_id NUMBER(10),
    arrival_month VARCHAR2(10 CHAR) NOT NULL,
    arrival_day NUMBER(2) NOT NULL,
    adults NUMBER(3) NOT NULL,
    children NUMBER(3),
    babies NUMBER(3) NOT NULL,
    weekend_nights NUMBER(3) NOT NULL,
    week_nights NUMBER(3) NOT NULL,
    reserved_room_type CHAR(1) NOT NULL,
    meal VARCHAR2(15 CHAR) NOT NULL,

    CONSTRAINT pk_stay_details_3
        PRIMARY KEY (booking_id),

    CONSTRAINT fk_stay_details_3_booking
        FOREIGN KEY (booking_id)
        REFERENCES BOOKING_3A(booking_id),

    CONSTRAINT chk_sd3_arrival_day
        CHECK (arrival_day BETWEEN 1 AND 31),

    CONSTRAINT chk_sd3_adults
        CHECK (adults >= 0),

    CONSTRAINT chk_sd3_children
        CHECK (children >= 0),

    CONSTRAINT chk_sd3_babies
        CHECK (babies >= 0),

    CONSTRAINT chk_sd3_weekend_nights
        CHECK (weekend_nights >= 0),

    CONSTRAINT chk_sd3_week_nights
        CHECK (week_nights >= 0)
);
