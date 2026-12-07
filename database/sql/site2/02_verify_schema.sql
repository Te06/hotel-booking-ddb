
-- =========================================================
-- HOTEL BOOKING DISTRIBUTED DATABASE
-- Site: Site 2
-- File: 02_verify_schema.sql
-- Purpose: Verify physical schema and constraints
-- =========================================================
SET SQLBLANKLINES ON

SET LINESIZE 200
SET PAGESIZE 100

PROMPT =====================================================
PROMPT TEST 1 - DATABASE CONNECTION
PROMPT =====================================================

SELECT USER AS current_user,
       SYS_CONTEXT('USERENV', 'CON_NAME') AS container_name
FROM dual;


PROMPT =====================================================
PROMPT TEST 2 - TABLE LIST
PROMPT =====================================================

SELECT table_name
FROM user_tables
WHERE table_name IN (
    'HOTEL',
    'BOOKING_2',
    'STAY_DETAILS_2'
)
ORDER BY table_name;


PROMPT =====================================================
PROMPT TEST 3 - TABLE STRUCTURES
PROMPT =====================================================

DESC HOTEL;
DESC BOOKING_2;
DESC STAY_DETAILS_2;


PROMPT =====================================================
PROMPT TEST 4 - ALL CONSTRAINTS
PROMPT =====================================================

SELECT table_name,
       constraint_name,
       constraint_type,
       status,
       validated
FROM user_constraints
WHERE table_name IN (
    'HOTEL',
    'BOOKING_2',
    'STAY_DETAILS_2'
)
ORDER BY table_name,
         constraint_type,
         constraint_name;


PROMPT =====================================================
PROMPT TEST 5 - CONSTRAINT SUMMARY
PROMPT =====================================================

SELECT table_name,
       COUNT(*) AS total_constraints,
       SUM(CASE
           WHEN constraint_type = 'P' THEN 1 ELSE 0
       END) AS primary_keys,
       SUM(CASE
           WHEN constraint_type = 'R' THEN 1 ELSE 0
       END) AS foreign_keys,
       SUM(CASE
           WHEN constraint_type = 'C' THEN 1 ELSE 0
       END) AS check_constraints
FROM user_constraints
WHERE table_name IN (
    'HOTEL',
    'BOOKING_2',
    'STAY_DETAILS_2'
)
GROUP BY table_name
ORDER BY table_name;


PROMPT =====================================================
PROMPT TEST 6 - FOREIGN KEY REFERENCES
PROMPT =====================================================

SELECT c.table_name AS child_table,
       cc.column_name AS foreign_key_column,
       p.table_name AS parent_table,
       pc.column_name AS referenced_column
FROM user_constraints c
JOIN user_constraints p
    ON c.r_constraint_name = p.constraint_name
    AND c.r_owner = p.owner
JOIN user_cons_columns cc
    ON c.constraint_name = cc.constraint_name
    AND c.owner = cc.owner
JOIN user_cons_columns pc
    ON p.constraint_name = pc.constraint_name
    AND p.owner = pc.owner
    AND cc.position = pc.position
WHERE c.constraint_type = 'R'
    AND c.table_name IN (
        'BOOKING_2',
        'STAY_DETAILS_2'
    )
ORDER BY c.table_name, cc.position;


PROMPT =====================================================
PROMPT TEST 7 - FRAGMENTATION CONSTRAINT
PROMPT =====================================================

SELECT constraint_name,
       search_condition
FROM user_constraints
WHERE constraint_name = 'CHK_BOOKING_2_COUNTRY';


PROMPT =====================================================
PROMPT TEST 8 - NULLABLE ATTRIBUTES
PROMPT =====================================================

SELECT table_name,
       column_name,
       nullable
FROM user_tab_columns
WHERE table_name IN (
    'HOTEL',
    'BOOKING_2',
    'STAY_DETAILS_2'
)
AND nullable = 'Y'
ORDER BY table_name, column_id;


PROMPT =====================================================
PROMPT TEST 9 - CURRENT ROW COUNTS
PROMPT =====================================================

SELECT 'HOTEL' AS table_name,
       COUNT(*) AS total_records
FROM HOTEL

UNION ALL

SELECT 'BOOKING_2',
       COUNT(*)
FROM BOOKING_2

UNION ALL

SELECT 'STAY_DETAILS_2',
       COUNT(*)
FROM STAY_DETAILS_2;


PROMPT =====================================================
PROMPT TEST 10 - SCHEMA SUMMARY
PROMPT =====================================================

SELECT COUNT(*) AS total_tables
FROM user_tables
WHERE table_name IN (
    'HOTEL',
    'BOOKING_2',
    'STAY_DETAILS_2'
);

SELECT COUNT(*) AS total_primary_keys
FROM user_constraints
WHERE constraint_type = 'P'
AND table_name IN (
    'HOTEL',
    'BOOKING_2',
    'STAY_DETAILS_2'
);

SELECT COUNT(*) AS total_foreign_keys
FROM user_constraints
WHERE constraint_type = 'R'
AND table_name IN (
    'HOTEL',
    'BOOKING_2',
    'STAY_DETAILS_2'
);

SELECT COUNT(*) AS invalid_constraints
FROM user_constraints
WHERE table_name IN (
    'HOTEL',
    'BOOKING_2',
    'STAY_DETAILS_2'
)
AND (
    status <> 'ENABLED'
    OR validated <> 'VALIDATED'
);


PROMPT =====================================================
PROMPT SITE 2 SCHEMA VERIFICATION FINISHED
PROMPT =====================================================
