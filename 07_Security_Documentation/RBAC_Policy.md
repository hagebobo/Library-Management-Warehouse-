# Role-Based Access Control (RBAC) Policy
## Library Data Warehouse Security Framework

**Document Version:** 1.0  
**Effective Date:** February 2026  
**Review Date:** August 2026  
**Owner:** IT Security Team  
**Classification:** Internal

---

## Table of Contents

1. Executive Summary
2. RBAC Overview
3. Role Definitions
4. Permission Matrix
5. User Management
6. Implementation Guide
7. Compliance & Audit
8. Appendix

---

## 1. EXECUTIVE SUMMARY

### 1.1 Purpose
This document defines the Role-Based Access Control (RBAC) policy for the Library Data Warehouse system. It establishes security standards, user roles, permission levels, and access control procedures to protect sensitive student and library data.

### 1.2 Scope
**Applies to:**
- All users accessing the Library Data Warehouse
- Database administrators, analysts, librarians, and guest users
- All database objects (tables, views, stored procedures)
- All data access methods (SQL clients, dashboards, APIs)

**Does not apply to:**
- Source operational systems
- Backup and recovery systems (separate policy)

### 1.3 Objectives
- **Confidentiality:** Ensure only authorized users access sensitive data
- **Integrity:** Prevent unauthorized data modification
- **Accountability:** Track all user actions through audit logging
- **Compliance:** Meet FERPA and institutional data protection requirements
- **Principle of Least Privilege:** Grant minimum necessary permissions

---

## 2. RBAC OVERVIEW

### 2.1 What is RBAC?

Role-Based Access Control is a security model where:
- Permissions are assigned to **roles**, not individuals
- Users are assigned to **roles** based on job function
- Users inherit permissions from their assigned role(s)
- Changes to role permissions automatically affect all assigned users

### 2.2 Benefits

| Benefit | Description |
|---------|-------------|
| **Simplified Management** | Manage permissions by role, not individual user |
| **Consistency** | Same role = same permissions across all users |
| **Auditability** | Clear trail of who has what access |
| **Scalability** | Easy to onboard new users (assign to existing role) |
| **Compliance** | Documented access control for audits |

### 2.3 RBAC Model

```
┌─────────────┐
│    Users    │
└──────┬──────┘
       │ assigned to
       ▼
┌─────────────┐
│    Roles    │ (Admin, Analyst, Librarian, Guest)
└──────┬──────┘
       │ have
       ▼
┌─────────────┐
│ Permissions │ (SELECT, INSERT, UPDATE, DELETE, etc.)
└──────┬──────┘
       │ on
       ▼
┌─────────────┐
│  Resources  │ (Tables, Views, Procedures)
└─────────────┘
```

---

## 3. ROLE DEFINITIONS

### 3.1 Role: Database Administrator (DBA)

**Purpose:** Full system administration and maintenance

**Typical Users:**
- IT Database Administrators
- System Administrators
- DevOps Engineers (limited)

**Access Level:** FULL (unrestricted)

**Responsibilities:**
- Database schema changes (CREATE, ALTER, DROP)
- User account management
- Backup and recovery operations
- Performance tuning and optimization
- Security policy enforcement
- Disaster recovery execution

**Permissions:**
```sql
-- Grant all privileges
GRANT ALL PRIVILEGES ON library_dw.* TO 'library_admin'@'%';

-- Including administrative privileges
GRANT CREATE USER, RELOAD, PROCESS, SHOW DATABASES 
ON *.* TO 'library_admin'@'%';
```

**Restrictions:**
- Requires MFA (Multi-Factor Authentication)
- All actions logged in audit_log table
- Cannot disable audit logging
- Requires supervisor approval for schema changes in production

---

### 3.2 Role: Business Analyst

**Purpose:** Data analysis, reporting, and limited data modification

**Typical Users:**
- Library Data Analysts
- Business Intelligence Team
- Institutional Researchers
- Academic Affairs Analysts

**Access Level:** READ/WRITE (limited)

**Responsibilities:**
- Run analytical queries
- Create ad-hoc reports
- Insert new fact records (controlled)
- Update dimension attributes (with approval)
- Develop and test new queries
- Create and manage dashboards

