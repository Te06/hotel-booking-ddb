
-- =========================================================
-- HOTEL BOOKING DISTRIBUTED DATABASE
-- Site: Site 3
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
           'BOOKING_3A row count',
           '32401',
           TO_CHAR(COUNT(*))
    FROM BOOKING_3A

    UNION ALL

    SELECT 4,
           'BOOKING_3B row count',
           '32401',
           TO_CHAR(COUNT(*))
    FROM BOOKING_3B

    UNION ALL

    SELECT 5,
           'STAY_DETAILS_3 row count',
           '32401',
           TO_CHAR(COUNT(*))
    FROM STAY_DETAILS_3

    UNION ALL

    SELECT 6,
           'Total physical rows',
           '97205',
           TO_CHAR(
               (SELECT COUNT(*) FROM HOTEL)
               + (SELECT COUNT(*) FROM BOOKING_3A)
               + (SELECT COUNT(*) FROM BOOKING_3B)
               + (SELECT COUNT(*) FROM STAY_DETAILS_3)
           )
    FROM dual

    UNION ALL

    SELECT 7,
           'Correct HOTEL records',
           '2',
           TO_CHAR(COUNT(*))
    FROM HOTEL
    WHERE (hotel_id = 1 AND hotel_name = 'City Hotel')
       OR (hotel_id = 2 AND hotel_name = 'Resort Hotel')

    UNION ALL

    SELECT 8,
           'Invalid country records',
           '0',
           TO_CHAR(COUNT(*))
    FROM BOOKING_3A
    WHERE country IN (
        'PRT', 'GBR', 'FRA', 'ESP', 'DEU'
    )

    UNION ALL

    SELECT 9,
           'NULL country records',
           '488',
           TO_CHAR(COUNT(*))
    FROM BOOKING_3A
    WHERE country IS NULL

    UNION ALL

    SELECT 10,
           'Invalid HOTEL primary keys',
           '0',
           TO_CHAR(COUNT(*) - COUNT(DISTINCT hotel_id))
    FROM HOTEL

    UNION ALL

    SELECT 11,
           'Invalid BOOKING_3A primary keys',
           '0',
           TO_CHAR(COUNT(*) - COUNT(DISTINCT booking_id))
    FROM BOOKING_3A

    UNION ALL

    SELECT 12,
           'Invalid BOOKING_3B primary keys',
           '0',
           TO_CHAR(COUNT(*) - COUNT(DISTINCT booking_id))
    FROM BOOKING_3B

    UNION ALL

    SELECT 13,
           'Invalid STAY_DETAILS_3 primary keys',
           '0',
           TO_CHAR(COUNT(*) - COUNT(DISTINCT booking_id))
    FROM STAY_DETAILS_3

    UNION ALL

    SELECT 14,
           'Invalid HOTEL foreign keys',
           '0',
           TO_CHAR(COUNT(*))
    FROM BOOKING_3A a
    WHERE NOT EXISTS (
        SELECT 1
        FROM HOTEL h
        WHERE h.hotel_id = a.hotel_id
    )

    UNION ALL

    SELECT 15,
           'BOOKING_3B without BOOKING_3A',
           '0',
           TO_CHAR(COUNT(*))
    FROM BOOKING_3B b
    WHERE NOT EXISTS (
        SELECT 1
        FROM BOOKING_3A a
        WHERE a.booking_id = b.booking_id
    )

    UNION ALL

    SELECT 16,
           'BOOKING_3A without BOOKING_3B',
           '0',
           TO_CHAR(COUNT(*))
    FROM BOOKING_3A a
    WHERE NOT EXISTS (
        SELECT 1
        FROM BOOKING_3B b
        WHERE a.booking_id = b.booking_id
    )

    UNION ALL

    SELECT 17,
           'Invalid STAY_DETAILS foreign keys',
           '0',
           TO_CHAR(COUNT(*))
    FROM STAY_DETAILS_3 s
    WHERE NOT EXISTS (
        SELECT 1
        FROM BOOKING_3A a
        WHERE a.booking_id = s.booking_id
    )

    UNION ALL

    SELECT 18,
           'Bookings without stay details',
           '0',
           TO_CHAR(COUNT(*))
    FROM BOOKING_3A a
    WHERE NOT EXISTS (
        SELECT 1
        FROM STAY_DETAILS_3 s
        WHERE a.booking_id = s.booking_id
    )

    UNION ALL

    SELECT 19,
           'Vertical JOIN reconstruction',
           '32401',
           TO_CHAR(COUNT(*))
    FROM BOOKING_3A a
    JOIN BOOKING_3B b
        ON a.booking_id = b.booking_id

    UNION ALL

    SELECT 20,
           'Full local JOIN row count',
           '32401',
           TO_CHAR(COUNT(*))
    FROM BOOKING_3A a
    JOIN BOOKING_3B b
        ON a.booking_id = b.booking_id
    JOIN HOTEL h
        ON a.hotel_id = h.hotel_id
    JOIN STAY_DETAILS_3 s
        ON a.booking_id = s.booking_id

    UNION ALL

    SELECT 21,
           'NULL children records',
           'OBSERVE',
           TO_CHAR(COUNT(*))
    FROM STAY_DETAILS_3
    WHERE children IS NULL

    UNION ALL

    SELECT 22,
           'Total constraints',
           '32',
           TO_CHAR(COUNT(*))
    FROM user_constraints
    WHERE table_name IN (
        'HOTEL',
        'BOOKING_3A',
        'BOOKING_3B',
        'STAY_DETAILS_3'
    )

    UNION ALL

    SELECT 23,
           'Invalid constraints',
           '0',
           TO_CHAR(COUNT(*))
    FROM user_constraints
    WHERE table_name IN (
        'HOTEL',
        'BOOKING_3A',
        'BOOKING_3B',
        'STAY_DETAILS_3'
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

SELECT 24,
       'OVERALL VALIDATION',
       '22 tests passed',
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
