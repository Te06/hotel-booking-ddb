
-- =========================================================
-- HOTEL BOOKING DISTRIBUTED DATABASE
-- File: 00_create_schema.sql
-- Scope: All three database sites
-- Purpose: Create standardized Oracle schema
-- Execution user: SYSTEM
-- Execute inside the local PDB
-- =========================================================
SET SQLBLANKLINES ON

SET VERIFY OFF

-- Create application schema
CREATE USER HOTEL_DDB
IDENTIFIED BY "&schema_password"
DEFAULT TABLESPACE USERS
TEMPORARY TABLESPACE TEMP
QUOTA 500M ON USERS;

-- Grant required privileges
-- Cấp các quyền cần thiết cho schema đồ án
GRANT CREATE SESSION,
      CREATE TABLE,
      CREATE VIEW,
      CREATE PROCEDURE,
      CREATE SEQUENCE,
      CREATE TRIGGER,
      CREATE DATABASE LINK
TO HOTEL_DDB;

UNDEFINE schema_password

SET VERIFY ON
