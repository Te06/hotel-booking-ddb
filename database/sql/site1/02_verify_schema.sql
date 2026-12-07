
-- =========================================================
-- SITE 1 - SCHEMA VERIFICATION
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
DESC BOOKING_1;
DESC STAY_DETAILS_1;


PROMPT TEST 3 - CONSTRAINT DETAILS

SELECT table_name,
       constraint_name,
       constraint_type,
       status,
       validated
FROM user_constraints
WHERE table_name IN (
    'HOTEL', 'BOOKING_1', 'STAY_DETAILS_1'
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
        'BOOKING_1', 'STAY_DETAILS_1'
    );


PROMPT TEST 5 - FRAGMENTATION CONSTRAINT

SELECT constraint_name,
       search_condition
FROM user_constraints
WHERE constraint_name = 'CHK_BOOKING_1_COUNTRY';


PROMPT TEST 6 - NULLABLE ATTRIBUTES

SELECT table_name, column_name, nullable
FROM user_tab_columns
WHERE table_name IN (
    'HOTEL', 'BOOKING_1', 'STAY_DETAILS_1'
)
AND nullable = 'Y';


PROMPT TEST 7 - SCHEMA SUMMARY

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

    (SELECT COUNT(*) FROM BOOKING_1)
        AS booking_rows,

    (SELECT COUNT(*) FROM STAY_DETAILS_1)
        AS stay_rows

FROM dual;

PROMPT SITE 1 SCHEMA VERIFICATION FINISHED
