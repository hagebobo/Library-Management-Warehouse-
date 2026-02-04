-- ============================================================================
-- Library Data Warehouse - Business Analytics Queries (FULLY CORRECTED)
-- Matches exact database structure - NO column mismatches
-- File: 03_business_queries_corrected.sql
-- ============================================================================

USE library_dw;

-- ============================================================================
-- LEVEL 1: BASIC REPORTING QUERIES (Required)
-- ============================================================================

-- Query 1: Monthly Usage Trends
-- Compare physical books vs digital downloads vs room bookings month-over-month
-- ============================================================================
SELECT 
    d.year,
    d.month,
    d.month_name,
    COUNT(CASE WHEN f.source_system = 'lending' THEN 1 END) as book_checkouts,
    COUNT(CASE WHEN f.source_system = 'digital' THEN 1 END) as digital_downloads,
    COUNT(CASE WHEN f.source_system = 'booking' THEN 1 END) as room_bookings,
    COUNT(*) as total_usage,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) as percentage_of_total
FROM fact_library_usage f
JOIN dim_date d ON f.date_key = d.date_key
WHERE d.year = 2024
GROUP BY d.year, d.month, d.month_name
ORDER BY d.year, d.month;

-- Query 2: Department Analysis & Rankings
-- Rank departments by total library resource usage
-- ============================================================================
SELECT 
    COALESCE(s.department, 'Unknown') as department,
    COUNT(*) as total_transactions,
    COUNT(DISTINCT f.student_key) as unique_students,
    COUNT(CASE WHEN f.source_system = 'lending' THEN 1 END) as books_borrowed,
    COUNT(CASE WHEN f.source_system = 'digital' THEN 1 END) as digital_accessed,
    COUNT(CASE WHEN f.source_system = 'booking' THEN 1 END) as rooms_booked,
    ROUND(AVG(f.duration_hours), 2) as avg_duration_hours,
    RANK() OVER (ORDER BY COUNT(*) DESC) as usage_rank,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) as percentage_share
FROM fact_library_usage f
JOIN dim_student s ON f.student_key = s.student_key
WHERE s.is_current = TRUE
GROUP BY s.department
ORDER BY total_transactions DESC;

-- Query 3: Peak Usage Times
-- Identify busiest hours/days for study room bookings
-- ============================================================================
SELECT 
    COALESCE(t.time_slot, 'General') as time_slot,
    d.day_of_week,
    COUNT(*) as booking_count,
    ROUND(AVG(f.duration_hours), 2) as avg_duration,
    ROUND(MIN(f.duration_hours), 2) as min_duration,
    ROUND(MAX(f.duration_hours), 2) as max_duration,
    COUNT(DISTINCT f.student_key) as unique_students
FROM fact_library_usage f
JOIN dim_time t ON f.time_key = t.time_key
JOIN dim_date d ON f.date_key = d.date_key
WHERE f.source_system = 'booking'
GROUP BY t.time_slot, d.day_of_week
ORDER BY booking_count DESC
LIMIT 20;

-- Query 4: Popular Resources
-- Top 10 borrowed books and downloaded journals
-- ============================================================================
-- Top Books
SELECT 
    'Book' as resource_category,
    r.resource_name,
    COALESCE(r.category, 'Uncategorized') as category,
    COUNT(*) as usage_count,
    COUNT(DISTINCT f.student_key) as unique_users,
    ROUND(AVG(COALESCE(f.duration_hours, 0) / 24), 1) as avg_loan_days
FROM fact_library_usage f
JOIN dim_resource r ON f.resource_key = r.resource_key
WHERE r.resource_type = 'Book'
GROUP BY r.resource_name, r.category
ORDER BY usage_count DESC
LIMIT 10;

