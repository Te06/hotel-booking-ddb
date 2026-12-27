-- Site 3: transactional audit of local physical booking fragments.
-- Run ONCE in a dedicated HOTEL_DDB deployment session after tables exist.
-- Requires CREATE TABLE and CREATE TRIGGER; DDL implicitly commits in Oracle.
-- Existing deployments: do not rerun schema creation or import the dataset.
SET SQLBLANKLINES ON
WHENEVER SQLERROR EXIT SQL.SQLCODE ROLLBACK

CREATE TABLE BOOKING_AUDIT (
    audit_id NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    site_id NUMBER(1) NOT NULL CHECK (site_id = 3),
    fragment_name VARCHAR2(30 CHAR) NOT NULL,
    operation VARCHAR2(6 CHAR) NOT NULL CHECK (operation IN ('INSERT', 'UPDATE', 'DELETE')),
    changed_at TIMESTAMP WITH TIME ZONE DEFAULT SYSTIMESTAMP NOT NULL,
    changed_by VARCHAR2(128 CHAR) NOT NULL,
    old_booking_id NUMBER(10),
    old_hotel_id NUMBER(5),
    old_arrival_year NUMBER(4),
    old_country VARCHAR2(3 CHAR),
    old_customer_type VARCHAR2(20 CHAR),
    old_market_segment VARCHAR2(30 CHAR),
    old_lead_time NUMBER(5),
    old_adr NUMBER(10,2),
    old_is_canceled NUMBER(1),
    new_booking_id NUMBER(10),
    new_hotel_id NUMBER(5),
    new_arrival_year NUMBER(4),
    new_country VARCHAR2(3 CHAR),
    new_customer_type VARCHAR2(20 CHAR),
    new_market_segment VARCHAR2(30 CHAR),
    new_lead_time NUMBER(5),
    new_adr NUMBER(10,2),
    new_is_canceled NUMBER(1)
);

-- No foreign key to booking: history must survive deletion of its source row.

CREATE OR REPLACE TRIGGER TRG_BOOKING_3A_AUDIT
AFTER INSERT OR UPDATE OR DELETE ON BOOKING_3A
FOR EACH ROW
DECLARE
    v_operation VARCHAR2(6);
BEGIN
    IF INSERTING THEN
        v_operation := 'INSERT';
    ELSIF UPDATING THEN
        v_operation := 'UPDATE';
    ELSE
        v_operation := 'DELETE';
    END IF;
    INSERT INTO BOOKING_AUDIT (
        site_id, fragment_name, operation, changed_by,
        old_booking_id, old_hotel_id, old_arrival_year, old_country,
        old_customer_type, old_market_segment, old_lead_time, old_adr,
        old_is_canceled, new_booking_id, new_hotel_id, new_arrival_year,
        new_country, new_customer_type, new_market_segment, new_lead_time,
        new_adr, new_is_canceled
    ) VALUES (
        3, 'BOOKING_3A', v_operation, SYS_CONTEXT('USERENV', 'SESSION_USER'),
        :OLD.booking_id, :OLD.hotel_id, :OLD.arrival_year, :OLD.country,
        :OLD.customer_type, NULL, NULL, NULL,
        NULL, :NEW.booking_id, :NEW.hotel_id, :NEW.arrival_year,
        :NEW.country, :NEW.customer_type, NULL, NULL,
        NULL, NULL
    );
END;
/
SHOW ERRORS TRIGGER TRG_BOOKING_3A_AUDIT

CREATE OR REPLACE TRIGGER TRG_BOOKING_3B_AUDIT
AFTER INSERT OR UPDATE OR DELETE ON BOOKING_3B
FOR EACH ROW
DECLARE
    v_operation VARCHAR2(6);
BEGIN
    IF INSERTING THEN
        v_operation := 'INSERT';
    ELSIF UPDATING THEN
        v_operation := 'UPDATE';
    ELSE
        v_operation := 'DELETE';
    END IF;
    INSERT INTO BOOKING_AUDIT (
        site_id, fragment_name, operation, changed_by,
        old_booking_id, old_hotel_id, old_arrival_year, old_country,
        old_customer_type, old_market_segment, old_lead_time, old_adr,
        old_is_canceled, new_booking_id, new_hotel_id, new_arrival_year,
        new_country, new_customer_type, new_market_segment, new_lead_time,
        new_adr, new_is_canceled
    ) VALUES (
        3, 'BOOKING_3B', v_operation, SYS_CONTEXT('USERENV', 'SESSION_USER'),
        :OLD.booking_id, NULL, NULL, NULL,
        NULL, :OLD.market_segment, :OLD.lead_time, :OLD.adr,
        :OLD.is_canceled, :NEW.booking_id, NULL, NULL,
        NULL, NULL, :NEW.market_segment, :NEW.lead_time,
        :NEW.adr, :NEW.is_canceled
    );
END;
/
SHOW ERRORS TRIGGER TRG_BOOKING_3B_AUDIT

-- SHOW ERRORS alone does not make an invalid trigger fail a script.
DECLARE
    v_count NUMBER;
BEGIN
    SELECT COUNT(*) INTO v_count FROM user_objects
    WHERE object_type = 'TRIGGER' AND status = 'VALID'
      AND object_name IN ('TRG_BOOKING_3A_AUDIT', 'TRG_BOOKING_3B_AUDIT');
    IF v_count <> 2 THEN
        RAISE_APPLICATION_ERROR(-20040, 'Audit trigger compilation failed; inspect USER_ERRORS');
    END IF;
END;
/
WHENEVER SQLERROR CONTINUE NONE
