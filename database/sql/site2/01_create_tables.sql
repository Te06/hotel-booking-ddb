
-- =========================================================
-- HOTEL BOOKING DISTRIBUTED DATABASE
-- Site: Site 2
-- File: 01_create_tables.sql
-- Purpose: Create physical database schema for Site 2
-- =========================================================


-- =========================================================
-- TABLE 1: HOTEL
-- Fragmentation type: Full Replication
-- =========================================================
SET SQLBLANKLINES ON

CREATE TABLE HOTEL (
    hotel_id NUMBER(5),
    hotel_name VARCHAR2(50 CHAR) NOT NULL,

    CONSTRAINT pk_hotel
        PRIMARY KEY (hotel_id)
);


-- =========================================================
-- TABLE 2: BOOKING_2
-- Fragmentation type: Primary Horizontal Fragmentation
-- Site: Site 2
-- Predicate: country IN ('GBR', 'FRA', 'ESP', 'DEU')
-- =========================================================

CREATE TABLE BOOKING_2 (
    booking_id NUMBER(10),
    hotel_id NUMBER(5) NOT NULL,
    arrival_year NUMBER(4) NOT NULL,
    country VARCHAR2(3 CHAR) NOT NULL,
    customer_type VARCHAR2(20 CHAR) NOT NULL,
    market_segment VARCHAR2(30 CHAR) NOT NULL,
    lead_time NUMBER(5) NOT NULL,
    adr NUMBER(10,2) NOT NULL,
    is_canceled NUMBER(1) NOT NULL,

    CONSTRAINT pk_booking_2
        PRIMARY KEY (booking_id),

    CONSTRAINT fk_booking_2_hotel
        FOREIGN KEY (hotel_id)
        REFERENCES HOTEL(hotel_id),

    CONSTRAINT chk_booking_2_country
        CHECK (country IN ('GBR', 'FRA', 'ESP', 'DEU')),

    CONSTRAINT chk_booking_2_lead_time
        CHECK (lead_time >= 0),

    CONSTRAINT chk_booking_2_is_canceled
        CHECK (is_canceled IN (0, 1))
);


-- =========================================================
-- TABLE 3: STAY_DETAILS_2
-- Fragmentation type: Derived Horizontal Fragmentation
-- Site: Site 2
-- Derived from: BOOKING_2
-- =========================================================

CREATE TABLE STAY_DETAILS_2 (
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

    CONSTRAINT pk_stay_details_2
        PRIMARY KEY (booking_id),

    CONSTRAINT fk_stay_details_2_booking
        FOREIGN KEY (booking_id)
        REFERENCES BOOKING_2(booking_id),

    CONSTRAINT chk_sd2_arrival_day
        CHECK (arrival_day BETWEEN 1 AND 31),

    CONSTRAINT chk_sd2_adults
        CHECK (adults >= 0),

    CONSTRAINT chk_sd2_children
        CHECK (children >= 0),

    CONSTRAINT chk_sd2_babies
        CHECK (babies >= 0),

    CONSTRAINT chk_sd2_weekend_nights
        CHECK (weekend_nights >= 0),

    CONSTRAINT chk_sd2_week_nights
        CHECK (week_nights >= 0)
);
