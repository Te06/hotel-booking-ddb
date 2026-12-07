
-- =========================================================
-- SITE 3 - SCHEMA VERIFICATION
-- =========================================================
SET SQLBLANKLINES ON

SET LINESIZE 200
SET PAGESIZE 100

PROMPT TEST 1 - CONNECTION

SELECT USER AS current_user,
       SYS_CONTEXT('USERENV', 'CON_NAME') AS pdb
FROM dual;


PROMPT TEST 2 - TABLE STRUCTURES

DESC HOTEL;
DESC BOOKING_3A;
DESC BOOKING_3B;
DESC STAY_DETAILS_3;


PROMPT TEST 3 - CONSTRAINT DETAILS

SELECT table_name,
       constraint_name,
       constraint_type,
       status,
       validated
FROM user_constraints
WHERE table_name IN (
    'HOTEL',
    'BOOKING_3A',
    'BOOKING_3B',
    'STAY_DETAILS_3'
)
ORDER BY table_name, constraint_type, constraint_name;


PROMPT TEST 4 - FOREIGN KEY REFERENCES

SELECT c.table_name AS child_table,
       c.constraint_name AS foreign_key,
       p.table_name AS parent_table,
       p.constraint_name AS referenced_key
FROM user_constraints c
JOIN user_constraints p
    ON c.r_constraint_name = p.constraint_name
    AND c.r_owner = p.owner
WHERE c.constraint_type = 'R'
    AND c.table_name IN (
        'BOOKING_3A',
        'BOOKING_3B',
        'STAY_DETAILS_3'
    );


PROMPT TEST 5 - FRAGMENTATION CONSTRAINT

SELECT constraint_name,
       search_condition
FROM user_constraints
WHERE constraint_name = 'CHK_BOOKING_3A_COUNTRY';


PROMPT TEST 6 - NULLABLE ATTRIBUTES

SELECT table_name, column_name, nullable
FROM user_tab_columns
WHERE table_name IN (
    'HOTEL',
    'BOOKING_3A',
    'BOOKING_3B',
    'STAY_DETAILS_3'
)
AND nullable = 'Y';


PROMPT TEST 7 - VERTICAL FRAGMENT RECONSTRUCTION

SELECT a.booking_id,
       a.hotel_id,
       a.arrival_year,
       a.country,
       a.customer_type,
       b.market_segment,
       b.lead_time,
       b.adr,
       b.is_canceled
FROM BOOKING_3A a
JOIN BOOKING_3B b
    ON a.booking_id = b.booking_id;


PROMPT TEST 8 - VERTICAL FRAGMENT CONSISTENCY

SELECT COUNT(*) AS missing_booking_3b
FROM BOOKING_3A a
WHERE NOT EXISTS (
    SELECT 1
    FROM BOOKING_3B b
    WHERE a.booking_id = b.booking_id
);


PROMPT TEST 9 - SCHEMA SUMMARY

SELECT
    USER AS current_user,
    SYS_CONTEXT('USERENV', 'CON_NAME') AS pdb,

    (SELECT COUNT(*) FROM user_tables)
        AS total_tables,

    (SELECT COUNT(*) FROM user_constraints
     WHERE constraint_type = 'P')
        AS total_pk,

    (SELECT COUNT(*) FROM user_constraints
     WHERE constraint_type = 'R')
        AS total_fk,

    (SELECT COUNT(*) FROM user_constraints)
        AS total_constraints,

    (SELECT COUNT(*) FROM user_constraints
     WHERE status <> 'ENABLED'
        OR validated <> 'VALIDATED')
        AS invalid_constraints,

    (SELECT COUNT(*) FROM HOTEL)
        AS hotel_rows,

    (SELECT COUNT(*) FROM BOOKING_3A)
        AS booking_3a_rows,

    (SELECT COUNT(*) FROM BOOKING_3B)
        AS booking_3b_rows,

    (SELECT COUNT(*) FROM STAY_DETAILS_3)
        AS stay_rows

FROM dual;

PROMPT SITE 3 SCHEMA VERIFICATION FINISHED
