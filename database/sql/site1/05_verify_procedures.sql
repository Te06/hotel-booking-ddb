
SET SQLBLANKLINES ON
SET AUTOCOMMIT OFF
SET SERVEROUTPUT ON
WHENEVER SQLERROR EXIT SQL.SQLCODE ROLLBACK

-- Kiem thu trong phien SQL*Plus rieng
-- Kiem tra ID mau chua ton tai
DECLARE
    v_count NUMBER;
BEGIN
    SELECT
        (SELECT COUNT(*) FROM BOOKING_1
         WHERE booking_id = 900000001)
        +
        (SELECT COUNT(*) FROM STAY_DETAILS_1
         WHERE booking_id = 900000001)
    INTO v_count
    FROM dual;

    IF v_count <> 0 THEN
        RAISE_APPLICATION_ERROR(
            -20010, 'ID kiem thu da ton tai'
        );
    END IF;
END;
/

-- Danh dau giao dich
SAVEPOINT test_procedures;

-- Them booking va thong tin luu tru
BEGIN
    InsertBooking(
        900000001, 1, 2017, 'PRT',
        'Transient', 'Online TA', 10, 125.50, 0
    );

    InsertStayDetails(
        900000001, 'July', 15,
        2, 1, 0, 2, 3, 'A', 'BB'
    );
END;
/

-- Doc du lieu vua them
VARIABLE booking_result REFCURSOR
VARIABLE stay_result REFCURSOR

BEGIN
    GetBooking(900000001, :booking_result);
    GetStayDetails(900000001, :stay_result);
END;
/

-- Hien thi ket qua de kiem tra
PRINT booking_result
PRINT stay_result

-- Hoan tac du lieu kiem thu
ROLLBACK TO test_procedures;

-- Kiem tra du lieu goc
SELECT 'HOTEL' AS table_name,
       2 AS expected,
       COUNT(*) AS actual,
       CASE WHEN COUNT(*) = 2
            THEN 'PASS' ELSE 'FAIL'
       END AS status
FROM HOTEL

UNION ALL

SELECT 'BOOKING_1', 48590, COUNT(*),
       CASE WHEN COUNT(*) = 48590
            THEN 'PASS' ELSE 'FAIL' END
FROM BOOKING_1

UNION ALL

SELECT 'BOOKING_1 test ID', 0, COUNT(*),
       CASE WHEN COUNT(*) = 0
            THEN 'PASS' ELSE 'FAIL' END
FROM BOOKING_1
WHERE booking_id = 900000001

UNION ALL

SELECT 'STAY_DETAILS_1', 48590, COUNT(*),
       CASE WHEN COUNT(*) = 48590
            THEN 'PASS' ELSE 'FAIL' END
FROM STAY_DETAILS_1

UNION ALL

SELECT 'STAY_DETAILS_1 test ID', 0, COUNT(*),
       CASE WHEN COUNT(*) = 0
            THEN 'PASS' ELSE 'FAIL' END
FROM STAY_DETAILS_1
WHERE booking_id = 900000001;

ROLLBACK;

WHENEVER SQLERROR CONTINUE NONE
