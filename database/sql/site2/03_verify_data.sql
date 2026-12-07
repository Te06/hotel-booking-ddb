
-- =========================================================
-- HOTEL BOOKING DISTRIBUTED DATABASE
-- Site: Site 2
-- Schema: HOTEL_DDB
-- File: 03_verify_data.sql
-- Purpose: Combined data integrity verification
-- =========================================================

SET SQLBLANKLINES ON

WITH test_results AS (

    -- TEST 01: Schema username
    SELECT 1 AS test_id,
           'Schema username' AS test_name,
           'HOTEL_DDB' AS expected,
           USER AS actual
    FROM dual

    UNION ALL

    -- TEST 02: PDB
    SELECT 2,
           'PDB name',
           'XEPDB1',
           SYS_CONTEXT('USERENV', 'CON_NAME')
    FROM dual

    UNION ALL

    -- TEST 03: HOTEL row count
    SELECT 3,
           'HOTEL row count',
           '2',
           TO_CHAR(COUNT(*))
    FROM HOTEL

    UNION ALL

    -- TEST 04: BOOKING_2 row count
    SELECT 4,
           'BOOKING_2 row count',
           '38399',
           TO_CHAR(COUNT(*))
    FROM BOOKING_2

    UNION ALL

    -- TEST 05: STAY_DETAILS_2 row count
    SELECT 5,
           'STAY_DETAILS_2 row count',
           '38399',
           TO_CHAR(COUNT(*))
    FROM STAY_DETAILS_2

    UNION ALL

    -- TEST 06: Total physical rows
    SELECT 6,
           'Total physical rows',
           '76800',
           TO_CHAR(
               (SELECT COUNT(*) FROM HOTEL)
               + (SELECT COUNT(*) FROM BOOKING_2)
               + (SELECT COUNT(*) FROM STAY_DETAILS_2)
           )
    FROM dual

    UNION ALL

    -- TEST 07: HOTEL replica values
    SELECT 7,
           'Correct HOTEL records',
           '2',
           TO_CHAR(COUNT(*))
    FROM HOTEL
    WHERE (hotel_id = 1 AND hotel_name = 'City Hotel')
       OR (hotel_id = 2 AND hotel_name = 'Resort Hotel')

    UNION ALL

    -- TEST 08: GBR distribution
    SELECT 8,
           'Country GBR',
           '12129',
           TO_CHAR(COUNT(*))
    FROM BOOKING_2
    WHERE country = 'GBR'

    UNION ALL

    -- TEST 09: FRA distribution
    SELECT 9,
           'Country FRA',
           '10415',
           TO_CHAR(COUNT(*))
    FROM BOOKING_2
    WHERE country = 'FRA'

    UNION ALL

    -- TEST 10: ESP distribution
    SELECT 10,
           'Country ESP',
           '8568',
           TO_CHAR(COUNT(*))
    FROM BOOKING_2
    WHERE country = 'ESP'

    UNION ALL

    -- TEST 11: DEU distribution
    SELECT 11,
           'Country DEU',
           '7287',
           TO_CHAR(COUNT(*))
    FROM BOOKING_2
    WHERE country = 'DEU'

    UNION ALL

    -- TEST 12: Fragmentation predicate
    SELECT 12,
           'Invalid country records',
           '0',
           TO_CHAR(COUNT(*))
    FROM BOOKING_2
    WHERE country NOT IN (
        'GBR', 'FRA', 'ESP', 'DEU'
    )
    OR country IS NULL

    UNION ALL

    -- TEST 13: HOTEL primary key
    SELECT 13,
           'Invalid HOTEL primary keys',
           '0',
           TO_CHAR(
               COUNT(*) - COUNT(DISTINCT hotel_id)
           )
    FROM HOTEL

    UNION ALL

    -- TEST 14: BOOKING_2 primary key
    SELECT 14,
           'Invalid BOOKING_2 primary keys',
           '0',
           TO_CHAR(
               COUNT(*) - COUNT(DISTINCT booking_id)
           )
    FROM BOOKING_2

    UNION ALL

    -- TEST 15: STAY_DETAILS_2 primary key
    SELECT 15,
           'Invalid STAY_DETAILS_2 primary keys',
           '0',
           TO_CHAR(
               COUNT(*) - COUNT(DISTINCT booking_id)
           )
    FROM STAY_DETAILS_2

    UNION ALL

    -- TEST 16: HOTEL foreign key
    SELECT 16,
           'Invalid HOTEL foreign keys',
           '0',
           TO_CHAR(COUNT(*))
    FROM BOOKING_2 b
    WHERE NOT EXISTS (
        SELECT 1
        FROM HOTEL h
        WHERE h.hotel_id = b.hotel_id
    )

    UNION ALL

    -- TEST 17: BOOKING foreign key
    SELECT 17,
           'Invalid BOOKING foreign keys',
           '0',
           TO_CHAR(COUNT(*))
    FROM STAY_DETAILS_2 s
    WHERE NOT EXISTS (
        SELECT 1
        FROM BOOKING_2 b
        WHERE b.booking_id = s.booking_id
    )

    UNION ALL

    -- TEST 18: One-to-one relationship
    SELECT 18,
           'Bookings without stay details',
           '0',
           TO_CHAR(COUNT(*))
    FROM BOOKING_2 b
    WHERE NOT EXISTS (
        SELECT 1
        FROM STAY_DETAILS_2 s
        WHERE s.booking_id = b.booking_id
    )

    UNION ALL

    -- TEST 19: Local join
    SELECT 19,
           'Local JOIN row count',
           '38399',
           TO_CHAR(COUNT(*))
    FROM BOOKING_2 b
    JOIN HOTEL h
        ON b.hotel_id = h.hotel_id
    JOIN STAY_DETAILS_2 s
        ON b.booking_id = s.booking_id

    UNION ALL

    -- TEST 20: NULL country
    SELECT 20,
           'NULL country records',
           '0',
           TO_CHAR(COUNT(*))
    FROM BOOKING_2
    WHERE country IS NULL

    UNION ALL

    -- TEST 21: NULL children observation
    SELECT 21,
           'NULL children records',
           'OBSERVE',
           TO_CHAR(COUNT(*))
    FROM STAY_DETAILS_2
    WHERE children IS NULL

    UNION ALL

    -- TEST 22: Total constraints
    SELECT 22,
           'Total constraints',
           '31',
           TO_CHAR(COUNT(*))
    FROM user_constraints
    WHERE table_name IN (
        'HOTEL',
        'BOOKING_2',
        'STAY_DETAILS_2'
    )

    UNION ALL

    -- TEST 23: Constraint status
    SELECT 23,
           'Invalid constraints',
           '0',
           TO_CHAR(COUNT(*))
    FROM user_constraints
    WHERE table_name IN (
        'HOTEL',
        'BOOKING_2',
        'STAY_DETAILS_2'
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

-- FINAL OVERALL RESULT
SELECT 24,
       'OVERALL VALIDATION',
       '22 tests passed',
       TO_CHAR(
           SUM(
               CASE
                   WHEN status = 'PASS' THEN 1
                   ELSE 0
               END
           )
       ) || ' tests passed',
       CASE
           WHEN SUM(
               CASE
                   WHEN status = 'FAIL' THEN 1
                   ELSE 0
               END
           ) = 0
           THEN 'PASS'
           ELSE 'FAIL'
       END
FROM validation_results

ORDER BY test_id;
