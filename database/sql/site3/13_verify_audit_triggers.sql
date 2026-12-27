-- Manual Oracle integration test: run in a fresh session with F5 / SQL*Plus.
-- Requires local tables, CRUD procedures and 12_create_audit_triggers.sql.
-- No COMMIT: fixtures AND their audit rows are rolled back on success/failure.
SET SQLBLANKLINES ON
SET AUTOCOMMIT OFF
SET SERVEROUTPUT ON
WHENEVER SQLERROR EXIT SQL.SQLCODE ROLLBACK

DECLARE
    c_id CONSTANT NUMBER := 900002003;
    v_count NUMBER;
    v_before NUMBER;
    v_base NUMBER;
    PROCEDURE assert_equal(p_actual NUMBER, p_expected NUMBER, p_label VARCHAR2) IS
    BEGIN
        IF p_actual IS NULL OR p_actual <> p_expected THEN
            RAISE_APPLICATION_ERROR(-20041, p_label || ' FAIL');
        END IF;
        DBMS_OUTPUT.PUT_LINE(p_label || ' PASS');
    END;
BEGIN
    SELECT COUNT(*) INTO v_count FROM user_triggers t
    JOIN user_objects o ON o.object_name = t.trigger_name AND o.object_type = 'TRIGGER'
    WHERE t.trigger_name IN ('TRG_BOOKING_3A_AUDIT', 'TRG_BOOKING_3B_AUDIT') AND t.status = 'ENABLED' AND o.status = 'VALID';
    assert_equal(v_count, 2, 'Triggers valid and enabled');
    SELECT (SELECT COUNT(*) FROM BOOKING_3A WHERE booking_id = c_id) + (SELECT COUNT(*) FROM BOOKING_3B WHERE booking_id = c_id) + (SELECT COUNT(*) FROM STAY_DETAILS_3 WHERE booking_id = c_id) INTO v_count FROM dual;
    assert_equal(v_count, 0, 'Fixture ID unused in all local fragments');
    SELECT COUNT(*) INTO v_base FROM BOOKING_AUDIT
    WHERE old_booking_id = c_id OR new_booking_id = c_id;
    assert_equal(v_base, 0, 'Fixture ID unused in audit history');
    SAVEPOINT before_audit_test;
    BEGIN
        InsertBooking(c_id, 1, 2017, NULL, 'Transient', 'Online TA', 10, 125.50, 0);
        SELECT COUNT(*) INTO v_count FROM BOOKING_AUDIT
        WHERE new_booking_id = c_id AND old_booking_id IS NULL AND operation = 'INSERT'
          AND audit_id > 0 AND site_id = 3 AND changed_at IS NOT NULL
          AND changed_by = SYS_CONTEXT('USERENV', 'SESSION_USER');
        SELECT COUNT(*) INTO v_before FROM BOOKING_AUDIT
        WHERE old_booking_id = c_id OR new_booking_id = c_id;
        assert_equal(v_before, v_base + 2, 'Insert creates one audit per fragment');
        assert_equal(v_count, 2, 'Insert metadata and absent OLD image');
        SELECT COUNT(*) INTO v_count FROM BOOKING_AUDIT
        WHERE new_booking_id = c_id AND fragment_name = 'BOOKING_3B'
          AND operation = 'INSERT' AND old_adr IS NULL AND new_adr = 125.50;
        assert_equal(v_count, 1, 'Insert price snapshot');

        UpdateBooking(c_id, 1, 2018, 'Transient', 'Online TA', 12, 150, 1);
        SELECT COUNT(*) INTO v_count FROM BOOKING_AUDIT
        WHERE old_booking_id = c_id AND new_booking_id = c_id
          AND fragment_name = 'BOOKING_3B' AND operation = 'UPDATE'
          AND old_adr = 125.50 AND new_adr = 150
          AND old_is_canceled = 0 AND new_is_canceled = 1;
        assert_equal(v_count, 1, 'Update preserves old and new price/cancellation');
        SELECT COUNT(*) INTO v_count FROM BOOKING_AUDIT
        WHERE new_booking_id = c_id AND fragment_name = 'BOOKING_3A'
          AND operation = 'UPDATE' AND old_arrival_year = 2017 AND new_arrival_year = 2018;
        assert_equal(v_count, 1, 'Update captures information fragment');
        SELECT COUNT(*) INTO v_before FROM BOOKING_AUDIT
        WHERE old_booking_id = c_id OR new_booking_id = c_id;
        assert_equal(v_before, v_base + 4, 'Update creates one audit per fragment');

        -- At Site 3, A updates first, then B fails: both data AND A audit must roll back.
        BEGIN
            UpdateBooking(c_id, 1, 2019, 'Transient', 'Online TA', -1, 999, 0);
            RAISE_APPLICATION_ERROR(-20042, 'Invalid update unexpectedly succeeded');
        EXCEPTION WHEN OTHERS THEN
            IF SQLCODE <> -2290 THEN RAISE; END IF;
        END;
        SELECT COUNT(*) INTO v_count FROM BOOKING_AUDIT
        WHERE old_booking_id = c_id OR new_booking_id = c_id;
        assert_equal(v_count, v_before, 'Failed operation leaves no audit');
        SELECT arrival_year INTO v_count FROM BOOKING_3A WHERE booking_id = c_id;
        assert_equal(v_count, 2018, 'Failed operation leaves data unchanged');

        -- Only physical 3A columns are populated in its audit snapshot.
        SELECT COUNT(*) INTO v_count FROM BOOKING_AUDIT
        WHERE new_booking_id = c_id AND fragment_name = 'BOOKING_3A'
          AND operation = 'INSERT' AND new_country IS NULL
          AND old_adr IS NULL AND new_adr IS NULL;
        assert_equal(v_count, 1, 'NULL country and nonlocal fields preserved');
        SELECT COUNT(*) INTO v_count FROM BOOKING_AUDIT
        WHERE new_booking_id = c_id AND fragment_name = 'BOOKING_3B'
          AND operation = 'INSERT' AND new_hotel_id IS NULL AND new_country IS NULL;
        assert_equal(v_count, 1, 'Commercial snapshot excludes information fields');
        SAVEPOINT before_null_changes;
        UPDATE BOOKING_3A SET country = 'USA' WHERE booking_id = c_id;
        UPDATE BOOKING_3A SET country = NULL WHERE booking_id = c_id;
        SELECT COUNT(*) INTO v_count FROM BOOKING_AUDIT
        WHERE new_booking_id = c_id AND fragment_name = 'BOOKING_3A'
          AND operation = 'UPDATE' AND old_country IS NULL AND new_country = 'USA';
        assert_equal(v_count, 1, 'NULL to value audited');
        SELECT COUNT(*) INTO v_count FROM BOOKING_AUDIT
        WHERE new_booking_id = c_id AND fragment_name = 'BOOKING_3A'
          AND operation = 'UPDATE' AND old_country = 'USA' AND new_country IS NULL;
        assert_equal(v_count, 1, 'Value to NULL audited');
        ROLLBACK TO before_null_changes;

        SAVEPOINT before_audit_delete;
        DeleteBooking(c_id);
        SELECT COUNT(*) INTO v_count FROM BOOKING_AUDIT
        WHERE old_booking_id = c_id AND new_booking_id IS NULL AND operation = 'DELETE';
        assert_equal(v_count, 2, 'Delete preserves history with absent NEW image');
        SELECT COUNT(*) INTO v_count FROM BOOKING_AUDIT
        WHERE old_booking_id = c_id AND fragment_name = 'BOOKING_3B'
          AND operation = 'DELETE' AND old_adr = 150 AND new_adr IS NULL;
        assert_equal(v_count, 1, 'Delete price snapshot');
        SELECT (SELECT COUNT(*) FROM BOOKING_3A WHERE booking_id = c_id) + (SELECT COUNT(*) FROM BOOKING_3B WHERE booking_id = c_id) + (SELECT COUNT(*) FROM STAY_DETAILS_3 WHERE booking_id = c_id) INTO v_count FROM dual;
        assert_equal(v_count, 0, 'Delete removes all booking fragments');
        ROLLBACK TO before_audit_delete;
        SELECT COUNT(*) INTO v_count FROM BOOKING_AUDIT
        WHERE old_booking_id = c_id OR new_booking_id = c_id;
        assert_equal(v_count, v_before, 'Rollback delete removes delete audit');
        SELECT (SELECT COUNT(*) FROM BOOKING_3A WHERE booking_id = c_id) + (SELECT COUNT(*) FROM BOOKING_3B WHERE booking_id = c_id) + (SELECT COUNT(*) FROM STAY_DETAILS_3 WHERE booking_id = c_id) INTO v_count FROM dual;
        assert_equal(v_count, 2, 'Rollback delete restores fragments');
        ROLLBACK TO before_audit_test;
    EXCEPTION WHEN OTHERS THEN
        ROLLBACK TO before_audit_test;
        RAISE;
    END;
    SELECT COUNT(*) INTO v_count FROM BOOKING_AUDIT
    WHERE old_booking_id = c_id OR new_booking_id = c_id;
    assert_equal(v_count, v_base, 'Final audit rollback');
    SELECT (SELECT COUNT(*) FROM BOOKING_3A WHERE booking_id = c_id) + (SELECT COUNT(*) FROM BOOKING_3B WHERE booking_id = c_id) + (SELECT COUNT(*) FROM STAY_DETAILS_3 WHERE booking_id = c_id) INTO v_count FROM dual;
    assert_equal(v_count, 0, 'Final booking cleanup');
END;
/
ROLLBACK;
WHENEVER SQLERROR CONTINUE NONE
