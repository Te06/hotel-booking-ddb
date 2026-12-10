SET SQLBLANKLINES ON
SET SERVEROUTPUT ON
WHENEVER SQLERROR EXIT SQL.SQLCODE ROLLBACK
DECLARE
    v_expected NUMBER;
    v_actual NUMBER;
BEGIN
    FOR h IN (SELECT hotel_id FROM HOTEL ORDER BY hotel_id) LOOP
        SELECT NVL(SUM(b.adr * (s.weekend_nights + s.week_nights)), 0)
        INTO v_expected
        FROM BOOKING_GLOBAL b JOIN STAY_DETAILS_GLOBAL s ON b.booking_id = s.booking_id
        WHERE b.hotel_id = h.hotel_id AND b.is_canceled = 0;
        v_actual := CalculateGlobalRevenue(h.hotel_id);
        IF v_actual IS NULL OR v_actual <> v_expected THEN
            RAISE_APPLICATION_ERROR(-20030, 'Global revenue FAIL');
        END IF;
        DBMS_OUTPUT.PUT_LINE('Hotel ' || h.hotel_id || ': global revenue = ' || v_actual || ' PASS');
    END LOOP;
END;
/
ROLLBACK;
WHENEVER SQLERROR CONTINUE NONE
