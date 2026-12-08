
SET SQLBLANKLINES ON
SET VERIFY OFF
SET ECHO OFF

-- =====================================================
-- SITE 2 - TẠO DATABASE LINK
-- =====================================================

-- Nhập thông tin kết nối đến Site 1
ACCEPT site1_ip CHAR PROMPT 'Nhap IP Site 1: '
ACCEPT site1_port NUMBER PROMPT 'Nhap Port Site 1: '
ACCEPT site1_service CHAR PROMPT 'Nhap Service Name Site 1: '
ACCEPT site1_password CHAR PROMPT 'Nhap mat khau Site 1: ' HIDE

-- Tạo liên kết từ Site 2 đến Site 1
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


-- Nhập thông tin kết nối đến Site 3
ACCEPT site3_ip CHAR PROMPT 'Nhap IP Site 3: '
ACCEPT site3_port NUMBER PROMPT 'Nhap Port Site 3: '
ACCEPT site3_service CHAR PROMPT 'Nhap Service Name Site 3: '
ACCEPT site3_password CHAR PROMPT 'Nhap mat khau Site 3: ' HIDE

-- Tạo liên kết từ Site 2 đến Site 3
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
