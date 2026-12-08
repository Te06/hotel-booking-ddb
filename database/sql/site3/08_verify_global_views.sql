
SET SQLBLANKLINES ON
SET TIMING ON
SET LINESIZE 180
SET PAGESIZE 100

-- ==================================================
-- SITE 3 - KIEM TRA GLOBAL VIEWS
-- ==================================================

-- Kiem tra ket noi den Site 1 va Site 2
SELECT 1 AS site1_connected FROM dual@SITE1_LINK;

SELECT 1 AS site2_connected FROM dual@SITE2_LINK;

-- Thuc hien 16 bai kiem thu
WITH test_results AS (

    SELECT 1 AS test_id,
           'Site 1 connection' AS test_name,
           1 AS expected,
           (SELECT COUNT(*) FROM dual@SITE1_LINK) AS actual
    FROM dual

    UNION ALL

    SELECT 2, 'Site 2 connection', 1,
           (SELECT COUNT(*) FROM dual@SITE2_LINK)
    FROM dual

    UNION ALL

    -- Kiem tra so luong ban ghi toan cuc
    SELECT 3, 'HOTEL_GLOBAL row count', 2,
           (SELECT COUNT(*) FROM HOTEL_GLOBAL)
    FROM dual

    UNION ALL

    SELECT 4, 'BOOKING_GLOBAL row count', 119390,
           (SELECT COUNT(*) FROM BOOKING_GLOBAL)
    FROM dual

    UNION ALL

    SELECT 5, 'STAY_DETAILS_GLOBAL row count', 119390,
           (SELECT COUNT(*) FROM STAY_DETAILS_GLOBAL)
    FROM dual

    UNION ALL

    -- Kiem tra tinh duy nhat cua khoa chinh
    SELECT 6, 'Distinct Booking IDs', 119390,
           (SELECT COUNT(DISTINCT booking_id)
            FROM BOOKING_GLOBAL)
    FROM dual

    UNION ALL

    SELECT 7, 'Distinct Stay Details IDs', 119390,
           (SELECT COUNT(DISTINCT booking_id)
            FROM STAY_DETAILS_GLOBAL)
    FROM dual

    UNION ALL

    -- Kiem tra dieu kien phan manh ngang
    SELECT 8, 'Site 1 country records', 48590,
           (SELECT COUNT(*)
            FROM BOOKING_GLOBAL
            WHERE country = 'PRT')
    FROM dual

    UNION ALL

    SELECT 9, 'Site 2 country records', 38399,
           (SELECT COUNT(*)
            FROM BOOKING_GLOBAL
            WHERE country IN ('GBR', 'FRA', 'ESP', 'DEU'))
    FROM dual

    UNION ALL

    SELECT 10, 'Site 3 country records', 32401,
           (SELECT COUNT(*)
            FROM BOOKING_GLOBAL
            WHERE country NOT IN (
                'PRT', 'GBR', 'FRA', 'ESP', 'DEU'
            )
            OR country IS NULL)
    FROM dual

    UNION ALL

    -- Kiem tra bao toan gia tri NULL
    SELECT 11, 'NULL country records', 488,
           (SELECT COUNT(*)
            FROM BOOKING_GLOBAL
            WHERE country IS NULL)
    FROM dual

    UNION ALL

    SELECT 12, 'NULL children records', 4,
           (SELECT COUNT(*)
            FROM STAY_DETAILS_GLOBAL
            WHERE children IS NULL)
    FROM dual

    UNION ALL

    -- Kiem tra ma Hotel khong hop le bang MINUS
    SELECT 13, 'Invalid Hotel IDs in Booking', 0,
           (
               SELECT COUNT(*)
               FROM (
                   SELECT hotel_id FROM BOOKING_GLOBAL
                   MINUS
                   SELECT hotel_id FROM HOTEL_GLOBAL
               )
           )
    FROM dual

    UNION ALL

    -- Kiem tra Stay Details khong co Booking
    SELECT 14, 'Stay Details without Booking', 0,
           (
               SELECT COUNT(*)
               FROM (
                   SELECT booking_id FROM STAY_DETAILS_GLOBAL
                   MINUS
                   SELECT booking_id FROM BOOKING_GLOBAL
               )
           )
    FROM dual

    UNION ALL

    -- Kiem tra Booking khong co Stay Details
    SELECT 15, 'Booking without Stay Details', 0,
           (
               SELECT COUNT(*)
               FROM (
                   SELECT booking_id FROM BOOKING_GLOBAL
                   MINUS
                   SELECT booking_id FROM STAY_DETAILS_GLOBAL
               )
           )
    FROM dual

    UNION ALL

    -- Kiem tra trang thai cua ba Global Views
    SELECT 16, 'Valid Global Views', 3,
           (
               SELECT COUNT(*)
               FROM user_objects
               WHERE object_type = 'VIEW'
               AND object_name IN (
                   'HOTEL_GLOBAL',
                   'BOOKING_GLOBAL',
                   'STAY_DETAILS_GLOBAL'
               )
               AND status = 'VALID'
           )
    FROM dual
),

validation_results AS (
    SELECT test_id,
           test_name,
           expected,
           actual,
           CASE
               WHEN expected = actual THEN 'PASS'
               ELSE 'FAIL'
           END AS status
    FROM test_results
)

-- Hien thi ket qua tung test va tong ket
SELECT test_id,
       test_name,
       expected,
       actual,
       status
FROM validation_results

UNION ALL

SELECT 17,
       'TOTAL PASS',
       16,
       COUNT(CASE WHEN status = 'PASS' THEN 1 END),
       CASE
           WHEN COUNT(CASE WHEN status = 'PASS' THEN 1 END) = 16
           THEN 'PASS'
           ELSE 'FAIL'
       END
FROM validation_results

ORDER BY test_id;

-- ==================================================
-- HIEN THI DU LIEU MAU TU GLOBAL VIEWS
-- ==================================================

SELECT *
FROM HOTEL_GLOBAL
ORDER BY hotel_id;

SELECT *
FROM BOOKING_GLOBAL
ORDER BY booking_id
FETCH FIRST 5 ROWS ONLY;

SELECT *
FROM STAY_DETAILS_GLOBAL
ORDER BY booking_id
FETCH FIRST 5 ROWS ONLY;

SET TIMING OFF
