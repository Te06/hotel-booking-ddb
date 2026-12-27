-- Consolidated report SQL for Site 3.
-- Apply to a fresh HOTEL_DDB schema after the schema user and privileges exist.
-- Runtime Database Link prompts are retained; no credentials are stored here.


-- ============================================================
-- Physical tables
-- Source: database/sql/site3/01_create_tables.sql
-- ============================================================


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


-- ============================================================
-- Private Database Links
-- Source: database/sql/site3/06_create_database_links.sql
-- ============================================================


SET SQLBLANKLINES ON
SET VERIFY OFF
SET ECHO OFF

-- =====================================================
-- SITE 3 - TẠO DATABASE LINK
-- =====================================================

-- Nhập thông tin kết nối đến Site 1
ACCEPT site1_ip CHAR PROMPT 'Nhap IP Site 1: '
ACCEPT site1_port NUMBER PROMPT 'Nhap Port Site 1: '
ACCEPT site1_service CHAR PROMPT 'Nhap Service Name Site 1: '
ACCEPT site1_password CHAR PROMPT 'Nhap mat khau Site 1: ' HIDE

-- Tạo liên kết từ Site 3 đến Site 1
CREATE DATABASE LINK SITE1_LINK
CONNECT TO HOTEL_DDB
IDENTIFIED BY "&site1_password"
USING '(DESCRIPTION=
    (ADDRESS=
        (PROTOCOL=TCP)
        (HOST=&site1_ip)
        (PORT=&site1_port)
    )
    (CONNECT_DATA=
        (SERVICE_NAME=&site1_service)
    )
)';

-- Xóa các biến chứa thông tin kết nối Site 1
UNDEFINE site1_ip
UNDEFINE site1_port
UNDEFINE site1_service
UNDEFINE site1_password


-- Nhập thông tin kết nối đến Site 2
ACCEPT site2_ip CHAR PROMPT 'Nhap IP Site 2: '
ACCEPT site2_port NUMBER PROMPT 'Nhap Port Site 2: '
ACCEPT site2_service CHAR PROMPT 'Nhap Service Name Site 2: '
ACCEPT site2_password CHAR PROMPT 'Nhap mat khau Site 2: ' HIDE

-- Tạo liên kết từ Site 3 đến Site 2
CREATE DATABASE LINK SITE2_LINK
CONNECT TO HOTEL_DDB
IDENTIFIED BY "&site2_password"
USING '(DESCRIPTION=
    (ADDRESS=
        (PROTOCOL=TCP)
        (HOST=&site2_ip)
        (PORT=&site2_port)
    )
    (CONNECT_DATA=
        (SERVICE_NAME=&site2_service)
    )
)';

-- Xóa các biến chứa thông tin kết nối Site 2
UNDEFINE site2_ip
UNDEFINE site2_port
UNDEFINE site2_service
UNDEFINE site2_password

SET VERIFY ON


-- ============================================================
-- Stored procedures and local revenue function
-- Source: database/sql/site3/04_create_procedures.sql
-- ============================================================


SET SQLBLANKLINES ON

-- Procedure thêm booking tại Site 3
CREATE OR REPLACE PROCEDURE InsertBooking (
    p_booking_id     IN NUMBER,
    p_hotel_id       IN NUMBER,
    p_arrival_year   IN NUMBER,
    p_country        IN VARCHAR2,
    p_customer_type  IN VARCHAR2,
    p_market_segment IN VARCHAR2,
    p_lead_time      IN NUMBER,
    p_adr            IN NUMBER,
    p_is_canceled    IN NUMBER
)
AS
BEGIN
    -- Site 3 lưu các quốc gia còn lại và NULL
    IF p_country IN ('PRT', 'GBR', 'FRA', 'ESP', 'DEU')
    THEN
        RAISE_APPLICATION_ERROR(
            -20001, 'Country khong thuoc Site 3'
        );
    END IF;

    -- Đánh dấu vị trí trước khi thêm dữ liệu
    SAVEPOINT before_insert_booking;

    BEGIN
        -- Thêm nhóm thuộc tính của phân mảnh dọc A
        INSERT INTO BOOKING_3A (
            booking_id, hotel_id, arrival_year,
            country, customer_type
        )
        VALUES (
            p_booking_id, p_hotel_id, p_arrival_year,
            p_country, p_customer_type
        );

        -- Thêm nhóm thuộc tính của phân mảnh dọc B
        INSERT INTO BOOKING_3B (
            booking_id, market_segment,
            lead_time, adr, is_canceled
        )
        VALUES (
            p_booking_id, p_market_segment,
            p_lead_time, p_adr, p_is_canceled
        );

    EXCEPTION
        -- Nếu xảy ra lỗi, hoàn tác cả hai thao tác INSERT
        WHEN OTHERS THEN
            ROLLBACK TO before_insert_booking;
            RAISE;
    END;
