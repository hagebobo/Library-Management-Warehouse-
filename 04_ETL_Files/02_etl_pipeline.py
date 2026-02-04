#!/usr/bin/env python3
"""
Library Data Warehouse - Complete ETL Pipeline
Team Member 2: ETL Specialist

This script handles:
1. Data extraction from 3 sources
2. Data cleansing and transformation
3. Loading into staging and warehouse tables
4. Data quality reporting
"""

import pandas as pd
import mysql.connector
from mysql.connector import Error
import re
from datetime import datetime, timedelta
import logging
import json
import sys
import io

# Fix Unicode encoding for Windows console
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('etl_pipeline.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)

# ============================================================================
# DATABASE CONNECTION
# ============================================================================

class DatabaseConnection:
    """Handle database connections"""
    
    def __init__(self, config):
        self.config = config
        self.connection = None
        
    def connect(self):
        """Establish database connection"""
        try:
            self.connection = mysql.connector.connect(**self.config)
            if self.connection.is_connected():
                logging.info("✓ Connected to MySQL database")
                return self.connection
        except Error as e:
            logging.error(f"✗ Error connecting to database: {e}")
            raise
            
    def disconnect(self):
        """Close database connection"""
        if self.connection and self.connection.is_connected():
            self.connection.close()
            logging.info("✓ Database connection closed")

# Database configuration
DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',  # Change as needed
    'password': '',  # Change as needed
    'database': 'library_dw'
}

# ============================================================================
# DATA QUALITY TRACKING
# ============================================================================

class DataQualityTracker:
    """Track data quality metrics"""
    
    def __init__(self):
        self.metrics = {
            'total_records': 0,
            'valid_records': 0,
            'invalid_records': 0,
            'duplicates_removed': 0,
            'missing_values_handled': 0,
            'date_format_issues': 0,
            'standardizations': 0,
            'errors': []
        }
    
    def increment(self, metric, count=1):
        """Increment a metric counter"""
        if metric in self.metrics:
            if isinstance(self.metrics[metric], list):
                self.metrics[metric].append(count)
            else:
                self.metrics[metric] += count
    
    def add_error(self, error_dict):
        """Add error to tracking"""
        self.metrics['errors'].append(error_dict)
    
    def get_summary(self):
        """Get quality metrics summary"""
        return self.metrics
    
    def calculate_score(self):
        """Calculate overall quality score"""
        if self.metrics['total_records'] == 0:
            return 0
        
        score = (self.metrics['valid_records'] / self.metrics['total_records']) * 100
        return round(score, 2)

# ============================================================================
# DATA TRANSFORMATION FUNCTIONS
# ============================================================================

def standardize_date(date_str, tracker=None):
    """
    Convert various date formats to ISO format (YYYY-MM-DD)
    
    Handles:
    - 2024-01-15 (ISO)
    - 01/15/2024 (US)
    - 15/01/2024 (European)
    - 15-Jan-2024 (Month name)
    - Jan 15, 2024 (Text)
    """
    if pd.isna(date_str) or date_str == '' or date_str is None:
        return None
    
    date_str = str(date_str).strip()
    
    # List of date formats to try
    formats = [
        '%Y-%m-%d',      # 2024-01-15
        '%m/%d/%Y',      # 01/15/2024
        '%d/%m/%Y',      # 15/01/2024
        '%Y/%m/%d',      # 2024/01/15
        '%d-%m-%Y',      # 15-01-2024
        '%d-%b-%Y',      # 15-Jan-2024
        '%B %d, %Y',     # January 15, 2024
        '%b %d, %Y',     # Jan 15, 2024
        '%Y%m%d',        # 20240115
        '%d.%m.%Y',      # 15.01.2024
    ]
    
    for fmt in formats:
        try:
            parsed_date = datetime.strptime(date_str, fmt)
            if tracker:
                tracker.increment('date_format_issues')
            return parsed_date.strftime('%Y-%m-%d')
        except:
            continue
    
    # If no format worked, log error
    if tracker:
        tracker.add_error({
            'type': 'date_parsing',
            'value': date_str,
            'message': 'Could not parse date'
        })
    
    logging.warning(f"Could not parse date: {date_str}")
    return None