**Permissions:**
```sql
-- Read access to all tables
GRANT SELECT ON library_dw.* TO 'library_analyst'@'%';

-- Write access to fact table (inserts only)
GRANT INSERT ON library_dw.fact_library_usage TO 'library_analyst'@'%';

-- Limited update on dimensions (specific columns)
GRANT UPDATE (is_active, expiration_date) 
ON library_dw.dim_student TO 'library_analyst'@'%';

-- Access to aggregate tables
GRANT INSERT, UPDATE, DELETE 
ON library_dw.agg_* TO 'library_analyst'@'%';

-- Execute pre-approved stored procedures
GRANT EXECUTE ON PROCEDURE library_dw.sp_refresh_aggregates 
TO 'library_analyst'@'%';
```

**Restrictions:**
- Cannot modify dimension tables (except approved columns)
- Cannot delete fact records
- Cannot drop or alter tables
- Cannot create new users
- Query timeout: 300 seconds (5 minutes)
- Rate limit: 100 queries per hour

---

### 3.3 Role: Librarian

**Purpose:** Read-only access for operational reporting

**Typical Users:**
- Library Directors
- Department Heads
- Reference Librarians
- Circulation Staff

**Access Level:** READ-ONLY

**Responsibilities:**
- View dashboards and reports
- Run pre-built queries
- Export report data (CSV, Excel)
- Monitor library usage metrics
- Answer management questions using data

**Permissions:**
```sql
-- Read access to fact and dimension tables
GRANT SELECT 
ON library_dw.fact_library_usage TO 'library_librarian'@'%';

GRANT SELECT 
ON library_dw.dim_* TO 'library_librarian'@'%';

-- Access to pre-aggregated tables
GRANT SELECT 
ON library_dw.agg_* TO 'library_librarian'@'%';

-- Access to materialized views
GRANT SELECT 
ON library_dw.v_* TO 'library_librarian'@'%';
```

**Restrictions:**
- No INSERT, UPDATE, DELETE permissions
- Cannot view audit logs
- Cannot access staging tables
- Cannot access error logs
- Query timeout: 60 seconds
- Rate limit: 50 queries per hour

---

### 3.4 Role: Guest / External User

**Purpose:** Limited read access for external stakeholders

**Typical Users:**
- Board Members
- External Auditors (supervised)
- Partner Institutions
- Vendors (for troubleshooting only)

**Access Level:** HIGHLY RESTRICTED READ-ONLY

**Responsibilities:**
- View summary statistics only
- Access public-facing dashboards
- No direct database access (dashboards only)

**Permissions:**
```sql
-- Access to public aggregate views only
GRANT SELECT 
ON library_dw.v_public_statistics TO 'library_guest'@'%';

GRANT SELECT 
ON library_dw.v_monthly_summary TO 'library_guest'@'%';
```

**Restrictions:**
- No access to raw fact or dimension tables
- No student-level data access
- No PII (Personally Identifiable Information)
- Cannot see individual transactions
- Session timeout: 30 minutes
- Single concurrent session per user

---

## 4. PERMISSION MATRIX

### 4.1 Comprehensive Permission Table

| Object/Action | Admin | Analyst | Librarian | Guest |
|--------------|-------|---------|-----------|-------|
| **Database Objects** |
| CREATE DATABASE | ✓ | ✗ | ✗ | ✗ |
| DROP DATABASE | ✓ | ✗ | ✗ | ✗ |
| ALTER DATABASE | ✓ | ✗ | ✗ | ✗ |
| **Tables** |
| CREATE TABLE | ✓ | ✗ | ✗ | ✗ |
| ALTER TABLE | ✓ | ✗ | ✗ | ✗ |
| DROP TABLE | ✓ | ✗ | ✗ | ✗ |
| TRUNCATE TABLE | ✓ | ✗ | ✗ | ✗ |
| **Fact Table (fact_library_usage)** |
| SELECT | ✓ | ✓ | ✓ | ✗ |
| INSERT | ✓ | ✓ | ✗ | ✗ |
| UPDATE | ✓ | ✗ | ✗ | ✗ |
| DELETE | ✓ | ✗ | ✗ | ✗ |
| **Dimension Tables (dim_*)** |
| SELECT | ✓ | ✓ | ✓ | ✗ |
| INSERT | ✓ | ✗ | ✗ | ✗ |
| UPDATE | ✓ | ✓ (limited) | ✗ | ✗ |
| DELETE | ✓ | ✗ | ✗ | ✗ |
| **Staging Tables (stg_*)** |
| SELECT | ✓ | ✓ | ✗ | ✗ |
| INSERT | ✓ | ✗ | ✗ | ✗ |
| TRUNCATE | ✓ | ✗ | ✗ | ✗ |
| **Aggregate Tables (agg_*)** |
| SELECT | ✓ | ✓ | ✓ | ✗ |
| INSERT/UPDATE/DELETE | ✓ | ✓ | ✗ | ✗ |
| **Public Views (v_public_*)** |
| SELECT | ✓ | ✓ | ✓ | ✓ |
| **Stored Procedures** |
| EXECUTE (sp_refresh_aggregates) | ✓ | ✓ | ✗ | ✗ |
| EXECUTE (sp_populate_date_dimension) | ✓ | ✗ | ✗ | ✗ |
| **User Management** |
| CREATE USER | ✓ | ✗ | ✗ | ✗ |
| DROP USER | ✓ | ✗ | ✗ | ✗ |
| GRANT PRIVILEGES | ✓ | ✗ | ✗ | ✗ |
| REVOKE PRIVILEGES | ✓ | ✗ | ✗ | ✗ |
| **System Operations** |
| BACKUP | ✓ | ✗ | ✗ | ✗ |
| RESTORE | ✓ | ✗ | ✗ | ✗ |
| RELOAD | ✓ | ✗ | ✗ | ✗ |
| SHOW PROCESSLIST | ✓ | ✗ | ✗ | ✗ |
| KILL CONNECTION | ✓ | ✗ | ✗ | ✗ |