-- Top Digital Resources
SELECT 
    'Digital' as resource_category,
    r.resource_name,
    COALESCE(r.category, 'Uncategorized') as category,
    COUNT(*) as total_accesses,
    COUNT(DISTINCT f.student_key) as unique_users,
    ROUND(AVG(COALESCE(f.duration_hours, 0) * 60), 0) as avg_reading_minutes
FROM fact_library_usage f
JOIN dim_resource r ON f.resource_key = r.resource_key
WHERE r.resource_type = 'Digital'
GROUP BY r.resource_name, r.category
ORDER BY total_accesses DESC
LIMIT 10;

-- Query 5: Efficiency Metrics (CORRECTED - removed is_returned)
-- Average loan duration by department and book category
-- ============================================================================
SELECT 
    COALESCE(s.department, 'Unknown') as department,
    COALESCE(r.category, 'Uncategorized') as book_category,
    COUNT(*) as loan_count,
    ROUND(AVG(COALESCE(f.duration_hours, 0) / 24), 1) as avg_loan_days,
    ROUND(MIN(COALESCE(f.duration_hours, 0) / 24), 1) as min_loan_days,
    ROUND(MAX(COALESCE(f.duration_hours, 0) / 24), 1) as max_loan_days
FROM fact_library_usage f
JOIN dim_student s ON f.student_key = s.student_key
JOIN dim_resource r ON f.resource_key = r.resource_key
WHERE f.source_system = 'lending' 
  AND f.duration_hours IS NOT NULL
GROUP BY s.department, r.category
HAVING COUNT(*) >= 5
ORDER BY s.department, avg_loan_days DESC;

-- ============================================================================
-- LEVEL 2: OLAP OPERATIONS (Required)
-- ============================================================================

-- Query 6: Drill-Down Analysis
-- Start with yearly → quarterly → monthly → daily usage patterns
-- ============================================================================

-- Level 1: Yearly Summary
SELECT 
    d.year,
    COUNT(*) as total_usage,
    COUNT(DISTINCT f.student_key) as unique_students,
    COUNT(*) as total_transactions,
    ROUND(AVG(COALESCE(f.duration_hours, 0)), 2) as avg_duration_hours
FROM fact_library_usage f
JOIN dim_date d ON f.date_key = d.date_key
GROUP BY d.year
ORDER BY d.year;

-- Level 2: Quarterly Breakdown (for specific year)
SELECT 
    d.year,
    d.quarter,
    d.quarter_name,
    COUNT(*) as total_usage,
    COUNT(DISTINCT f.student_key) as unique_students,
    COUNT(CASE WHEN f.source_system = 'lending' THEN 1 END) as books,
    COUNT(CASE WHEN f.source_system = 'digital' THEN 1 END) as digital,
    COUNT(CASE WHEN f.source_system = 'booking' THEN 1 END) as rooms,
    ROUND(AVG(COALESCE(f.duration_hours, 0)), 2) as avg_duration
FROM fact_library_usage f
JOIN dim_date d ON f.date_key = d.date_key
WHERE d.year = 2024
GROUP BY d.year, d.quarter, d.quarter_name
ORDER BY d.quarter;

-- Level 3: Monthly Breakdown (for specific quarter)
SELECT 
    d.year,
    d.quarter,
    d.month,
    d.month_name,
    COUNT(*) as total_usage,
    COUNT(DISTINCT f.student_key) as unique_students,
    ROUND(COUNT(*) * 1.0 / COUNT(DISTINCT d.full_date), 1) as avg_per_day
FROM fact_library_usage f
JOIN dim_date d ON f.date_key = d.date_key
WHERE d.year = 2024 AND d.quarter = 1
GROUP BY d.year, d.quarter, d.month, d.month_name
ORDER BY d.month;

-- Level 4: Daily Breakdown (for specific month)
SELECT 
    d.full_date,
    d.day_of_week,
    d.is_weekend,
    COUNT(*) as total_usage,
    COUNT(DISTINCT f.student_key) as unique_students,
    COUNT(CASE WHEN f.source_system = 'lending' THEN 1 END) as books,
    COUNT(CASE WHEN f.source_system = 'digital' THEN 1 END) as digital,
    COUNT(CASE WHEN f.source_system = 'booking' THEN 1 END) as rooms