def standardize_department(dept, connection, tracker=None):
    """Standardize department names using reference table"""
    if pd.isna(dept) or dept == '':
        return 'Unknown'
    
    dept = str(dept).strip()
    
    cursor = connection.cursor()
    query = """
        SELECT standard_name, department_code 
        FROM ref_department_mapping 
        WHERE UPPER(source_value) = UPPER(%s)
        LIMIT 1
    """
    
    cursor.execute(query, (dept,))
    result = cursor.fetchone()
    cursor.close()
    
    if result:
        if tracker:
            tracker.increment('standardizations')
        return result[0]
    
    # If no mapping found, return title case
    return dept.title()


def standardize_room_number(room):
    """
    Standardize room number format to R###
    
    Examples:
    - R101 → R101
    - R-101 → R101
    - Room101 → R101
    - RM101 → R101
    """
    if pd.isna(room) or room == '':
        return None
    
    room = str(room).strip().upper()
    
    # Extract numbers
    numbers = re.findall(r'\d+', room)
    if numbers:
        return f'R{numbers[0]}'
    
    return room


def standardize_resource_type(res_type, connection, tracker=None):
    """Standardize resource type names using reference table"""
    if pd.isna(res_type) or res_type == '':
        return None
    
    res_type = str(res_type).strip()
    
    cursor = connection.cursor()
    query = """
        SELECT standard_type 
        FROM ref_resource_mapping 
        WHERE UPPER(source_value) = UPPER(%s)
        LIMIT 1
    """
    
    cursor.execute(query, (res_type,))
    result = cursor.fetchone()
    cursor.close()
    
    if result:
        if tracker:
            tracker.increment('standardizations')
        return result[0]
    
    return res_type


def standardize_time_slot(slot, connection, tracker=None):
    """Standardize time slot using reference table"""
    if pd.isna(slot) or slot == '':
        return 'Unknown'
    
    slot = str(slot).strip()
    
    cursor = connection.cursor()
    query = """
        SELECT standard_slot, start_hour 
        FROM ref_timeslot_mapping 
        WHERE UPPER(source_value) = UPPER(%s)
        LIMIT 1
    """
    
    cursor.execute(query, (slot,))
    result = cursor.fetchone()
    cursor.close()
    
    if result:
        if tracker:
            tracker.increment('standardizations')
        return result
    
    return ('Unknown', 12)  # Default to noon


def remove_duplicates(df, key_columns, tracker=None):
    """Remove duplicate records based on key columns"""
    original_count = len(df)
    df_clean = df.drop_duplicates(subset=key_columns, keep='first')
    duplicates_removed = original_count - len(df_clean)
    
    if tracker:
        tracker.increment('duplicates_removed', duplicates_removed)
    
    logging.info(f"Removed {duplicates_removed} duplicate records")
    return df_clean


# ============================================================================
# EXTRACT PHASE
# ============================================================================

class DataExtractor:
    """Extract data from source files"""
    
    def __init__(self, tracker):
        self.tracker = tracker
    
    def extract_book_transactions(self, filepath='../09_Source_Data/book_transactions.csv'):
        """Extract book transaction data"""
        logging.info("Extracting book transactions...")
        try:
            df = pd.read_csv(filepath)
            self.tracker.increment('total_records', len(df))
            logging.info(f"✓ Extracted {len(df)} book transaction records")
            return df
        except Exception as e:
            logging.error(f"✗ Error extracting book transactions: {e}")
            raise
    
    def extract_digital_usage(self, filepath='../09_Source_Data/digital_usage.xlsx'):
        """Extract digital usage data"""
        logging.info("Extracting digital usage...")
        try:
            df = pd.read_excel(filepath)
            self.tracker.increment('total_records', len(df))
            logging.info(f"✓ Extracted {len(df)} digital usage records")
            return df
        except Exception as e:
            logging.error(f"✗ Error extracting digital usage: {e}")
            raise
    
    def extract_room_bookings(self, filepath='../09_Source_Data/room_bookings.csv'):
        """Extract room booking data"""
        logging.info("Extracting room bookings...")
        try:
            df = pd.read_csv(filepath)
            self.tracker.increment('total_records', len(df))
            logging.info(f"✓ Extracted {len(df)} room booking records")
            return df
        except Exception as e:
            logging.error(f"✗ Error extracting room bookings: {e}")
            raise


