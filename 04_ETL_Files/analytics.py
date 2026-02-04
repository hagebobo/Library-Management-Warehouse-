import mysql.connector
import pandas as pd
from tabulate import tabulate

# ============================================================
# CONFIGURATION
# ============================================================

DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "",
    "database": "library_dw",
}

# ============================================================
# HELPER FUNCTION
# ============================================================

def run_query(cursor, query, title):
    print("\n" + "=" * 100)
    print(title)
    print("=" * 100)

    cursor.execute(query)

    if cursor.description is None:
        print("✔ Executed.")
        return None

    columns = [c[0] for c in cursor.description]
    rows = cursor.fetchall()

    df = pd.DataFrame(rows, columns=columns)

    if df.empty:
        print("⚠ No results.")
    else:
        print(tabulate(df, headers="keys", tablefmt="psql", showindex=False))

    return df


# ============================================================
# MAIN DASHBOARD
# ============================================================

def main():

    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor()

    print("\n📊 LIBRARY DATA WAREHOUSE – BUSINESS ANALYTICS DASHBOARD\n")

    # ========================================================
    # QUERY 1 – MONTHLY USAGE
    # ========================================================

    run_query(cursor, """
    SELECT d.year,d.month,d.month_name,
           COUNT(CASE WHEN f.source_system='lending' THEN 1 END) AS book_checkouts,
           COUNT(CASE WHEN f.source_system='digital' THEN 1 END) AS digital_downloads,
           COUNT(CASE WHEN f.source_system='booking' THEN 1 END) AS room_bookings,
           COUNT(*) AS total_usage,
           ROUND(COUNT(*)*100.0/SUM(COUNT(*)) OVER(),2) pct
    FROM fact_library_usage f
    JOIN dim_date d ON f.date_key=d.date_key
    WHERE d.year=2024
    GROUP BY d.year,d.month,d.month_name
    ORDER BY d.month;
    """, "QUERY 1 – MONTHLY USAGE")

    # ========================================================
    # QUERY 2 – DEPARTMENT RANKINGS
    # ========================================================

    run_query(cursor, """
    SELECT COALESCE(s.department,'Unknown') department,
           COUNT(*) total_transactions,
           COUNT(DISTINCT f.student_key) unique_students,
           COUNT(CASE WHEN f.source_system='lending' THEN 1 END) books,
           COUNT(CASE WHEN f.source_system='digital' THEN 1 END) digital,
           COUNT(CASE WHEN f.source_system='booking' THEN 1 END) rooms,
           ROUND(AVG(f.duration_hours),2) avg_duration,
           RANK() OVER(ORDER BY COUNT(*) DESC) usage_rank,
           ROUND(COUNT(*)*100.0/SUM(COUNT(*)) OVER(),2) pct
    FROM fact_library_usage f
    JOIN dim_student s ON f.student_key=s.student_key
    WHERE s.is_current=TRUE
    GROUP BY s.department
    ORDER BY total_transactions DESC;
    """, "QUERY 2 – DEPARTMENT RANKINGS")

    # ========================================================
    # QUERY 3 – PEAK TIMES
    # ========================================================

    run_query(cursor, """
    SELECT t.time_slot,d.day_of_week,
           COUNT(*) booking_count,
           ROUND(AVG(f.duration_hours),2) avg_duration,
           ROUND(MIN(f.duration_hours),2) min_duration,
           ROUND(MAX(f.duration_hours),2) max_duration,
           COUNT(DISTINCT f.student_key) unique_students
    FROM fact_library_usage f
    JOIN dim_time t ON f.time_key=t.time_key
    JOIN dim_date d ON f.date_key=d.date_key
    WHERE f.source_system='booking'
    GROUP BY t.time_slot,d.day_of_week
    ORDER BY booking_count DESC
    LIMIT 20;
    """, "QUERY 3 – PEAK TIMES")

    # ========================================================
    # QUERY 4 – POPULAR RESOURCES
    # ========================================================

    run_query(cursor, """
    SELECT r.resource_name,r.category,
           COUNT(*) usage_count,
           COUNT(DISTINCT f.student_key) users,
           ROUND(AVG(f.duration_hours/24),1) avg_days
    FROM fact_library_usage f
    JOIN dim_resource r ON f.resource_key=r.resource_key
    WHERE r.resource_type='Book'
    GROUP BY r.resource_name,r.category
    ORDER BY usage_count DESC
    LIMIT 10;
    """, "QUERY 4A – TOP BOOKS")

    run_query(cursor, """
    SELECT r.resource_name,r.category,
           COUNT(*) total_accesses,
           COUNT(DISTINCT f.student_key) users,
           ROUND(AVG(f.duration_hours*60),0) avg_minutes
    FROM fact_library_usage f
    JOIN dim_resource r ON f.resource_key=r.resource_key
    WHERE r.resource_type='Digital'
    GROUP BY r.resource_name,r.category
    ORDER BY total_accesses DESC
    LIMIT 10;
    """, "QUERY 4B – TOP DIGITAL")

    # ========================================================
    # QUERY 5 – EFFICIENCY
    # ========================================================

    run_query(cursor, """
    SELECT s.department,r.category,
           COUNT(*) loans,
           ROUND(AVG(f.duration_hours/24),1) avg_days,
           ROUND(MIN(f.duration_hours/24),1) min_days,
           ROUND(MAX(f.duration_hours/24),1) max_days
    FROM fact_library_usage f
    JOIN dim_student s ON f.student_key=s.student_key
    JOIN dim_resource r ON f.resource_key=r.resource_key
    WHERE f.source_system='lending'
      AND f.duration_hours IS NOT NULL
    GROUP BY s.department,r.category
    HAVING COUNT(*)>=5;
    """, "QUERY 5 – EFFICIENCY")

    # ========================================================
    # QUERY 6 – DRILL DOWN (TEMP TABLE)
    # ========================================================

    run_query(cursor, """
    CREATE TEMPORARY TABLE temp_drilldown AS
    SELECT d.year,
           d.quarter,
           d.month,
           d.month_name,
           d.full_date,
           COUNT(*) total_usage
    FROM fact_library_usage f
    JOIN dim_date d ON f.date_key=d.date_key
    WHERE d.year=2024
    GROUP BY d.year,d.quarter,d.month,d.month_name,d.full_date;
    """, "QUERY 6A – CREATE DRILLDOWN TEMP")

    run_query(cursor,
              "SELECT * FROM temp_drilldown ORDER BY year,quarter,month,full_date;",
              "QUERY 6B – FULL DRILLDOWN TABLE")

    run_query(cursor, """
    SELECT year,quarter,SUM(total_usage) total_usage
    FROM temp_drilldown
    GROUP BY year,quarter;
    """, "QUERY 6C – DRILLDOWN QUARTER SUMMARY")

    run_query(cursor,
              "DROP TEMPORARY TABLE temp_drilldown;",
              "QUERY 6D – DROP DRILLDOWN TEMP")

    # ========================================================
    # QUERY 7 – ROLL UP (TEMP TABLE)
    # ========================================================

    run_query(cursor, """
    CREATE TEMPORARY TABLE temp_rollup_daily AS
    SELECT d.full_date,
           d.year,
           d.month,
           d.week_of_year,
           COUNT(*) booking_count,
           COUNT(DISTINCT f.student_key) students,
           ROUND(AVG(f.duration_hours),2) avg_duration
    FROM fact_library_usage f
    JOIN dim_date d ON f.date_key=d.date_key
    WHERE f.source_system='booking'
    GROUP BY d.full_date,d.year,d.month,d.week_of_year;
    """, "QUERY 7A – CREATE ROLLUP TEMP")

    run_query(cursor,
              "SELECT * FROM temp_rollup_daily;",
              "QUERY 7B – DAILY LEVEL")

    run_query(cursor, """
    SELECT year,week_of_year,
           SUM(booking_count) weekly_bookings
    FROM temp_rollup_daily
    GROUP BY year,week_of_year;
    """, "QUERY 7C – WEEKLY ROLLUP")

    run_query(cursor, """
    SELECT year,month,
           SUM(booking_count) monthly_bookings
    FROM temp_rollup_daily
    GROUP BY year,month;
    """, "QUERY 7D – MONTHLY ROLLUP")

    run_query(cursor, """
    SELECT year,
           SUM(booking_count) yearly_bookings
    FROM temp_rollup_daily
    GROUP BY year;
    """, "QUERY 7E – YEARLY ROLLUP")

    run_query(cursor,
              "DROP TEMPORARY TABLE temp_rollup_daily;",
              "QUERY 7F – DROP ROLLUP TEMP")

    # ========================================================
    # QUERY 8 – SLICE
    # ========================================================

    run_query(cursor, """
    SELECT s.department,r.resource_type,
           COUNT(*) usage_count,
           COUNT(DISTINCT f.student_key) unique_students,
           ROUND(AVG(f.duration_hours),2) avg_duration
    FROM fact_library_usage f
    JOIN dim_date d ON f.date_key=d.date_key
    JOIN dim_student s ON f.student_key=s.student_key
    JOIN dim_resource r ON f.resource_key=r.resource_key
    WHERE d.year=2024 AND d.quarter=1
    GROUP BY s.department,r.resource_type;
    """, "QUERY 8 – SLICE")

    # ========================================================
    # QUERY 9 – DICE
    # ========================================================

    run_query(cursor, """
    SELECT d.full_date,r.resource_name,
           COUNT(*) total_accesses
    FROM fact_library_usage f
    JOIN dim_student s ON f.student_key=s.student_key
    JOIN dim_resource r ON f.resource_key=r.resource_key
    JOIN dim_date d ON f.date_key=d.date_key
    WHERE s.department='Engineering'
      AND r.resource_type='Digital'
      AND d.year=2024
      AND d.month=3
    GROUP BY d.full_date,r.resource_name;
    """, "QUERY 9 – DICE")

    # ========================================================
    # QUERY 10 – PIVOT
    # ========================================================

    run_query(cursor, """
    SELECT s.department,
           SUM(CASE WHEN r.resource_type='Book' THEN 1 ELSE 0 END) books,
           SUM(CASE WHEN r.resource_type='Digital' THEN 1 ELSE 0 END) digital,
           SUM(CASE WHEN f.source_system='booking' THEN 1 ELSE 0 END) rooms,
           COUNT(*) total_usage
    FROM fact_library_usage f
    JOIN dim_student s ON f.student_key=s.student_key
    LEFT JOIN dim_resource r ON f.resource_key=r.resource_key
    GROUP BY s.department;
    """, "QUERY 10 – PIVOT")

    # ========================================================
    # QUERY 16 – PERFORMANCE
    # ========================================================

    run_query(cursor, """
    SELECT 'Total Fact Records',COUNT(*) FROM fact_library_usage
    UNION ALL SELECT 'Students',COUNT(*) FROM dim_student
    UNION ALL SELECT 'Resources',COUNT(*) FROM dim_resource
    UNION ALL SELECT 'Locations',COUNT(*) FROM dim_location
    UNION ALL
    SELECT 'Date Range Days',
           COALESCE(DATEDIFF(MAX(full_date),MIN(full_date)),0)
    FROM dim_date;
    """, "QUERY 16 – DATABASE SIZE")

    cursor.close()
    conn.close()

    print("\n✅ ALL BUSINESS ANALYTICS QUERIES EXECUTED SUCCESSFULLY.\n")


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":
    main()
