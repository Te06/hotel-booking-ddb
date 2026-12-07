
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