### 4.2 Column-Level Security

Certain sensitive columns have additional restrictions:

| Table | Column | Admin | Analyst | Librarian | Guest |
|-------|--------|-------|---------|-----------|-------|
| dim_student | student_id | ✓ | ✓ | ✓ | ✗ |
| dim_student | department | ✓ | ✓ | ✓ | Aggregated only |
| dim_student | is_active | ✓ | UPDATE | READ | ✗ |
| audit_log | * (all columns) | ✓ | ✗ | ✗ | ✗ |
| etl_error_log | * (all columns) | ✓ | ✓ | ✗ | ✗ |

---

## 5. USER MANAGEMENT

### 5.1 User Provisioning Process

**Step 1: Request**
- User submits access request via IT ticketing system
- Includes: Name, Email, Department, Justification, Requested Role

**Step 2: Approval**
- Manager approval required
- Security team reviews request
- Approval documented in ticket

**Step 3: Account Creation**
```sql
-- Create user
CREATE USER 'jane.doe'@'%' 
IDENTIFIED BY 'temporary_password_12345!';

-- Assign to role (example: Analyst)
GRANT library_analyst TO 'jane.doe'@'%';
SET DEFAULT ROLE library_analyst TO 'jane.doe'@'%';

-- Force password change on first login
ALTER USER 'jane.doe'@'%' PASSWORD EXPIRE;

-- Log account creation
INSERT INTO audit_log (user_name, action_type, table_name, timestamp)
VALUES ('admin', 'CREATE_USER', 'mysql.user', NOW());
```

**Step 4: Notification**
- User receives welcome email with:
  - Username
  - Temporary password
  - Login instructions
  - Link to User Guide
  - Security policy acknowledgment form

**Step 5: Training**
- Mandatory security awareness training
- Role-specific tool training
- Sign-off on acceptable use policy

### 5.2 User Deprovisioning Process

**Triggers:**
- Employee termination
- Role change
- Inactivity > 90 days
- Security incident

**Process:**
```sql
-- Disable account immediately
ALTER USER 'john.smith'@'%' ACCOUNT LOCK;

-- Revoke all privileges
REVOKE ALL PRIVILEGES ON library_dw.* FROM 'john.smith'@'%';

-- Log deactivation
INSERT INTO audit_log (user_name, action_type, timestamp)
VALUES ('admin', 'DISABLE_USER_john.smith', NOW());

-- After 30 days, drop user
DROP USER 'john.smith'@'%';
```

### 5.3 Password Policy

**Requirements:**
- Minimum 12 characters
- Must include: uppercase, lowercase, number, special character
- Cannot reuse last 5 passwords
- Expires every 90 days
- Account locks after 5 failed attempts

**Implementation:**
```sql
-- Set global password policy
SET GLOBAL validate_password.length = 12;
SET GLOBAL validate_password.mixed_case_count = 1;
SET GLOBAL validate_password.number_count = 1;
SET GLOBAL validate_password.special_char_count = 1;
SET GLOBAL validate_password.policy = 'STRONG';

-- Set password expiration
ALTER USER 'all_users'@'%' PASSWORD EXPIRE INTERVAL 90 DAY;

-- Failed login lockout
SET GLOBAL max_connect_errors = 5;
```

### 5.4 Multi-Factor Authentication (MFA)

