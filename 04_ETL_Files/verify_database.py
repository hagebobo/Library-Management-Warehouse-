#!/usr/bin/env python3
"""
Library Data Warehouse - Database Verification Script
Checks data in all tables after ETL execution
"""

import mysql.connector
from mysql.connector import Error

# Database configuration
DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': '',
    'database': 'library_dw'
}

def run_verification():
    """Run comprehensive database verification"""
    
    print("\n" + "="*70)
    print("LIBRARY DATA WAREHOUSE - DATABASE VERIFICATION")
    print("="*70 + "\n")
    
    try:
        connection = mysql.connector.connect(**DB_CONFIG)
        cursor = connection.cursor()
        
        # ===== STAGING TABLES =====
        print("[STAGING TABLES]")
        print("-" * 70)
        
        tables = [
            'stg_book_transactions',
            'stg_digital_usage',
            'stg_room_bookings'
        ]
        
        for table in tables:
            cursor.execute(f"SELECT COUNT(*) FROM {table}")
            count = cursor.fetchone()[0]
            
            cursor.execute(f"SELECT COUNT(*) FROM {table} WHERE is_processed = TRUE")
            processed = cursor.fetchone()[0]
            
            print(f"{table:30} Total: {count:5} | Processed: {processed:5}")
        
        # ===== DIMENSION TABLES =====
        print("\n[DIMENSION TABLES]")
        print("-" * 70)
        
        # dim_date
        cursor.execute("SELECT COUNT(*) FROM dim_date")
        count = cursor.fetchone()[0]
        cursor.execute("SELECT MIN(full_date), MAX(full_date) FROM dim_date")
        date_range = cursor.fetchone()
        print(f"dim_date:                      Records: {count:5}")
        print(f"                                Date Range: {date_range[0]} to {date_range[1]}")
        
        # dim_student
        cursor.execute("SELECT COUNT(*) FROM dim_student")
        count = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(DISTINCT department) FROM dim_student")
        dept_count = cursor.fetchone()[0]
        print(f"\ndim_student:                   Records: {count:5}")
        print(f"                                Unique Departments: {dept_count:5}")
        
        # dim_resource
        cursor.execute("SELECT COUNT(*) FROM dim_resource")
        count = cursor.fetchone()[0]
        cursor.execute("SELECT resource_type, COUNT(*) FROM dim_resource GROUP BY resource_type")
        resource_breakdown = cursor.fetchall()
        print(f"\ndim_resource:                  Total Records: {count:5}")
        for res_type, res_count in resource_breakdown:
            print(f"                                - {res_type}: {res_count}")
        
        # dim_location
        cursor.execute("SELECT COUNT(*) FROM dim_location")
        count = cursor.fetchone()[0]
        cursor.execute("SELECT room_number, location_type FROM dim_location ORDER BY room_number")
        locations = cursor.fetchall()
        print(f"\ndim_location:                  Records: {count:5}")
        for room, loc_type in locations[:5]:  # Show first 5
            print(f"                                - {room}: {loc_type}")
        if len(locations) > 5:
            print(f"                                ... and {len(locations) - 5} more")
        
        # dim_time
        cursor.execute("SELECT COUNT(*) FROM dim_time")
        count = cursor.fetchone()[0]
        print(f"\ndim_time:                      Records: {count:5} (24 hours)")
        
        # ===== FACT TABLE =====
        print("\n[FACT TABLE]")
        print("-" * 70)
        
        cursor.execute("SELECT COUNT(*) FROM fact_library_usage")
        total_count = cursor.fetchone()[0]
        print(f"fact_library_usage:            Total Records: {total_count:5}")
        
        # By source system
        cursor.execute("""
            SELECT source_system, COUNT(*) 
            FROM fact_library_usage 
            GROUP BY source_system
        """)
        source_breakdown = cursor.fetchall()
        print("\nRecords by Source System:")
        for source, count in source_breakdown:
            print(f"  - {source:20} {count:5} records")
        
        # Date range in fact table
        cursor.execute("""
            SELECT MIN(d.full_date), MAX(d.full_date)
            FROM fact_library_usage f
            JOIN dim_date d ON f.date_key = d.date_key
        """)
        fact_date_range = cursor.fetchone()
        print(f"\nDate Range in Facts: {fact_date_range[0]} to {fact_date_range[1]}")
        
        # ===== SAMPLE DATA =====
        print("\n[SAMPLE FACT RECORDS WITH DIMENSIONS]")
        print("-" * 70)
        
        cursor.execute("""
            SELECT 
                d.full_date as date,
                s.student_id,
                s.department,
                r.resource_type,
                r.resource_name,
                l.room_number,
                f.duration_hours,
                f.source_system
            FROM fact_library_usage f
            JOIN dim_date d ON f.date_key = d.date_key
            JOIN dim_student s ON f.student_key = s.student_key
            JOIN dim_resource r ON f.resource_key = r.resource_key
            JOIN dim_location l ON f.location_key = l.location_key
            ORDER BY d.full_date
            LIMIT 5
        """)
        
        sample_records = cursor.fetchall()
        
        if sample_records:
            print(f"{'Date':<12} {'Student':<15} {'Dept':<18} {'Resource':<15} {'Room':<8} {'Hours':<8} {'Source'}")
            print("-" * 120)
            for record in sample_records:
                date, student, dept, res_type, res_name, room, hours, source = record
                hours_str = f"{hours:.1f}" if hours else "N/A"
                res_name_short = (res_name[:20] + '...') if len(str(res_name)) > 23 else res_name
                print(f"{date} {student:<15} {dept:<18} {res_type:<15} {room:<8} {hours_str:<8} {source}")
        else:
            print("No records found in fact table!")
        
        # ===== DATA QUALITY METRICS =====
        print("\n[DATA QUALITY METRICS]")
        print("-" * 70)
        
        # Check for NULL values in fact table
        cursor.execute("""
            SELECT 
                COUNT(*) as total,
                SUM(CASE WHEN date_key IS NULL THEN 1 ELSE 0 END) as null_dates,
                SUM(CASE WHEN student_key IS NULL THEN 1 ELSE 0 END) as null_students,
                SUM(CASE WHEN resource_key IS NULL THEN 1 ELSE 0 END) as null_resources,
                SUM(CASE WHEN location_key IS NULL THEN 1 ELSE 0 END) as null_locations
            FROM fact_library_usage
        """)
        quality = cursor.fetchone()
        
        print(f"Total Fact Records: {quality[0]}")
        print(f"NULL Date Keys: {quality[1]}")
        print(f"NULL Student Keys: {quality[2]}")
        print(f"NULL Resource Keys: {quality[3]}")
        print(f"NULL Location Keys: {quality[4]}")
        
        # Check for orphaned records
        cursor.execute("""
            SELECT COUNT(*) 
            FROM fact_library_usage f
            LEFT JOIN dim_date d ON f.date_key = d.date_key
            WHERE d.date_key IS NULL
        """)
        orphaned_dates = cursor.fetchone()[0]
        print(f"\nOrphaned Records (no matching date): {orphaned_dates}")
        
        # ===== REFERENCE TABLES =====
        print("\n[REFERENCE TABLES]")
        print("-" * 70)
        
        cursor.execute("SELECT COUNT(*) FROM ref_department_mapping WHERE is_active = TRUE")
        dept_mappings = cursor.fetchone()[0]
        print(f"Active Department Mappings: {dept_mappings}")
        
        cursor.execute("SELECT COUNT(*) FROM ref_resource_mapping")
        res_mappings = cursor.fetchone()[0]
        print(f"Resource Type Mappings: {res_mappings}")
        
        cursor.execute("SELECT COUNT(*) FROM ref_timeslot_mapping")
        time_mappings = cursor.fetchone()[0]
        print(f"Time Slot Mappings: {time_mappings}")
        
        # ===== SUMMARY =====
        print("\n" + "="*70)
        print("✓ VERIFICATION COMPLETED")
        print("="*70 + "\n")
        
        cursor.close()
        connection.close()
        
    except Error as e:
        print(f"\n✗ Verification failed: {e}\n")
        raise

if __name__ == "__main__":
    run_verification()