#!/usr/bin/env python3
"""
Intelligent Department Assignment
Assigns departments to students based on their book borrowing patterns
"""

import mysql.connector
from collections import Counter

# Database configuration
DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': '',  # Change as needed
    'database': 'library_dw'
}

def assign_departments_intelligently():
    """Assign departments based on book categories borrowed"""
    
    print("\n" + "="*70)
    print("INTELLIGENT DEPARTMENT ASSIGNMENT")
    print("="*70 + "\n")
    
    connection = mysql.connector.connect(**DB_CONFIG)
    cursor = connection.cursor()
    
    # Get students who borrowed books and their book categories
    print("[1/4] Analyzing student borrowing patterns...")
    
    cursor.execute("""
        SELECT 
            s.student_id,
            s.department,
            GROUP_CONCAT(r.category) as categories
        FROM fact_library_usage f
        JOIN dim_student s ON f.student_key = s.student_key
        JOIN dim_resource r ON f.resource_key = r.resource_key
        WHERE f.source_system = 'lending'
          AND r.category IS NOT NULL
        GROUP BY s.student_id, s.department
    """)
    
    student_patterns = cursor.fetchall()
    
    # Category to department mapping
    category_dept_map = {
        'programming': 'Computer Science',
        'algorithms': 'Computer Science',
        'database': 'Computer Science',
        'ai': 'Computer Science',
        'web development': 'Computer Science',
        'data science': 'Computer Science',
        'machine learning': 'Computer Science',
        'networking': 'Computer Science',
        
        'statistics': 'Mathematics',
        'calculus': 'Mathematics',
        'algebra': 'Mathematics',
        
        'physics': 'Physics',
        'mechanics': 'Physics',
        
        'biology': 'Biology',
        'chemistry': 'Chemistry',
        
        'business': 'Business',
        'economics': 'Business',
        'management': 'Business',
        
        'engineering': 'Engineering',
        'electrical': 'Engineering',
        'mechanical': 'Engineering',
    }
    
    updates_made = 0
    
    for student_id, current_dept, categories in student_patterns:
        if current_dept is None and categories:
            # Analyze categories
            category_list = [cat.lower().strip() for cat in categories.split(',')]
            
            # Count matches for each department
            dept_scores = Counter()
            
            for category in category_list:
                for keyword, department in category_dept_map.items():
                    if keyword in category:
                        dept_scores[department] += 1
            
            # Assign most common department
            if dept_scores:
                best_dept = dept_scores.most_common(1)[0][0]
                
                # Update student
                cursor.execute("""
                    UPDATE dim_student
                    SET department = %s,
                        department_code = CASE
                            WHEN %s = 'Computer Science' THEN 'CS'
                            WHEN %s = 'Engineering' THEN 'ENG'
                            WHEN %s = 'Business' THEN 'BUS'
                            WHEN %s = 'Biology' THEN 'BIO'
                            WHEN %s = 'Mathematics' THEN 'MATH'
                            WHEN %s = 'Physics' THEN 'PHYS'
                            WHEN %s = 'Chemistry' THEN 'CHEM'
                            ELSE NULL
                        END
                    WHERE student_id = %s
                """, (best_dept, best_dept, best_dept, best_dept, best_dept, 
                      best_dept, best_dept, best_dept, student_id))
                
                updates_made += 1
                print(f"  ✓ Assigned {best_dept} to {student_id} based on {dict(dept_scores)}")
    
    connection.commit()
    
    print(f"\n[2/4] Assigned departments to {updates_made} students based on borrowing patterns")
    
    # For remaining students, assign random departments
    print("[3/4] Assigning random departments to remaining students...")
    
    cursor.execute("""
        UPDATE dim_student
        SET 
            department = CASE FLOOR(1 + RAND() * 7)
                WHEN 1 THEN 'Computer Science'
                WHEN 2 THEN 'Engineering'
                WHEN 3 THEN 'Business'
                WHEN 4 THEN 'Biology'
                WHEN 5 THEN 'Mathematics'
                WHEN 6 THEN 'Physics'
                ELSE 'Chemistry'
            END,
            department_code = CASE FLOOR(1 + RAND() * 7)
                WHEN 1 THEN 'CS'
                WHEN 2 THEN 'ENG'
                WHEN 3 THEN 'BUS'
                WHEN 4 THEN 'BIO'
                WHEN 5 THEN 'MATH'
                WHEN 6 THEN 'PHYS'
                ELSE 'CHEM'
            END
        WHERE department IS NULL 
          AND student_id != 'UNKNOWN-WALKIN'
    """)
    
    random_assigned = cursor.rowcount
    connection.commit()
    
    print(f"  ✓ Assigned random departments to {random_assigned} students")
    
    # Show final distribution
    print("\n[4/4] Final Department Distribution:")
    print("-" * 70)
    
    cursor.execute("""
        SELECT 
            COALESCE(department, 'Unknown') as department,
            department_code,
            COUNT(*) as student_count,
            ROUND(COUNT(*) * 100.0 / (SELECT COUNT(*) FROM dim_student), 2) as percentage
        FROM dim_student
        GROUP BY department, department_code
        ORDER BY student_count DESC
    """)
    
    results = cursor.fetchall()
    
    print(f"{'Department':<20} {'Code':<8} {'Students':<10} {'Percentage'}")
    print("-" * 70)
    
    for dept, code, count, pct in results:
        code_display = code if code else 'N/A'
        print(f"{dept:<20} {code_display:<8} {count:<10} {pct}%")
    
    # Summary
    cursor.execute("SELECT COUNT(*) FROM dim_student WHERE department IS NOT NULL")
    with_dept = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM dim_student")
    total = cursor.fetchone()[0]
    
    print("\n" + "="*70)
    print(f"✓ COMPLETED: {with_dept}/{total} students now have departments")
    print("="*70 + "\n")
    
    cursor.close()
    connection.close()

if __name__ == "__main__":
    assign_departments_intelligently()