# Library Data Warehouse Project - Group 07

**Project:** University Library Analytics Data Warehouse
**Created:** 2026-01-31

## Project Structure

```
Group07_LibraryDW/
├── 01_Design_Document/        # Architecture, ERD, ETL flowcharts
├── 02_Final_Presentation/     # Presentation slides
├── 03_Database_Files/         # SQL scripts for database setup
├── 04_ETL_Files/              # ETL scripts and data processing
├── 05_Analytics_Package/      # Business queries and OLAP operations
├── 06_Dashboards/             # Visualization dashboards
├── 07_Security_Documentation/ # RBAC, security policies
├── 08_User_Guide/             # End-user documentation
├── 09_Source_Data/            # Original data files
└── 10_Team_Contribution_Report/ # Team member contributions
```

## Quick Start

1. **Setup Database:**
   ```bash
   mysql -u root -p < 03_Database_Files/01_create_database.sql
   ```

2. **Run ETL:**
   ```bash
   python 04_ETL_Files/etl_script.py
   ```

3. **View Dashboards:**
   - Open files in `06_Dashboards/` folder

## Team Members
- Member 1: Data Architect & Database Designer
- Member 2: ETL Specialist & Data Quality Manager
- Member 3: Analytics, Reporting & Security Lead

## Technologies Used
- Database: MySQL
- ETL: Python (pandas)
- Visualization: Excel/Power BI
- Version Control: Git/GitHub