**Required For:**
- Database Administrators
- Users with write access (Analysts)
- Remote access (VPN users)

**Exemptions:**
- Read-only users on campus network
- Service accounts (with approval)

**Implementation:**
- Duo Security integration
- TOTP authenticator apps (Google Authenticator, Authy)
- SMS backup (less preferred)

---

## 6. IMPLEMENTATION GUIDE

### 6.1 Role Creation Script

```sql
-- ============================================
-- Create Roles
-- ============================================

-- 1. Database Administrator Role
CREATE ROLE 'library_admin';
GRANT ALL PRIVILEGES ON library_dw.* TO 'library_admin';
GRANT CREATE USER, RELOAD, PROCESS, SHOW DATABASES 
ON *.* TO 'library_admin';

-- 2. Business Analyst Role
CREATE ROLE 'library_analyst';
GRANT SELECT ON library_dw.* TO 'library_analyst';
GRANT INSERT ON library_dw.fact_library_usage TO 'library_analyst';
GRANT UPDATE (is_active, expiration_date) 
ON library_dw.dim_student TO 'library_analyst';
GRANT INSERT, UPDATE, DELETE ON library_dw.agg_* TO 'library_analyst';
GRANT EXECUTE ON PROCEDURE library_dw.sp_refresh_aggregates 
TO 'library_analyst';

-- 3. Librarian Role (Read-Only)
CREATE ROLE 'library_librarian';
GRANT SELECT ON library_dw.fact_library_usage TO 'library_librarian';
GRANT SELECT ON library_dw.dim_* TO 'library_librarian';
GRANT SELECT ON library_dw.agg_* TO 'library_librarian';
GRANT SELECT ON library_dw.v_* TO 'library_librarian';

-- 4. Guest Role (Public Views Only)
CREATE ROLE 'library_guest';
GRANT SELECT ON library_dw.v_public_* TO 'library_guest';

-- ============================================
-- Create Example Users
-- ============================================

-- Admin user
CREATE USER 'db_admin'@'localhost' 
IDENTIFIED BY 'AdminP@ss2024!';
GRANT 'library_admin' TO 'db_admin'@'localhost';
SET DEFAULT ROLE 'library_admin' TO 'db_admin'@'localhost';

-- Analyst user
CREATE USER 'analyst_user'@'%' 
IDENTIFIED BY 'AnalystP@ss2024!';
GRANT 'library_analyst' TO 'analyst_user'@'%';
SET DEFAULT ROLE 'library_analyst' TO 'analyst_user'@'%';

-- Librarian user
CREATE USER 'librarian_user'@'%' 
IDENTIFIED BY 'LibrarianP@ss2024!';
GRANT 'library_librarian' TO 'librarian_user'@'%';
SET DEFAULT ROLE 'library_librarian' TO 'librarian_user'@'%';

-- Guest user
CREATE USER 'guest_user'@'%' 
IDENTIFIED BY 'GuestP@ss2024!';
GRANT 'library_guest' TO 'guest_user'@'%';
SET DEFAULT ROLE 'library_guest' TO 'guest_user'@'%';

-- Force password change on first login
ALTER USER 'analyst_user'@'%' PASSWORD EXPIRE;
ALTER USER 'librarian_user'@'%' PASSWORD EXPIRE;
ALTER USER 'guest_user'@'%' PASSWORD EXPIRE;
```

### 6.2 Verification Script

```sql
-- Check user roles
SELECT 
    user, 
    host, 
    default_role 
FROM mysql.user 
WHERE user LIKE 'library_%' OR user LIKE '%_user';

-- Check role privileges
SHOW GRANTS FOR 'library_admin';
SHOW GRANTS FOR 'library_analyst';
SHOW GRANTS FOR 'library_librarian';
SHOW GRANTS FOR 'library_guest';

-- Check specific user privileges
SHOW GRANTS FOR 'analyst_user'@'%';
```

---

## 7. COMPLIANCE & AUDIT

### 7.1 FERPA Compliance

**Student Privacy Protection:**

Library Data Warehouse contains "education records" under FERPA:
- Student IDs linked to library usage
- Department affiliation
- Resource usage patterns

**FERPA Requirements:**
1. **Consent:** Written consent before disclosure (except authorized officials)
2. **Access Control:** Only authorized personnel can access student records
3. **Audit Trail:** Log all access to student records
4. **Notice:** Students have right to inspect their records