FROM fact_library_usage f
JOIN dim_date d ON f.date_key = d.date_key
WHERE d.year = 2024 AND d.month = 1
GROUP BY d.full_date, d.day_of_week, d.is_weekend
ORDER BY d.full_date;

-- Query 7: Roll-Up Analysis
-- Aggregate daily room bookings into weekly and monthly summaries
-- ============================================================================

-- Daily Level (most granular)
CREATE TEMPORARY TABLE temp_daily_bookings AS
SELECT 
    d.full_date,
    d.year,
    d.month,
    d.week_of_year,
    COUNT(*) as booking_count,
    COUNT(DISTINCT f.student_key) as unique_students,
    ROUND(AVG(COALESCE(f.duration_hours, 0)), 2) as avg_duration
FROM fact_library_usage f
JOIN dim_date d ON f.date_key = d.date_key
WHERE f.source_system = 'booking'
GROUP BY d.full_date, d.year, d.month, d.week_of_year;

-- Weekly Roll-up
SELECT 
    year,
    week_of_year,
    MIN(full_date) as week_start,
    MAX(full_date) as week_end,
    SUM(booking_count) as weekly_bookings,
    ROUND(AVG(unique_students), 0) as avg_daily_students,
    ROUND(AVG(avg_duration), 2) as avg_duration
FROM temp_daily_bookings
GROUP BY year, week_of_year
ORDER BY year, week_of_year;

-- Monthly Roll-up
SELECT 
    year,
    month,
    SUM(booking_count) as monthly_bookings,
    ROUND(AVG(booking_count), 1) as avg_daily_bookings,
    MAX(booking_count) as peak_day_bookings,
    SUM(unique_students) as total_student_visits
FROM temp_daily_bookings
GROUP BY year, month
ORDER BY year, month;

DROP TEMPORARY TABLE temp_daily_bookings;

-- Query 8: Slicing
-- View data for a specific time period (Q1 2024 only)
-- ============================================================================
SELECT 
    COALESCE(s.department, 'Unknown') as department,
    r.resource_type,
    COUNT(*) as usage_count,
    COUNT(DISTINCT f.student_key) as unique_students,
    ROUND(AVG(COALESCE(f.duration_hours, 0)), 2) as avg_duration,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) as percentage
FROM fact_library_usage f
JOIN dim_date d ON f.date_key = d.date_key
JOIN dim_student s ON f.student_key = s.student_key
JOIN dim_resource r ON f.resource_key = r.resource_key
WHERE d.year = 2024 AND d.quarter = 1  -- SLICE: Q1 2024 only
GROUP BY s.department, r.resource_type
ORDER BY s.department, usage_count DESC;

-- Query 9: Dicing (CORRECTED)
-- Multi-dimensional analysis: Engineering students' digital downloads in March
-- ============================================================================
SELECT 
    d.full_date,
    d.day_of_week,
    r.resource_name,
    COALESCE(r.category, 'Uncategorized') as category,
    COUNT(*) as total_accesses,
    SUM(COALESCE(f.duration_hours, 0)) as total_hours,
    ROUND(AVG(COALESCE(f.duration_hours, 0) * 60), 0) as avg_reading_minutes,
    COUNT(DISTINCT f.student_key) as unique_students
FROM fact_library_usage f
JOIN dim_date d ON f.date_key = d.date_key
JOIN dim_student s ON f.student_key = s.student_key
JOIN dim_resource r ON f.resource_key = r.resource_key
WHERE s.department = 'Engineering'    -- Dimension 1: Department
  AND r.resource_type = 'Digital'     -- Dimension 2: Resource Type
  AND d.year = 2024                   -- Dimension 3: Time (Year)
  AND d.month = 3                     -- Dimension 3: Time (Month)