END;
/


-- Procedure xem thông tin booking tại Site 3
CREATE OR REPLACE PROCEDURE GetBooking (
    p_booking_id IN NUMBER,
    p_result OUT SYS_REFCURSOR
)
AS
BEGIN
    -- Kết hợp hai phân mảnh dọc bằng booking_id
    -- để khôi phục đầy đủ thông tin booking
    OPEN p_result FOR
        SELECT a.booking_id,
               a.hotel_id,
               a.arrival_year,
               a.country,
               a.customer_type,
               b.market_segment,
               b.lead_time,
               b.adr,
               b.is_canceled
        FROM BOOKING_3A a
        JOIN BOOKING_3B b
            ON a.booking_id = b.booking_id
        WHERE a.booking_id = p_booking_id;
END;
/


-- Procedure thêm thông tin lưu trú tại Site 3
CREATE OR REPLACE PROCEDURE InsertStayDetails (
    p_booking_id         IN NUMBER,
    p_arrival_month      IN VARCHAR2,
    p_arrival_day        IN NUMBER,
    p_adults             IN NUMBER,
    p_children           IN NUMBER,
    p_babies             IN NUMBER,
    p_weekend_nights     IN NUMBER,
    p_week_nights        IN NUMBER,
    p_reserved_room_type IN VARCHAR2,
    p_meal               IN VARCHAR2
)
AS
BEGIN
    -- Thêm thông tin lưu trú vào bảng tại Site 3
    -- booking_id tham chiếu đến bảng BOOKING_3A
    INSERT INTO STAY_DETAILS_3 (
        booking_id,
        arrival_month,
        arrival_day,
        adults,
        children,
        babies,
        weekend_nights,
        week_nights,
        reserved_room_type,
        meal
    )
    VALUES (
        p_booking_id,
        p_arrival_month,
        p_arrival_day,
        p_adults,
        p_children,
        p_babies,
        p_weekend_nights,
        p_week_nights,
        p_reserved_room_type,
        p_meal
    );
END;
/


-- Procedure xem thông tin lưu trú tại Site 3
CREATE OR REPLACE PROCEDURE GetStayDetails (
    p_booking_id IN NUMBER,
    p_result OUT SYS_REFCURSOR
)
AS
BEGIN
    -- Lấy thông tin lưu trú theo mã booking
    OPEN p_result FOR
        SELECT *
        FROM STAY_DETAILS_3
        WHERE booking_id = p_booking_id;
END;
/

-- CRUD extension: country and booking_id cannot be changed. Caller controls COMMIT.

CREATE OR REPLACE PROCEDURE UpdateBooking (
    p_booking_id IN NUMBER,
    p_hotel_id IN NUMBER,
    p_arrival_year IN NUMBER,
    p_customer_type IN VARCHAR2,
    p_market_segment IN VARCHAR2,
    p_lead_time IN NUMBER,
    p_adr IN NUMBER,
    p_is_canceled IN NUMBER
)
AS
BEGIN
    SAVEPOINT before_updatebooking;
    BEGIN
        UPDATE BOOKING_3A
        SET hotel_id = p_hotel_id,
            arrival_year = p_arrival_year,
            customer_type = p_customer_type
        WHERE booking_id = p_booking_id;
        IF SQL%ROWCOUNT = 0 THEN
            RAISE_APPLICATION_ERROR(-20020, 'Booking fragment not found');
        END IF;
        UPDATE BOOKING_3B
        SET market_segment = p_market_segment,
            lead_time = p_lead_time,
            adr = p_adr,
            is_canceled = p_is_canceled
        WHERE booking_id = p_booking_id;
        IF SQL%ROWCOUNT = 0 THEN
            RAISE_APPLICATION_ERROR(-20020, 'Booking fragment not found');
        END IF;
    EXCEPTION
        WHEN OTHERS THEN
            ROLLBACK TO before_updatebooking;
            RAISE;
    END;
