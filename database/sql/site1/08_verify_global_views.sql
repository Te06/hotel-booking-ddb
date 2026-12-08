
SET SQLBLANKLINES ON

-- =====================================================
-- SITE 1 - KIEM TRA DATABASE LINK VA GLOBAL VIEW
-- Chi chay khi ca 3 Site online
-- =====================================================

-- Kiem tra ket noi den Site 2 va Site 3
SELECT 1 AS site2_connected FROM dual@SITE2_LINK;
SELECT 1 AS site3_connected FROM dual@SITE3_LINK;

-- Kiem tra 16 dieu kien
WITH test_results AS (

    SELECT 'SITE2_LINK' AS test_name,
           1 AS expected, actual,
           CASE WHEN actual = 1
                THEN 'PASS' ELSE 'FAIL'
           END AS status
    FROM (
        SELECT COUNT(*) AS actual
        FROM dual@SITE2_LINK
    )

    UNION ALL

    SELECT 'SITE3_LINK', 1, actual,
           CASE WHEN actual = 1
                THEN 'PASS' ELSE 'FAIL' END
    FROM (
        SELECT COUNT(*) AS actual
        FROM dual@SITE3_LINK
    )

    UNION ALL

    -- Kiem tra so luong khach san
    SELECT 'HOTEL_GLOBAL rows', 2, actual,
           CASE WHEN actual = 2
                THEN 'PASS' ELSE 'FAIL' END
    FROM (
        SELECT COUNT(*) AS actual FROM HOTEL_GLOBAL
    )

    UNION ALL

    -- Kiem tra tong so booking
    SELECT 'BOOKING_GLOBAL rows', 119390, actual,
           CASE WHEN actual = 119390
                THEN 'PASS' ELSE 'FAIL' END
    FROM (
        SELECT COUNT(*) AS actual FROM BOOKING_GLOBAL
    )

    UNION ALL

    -- Kiem tra tong so thong tin luu tru
    SELECT 'STAY_DETAILS_GLOBAL rows', 119390, actual,
           CASE WHEN actual = 119390
                THEN 'PASS' ELSE 'FAIL' END
    FROM (
        SELECT COUNT(*) AS actual
        FROM STAY_DETAILS_GLOBAL
    )

    UNION ALL

    -- Kiem tra booking_id duy nhat
    SELECT 'BOOKING unique IDs', 119390, actual,
           CASE WHEN actual = 119390
                THEN 'PASS' ELSE 'FAIL' END
    FROM (
        SELECT COUNT(DISTINCT booking_id) AS actual
        FROM BOOKING_GLOBAL
    )

    UNION ALL

    SELECT 'STAY_DETAILS unique IDs', 119390, actual,
           CASE WHEN actual = 119390
                THEN 'PASS' ELSE 'FAIL' END
    FROM (
        SELECT COUNT(DISTINCT booking_id) AS actual
        FROM STAY_DETAILS_GLOBAL
    )

    UNION ALL

    -- Kiem tra dieu kien phan manh ngang Site 1
    SELECT 'Site 1 country rows', 48590, actual,
           CASE WHEN actual = 48590
                THEN 'PASS' ELSE 'FAIL' END
    FROM (
        SELECT COUNT(*) AS actual
        FROM BOOKING_GLOBAL
        WHERE country = 'PRT'
    )

    UNION ALL

    -- Kiem tra dieu kien phan manh ngang Site 2
    SELECT 'Site 2 country rows', 38399, actual,
           CASE WHEN actual = 38399
                THEN 'PASS' ELSE 'FAIL' END
    FROM (
        SELECT COUNT(*) AS actual
        FROM BOOKING_GLOBAL
        WHERE country IN ('GBR', 'FRA', 'ESP', 'DEU')
    )

    UNION ALL

    -- Kiem tra dieu kien phan manh ngang Site 3
    SELECT 'Site 3 country rows', 32401, actual,
           CASE WHEN actual = 32401
                THEN 'PASS' ELSE 'FAIL' END
    FROM (
        SELECT COUNT(*) AS actual
        FROM BOOKING_GLOBAL
        WHERE country NOT IN (
            'PRT', 'GBR', 'FRA', 'ESP', 'DEU'
        )
        OR country IS NULL
    )

    UNION ALL

    -- Kiem tra gia tri NULL cua country
    SELECT 'NULL country', 488, actual,
           CASE WHEN actual = 488
                THEN 'PASS' ELSE 'FAIL' END
    FROM (
        SELECT COUNT(*) AS actual
        FROM BOOKING_GLOBAL
        WHERE country IS NULL
    )

    UNION ALL

    -- Kiem tra gia tri NULL cua children
    SELECT 'NULL children', 4, actual,
           CASE WHEN actual = 4
                THEN 'PASS' ELSE 'FAIL' END
    FROM (
        SELECT COUNT(*) AS actual
        FROM STAY_DETAILS_GLOBAL
        WHERE children IS NULL
    )

    UNION ALL

    -- Kiem tra booking tham chieu den hotel
    SELECT 'Booking without hotel', 0, actual,
           CASE WHEN actual = 0
                THEN 'PASS' ELSE 'FAIL' END
    FROM (
        SELECT COUNT(*) AS actual
        FROM BOOKING_GLOBAL b
        WHERE NOT EXISTS (
            SELECT 1
            FROM HOTEL_GLOBAL h
            WHERE h.hotel_id = b.hotel_id
        )
    )

    UNION ALL

    -- Kiem tra thong tin luu tru co booking
    SELECT 'Stay without booking', 0, actual,
           CASE WHEN actual = 0
                THEN 'PASS' ELSE 'FAIL' END
    FROM (
        SELECT COUNT(*) AS actual
        FROM STAY_DETAILS_GLOBAL s
        WHERE NOT EXISTS (
            SELECT 1
            FROM BOOKING_GLOBAL b
            WHERE b.booking_id = s.booking_id
        )
    )

    UNION ALL

    -- Kiem tra booking co thong tin luu tru
    SELECT 'Booking without stay', 0, actual,
           CASE WHEN actual = 0
                THEN 'PASS' ELSE 'FAIL' END
    FROM (
        SELECT COUNT(*) AS actual
        FROM BOOKING_GLOBAL b
        WHERE NOT EXISTS (
            SELECT 1
            FROM STAY_DETAILS_GLOBAL s
            WHERE s.booking_id = b.booking_id
        )
    )

    UNION ALL

    -- Kiem tra trang thai cua 3 Global View
    SELECT 'Valid global views', 3, actual,
           CASE WHEN actual = 3
                THEN 'PASS' ELSE 'FAIL' END
    FROM (
        SELECT COUNT(*) AS actual
        FROM user_objects
        WHERE object_type = 'VIEW'
          AND status = 'VALID'
          AND object_name IN (
              'HOTEL_GLOBAL',
              'BOOKING_GLOBAL',
              'STAY_DETAILS_GLOBAL'
          )
    )
)

-- Hien thi ket qua kiem thu
SELECT test_name, expected, actual, status
FROM test_results

UNION ALL

-- Tong hop so bai kiem thu PASS
SELECT 'TOTAL PASS',
       16,
       COUNT(CASE WHEN status = 'PASS' THEN 1 END),
       CASE
           WHEN COUNT(
               CASE WHEN status = 'PASS' THEN 1 END
           ) = 16
           THEN 'PASS'
           ELSE 'FAIL'
       END
FROM test_results;

-- Xem mau du lieu toan cuc
SELECT * FROM HOTEL_GLOBAL;

SELECT * FROM BOOKING_GLOBAL
ORDER BY booking_id
FETCH FIRST 5 ROWS ONLY;

SELECT * FROM STAY_DETAILS_GLOBAL
ORDER BY booking_id
FETCH FIRST 5 ROWS ONLY;