**Implementation:**
- Student-level data restricted to Analyst role and above
- Audit logging captures all queries on dim_student
- Annual FERPA training for all users
- Student data retention: 5 years, then anonymized

### 7.2 Audit Logging

**What We Log:**

| Event Type | Details Logged |
|------------|---------------|
| Login/Logout | Username, timestamp, IP address, success/failure |
| Query Execution | SQL text, user, timestamp, rows affected |
| Data Modification | Table, old value, new value, user, timestamp |
| Schema Changes | DDL statement, user, timestamp |
| Permission Changes | User affected, privilege granted/revoked, timestamp |
| Failed Access Attempts | User, resource, reason, timestamp |

**Audit Table Schema:**
```sql
CREATE TABLE audit_log (
    audit_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_name VARCHAR(100),
    action_type VARCHAR(50),
    table_name VARCHAR(100),
    record_id VARCHAR(100),
    old_value TEXT,
    new_value TEXT,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    ip_address VARCHAR(45),
    session_id VARCHAR(100),
    query_text TEXT,
    INDEX idx_user (user_name),
    INDEX idx_timestamp (timestamp),
    INDEX idx_action (action_type)
);
```

**Audit Log Retention:** 7 years (institutional policy)

### 7.3 Access Reviews

**Quarterly Review Process:**
1. Generate list of all active users and their roles
2. Manager reviews team members' access
3. Identify accounts for deactivation (terminated, transferred)
4. Identify role changes (promotions, job changes)
5. Update access accordingly
6. Document review in compliance folder

**Annual Certification:**
- All users re-certify need for access
- Sign updated acceptable use policy
- Re-take security awareness training

### 7.4 Incident Response

**Security Incident Triggers:**
- Unauthorized access attempt
- Privilege escalation attempt
- Bulk data export by unauthorized user
- Suspicious query patterns
- Account sharing detected
- Password compromise

**Response Procedure:**
1. **Detect:** Monitoring alerts or manual report
2. **Contain:** Lock affected accounts immediately
3. **Investigate:** Review audit logs, interview user
4. **Remediate:** Revoke access, reset passwords, patch vulnerabilities
5. **Document:** Incident report with timeline, impact, resolution
6. **Follow-up:** Disciplinary action if necessary, policy updates

---

## 8. APPENDIX

### 8.1 Role Assignment Form

**Library Data Warehouse - Access Request Form**

| Field | Value |
|-------|-------|
| Requestor Name | _________________ |
| Email | _________________ |
| Department | _________________ |
| Job Title | _________________ |
| Manager | _________________ |
| Requested Role | ☐ Admin ☐ Analyst ☐ Librarian ☐ Guest |
| Business Justification | _________________ |
| Effective Date | _________________ |
| Termination Date (if applicable) | _________________ |

**Approvals:**

| Approver | Signature | Date |
|----------|-----------|------|
| Direct Manager | __________ | ______ |
| IT Security | __________ | ______ |
| Data Steward | __________ | ______ |

### 8.2 Acceptable Use Policy (Summary)

Users with access to the Library Data Warehouse agree to:

1. **Use only for authorized purposes** - Library operations and analysis
2. **Protect credentials** - Never share passwords or accounts
3. **Respect privacy** - Do not access student data unnecessarily
4. **Report incidents** - Notify IT immediately of security concerns
5. **Comply with policies** - Follow all institutional data policies
6. **Accept monitoring** - Understand all actions are logged

Violations may result in:
- Account suspension
- Disciplinary action
- Termination of employment
- Legal action (if applicable)

### 8.3 Glossary

| Term | Definition |
|------|------------|
| **RBAC** | Role-Based Access Control |
| **FERPA** | Family Educational Rights and Privacy Act |
| **PII** | Personally Identifiable Information |
| **MFA** | Multi-Factor Authentication |
| **Least Privilege** | Granting minimum permissions necessary |
| **SCD** | Slowly Changing Dimension |
| **RTO** | Recovery Time Objective |
| **RPO** | Recovery Point Objective |

---

**Document Control:**

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 0.1 | 2024-01-10 | Security Team | Initial draft |
| 1.0 | 2024-02-01 | Security Team | Final version |

**Approval:**

| Role | Name | Signature | Date |
|------|------|-----------|------|
| CISO | __________ | __________ | ______ |
| DBA Manager | __________ | __________ | ______ |
| Library Director | __________ | __________ | ______ |
| Legal Counsel | __________ | __________ | ______ |

---

**END OF RBAC POLICY DOCUMENT**

*Classification: Internal Use Only*  
*Next Review: August 2026*
