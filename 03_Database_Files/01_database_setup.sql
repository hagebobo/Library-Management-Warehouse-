-- ============================================================================
-- Library Data Warehouse - Complete SQL Implementation
-- File: 01_complete_database_setup.sql
-- ============================================================================

DROP DATABASE IF EXISTS library_dw;
CREATE DATABASE IF NOT EXISTS library_dw 
CHARACTER SET utf8mb4 
COLLATE utf8mb4_unicode_ci;

USE library_dw;

-- ============================================================================
-- PART 2: STAGING TABLES
-- ============================================================================

DROP TABLE IF EXISTS stg_book_transactions;
CREATE TABLE stg_book_transactions (
    staging_id INT AUTO_INCREMENT PRIMARY KEY,
    transaction_id VARCHAR(50),
    student_id VARCHAR(20),
    book_isbn VARCHAR(20),
    checkout_date VARCHAR(50),
    return_date VARCHAR(50),
    department VARCHAR(100),
    book_category VARCHAR(50),
    load_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    is_processed BOOLEAN DEFAULT FALSE,
    INDEX idx_student (student_id),
    INDEX idx_processed (is_processed)
) ENGINE=InnoDB;

DROP TABLE IF EXISTS stg_digital_usage;
CREATE TABLE stg_digital_usage (
    staging_id INT AUTO_INCREMENT PRIMARY KEY,
    date_downloaded VARCHAR(50),
    user_type VARCHAR(50),
    resource_type VARCHAR(50),
    faculty VARCHAR(100),
    download_count INT,
    duration_minutes VARCHAR(20),
    load_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    is_processed BOOLEAN DEFAULT FALSE,
    INDEX idx_processed (is_processed)
) ENGINE=InnoDB;

DROP TABLE IF EXISTS stg_room_bookings;
CREATE TABLE stg_room_bookings (
    staging_id INT AUTO_INCREMENT PRIMARY KEY,
    booking_id VARCHAR(50),
    room_number VARCHAR(20),
    booking_date VARCHAR(50),
    time_slot VARCHAR(50),
    student_id VARCHAR(20),
    duration_hours DECIMAL(5,2),
    purpose VARCHAR(100),
    load_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    is_processed BOOLEAN DEFAULT FALSE,
    INDEX idx_student (student_id),
    INDEX idx_processed (is_processed)
) ENGINE=InnoDB;

-- ============================================================================
-- PART 3: DIMENSIONS
-- ============================================================================

DROP TABLE IF EXISTS dim_date;
CREATE TABLE dim_date (
    date_key INT PRIMARY KEY AUTO_INCREMENT,
    full_date DATE NOT NULL UNIQUE,
    day_of_week VARCHAR(10) NOT NULL,
    day_of_week_num INT NOT NULL,
    day_of_month INT NOT NULL,
    day_of_year INT NOT NULL,
    week_of_year INT NOT NULL,
    month INT NOT NULL,
    month_name VARCHAR(10) NOT NULL,
    quarter INT NOT NULL,
    quarter_name VARCHAR(10) NOT NULL,
    year INT NOT NULL,
    is_weekend BOOLEAN NOT NULL,
    is_holiday BOOLEAN DEFAULT FALSE,
    holiday_name VARCHAR(100),
    academic_term VARCHAR(20),
    fiscal_year INT,
    fiscal_quarter INT
) ENGINE=InnoDB;

DROP TABLE IF EXISTS dim_student;
CREATE TABLE dim_student (
    student_key INT PRIMARY KEY AUTO_INCREMENT,
    student_id VARCHAR(20) NOT NULL,
    department VARCHAR(50),
    department_code VARCHAR(10),
    student_level VARCHAR(20),
    enrollment_year INT,
    is_active BOOLEAN DEFAULT TRUE,
    effective_date DATE NOT NULL,
    expiration_date DATE,
    is_current BOOLEAN DEFAULT TRUE,
    version INT DEFAULT 1,
    UNIQUE KEY uk_student_version (student_id, version)
) ENGINE=InnoDB;

DROP TABLE IF EXISTS dim_resource;
CREATE TABLE dim_resource (
    resource_key INT PRIMARY KEY AUTO_INCREMENT,
    resource_type VARCHAR(20) NOT NULL,
    resource_id VARCHAR(50) NOT NULL,
    resource_name VARCHAR(200),
    category VARCHAR(50),
    sub_category VARCHAR(50),
    author VARCHAR(200),
    publisher VARCHAR(200),
    publication_year INT,
    is_available BOOLEAN DEFAULT TRUE,
    UNIQUE KEY uk_resource (resource_type, resource_id)
) ENGINE=InnoDB;

