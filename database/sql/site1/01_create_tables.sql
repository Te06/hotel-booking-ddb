
-- =========================================================
-- HOTEL BOOKING DISTRIBUTED DATABASE
-- Site: Site 1
-- Schema: HOTEL_DDB
-- File: 01_create_tables.sql
-- Predicate: country = 'PRT'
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


-- TABLE 2: BOOKING_1
-- Primary Horizontal Fragmentation

CREATE TABLE BOOKING_1 (
    booking_id NUMBER(10),
    hotel_id NUMBER(5) NOT NULL,
    arrival_year NUMBER(4) NOT NULL,
    country VARCHAR2(3 CHAR) NOT NULL,
    customer_type VARCHAR2(20 CHAR) NOT NULL,
    market_segment VARCHAR2(30 CHAR) NOT NULL,
    lead_time NUMBER(5) NOT NULL,
    adr NUMBER(10,2) NOT NULL,
    is_canceled NUMBER(1) NOT NULL,

    CONSTRAINT pk_booking_1
        PRIMARY KEY (booking_id),

    CONSTRAINT fk_booking_1_hotel
        FOREIGN KEY (hotel_id)
        REFERENCES HOTEL(hotel_id),

    CONSTRAINT chk_booking_1_country
        CHECK (country = 'PRT'),

    CONSTRAINT chk_booking_1_lead_time
        CHECK (lead_time >= 0),

    CONSTRAINT chk_booking_1_is_canceled
        CHECK (is_canceled IN (0, 1))
);


-- TABLE 3: STAY_DETAILS_1
-- Derived Horizontal Fragmentation

CREATE TABLE STAY_DETAILS_1 (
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

    CONSTRAINT pk_stay_details_1
        PRIMARY KEY (booking_id),

    CONSTRAINT fk_stay_details_1_booking
        FOREIGN KEY (booking_id)
        REFERENCES BOOKING_1(booking_id),

    CONSTRAINT chk_sd1_arrival_day
        CHECK (arrival_day BETWEEN 1 AND 31),

    CONSTRAINT chk_sd1_adults
        CHECK (adults >= 0),

    CONSTRAINT chk_sd1_children
        CHECK (children >= 0),

    CONSTRAINT chk_sd1_babies
        CHECK (babies >= 0),

    CONSTRAINT chk_sd1_weekend_nights
        CHECK (weekend_nights >= 0),

    CONSTRAINT chk_sd1_week_nights
        CHECK (week_nights >= 0)
);
