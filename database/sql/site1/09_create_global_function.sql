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
