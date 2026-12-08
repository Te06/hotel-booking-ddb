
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
        (SELECT COUNT(*) FROM BOOKING_3A
         WHERE booking_id = 900000001)
        +
        (SELECT COUNT(*) FROM STAY_DETAILS_3
         WHERE booking_id = 900000001)
        +
        (SELECT COUNT(*) FROM BOOKING_3B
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

-- Them booking vao hai phan manh doc
-- Country USA thuoc dieu kien phan manh Site 3
BEGIN
    InsertBooking(
        900000001, 1, 2017, 'USA',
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

-- Hien thi ket qua sau khi tai thiet booking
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

SELECT 'BOOKING_3A', 32401, COUNT(*),
       CASE WHEN COUNT(*) = 32401
            THEN 'PASS' ELSE 'FAIL' END
FROM BOOKING_3A

UNION ALL

SELECT 'BOOKING_3A test ID', 0, COUNT(*),
       CASE WHEN COUNT(*) = 0
            THEN 'PASS' ELSE 'FAIL' END
FROM BOOKING_3A
WHERE booking_id = 900000001

UNION ALL

SELECT 'STAY_DETAILS_3', 32401, COUNT(*),
       CASE WHEN COUNT(*) = 32401
            THEN 'PASS' ELSE 'FAIL' END
FROM STAY_DETAILS_3

UNION ALL

SELECT 'STAY_DETAILS_3 test ID', 0, COUNT(*),
       CASE WHEN COUNT(*) = 0
            THEN 'PASS' ELSE 'FAIL' END
FROM STAY_DETAILS_3
WHERE booking_id = 900000001

UNION ALL

SELECT 'BOOKING_3B', 32401, COUNT(*),
       CASE WHEN COUNT(*) = 32401
            THEN 'PASS' ELSE 'FAIL' END
FROM BOOKING_3B

UNION ALL

SELECT 'BOOKING_3B test ID', 0, COUNT(*),
       CASE WHEN COUNT(*) = 0
            THEN 'PASS' ELSE 'FAIL' END
FROM BOOKING_3B
WHERE booking_id = 900000001;

ROLLBACK;

WHENEVER SQLERROR CONTINUE NONE