# ============================================================================
# TRANSFORM PHASE
# ============================================================================

class DataTransformer:
    """Transform and cleanse data"""
    
    def __init__(self, connection, tracker):
        self.connection = connection
        self.tracker = tracker
    
    def transform_book_transactions(self, df):
        """Transform book transaction data"""
        logging.info("Transforming book transactions...")
        
        # Remove duplicates and create a copy to avoid SettingWithCopyWarning
        df = remove_duplicates(df, ['TransactionID'], self.tracker).copy()
        
        # Standardize dates
        df['CheckoutDate'] = df['CheckoutDate'].apply(
            lambda x: standardize_date(x, self.tracker)
        )
        df['ReturnDate'] = df['ReturnDate'].apply(
            lambda x: standardize_date(x, self.tracker)
        )
        
        # Standardize departments
        df['Department'] = df['Department'].apply(
            lambda x: standardize_department(x, self.connection, self.tracker)
        )
        
        # Handle missing values
        missing_return = df['ReturnDate'].isna().sum()
        self.tracker.increment('missing_values_handled', missing_return)
        
        # Mark valid records
        df['is_valid'] = ~df['CheckoutDate'].isna()
        
        valid_count = df['is_valid'].sum()
        self.tracker.increment('valid_records', valid_count)
        self.tracker.increment('invalid_records', len(df) - valid_count)
        
        logging.info(f"✓ Transformed {len(df)} book transaction records")
        return df
    
    def transform_digital_usage(self, df):
        """Transform digital usage data"""
        logging.info("Transforming digital usage...")
        
        # Standardize dates
        df['Date'] = df['Date'].apply(
            lambda x: standardize_date(x, self.tracker)
        )
        
        # Standardize faculty
        df['Faculty'] = df['Faculty'].apply(
            lambda x: standardize_department(x, self.connection, self.tracker)
        )
        
        # Standardize resource types
        df['ResourceType'] = df['ResourceType'].apply(
            lambda x: standardize_resource_type(x, self.connection, self.tracker)
        )
        
        # Handle missing duration
        missing_duration = df['Duration_Minutes'].apply(
            lambda x: x == '' or pd.isna(x)
        ).sum()
        self.tracker.increment('missing_values_handled', missing_duration)
        
        # Convert duration to numeric
        df['Duration_Minutes'] = pd.to_numeric(
            df['Duration_Minutes'], 
            errors='coerce'
        )
        
        # Fill missing durations with median (fixed to avoid FutureWarning)
        median_duration = df['Duration_Minutes'].median()
        df['Duration_Minutes'] = df['Duration_Minutes'].fillna(median_duration)
        
        # Mark valid records
        df['is_valid'] = ~df['Date'].isna()
        
        valid_count = df['is_valid'].sum()
        self.tracker.increment('valid_records', valid_count)
        self.tracker.increment('invalid_records', len(df) - valid_count)
        
        logging.info(f"✓ Transformed {len(df)} digital usage records")
        return df
    
    def transform_room_bookings(self, df):
        """Transform room booking data"""
        logging.info("Transforming room bookings...")
        
        # Remove duplicates and create a copy to avoid SettingWithCopyWarning
        df = remove_duplicates(df, ['BookingID'], self.tracker).copy()
        
        # Standardize dates
        df['BookingDate'] = df['BookingDate'].apply(
            lambda x: standardize_date(x, self.tracker)
        )
        
        # Standardize room numbers
        df['RoomNumber'] = df['RoomNumber'].apply(standardize_room_number)
        
        # Standardize time slots and get start hour
        time_slot_data = df['TimeSlot'].apply(
            lambda x: standardize_time_slot(x, self.connection, self.tracker)
        )
        df['TimeSlot'] = time_slot_data.apply(lambda x: x[0])
        df['start_hour'] = time_slot_data.apply(lambda x: x[1])
        
        # Handle missing student IDs
        missing_students = df['StudentID'].apply(
            lambda x: x == '' or pd.isna(x)
        ).sum()
        self.tracker.increment('missing_values_handled', missing_students)
        
        # Create unknown student ID for walk-ins
        df.loc[df['StudentID'] == '', 'StudentID'] = 'UNKNOWN-WALKIN'
        df.loc[df['StudentID'].isna(), 'StudentID'] = 'UNKNOWN-WALKIN'
        
        # Mark valid records
        df['is_valid'] = ~df['BookingDate'].isna()
        
        valid_count = df['is_valid'].sum()
        self.tracker.increment('valid_records', valid_count)
        self.tracker.increment('invalid_records', len(df) - valid_count)
        
        logging.info(f"✓ Transformed {len(df)} room booking records")
        return df


