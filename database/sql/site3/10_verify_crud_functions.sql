SET SQLBLANKLINES ON
SET AUTOCOMMIT OFF
SET SERVEROUTPUT ON
WHENEVER SQLERROR EXIT SQL.SQLCODE ROLLBACK

DECLARE
    v_count NUMBER;
    v_base NUMBER;
    v_value NUMBER;
    v_before NUMBER;
    PROCEDURE assert_equal(p_actual NUMBER, p_expected NUMBER, p_label VARCHAR2) IS
    BEGIN
        IF p_actual IS NULL OR p_actual <> p_expected THEN
            RAISE_APPLICATION_ERROR(-20030, p_label || ' FAIL');
        END IF;
        DBMS_OUTPUT.PUT_LINE(p_label || ' PASS');
    END;
BEGIN
    SELECT COUNT(*) INTO v_count FROM user_objects
    WHERE object_type IN ('PROCEDURE','FUNCTION') AND status = 'VALID'
      AND object_name IN ('INSERTBOOKING','GETBOOKING','INSERTSTAYDETAILS','GETSTAYDETAILS',
          'UPDATEBOOKING','DELETEBOOKING','UPDATESTAYDETAILS','DELETESTAYDETAILS','CALCULATETOTALREVENUE');
    assert_equal(v_count, 9, 'Compile local objects');
    SELECT (SELECT COUNT(*) FROM BOOKING_3A WHERE booking_id = 900000002) + (SELECT COUNT(*) FROM STAY_DETAILS_3 WHERE booking_id = 900000002) + (SELECT COUNT(*) FROM BOOKING_3B WHERE booking_id = 900000002) INTO v_count FROM dual;
    assert_equal(v_count, 0, 'Test ID available');
    v_base := CalculateTotalRevenue(1);
    SAVEPOINT before_crud_test;
    BEGIN
        InsertBooking(900000002, 1, 2017, 'USA', 'Transient', 'Online TA', 10, 100, 0);
        InsertStayDetails(900000002, 'July', 15, 2, 1, 0, 2, 3, 'A', 'BB');
        assert_equal(CalculateTotalRevenue(1), v_base + 500, 'Insert revenue');
        UpdateBooking(900000002, 1, 2018, 'Transient', 'Online TA', 12, 150, 0);
        SELECT arrival_year INTO v_value FROM BOOKING_3A WHERE booking_id = 900000002;
        assert_equal(v_value, 2018, 'Update booking arrival year');
        SELECT adr INTO v_value FROM BOOKING_3B WHERE booking_id = 900000002;
        assert_equal(v_value, 150, 'Update booking ADR');
        UpdateStayDetails(900000002, 'July', 16, 3, NULL, 0, 2, 4, 'A', 'BB');
        SELECT adults INTO v_value FROM STAY_DETAILS_3 WHERE booking_id = 900000002;
        assert_equal(v_value, 3, 'Update stay details');
        assert_equal(CalculateTotalRevenue(1), v_base + 900, 'Updated revenue');
        -- Negative lead_time violates a constraint; previous data must remain intact.
        BEGIN
            UpdateBooking(900000002, 1, 2019, 'Transient', 'Online TA', -1, 150, 0);
            RAISE_APPLICATION_ERROR(-20031, 'Invalid update unexpectedly succeeded');
        EXCEPTION WHEN OTHERS THEN
            IF SQLCODE <> -2290 THEN RAISE; END IF;
        END;
        SELECT arrival_year INTO v_value FROM BOOKING_3A WHERE booking_id = 900000002;
        assert_equal(v_value, 2018, 'Failed update rollback');
        UpdateBooking(900000002, 1, 2018, 'Transient', 'Online TA', 12, 150, 1);
        assert_equal(CalculateTotalRevenue(1), v_base, 'Canceled booking excluded');
        UpdateBooking(900000002, 1, 2018, 'Transient', 'Online TA', 12, 150, 0);
        DeleteStayDetails(900000002);
        SELECT COUNT(*) INTO v_count FROM STAY_DETAILS_3 WHERE booking_id = 900000002;
        assert_equal(v_count, 0, 'Delete stay details');
        InsertStayDetails(900000002, 'July', 15, 2, 1, 0, 2, 3, 'A', 'BB');
        SAVEPOINT before_delete_test;
        DeleteBooking(900000002);
        SELECT (SELECT COUNT(*) FROM BOOKING_3A WHERE booking_id = 900000002) + (SELECT COUNT(*) FROM STAY_DETAILS_3 WHERE booking_id = 900000002) + (SELECT COUNT(*) FROM BOOKING_3B WHERE booking_id = 900000002) INTO v_count FROM dual;
        assert_equal(v_count, 0, 'Delete all booking fragments and stay');
        ROLLBACK TO before_delete_test;
        SELECT (SELECT COUNT(*) FROM BOOKING_3A WHERE booking_id = 900000002) + (SELECT COUNT(*) FROM STAY_DETAILS_3 WHERE booking_id = 900000002) + (SELECT COUNT(*) FROM BOOKING_3B WHERE booking_id = 900000002) INTO v_count FROM dual;
        assert_equal(v_count, 3, 'Rollback delete');
        ROLLBACK TO before_crud_test;
    EXCEPTION WHEN OTHERS THEN
        ROLLBACK TO before_crud_test;
        RAISE;
    END;
    SELECT (SELECT COUNT(*) FROM BOOKING_3A WHERE booking_id = 900000002) + (SELECT COUNT(*) FROM STAY_DETAILS_3 WHERE booking_id = 900000002) + (SELECT COUNT(*) FROM BOOKING_3B WHERE booking_id = 900000002) INTO v_count FROM dual;
    assert_equal(v_count, 0, 'Final cleanup');
    assert_equal(CalculateTotalRevenue(1), v_base, 'Final revenue unchanged');
END;
/
ROLLBACK;
WHENEVER SQLERROR CONTINUE NONE
