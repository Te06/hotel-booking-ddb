
-- =========================================================
-- HOTEL BOOKING DISTRIBUTED DATABASE
-- Site: Site 1
-- Schema: HOTEL_DDB
-- File: 03_verify_data.sql
-- Purpose: Combined data integrity verification
-- =========================================================
SET SQLBLANKLINES ON

WITH test_results AS (

    SELECT 1 AS test_id,
           'Schema username' AS test_name,
           'HOTEL_DDB' AS expected,
           USER AS actual
    FROM dual

    UNION ALL

    SELECT 2,
           'HOTEL row count',
           '2',
           TO_CHAR(COUNT(*))
    FROM HOTEL

    UNION ALL

    SELECT 3,
           'BOOKING_1 row count',
           '48590',
           TO_CHAR(COUNT(*))
    FROM BOOKING_1

    UNION ALL

    SELECT 4,
           'STAY_DETAILS_1 row count',
           '48590',
           TO_CHAR(COUNT(*))
    FROM STAY_DETAILS_1

    UNION ALL

    SELECT 5,
           'Total physical rows',
           '97182',
           TO_CHAR(
               (SELECT COUNT(*) FROM HOTEL)
               + (SELECT COUNT(*) FROM BOOKING_1)
               + (SELECT COUNT(*) FROM STAY_DETAILS_1)
           )
    FROM dual

    UNION ALL

    SELECT 6,
           'Correct HOTEL records',
           '2',
           TO_CHAR(COUNT(*))
    FROM HOTEL
    WHERE (hotel_id = 1 AND hotel_name = 'City Hotel')
       OR (hotel_id = 2 AND hotel_name = 'Resort Hotel')

    UNION ALL

    SELECT 7,
           'Country PRT',
           '48590',
           TO_CHAR(COUNT(*))
    FROM BOOKING_1
    WHERE country = 'PRT'

    UNION ALL

    SELECT 8,
           'Invalid country records',
           '0',
           TO_CHAR(COUNT(*))
    FROM BOOKING_1
    WHERE country <> 'PRT'
       OR country IS NULL

    UNION ALL

    SELECT 9,
           'Invalid HOTEL primary keys',
           '0',
           TO_CHAR(COUNT(*) - COUNT(DISTINCT hotel_id))
    FROM HOTEL

    UNION ALL

    SELECT 10,
           'Invalid BOOKING_1 primary keys',
           '0',
           TO_CHAR(COUNT(*) - COUNT(DISTINCT booking_id))
    FROM BOOKING_1

    UNION ALL

    SELECT 11,
           'Invalid STAY_DETAILS_1 primary keys',
           '0',
           TO_CHAR(COUNT(*) - COUNT(DISTINCT booking_id))
    FROM STAY_DETAILS_1

    UNION ALL

    SELECT 12,
           'Invalid HOTEL foreign keys',
           '0',
           TO_CHAR(COUNT(*))
    FROM BOOKING_1 b
    WHERE NOT EXISTS (
        SELECT 1
        FROM HOTEL h
        WHERE h.hotel_id = b.hotel_id
    )

    UNION ALL

    SELECT 13,
           'Invalid BOOKING foreign keys',
           '0',
           TO_CHAR(COUNT(*))
    FROM STAY_DETAILS_1 s
    WHERE NOT EXISTS (
        SELECT 1
        FROM BOOKING_1 b
        WHERE b.booking_id = s.booking_id
    )

    UNION ALL

    SELECT 14,
           'Bookings without stay details',
           '0',
           TO_CHAR(COUNT(*))
    FROM BOOKING_1 b
    WHERE NOT EXISTS (
        SELECT 1
        FROM STAY_DETAILS_1 s
        WHERE s.booking_id = b.booking_id
    )

    UNION ALL

    SELECT 15,
           'Local JOIN row count',
           '48590',
           TO_CHAR(COUNT(*))
    FROM BOOKING_1 b
    JOIN HOTEL h
        ON b.hotel_id = h.hotel_id
    JOIN STAY_DETAILS_1 s
        ON b.booking_id = s.booking_id

    UNION ALL

    SELECT 16,
           'NULL country records',
           '0',
           TO_CHAR(COUNT(*))
    FROM BOOKING_1
    WHERE country IS NULL

    UNION ALL

    SELECT 17,
           'NULL children records',
           'OBSERVE',
           TO_CHAR(COUNT(*))
    FROM STAY_DETAILS_1
    WHERE children IS NULL

    UNION ALL

    SELECT 18,
           'Total constraints',
           '31',
           TO_CHAR(COUNT(*))
    FROM user_constraints
    WHERE table_name IN (
        'HOTEL', 'BOOKING_1', 'STAY_DETAILS_1'
    )

    UNION ALL

    SELECT 19,
           'Invalid constraints',
           '0',
           TO_CHAR(COUNT(*))
    FROM user_constraints
    WHERE table_name IN (
        'HOTEL', 'BOOKING_1', 'STAY_DETAILS_1'
    )
    AND (
        status <> 'ENABLED'
        OR validated <> 'VALIDATED'
    )

),

validation_results AS (

    SELECT test_id,
           test_name,
           expected,
           actual,
           CASE
               WHEN expected = 'OBSERVE' THEN 'INFO'
               WHEN expected = actual THEN 'PASS'
               ELSE 'FAIL'
           END AS status
    FROM test_results

)

SELECT test_id,
       test_name,
       expected,
       actual,
       status
FROM validation_results

UNION ALL

SELECT 20,
       'OVERALL VALIDATION',
       '18 tests passed',
       TO_CHAR(
           SUM(CASE WHEN status = 'PASS' THEN 1 ELSE 0 END)
       ) || ' tests passed',
       CASE
           WHEN SUM(
               CASE WHEN status = 'FAIL' THEN 1 ELSE 0 END
           ) = 0
           THEN 'PASS'
           ELSE 'FAIL'
       END
FROM validation_results

ORDER BY test_id;