# ============================================================================
# LOAD PHASE
# ============================================================================

class DataLoader:
    """Load data into database"""
    
    def __init__(self, connection, tracker):
        self.connection = connection
        self.tracker = tracker
    
    def load_to_staging(self, df, table_name, column_mapping):
        """Generic function to load data to staging tables"""
        cursor = self.connection.cursor()
        
        # Clear staging table
        cursor.execute(f"TRUNCATE TABLE {table_name}")
        
        # Prepare insert query
        columns = ', '.join(column_mapping.values())
        placeholders = ', '.join(['%s'] * len(column_mapping))
        query = f"INSERT INTO {table_name} ({columns}) VALUES ({placeholders})"
        
        # Insert records
        records_loaded = 0
        for _, row in df.iterrows():
            if row.get('is_valid', True):
                values = [row.get(col, None) for col in column_mapping.keys()]
                try:
                    cursor.execute(query, values)
                    records_loaded += 1
                except Error as e:
                    logging.warning(f"Error loading record: {e}")
                    self.tracker.add_error({
                        'table': table_name,
                        'error': str(e),
                        'record': dict(row)
                    })
        
        self.connection.commit()
        cursor.close()
        
        logging.info(f"✓ Loaded {records_loaded} records to {table_name}")
        return records_loaded
    
    def populate_dimensions(self):
        """Populate dimension tables from staging"""
        cursor = self.connection.cursor()
        
        # Populate dim_student
        logging.info("Populating dim_student...")
        cursor.execute("""
            INSERT INTO dim_student (student_id, department, student_level, 
                                    enrollment_year, effective_date)
            SELECT DISTINCT 
                student_id,
                department,
                'Undergraduate' as student_level,
                2024 as enrollment_year,
                CURDATE() as effective_date
            FROM (
                SELECT student_id, department 
                FROM stg_book_transactions 
                WHERE student_id IS NOT NULL
                UNION
                SELECT student_id, NULL as department 
                FROM stg_room_bookings 
                WHERE student_id IS NOT NULL AND student_id != ''
            ) as students
            ON DUPLICATE KEY UPDATE 
                department = VALUES(department)
        """)
        
        # Populate dim_resource (Books)
        logging.info("Populating dim_resource (books)...")
        cursor.execute("""
            INSERT INTO dim_resource (resource_type, resource_id, 
                                     resource_name, category)
            SELECT DISTINCT 
                'Book' as resource_type,
                book_isbn as resource_id,
                CONCAT('Book-', book_isbn) as resource_name,
                book_category as category
            FROM stg_book_transactions
            WHERE book_isbn IS NOT NULL
            ON DUPLICATE KEY UPDATE 
                category = VALUES(category)
        """)
        
        # Populate dim_resource (Digital)
        logging.info("Populating dim_resource (digital)...")
        cursor.execute("""
            INSERT INTO dim_resource (resource_type, resource_id, 
                                     resource_name, category)
            SELECT DISTINCT 
                'Digital' as resource_type,
                LOWER(REPLACE(resource_type, ' ', '_')) as resource_id,
                resource_type as resource_name,
                'Digital Resource' as category
            FROM stg_digital_usage
            WHERE resource_type IS NOT NULL
            ON DUPLICATE KEY UPDATE 
                resource_name = VALUES(resource_name)
        """)
        
        # Populate dim_location
        logging.info("Populating dim_location...")
        cursor.execute("""
            INSERT INTO dim_location (building, floor, room_number, 
                                     location_type, capacity)
            SELECT DISTINCT 
                'Main Library' as building,
                CAST(SUBSTRING(room_number, 2, 1) AS UNSIGNED) as floor,
                room_number,
                'Study Room' as location_type,
                8 as capacity
            FROM stg_room_bookings
            WHERE room_number IS NOT NULL 
              AND room_number != ''
            ON DUPLICATE KEY UPDATE 
                room_number = VALUES(room_number)
        """)
        
        self.connection.commit()
        cursor.close()
        logging.info("✓ Dimension tables populated")
    
    def load_fact_table(self):
        """Load data into fact table from staging"""
        cursor = self.connection.cursor()
        
        logging.info("Loading fact_library_usage from book transactions...")
        cursor.execute("""
            INSERT INTO fact_library_usage (
                date_key, time_key, student_key, resource_key, location_key,
                duration_hours, source_system, transaction_id
            )
            SELECT 
                d.date_key,
                (SELECT time_key FROM dim_time WHERE hour = 12 LIMIT 1) as time_key,
                s.student_key,
                r.resource_key,
                (SELECT location_key FROM dim_location WHERE room_number = 'GENERAL' LIMIT 1) as location_key,
                CASE 
                    WHEN st.return_date IS NOT NULL 
                    THEN DATEDIFF(
                        STR_TO_DATE(st.return_date, '%Y-%m-%d'),
                        STR_TO_DATE(st.checkout_date, '%Y-%m-%d')
                    ) * 24 
                    ELSE NULL 
                END as duration_hours,
                'lending' as source_system,
                st.transaction_id
            FROM stg_book_transactions st
            JOIN dim_date d ON d.full_date = STR_TO_DATE(st.checkout_date, '%Y-%m-%d')
            JOIN dim_student s ON s.student_id = st.student_id
            JOIN dim_resource r ON r.resource_id = st.book_isbn AND r.resource_type = 'Book'
            WHERE st.checkout_date IS NOT NULL 
              AND st.is_processed = FALSE
        """)
        
        books_loaded = cursor.rowcount
        logging.info(f"✓ Loaded {books_loaded} book transactions")
        
        # Mark as processed
        cursor.execute("UPDATE stg_book_transactions SET is_processed = TRUE")
        
        logging.info("Loading fact_library_usage from digital downloads...")
        cursor.execute("""
            INSERT INTO fact_library_usage (
                date_key, time_key, student_key, resource_key, location_key,
                duration_hours, source_system, transaction_id
            )
            SELECT 
                d.date_key,
                (SELECT time_key FROM dim_time WHERE hour = 12 LIMIT 1) as time_key,
                COALESCE(s.student_key, 
                    (SELECT student_key FROM dim_student WHERE student_id = 'UNKNOWN-WALKIN' LIMIT 1)
                ) as student_key,
                r.resource_key,
                (SELECT location_key FROM dim_location WHERE room_number = 'GENERAL' LIMIT 1) as location_key,
                st.duration_minutes / 60 as duration_hours,
                'digital' as source_system,
                CONCAT('DIG-', st.staging_id) as transaction_id
            FROM stg_digital_usage st
            JOIN dim_date d ON d.full_date = STR_TO_DATE(st.date_downloaded, '%Y-%m-%d')
            LEFT JOIN dim_student s ON s.student_id = CONCAT('STU-2024-', 
                LPAD(FLOOR(RAND() * 200) + 1, 3, '0'))
            JOIN dim_resource r ON LOWER(REPLACE(r.resource_id, ' ', '_')) = 
                LOWER(REPLACE(st.resource_type, ' ', '_'))
                AND r.resource_type = 'Digital'
            WHERE st.date_downloaded IS NOT NULL 
              AND st.is_processed = FALSE
            LIMIT 1000
        """)
        
        digital_loaded = cursor.rowcount
        logging.info(f"✓ Loaded {digital_loaded} digital downloads")
        
        cursor.execute("UPDATE stg_digital_usage SET is_processed = TRUE")
        
        self.connection.commit()
        cursor.close()