END;
/
SHOW ERRORS PROCEDURE UpdateBooking

CREATE OR REPLACE PROCEDURE DeleteBooking (
    p_booking_id IN NUMBER
)
AS
BEGIN
    SAVEPOINT before_deletebooking;
    BEGIN
        DELETE FROM STAY_DETAILS_3 WHERE booking_id = p_booking_id;
        DELETE FROM BOOKING_3B WHERE booking_id = p_booking_id;
        DELETE FROM BOOKING_3A WHERE booking_id = p_booking_id;
        IF SQL%ROWCOUNT = 0 THEN
            RAISE_APPLICATION_ERROR(-20020, 'Booking not found');
        END IF;
    EXCEPTION
        WHEN OTHERS THEN
            ROLLBACK TO before_deletebooking;
            RAISE;
    END;
END;
/
SHOW ERRORS PROCEDURE DeleteBooking

CREATE OR REPLACE PROCEDURE UpdateStayDetails (
    p_booking_id IN NUMBER,
    p_arrival_month IN VARCHAR2,
    p_arrival_day IN NUMBER,
    p_adults IN NUMBER,
    p_children IN NUMBER,
    p_babies IN NUMBER,
    p_weekend_nights IN NUMBER,
    p_week_nights IN NUMBER,
    p_reserved_room_type IN VARCHAR2,
    p_meal IN VARCHAR2
)
AS
BEGIN
    UPDATE STAY_DETAILS_3
    SET arrival_month = p_arrival_month,
        arrival_day = p_arrival_day,
        adults = p_adults,
        children = p_children,
        babies = p_babies,
        weekend_nights = p_weekend_nights,
        week_nights = p_week_nights,
        reserved_room_type = p_reserved_room_type,
        meal = p_meal
    WHERE booking_id = p_booking_id;
    IF SQL%ROWCOUNT = 0 THEN
        RAISE_APPLICATION_ERROR(-20020, 'Booking fragment not found');
    END IF;
END;
/
SHOW ERRORS PROCEDURE UpdateStayDetails

CREATE OR REPLACE PROCEDURE DeleteStayDetails (
    p_booking_id IN NUMBER
)
AS
BEGIN
    DELETE FROM STAY_DETAILS_3 WHERE booking_id = p_booking_id;
    IF SQL%ROWCOUNT = 0 THEN
        RAISE_APPLICATION_ERROR(-20020, 'Stay details not found');
    END IF;
END;
/
SHOW ERRORS PROCEDURE DeleteStayDetails

-- Estimated room revenue, excluding canceled bookings.
CREATE OR REPLACE FUNCTION CalculateTotalRevenue (
    p_hotel_id IN NUMBER
) RETURN NUMBER
AS
    v_revenue NUMBER;
BEGIN
    SELECT NVL(SUM(b.adr * (s.weekend_nights + s.week_nights)), 0)
    INTO v_revenue
    FROM BOOKING_3A a JOIN BOOKING_3B b ON a.booking_id = b.booking_id
    JOIN STAY_DETAILS_3 s ON a.booking_id = s.booking_id
    WHERE a.hotel_id = p_hotel_id AND b.is_canceled = 0;
    RETURN v_revenue;
END;
/
SHOW ERRORS FUNCTION CalculateTotalRevenue


-- ============================================================
-- Reconstructed Site 3 vertical fragment (restored from task reference)
-- ============================================================
CREATE OR REPLACE VIEW BOOKING_VERTICAL_VIEW AS
SELECT a.booking_id, a.hotel_id, a.arrival_year, a.country, a.customer_type,
       b.market_segment, b.lead_time, b.adr, b.is_canceled
FROM BOOKING_3A a
JOIN BOOKING_3B b ON a.booking_id = b.booking_id
WITH READ ONLY;

-- ============================================================
-- Existing global views (source: database/sql/site3/07_create_global_views.sql)
-- ============================================================


SET SQLBLANKLINES ON

-- =====================================================
-- SITE 3 - TẠO CÁC VIEW TOÀN CỤC
-- =====================================================