GROUP BY d.full_date, d.day_of_week, r.resource_name, r.category
ORDER BY d.full_date, total_accesses DESC;

-- Query 10: Pivot Analysis
-- Compare resource types across departments in matrix format
-- ============================================================================
SELECT 
    COALESCE(s.department, 'Unknown') as department,
    SUM(CASE WHEN r.resource_type = 'Book' THEN 1 ELSE 0 END) as books_borrowed,
    SUM(CASE WHEN r.resource_type = 'Digital' THEN 1 ELSE 0 END) as digital_accessed,
    SUM(CASE WHEN f.source_system = 'booking' THEN 1 ELSE 0 END) as rooms_booked,
    COUNT(*) as total_usage,
    ROUND(SUM(CASE WHEN r.resource_type = 'Book' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 1) as pct_books,
    ROUND(SUM(CASE WHEN r.resource_type = 'Digital' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 1) as pct_digital,
    ROUND(SUM(CASE WHEN f.source_system = 'booking' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 1) as pct_rooms
FROM fact_library_usage f
JOIN dim_student s ON f.student_key = s.student_key
LEFT JOIN dim_resource r ON f.resource_key = r.resource_key
GROUP BY s.department
ORDER BY total_usage DESC;

-- ============================================================================
-- LEVEL 3: ADVANCED ANALYTICS (Bonus)
-- ============================================================================

-- Query 11: Correlation Analysis (CORRECTED)
-- Do students who borrow more books also use more digital resources?
-- ============================================================================
WITH student_behavior AS (
    SELECT 
        f.student_key,
        s.student_id,
        COALESCE(s.department, 'Unknown') as department,
        SUM(CASE WHEN r.resource_type = 'Book' THEN 1 ELSE 0 END) as books_borrowed,
        SUM(CASE WHEN r.resource_type = 'Digital' THEN 1 ELSE 0 END) as digital_accesses,
        SUM(CASE WHEN f.source_system = 'booking' THEN 1 ELSE 0 END) as rooms_booked,
        SUM(CASE WHEN r.resource_type = 'Digital' THEN COALESCE(f.duration_hours, 0) ELSE 0 END) as digital_hours
    FROM fact_library_usage f
    JOIN dim_student s ON f.student_key = s.student_key
    LEFT JOIN dim_resource r ON f.resource_key = r.resource_key
    GROUP BY f.student_key, s.student_id, s.department
)
SELECT 
    CASE 
        WHEN books_borrowed >= 20 THEN 'Very High (20+)'
        WHEN books_borrowed >= 10 THEN 'High (10-19)'
        WHEN books_borrowed >= 5 THEN 'Medium (5-9)'
        WHEN books_borrowed > 0 THEN 'Low (1-4)'
        ELSE 'None'
    END as book_usage_category,
    COUNT(*) as student_count,
    ROUND(AVG(digital_accesses), 1) as avg_digital_accesses,
    ROUND(AVG(digital_hours), 1) as avg_digital_hours,
    ROUND(AVG(rooms_booked), 1) as avg_room_bookings,
    MIN(digital_accesses) as min_digital,
    MAX(digital_accesses) as max_digital,
    ROUND(STDDEV(digital_accesses), 1) as stddev_digital
FROM student_behavior
GROUP BY book_usage_category
ORDER BY 
    CASE book_usage_category
        WHEN 'Very High (20+)' THEN 1
        WHEN 'High (10-19)' THEN 2
        WHEN 'Medium (5-9)' THEN 3
        WHEN 'Low (1-4)' THEN 4
        ELSE 5
    END;

-- Query 12: Predictive Insights & Trend Analysis
-- Forecast future resource needs based on historical trends
-- ============================================================================
WITH monthly_trends AS (
    SELECT 
        d.year,
        d.month,
        d.month_name,
        COUNT(*) as total_usage,
        COUNT(CASE WHEN f.source_system = 'lending' THEN 1 END) as books,
        COUNT(CASE WHEN f.source_system = 'digital' THEN 1 END) as digital,
        COUNT(CASE WHEN f.source_system = 'booking' THEN 1 END) as rooms
    FROM fact_library_usage f
    JOIN dim_date d ON f.date_key = d.date_key
    GROUP BY d.year, d.month, d.month_name
)
SELECT 
    year,
    month,
    month_name,
    total_usage,
    books,
    digital,
    rooms,
    -- Moving Average (3-month)
    ROUND(AVG(total_usage) OVER (ORDER BY year, month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 1) as moving_avg_3month,
    -- Growth Rate
    ROUND((total_usage - LAG(total_usage) OVER (ORDER BY year, month)) * 100.0 / 
          NULLIF(LAG(total_usage) OVER (ORDER BY year, month), 0), 1) as growth_rate_pct,
    -- Trend Direction
    CASE 
        WHEN total_usage > LAG(total_usage) OVER (ORDER BY year, month) THEN 'Increasing'
        WHEN total_usage < LAG(total_usage) OVER (ORDER BY year, month) THEN 'Decreasing'
        ELSE 'Stable'
    END as trend_direction
FROM monthly_trends
ORDER BY year, month;

-- Query 13: Anomaly Detection
-- Identify unusual patterns (e.g., sudden drop in usage)
-- ============================================================================
WITH daily_stats AS (
    SELECT 
        d.full_date,
        d.day_of_week,
        d.is_weekend,
        COUNT(*) as usage_count,
        AVG(COUNT(*)) OVER () as avg_usage,
        STDDEV(COUNT(*)) OVER () as stddev_usage
    FROM fact_library_usage f
    JOIN dim_date d ON f.date_key = d.date_key
    WHERE d.year = 2024
    GROUP BY d.full_date, d.day_of_week, d.is_weekend
)
SELECT 
    full_date,
    day_of_week,
    usage_count,
    ROUND(avg_usage, 1) as average_usage,
    ROUND(stddev_usage, 1) as std_deviation,
    ROUND((usage_count - avg_usage) / NULLIF(stddev_usage, 0), 2) as z_score,
    CASE 
        WHEN usage_count > (avg_usage + 2 * stddev_usage) THEN 'Unusually High'
        WHEN usage_count < (avg_usage - 2 * stddev_usage) THEN 'Unusually Low'
        WHEN usage_count > (avg_usage + 1 * stddev_usage) THEN 'Above Normal'
        WHEN usage_count < (avg_usage - 1 * stddev_usage) THEN 'Below Normal'
        ELSE 'Normal'
    END as status
FROM daily_stats
WHERE usage_count > (avg_usage + 2 * stddev_usage) 
   OR usage_count < (avg_usage - 2 * stddev_usage)
ORDER BY ABS(usage_count - avg_usage) DESC
LIMIT 20;

-- ============================================================================
-- ADDITIONAL USEFUL QUERIES
-- ============================================================================

-- Query 14: Student Engagement Score
-- Calculate overall engagement score for each student
-- ============================================================================
WITH student_metrics AS (
    SELECT 
        s.student_key,
        s.student_id,
        COALESCE(s.department, 'Unknown') as department,
        COUNT(*) as total_activities,
        COUNT(DISTINCT d.full_date) as days_active,
        SUM(COALESCE(f.duration_hours, 0)) as total_hours_used,
        COUNT(DISTINCT r.resource_type) as resource_variety
    FROM fact_library_usage f
    JOIN dim_student s ON f.student_key = s.student_key
    JOIN dim_date d ON f.date_key = d.date_key
    LEFT JOIN dim_resource r ON f.resource_key = r.resource_key
    GROUP BY s.student_key, s.student_id, s.department
)
SELECT 
    student_id,
    department,
    total_activities,
    days_active,
    ROUND(total_hours_used, 1) as total_hours,
    resource_variety,
    -- Engagement Score (normalized to 0-100)
    ROUND(
        (total_activities * 0.3 + 
         days_active * 0.3 + 
         LEAST(total_hours_used, 100) * 0.2 + 
         resource_variety * 10 * 0.2) 
    , 1) as engagement_score,
    CASE 
        WHEN total_activities >= 50 THEN 'Highly Engaged'
        WHEN total_activities >= 20 THEN 'Engaged'
        WHEN total_activities >= 10 THEN 'Moderately Engaged'
        ELSE 'Low Engagement'
    END as engagement_level
FROM student_metrics
ORDER BY engagement_score DESC
LIMIT 50;

-- Query 15: Resource Utilization Rate
-- Calculate utilization rates for study rooms
-- ============================================================================
WITH room_capacity AS (
    SELECT 
        l.location_key,
        COALESCE(l.room_number, 'GENERAL') as room_number,
        COALESCE(l.capacity, 0) as capacity,
        COUNT(DISTINCT d.full_date) as operating_days,
        -- Assume 12 hours per day operation (8 AM to 8 PM)
        COUNT(DISTINCT d.full_date) * 12 as available_hours
    FROM dim_location l
    CROSS JOIN dim_date d
    WHERE d.year = 2024 
      AND (l.location_type = 'Study Room' OR l.location_type IS NULL)
    GROUP BY l.location_key, l.room_number, l.capacity
),
room_usage AS (
    SELECT 
        f.location_key,
        SUM(COALESCE(f.duration_hours, 0)) as total_hours_used,
        COUNT(*) as total_bookings
    FROM fact_library_usage f
    JOIN dim_date d ON f.date_key = d.date_key
    WHERE f.source_system = 'booking'
      AND d.year = 2024
    GROUP BY f.location_key
)
SELECT 
    rc.room_number,
    rc.capacity,
    rc.operating_days,
    rc.available_hours,
    COALESCE(ru.total_hours_used, 0) as hours_used,
    COALESCE(ru.total_bookings, 0) as bookings,
    ROUND(COALESCE(ru.total_hours_used, 0) * 100.0 / NULLIF(rc.available_hours, 0), 1) as utilization_rate,
    CASE 
        WHEN COALESCE(ru.total_hours_used, 0) * 100.0 / NULLIF(rc.available_hours, 0) >= 80 THEN 'Very High'
        WHEN COALESCE(ru.total_hours_used, 0) * 100.0 / NULLIF(rc.available_hours, 0) >= 60 THEN 'High'
        WHEN COALESCE(ru.total_hours_used, 0) * 100.0 / NULLIF(rc.available_hours, 0) >= 40 THEN 'Medium'
        WHEN COALESCE(ru.total_hours_used, 0) * 100.0 / NULLIF(rc.available_hours, 0) >= 20 THEN 'Low'
        ELSE 'Very Low'
    END as utilization_status
FROM room_capacity rc
LEFT JOIN room_usage ru ON rc.location_key = ru.location_key
ORDER BY utilization_rate DESC;

-- ============================================================================
-- PERFORMANCE TESTING QUERIES
-- ============================================================================

-- Query 16: Database Performance Metrics
SELECT 
    'Total Fact Records' as metric,
    COUNT(*) as value
FROM fact_library_usage
UNION ALL
SELECT 
    'Students',
    COUNT(*) 
FROM dim_student
UNION ALL
SELECT 
    'Resources',
    COUNT(*) 
FROM dim_resource
UNION ALL
SELECT 
    'Locations',
    COUNT(*) 
FROM dim_location
UNION ALL
SELECT 
    'Date Range Days',
    COALESCE(DATEDIFF(MAX(full_date), MIN(full_date)), 0)
FROM dim_date;

-- ============================================================================
-- END OF BUSINESS QUERIES
-- ============================================================================