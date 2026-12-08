
SET SQLBLANKLINES ON
SET VERIFY OFF
SET ECHO OFF

-- =====================================================
-- SITE 3 - TẠO DATABASE LINK
-- =====================================================

-- Nhập thông tin kết nối đến Site 1
ACCEPT site1_ip CHAR PROMPT 'Nhap IP Site 1: '
ACCEPT site1_port NUMBER PROMPT 'Nhap Port Site 1: '
ACCEPT site1_service CHAR PROMPT 'Nhap Service Name Site 1: '
ACCEPT site1_password CHAR PROMPT 'Nhap mat khau Site 1: ' HIDE

-- Tạo liên kết từ Site 3 đến Site 1
CREATE DATABASE LINK SITE1_LINK
CONNECT TO HOTEL_DDB
IDENTIFIED BY "&site1_password"
USING '(DESCRIPTION=
    (ADDRESS=
        (PROTOCOL=TCP)
        (HOST=&site1_ip)
        (PORT=&site1_port)
    )
    (CONNECT_DATA=
        (SERVICE_NAME=&site1_service)
    )
)';

-- Xóa các biến chứa thông tin kết nối Site 1
UNDEFINE site1_ip
UNDEFINE site1_port
UNDEFINE site1_service
UNDEFINE site1_password


-- Nhập thông tin kết nối đến Site 2
ACCEPT site2_ip CHAR PROMPT 'Nhap IP Site 2: '
ACCEPT site2_port NUMBER PROMPT 'Nhap Port Site 2: '
ACCEPT site2_service CHAR PROMPT 'Nhap Service Name Site 2: '
ACCEPT site2_password CHAR PROMPT 'Nhap mat khau Site 2: ' HIDE

-- Tạo liên kết từ Site 3 đến Site 2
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

SET VERIFY ON
