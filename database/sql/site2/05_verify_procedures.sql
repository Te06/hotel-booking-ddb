
SET SQLBLANKLINES ON

-- Đánh dấu vị trí trước khi kiểm thử
SAVEPOINT test_procedures;

-- Bước 1: Thêm booking mẫu
BEGIN
    InsertBooking(
        900000001,
        1,
        2017,
        'GBR',
        'Transient',
        'Online TA',
        10,
        125.50,
        0
    );
END;
/

-- Bước 2: Thêm thông tin lưu trú
BEGIN
    InsertStayDetails(
        900000001,
        'July',
        15,
        2,
        1,
        0,
        2,
        3,
        'A',
        'BB'
    );
END;
/

-- Bước 3: Khai báo biến để nhận kết quả
VARIABLE booking_result REFCURSOR
VARIABLE stay_result REFCURSOR

-- Gọi hai procedure xem dữ liệu
BEGIN
    GetBooking(900000001, :booking_result);
    GetStayDetails(900000001, :stay_result);
END;
/

-- Bước 4: Hiển thị kết quả
PRINT booking_result
PRINT stay_result

-- Bước 5: Hoàn tác dữ liệu kiểm thử
ROLLBACK TO test_procedures;