-- 1. Xem danh sách khách sạn toàn cục
-- HOTEL được sao chép đầy đủ tại cả 3 Site
-- Chỉ cần lấy dữ liệu từ bảng HOTEL cục bộ
CREATE OR REPLACE VIEW HOTEL_GLOBAL AS
SELECT hotel_id, hotel_name
FROM HOTEL
WITH READ ONLY;


-- 2. Tái thiết quan hệ BOOKING toàn cục
CREATE OR REPLACE VIEW BOOKING_GLOBAL AS

-- Lấy phân mảnh ngang từ Site 1
SELECT booking_id, hotel_id, arrival_year,
       country, customer_type, market_segment,
       lead_time, adr, is_canceled
FROM BOOKING_1@SITE1_LINK

UNION ALL

-- Lấy phân mảnh ngang từ Site 2
SELECT booking_id, hotel_id, arrival_year,
       country, customer_type, market_segment,
       lead_time, adr, is_canceled
FROM BOOKING_2@SITE2_LINK

UNION ALL

-- JOIN hai phân mảnh dọc cục bộ tại Site 3
SELECT a.booking_id,
       a.hotel_id,
       a.arrival_year,
       a.country,
       a.customer_type,
       b.market_segment,
       b.lead_time,
       b.adr,
       b.is_canceled
FROM BOOKING_3A a
JOIN BOOKING_3B b
    ON a.booking_id = b.booking_id
WITH READ ONLY;


-- 3. Tái thiết quan hệ STAY_DETAILS toàn cục
CREATE OR REPLACE VIEW STAY_DETAILS_GLOBAL AS

-- Lấy dữ liệu lưu trú từ Site 1
SELECT booking_id, arrival_month, arrival_day,
       adults, children, babies,
       weekend_nights, week_nights,
       reserved_room_type, meal
FROM STAY_DETAILS_1@SITE1_LINK

UNION ALL

-- Lấy dữ liệu lưu trú từ Site 2
SELECT booking_id, arrival_month, arrival_day,
       adults, children, babies,
       weekend_nights, week_nights,
       reserved_room_type, meal
FROM STAY_DETAILS_2@SITE2_LINK

UNION ALL

-- Lấy dữ liệu lưu trú cục bộ tại Site 3
SELECT booking_id, arrival_month, arrival_day,
       adults, children, babies,
       weekend_nights, week_nights,
       reserved_room_type, meal
FROM STAY_DETAILS_3
WITH READ ONLY;


-- ============================================================
-- Horizontal booking view with source site (restored from task reference)
-- ============================================================
CREATE OR REPLACE VIEW BOOKING_HORIZONTAL_VIEW AS
SELECT 'SITE 1' AS site_name, booking_id, hotel_id, arrival_year, country,
       customer_type, market_segment, lead_time, adr, is_canceled
FROM BOOKING_1@SITE1_LINK
UNION ALL
SELECT 'SITE 2', booking_id, hotel_id, arrival_year, country,
       customer_type, market_segment, lead_time, adr, is_canceled
FROM BOOKING_2@SITE2_LINK
UNION ALL
SELECT 'SITE 3', booking_id, hotel_id, arrival_year, country,
       customer_type, market_segment, lead_time, adr, is_canceled
FROM BOOKING_VERTICAL_VIEW
WITH READ ONLY;

-- ============================================================
-- Global revenue function (source: database/sql/site3/09_create_global_function.sql)
-- ============================================================

SET SQLBLANKLINES ON

-- Run after 07_create_global_views.sql and database links are available.
CREATE OR REPLACE FUNCTION CalculateGlobalRevenue (
    p_hotel_id IN NUMBER
) RETURN NUMBER
AS
    v_revenue NUMBER;
BEGIN
    SELECT NVL(SUM(a.adr * (s.weekend_nights + s.week_nights)), 0)
    INTO v_revenue
    FROM BOOKING_GLOBAL a
    JOIN STAY_DETAILS_GLOBAL s ON a.booking_id = s.booking_id
    WHERE a.hotel_id = p_hotel_id AND a.is_canceled = 0;
    RETURN v_revenue;
END;
/
SHOW ERRORS FUNCTION CalculateGlobalRevenue


-- ============================================================
-- Booking audit table and triggers
-- Source: database/sql/site3/12_create_audit_triggers.sql
-- ============================================================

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