DROP TABLE IF EXISTS dim_location;
CREATE TABLE dim_location (
    location_key INT PRIMARY KEY AUTO_INCREMENT,
    building VARCHAR(50),
    floor INT,
    room_number VARCHAR(10),
    room_name VARCHAR(100),
    capacity INT,
    location_type VARCHAR(20),
    is_active BOOLEAN DEFAULT TRUE,
    UNIQUE KEY uk_location (building, room_number)
) ENGINE=InnoDB;

DROP TABLE IF EXISTS dim_time;
CREATE TABLE dim_time (
    time_key INT PRIMARY KEY AUTO_INCREMENT,
    hour INT NOT NULL,
    minute INT DEFAULT 0,
    time_slot VARCHAR(20),
    period VARCHAR(10),
    is_business_hours BOOLEAN,
    is_peak_hours BOOLEAN,
    UNIQUE KEY uk_time (hour, minute)
) ENGINE=InnoDB;

-- ============================================================================
-- PART 4: FACT
-- ============================================================================

DROP TABLE IF EXISTS fact_library_usage;
CREATE TABLE fact_library_usage (
    usage_key BIGINT PRIMARY KEY AUTO_INCREMENT,
    date_key INT NOT NULL,
    time_key INT NOT NULL,
    student_key INT NOT NULL,
    resource_key INT NOT NULL,
    location_key INT NOT NULL,
    duration_hours DECIMAL(10,2),
    source_system VARCHAR(20) NOT NULL,
    transaction_id VARCHAR(50)
) ENGINE=InnoDB;

-- ============================================================================
-- PART 5: REFERENCE TABLES (FIXED WITH INSERT IGNORE)
-- ============================================================================

DROP TABLE IF EXISTS ref_department_mapping;
CREATE TABLE ref_department_mapping (
    mapping_id INT PRIMARY KEY AUTO_INCREMENT,
    source_value VARCHAR(100) NOT NULL UNIQUE,
    standard_name VARCHAR(50) NOT NULL,
    department_code VARCHAR(10),
    faculty VARCHAR(50),
    is_active BOOLEAN DEFAULT TRUE
) ENGINE=InnoDB;

INSERT IGNORE INTO ref_department_mapping VALUES
(NULL,'CS','Computer Science','CS','Engineering',1),
(NULL,'COMPSCI','Computer Science','CS','Engineering',1),
(NULL,'COMPUTER SCIENCE','Computer Science','CS','Engineering',1),
(NULL,'CompSci','Computer Science','CS','Engineering',1);

DROP TABLE IF EXISTS ref_resource_mapping;
CREATE TABLE ref_resource_mapping (
    mapping_id INT PRIMARY KEY AUTO_INCREMENT,
    source_value VARCHAR(100) NOT NULL UNIQUE,
    standard_type VARCHAR(50) NOT NULL,
    category VARCHAR(50)
) ENGINE=InnoDB;

INSERT IGNORE INTO ref_resource_mapping VALUES
(NULL,'E-book','E-Book','Digital'),
(NULL,'e-book','E-Book','Digital'),
(NULL,'eBook','E-Book','Digital');

DROP TABLE IF EXISTS ref_timeslot_mapping;
CREATE TABLE ref_timeslot_mapping (
    mapping_id INT PRIMARY KEY AUTO_INCREMENT,
    source_value VARCHAR(50) NOT NULL UNIQUE,
    standard_slot VARCHAR(30) NOT NULL,
    start_hour INT,
    end_hour INT
) ENGINE=InnoDB;

INSERT IGNORE INTO ref_timeslot_mapping VALUES
(NULL,'Morning','Morning (8AM-12PM)',8,12),
(NULL,'Afternoon','Afternoon (12PM-5PM)',12,17),
(NULL,'Evening','Evening (5PM-9PM)',17,21);

-- ============================================================================
-- PART 10: INIT DATA
-- ============================================================================

INSERT IGNORE INTO dim_time (hour, minute, time_slot, period, is_business_hours, is_peak_hours)
SELECT h,0,'General','AM',1,0 FROM (
    SELECT 0 h UNION SELECT 1 UNION SELECT 2 UNION SELECT 3 UNION SELECT 4 UNION SELECT 5
    UNION SELECT 6 UNION SELECT 7 UNION SELECT 8 UNION SELECT 9 UNION SELECT 10 UNION SELECT 11
    UNION SELECT 12 UNION SELECT 13 UNION SELECT 14 UNION SELECT 15 UNION SELECT 16 UNION SELECT 17
    UNION SELECT 18 UNION SELECT 19 UNION SELECT 20 UNION SELECT 21 UNION SELECT 22 UNION SELECT 23
) t;

SELECT 'Database setup completed successfully!' AS status;