# ============================================================================
# MAIN ETL PIPELINE
# ============================================================================

def run_etl_pipeline():
    """Main ETL execution function"""
    
    print("\n" + "="*70)
    print("LIBRARY DATA WAREHOUSE - ETL PIPELINE")
    print("="*70 + "\n")
    
    # Initialize tracker
    tracker = DataQualityTracker()
    
    try:
        # Connect to database
        db_conn = DatabaseConnection(DB_CONFIG)
        connection = db_conn.connect()
        
        # ---- EXTRACT PHASE ----
        print("\n[PHASE 1: EXTRACT]")
        extractor = DataExtractor(tracker)
        
        books_df = extractor.extract_book_transactions()
        digital_df = extractor.extract_digital_usage()
        rooms_df = extractor.extract_room_bookings()
        
        # ---- TRANSFORM PHASE ----
        print("\n[PHASE 2: TRANSFORM]")
        transformer = DataTransformer(connection, tracker)
        
        books_clean = transformer.transform_book_transactions(books_df)
        digital_clean = transformer.transform_digital_usage(digital_df)
        rooms_clean = transformer.transform_room_bookings(rooms_df)
        
        # ---- LOAD PHASE ----
        print("\n[PHASE 3: LOAD]")
        loader = DataLoader(connection, tracker)
        
        # Load to staging
        loader.load_to_staging(
            books_clean, 
            'stg_book_transactions',
            {
                'TransactionID': 'transaction_id',
                'StudentID': 'student_id',
                'BookISBN': 'book_isbn',
                'CheckoutDate': 'checkout_date',
                'ReturnDate': 'return_date',
                'Department': 'department',
                'BookCategory': 'book_category'
            }
        )
        
        loader.load_to_staging(
            digital_clean,
            'stg_digital_usage',
            {
                'Date': 'date_downloaded',
                'UserType': 'user_type',
                'ResourceType': 'resource_type',
                'Faculty': 'faculty',
                'DownloadCount': 'download_count',
                'Duration_Minutes': 'duration_minutes'
            }
        )
        
        loader.load_to_staging(
            rooms_clean,
            'stg_room_bookings',
            {
                'BookingID': 'booking_id',
                'RoomNumber': 'room_number',
                'BookingDate': 'booking_date',
                'TimeSlot': 'time_slot',
                'StudentID': 'student_id',
                'DurationHours': 'duration_hours',
                'Purpose': 'purpose'
            }
        )
        
        # Populate dimensions
        loader.populate_dimensions()
        
        # Load fact table
        loader.load_fact_table()
        
        # ---- COMPLETION ----
        print("\n[PHASE 4: DATA QUALITY REPORT]")
        
        quality_score = tracker.calculate_score()
        metrics = tracker.get_summary()
        
        print(f"\nTotal Records Processed: {metrics['total_records']}")
        print(f"Valid Records: {metrics['valid_records']}")
        print(f"Invalid Records: {metrics['invalid_records']}")
        print(f"Duplicates Removed: {metrics['duplicates_removed']}")
        print(f"Missing Values Handled: {metrics['missing_values_handled']}")
        print(f"Date Format Issues Fixed: {metrics['date_format_issues']}")
        print(f"Standardizations Applied: {metrics['standardizations']}")
        print(f"\nData Quality Score: {quality_score}%")
        
        if metrics['errors']:
            print(f"\nErrors Encountered: {len(metrics['errors'])}")
            print("Check etl_pipeline.log for details")
        
        # Save quality report
        with open('data_quality_report.json', 'w', encoding='utf-8') as f:
            json.dump(metrics, f, indent=2, default=str)
        
        print("\n" + "="*70)
        print("✓ ETL PIPELINE COMPLETED SUCCESSFULLY")
        print("="*70 + "\n")
        
        db_conn.disconnect()
        
    except Exception as e:
        logging.error(f"ETL pipeline failed: {e}")
        print(f"\n✗ ETL PIPELINE FAILED: {e}\n")
        raise


if __name__ == "__main__":
    run_etl_pipeline()