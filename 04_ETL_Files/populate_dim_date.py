#!/usr/bin/env python3
"""
Populate dim_date table with dates
"""

import mysql.connector
from datetime import datetime, timedelta

# Database configuration
DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': '',
    'database': 'library_dw'
}

def populate_dim_date():
    """Populate dim_date table with dates from 2024-01-01 to 2025-12-31"""
    
    print("Populating dim_date table...")
    
    connection = mysql.connector.connect(**DB_CONFIG)
    cursor = connection.cursor()
    
    # Start and end dates
    start_date = datetime(2024, 1, 1)
    end_date = datetime(2025, 12, 31)
    
    # Generate dates
    current_date = start_date
    records = []
    
    while current_date <= end_date:
        day_of_week = current_date.strftime('%A')
        day_of_week_num = current_date.weekday() + 1
        day_of_month = current_date.day
        day_of_year = current_date.timetuple().tm_yday
        week_of_year = current_date.isocalendar()[1]
        month = current_date.month
        month_name = current_date.strftime('%B')
        quarter = (month - 1) // 3 + 1
        quarter_name = f'Q{quarter}'
        year = current_date.year
        is_weekend = 1 if day_of_week_num > 5 else 0
        
        # Determine academic term (simple example)
        if month in [9, 10, 11, 12]:
            academic_term = 'Fall'
        elif month in [1, 2, 3, 4]:
            academic_term = 'Spring'
        else:
            academic_term = 'Summer'
        
        fiscal_year = year if month <= 6 else year + 1
        fiscal_quarter = ((month - 7) % 12) // 3 + 1
        
        record = (
            current_date.strftime('%Y-%m-%d'),
            day_of_week,
            day_of_week_num,
            day_of_month,
            day_of_year,
            week_of_year,
            month,
            month_name,
            quarter,
            quarter_name,
            year,
            is_weekend,
            academic_term,
            fiscal_year,
            fiscal_quarter
        )
        
        records.append(record)
        current_date += timedelta(days=1)
    
    # Insert all records
    query = """
        INSERT INTO dim_date (
            full_date, day_of_week, day_of_week_num, day_of_month, 
            day_of_year, week_of_year, month, month_name, quarter, 
            quarter_name, year, is_weekend, academic_term, 
            fiscal_year, fiscal_quarter
        ) VALUES (
            %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
        )
        ON DUPLICATE KEY UPDATE full_date = full_date
    """
    
    cursor.executemany(query, records)
    connection.commit()
    
    print(f"✓ Inserted {len(records)} date records")
    
    # Also ensure we have a GENERAL location for fact table
    cursor.execute("""
        INSERT INTO dim_location (building, floor, room_number, location_type, capacity)
        VALUES ('Main Library', 0, 'GENERAL', 'General', 999)
        ON DUPLICATE KEY UPDATE room_number = room_number
    """)
    connection.commit()
    
    print("✓ Created GENERAL location")
    
    # Create UNKNOWN-WALKIN student for walk-ins
    cursor.execute("""
        INSERT INTO dim_student (student_id, department, student_level, enrollment_year, effective_date)
        VALUES ('UNKNOWN-WALKIN', 'Unknown', 'Unknown', 2024, CURDATE())
        ON DUPLICATE KEY UPDATE student_id = student_id
    """)
    connection.commit()
    
    print("✓ Created UNKNOWN-WALKIN student")
    
    cursor.close()
    connection.close()
    
    print("✓ dim_date population completed!\n")

if __name__ == "__main__":
    populate_dim_date()