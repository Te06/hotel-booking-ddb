
SET SQLBLANKLINES ON

-- =====================================================
-- SITE 2 - TẠO CÁC VIEW TOÀN CỤC
-- =====================================================

-- 1. Xem danh sách khách sạn toàn cục
-- HOTEL được sao chép đầy đủ tại cả 3 Site
-- Vì vậy chỉ cần lấy dữ liệu từ bảng HOTEL cục bộ
CREATE OR REPLACE VIEW HOTEL_GLOBAL AS
SELECT hotel_id, hotel_name
FROM HOTEL
WITH READ ONLY;


-- 2. Tái thiết quan hệ BOOKING toàn cục
CREATE OR REPLACE VIEW BOOKING_GLOBAL AS

-- Lấy phân mảnh ngang từ Site 1
SELECT booking_id, hotel_id, arrival_year,
       country, customer_type, market_segment,
       lead_time, adr, is_canceled
FROM BOOKING_1@SITE1_LINK

UNION ALL

-- Lấy phân mảnh ngang tại Site 2
SELECT booking_id, hotel_id, arrival_year,
       country, customer_type, market_segment,
       lead_time, adr, is_canceled
FROM BOOKING_2

UNION ALL

-- JOIN hai phân mảnh dọc tại Site 3
SELECT a.booking_id,
       a.hotel_id,
       a.arrival_year,
       a.country,
       a.customer_type,
       b.market_segment,
       b.lead_time,
       b.adr,
       b.is_canceled
FROM BOOKING_3A@SITE3_LINK a
JOIN BOOKING_3B@SITE3_LINK b
    ON a.booking_id = b.booking_id
WITH READ ONLY;


-- 3. Tái thiết quan hệ STAY_DETAILS toàn cục
CREATE OR REPLACE VIEW STAY_DETAILS_GLOBAL AS

-- Lấy dữ liệu lưu trú từ Site 1
SELECT booking_id, arrival_month, arrival_day,
       adults, children, babies,
       weekend_nights, week_nights,
       reserved_room_type, meal
FROM STAY_DETAILS_1@SITE1_LINK

UNION ALL

-- Lấy dữ liệu lưu trú tại Site 2
SELECT booking_id, arrival_month, arrival_day,
       adults, children, babies,
       weekend_nights, week_nights,
       reserved_room_type, meal
FROM STAY_DETAILS_2

UNION ALL

-- Lấy dữ liệu lưu trú từ Site 3
SELECT booking_id, arrival_month, arrival_day,
       adults, children, babies,
       weekend_nights, week_nights,
       reserved_room_type, meal
FROM STAY_DETAILS_3@SITE3_LINK
WITH READ ONLY;
