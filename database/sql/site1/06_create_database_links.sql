
SET SQLBLANKLINES ON
SET VERIFY OFF
SET ECHO OFF

-- =====================================================
-- SITE 1 - TẠO DATABASE LINK
-- =====================================================

-- Nhập thông tin kết nối đến Site 2
ACCEPT site2_ip CHAR PROMPT 'Nhap IP Site 2: '
ACCEPT site2_port NUMBER PROMPT 'Nhap Port Site 2: '
ACCEPT site2_service CHAR PROMPT 'Nhap Service Name Site 2: '
ACCEPT site2_password CHAR PROMPT 'Nhap mat khau Site 2: ' HIDE

-- Tạo liên kết từ Site 1 đến Site 2
CREATE DATABASE LINK SITE2_LINK
CONNECT TO HOTEL_DDB
IDENTIFIED BY "&site2_password"
USING '(DESCRIPTION=
    (ADDRESS=
        (PROTOCOL=TCP)
        (HOST=&site2_ip)
        (PORT=&site2_port)
    )
    (CONNECT_DATA=
        (SERVICE_NAME=&site2_service)
    )
)';

-- Xóa các biến chứa thông tin kết nối Site 2
UNDEFINE site2_ip
UNDEFINE site2_port
UNDEFINE site2_service
UNDEFINE site2_password


-- Nhập thông tin kết nối đến Site 3
ACCEPT site3_ip CHAR PROMPT 'Nhap IP Site 3: '
ACCEPT site3_port NUMBER PROMPT 'Nhap Port Site 3: '
ACCEPT site3_service CHAR PROMPT 'Nhap Service Name Site 3: '
ACCEPT site3_password CHAR PROMPT 'Nhap mat khau Site 3: ' HIDE

-- Tạo liên kết từ Site 1 đến Site 3
CREATE DATABASE LINK SITE3_LINK
CONNECT TO HOTEL_DDB
IDENTIFIED BY "&site3_password"
USING '(DESCRIPTION=
    (ADDRESS=
        (PROTOCOL=TCP)
        (HOST=&site3_ip)
        (PORT=&site3_port)
    )
    (CONNECT_DATA=
        (SERVICE_NAME=&site3_service)
    )
)';

-- Xóa các biến chứa thông tin kết nối Site 3
UNDEFINE site3_ip
UNDEFINE site3_port
UNDEFINE site3_service
UNDEFINE site3_password

SET VERIFY ON
