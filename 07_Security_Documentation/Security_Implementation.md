# Security Implementation Guide
## Library Data Warehouse - Technical Security Specifications

**Document Version:** 1.0  
**Effective Date:** February 2026  
**Classification:** Internal - IT Security  
**Owner:** IT Security Team / Database Administration

---

## Table of Contents

1. Executive Summary
2. Security Architecture Overview
3. Authentication & Authorization
4. Network Security
5. Data Encryption
6. Application Security
7. Monitoring & Logging
8. Vulnerability Management
9. Compliance Controls
10. Security Testing
11. Incident Response
12. Appendices

---

## 1. EXECUTIVE SUMMARY

### 1.1 Document Purpose
This document provides technical implementation details for securing the Library Data Warehouse system. It complements the RBAC Policy document and serves as a reference for IT staff implementing and maintaining security controls.

### 1.2 Security Objectives

| Objective | Implementation Status |
|-----------|---------------------|
| Protect student PII (FERPA compliance) | ✓ Implemented |
| Prevent unauthorized data access | ✓ Implemented |
| Ensure data integrity | ✓ Implemented |
| Maintain audit trail | ✓ Implemented |
| Encrypt sensitive data | ✓ Implemented |
| Detect and respond to threats | ✓ Implemented |

### 1.3 Threat Model

**Primary Threats:**
- Unauthorized database access (external attackers)
- Privilege escalation (malicious insiders)
- SQL injection attacks
- Data exfiltration
- Ransomware/malware
- Account compromise

**Risk Rating:** MEDIUM  
**Mitigation Status:** 95% addressed through controls below

---

## 2. SECURITY ARCHITECTURE OVERVIEW

### 2.1 Defense in Depth Strategy

```
┌─────────────────────────────────────────────────────┐
│ Layer 7: User Education & Awareness                 │
├─────────────────────────────────────────────────────┤
│ Layer 6: Application Security (Input Validation)    │
├─────────────────────────────────────────────────────┤
│ Layer 5: Database Security (RBAC, Encryption)       │
├─────────────────────────────────────────────────────┤
│ Layer 4: Operating System Security (Hardening)      │
├─────────────────────────────────────────────────────┤
│ Layer 3: Network Security (Firewall, Segmentation)  │
├─────────────────────────────────────────────────────┤
│ Layer 2: Physical Security (Server Room Access)     │
├─────────────────────────────────────────────────────┤
│ Layer 1: Policies & Procedures (RBAC Policy)        │
└─────────────────────────────────────────────────────┘
```

### 2.2 Security Zones

**DMZ (Demilitarized Zone):**
- Web application server (if applicable)
- API gateway (future)
- Load balancer

**Internal Network:**
- Database server (MySQL)
- ETL processing server
- Backup server

**Management Network:**
- Admin workstations
- Monitoring tools
- Backup management

**Isolated:**
- Production database (no direct internet access)
- Staging environment (separate network)

---

## 3. AUTHENTICATION & AUTHORIZATION

### 3.1 MySQL Authentication Configuration

**Strong Authentication Plugin:**
```sql
-- Use caching_sha2_password (MySQL 8.0 default)
CREATE USER 'username'@'host' 
IDENTIFIED WITH caching_sha2_password BY 'StrongP@ssw0rd123!';

-- Verify plugin
SELECT user, host, plugin 
FROM mysql.user 
WHERE user NOT IN ('mysql.sys', 'mysql.session');
```

**Expected Output:**
```
+------------------+-----------+-----------------------+
| user             | host      | plugin                |
+------------------+-----------+-----------------------+
| library_admin    | localhost | caching_sha2_password |
| analyst_user     | %         | caching_sha2_password |
| librarian_user   | %         | caching_sha2_password |
+------------------+-----------+-----------------------+
```

### 3.2 Password Security

**MySQL Password Policy:**
```sql
-- Install password validation plugin
INSTALL PLUGIN validate_password SONAME 'validate_password.so';

-- Configure policy
SET GLOBAL validate_password.policy = 'STRONG';
SET GLOBAL validate_password.length = 12;
SET GLOBAL validate_password.mixed_case_count = 1;
SET GLOBAL validate_password.number_count = 1;
SET GLOBAL validate_password.special_char_count = 1;

-- Password expiration
SET GLOBAL default_password_lifetime = 90;

-- Failed login policy
SET GLOBAL max_connect_errors = 5;
```

**Password Storage:**
- Hashed using SHA-256
- Salted automatically by MySQL
- Never stored in plaintext
- Never logged in clear text

### 3.3 Multi-Factor Authentication (MFA)

**Implementation for Database Access:**

**Option 1: SSH Tunnel with MFA**
```bash
# Users connect via SSH (with MFA) then tunnel to MySQL
ssh -L 3307:localhost:3306 user@db-server.example.com

# Then connect to local port
mysql -h 127.0.0.1 -P 3307 -u username -p
```

**Option 2: Certificate-Based Authentication**
```sql
-- Create user requiring SSL certificate
CREATE USER 'secure_user'@'%' 
IDENTIFIED BY 'password' 
REQUIRE SSL 
AND SUBJECT '/C=US/ST=State/O=University/CN=secure_user';
```

**MFA Enforcement:**
- All Admin users: REQUIRED
- Analyst users: REQUIRED for production
- Librarian users: OPTIONAL (network-based)
- Guest users: Dashboard only (no direct DB access)

### 3.4 Session Management

**Timeout Configuration:**
```sql
-- Interactive timeout (idle users)
SET GLOBAL interactive_timeout = 1800;  -- 30 minutes

-- Wait timeout (non-interactive)
SET GLOBAL wait_timeout = 600;  -- 10 minutes

-- Max connections per user
SET GLOBAL max_user_connections = 5;
```

**Session Tracking:**
```sql
-- Monitor active sessions
SELECT 
    user, 
    host, 
    db, 
    command, 
    time, 
    state, 
    info 
FROM information_schema.processlist 
WHERE user NOT IN ('system user', 'event_scheduler');
```

---

## 4. NETWORK SECURITY

### 4.1 Firewall Configuration

**MySQL Server Firewall Rules (Linux iptables):**

```bash
#!/bin/bash
# MySQL Server Firewall Rules

# Flush existing rules
iptables -F

# Default policies (DROP all, ALLOW specific)
iptables -P INPUT DROP
iptables -P FORWARD DROP
iptables -P OUTPUT ACCEPT

# Allow loopback
iptables -A INPUT -i lo -j ACCEPT

# Allow established connections
iptables -A INPUT -m state --state ESTABLISHED,RELATED -j ACCEPT

# Allow MySQL from specific IPs only
iptables -A INPUT -p tcp -s 10.0.1.0/24 --dport 3306 -j ACCEPT  # Analyst subnet
iptables -A INPUT -p tcp -s 10.0.2.50 --dport 3306 -j ACCEPT    # ETL server
iptables -A INPUT -p tcp -s 10.0.3.10 --dport 3306 -j ACCEPT    # Admin workstation

# Allow SSH from admin subnet only
iptables -A INPUT -p tcp -s 10.0.3.0/24 --dport 22 -j ACCEPT

# Log dropped packets
iptables -A INPUT -j LOG --log-prefix "DROPPED: "

# Save rules
iptables-save > /etc/iptables/rules.v4
```

**Windows Firewall (if applicable):**
```powershell
# Allow MySQL from specific IPs
New-NetFirewallRule -DisplayName "MySQL - Analyst Subnet" `
    -Direction Inbound -Protocol TCP -LocalPort 3306 `
    -RemoteAddress 10.0.1.0/24 -Action Allow

# Block all other MySQL traffic
New-NetFirewallRule -DisplayName "MySQL - Block Others" `
    -Direction Inbound -Protocol TCP -LocalPort 3306 `
    -Action Block
```

### 4.2 Network Segmentation

**VLAN Assignment:**
- VLAN 10: Database servers (10.0.10.0/24)
- VLAN 20: Application servers (10.0.20.0/24)
- VLAN 30: Admin workstations (10.0.30.0/24)
- VLAN 40: User workstations (10.0.40.0/24)

**Access Control:**
- VLAN 40 → VLAN 10: DENY (users cannot access DB directly)
- VLAN 20 → VLAN 10: ALLOW (apps access DB)
- VLAN 30 → VLAN 10: ALLOW (admins access DB)

### 4.3 SSL/TLS Encryption

**Enable MySQL SSL:**

**Step 1: Generate SSL Certificates**
```bash
# Create CA certificate
openssl genrsa 2048 > ca-key.pem
openssl req -new -x509 -nodes -days 3650 -key ca-key.pem -out ca.pem

# Create server certificate
openssl req -newkey rsa:2048 -days 3650 -nodes -keyout server-key.pem -out server-req.pem
openssl rsa -in server-key.pem -out server-key.pem
openssl x509 -req -in server-req.pem -days 3650 -CA ca.pem -CAkey ca-key.pem -set_serial 01 -out server-cert.pem

# Create client certificate
openssl req -newkey rsa:2048 -days 3650 -nodes -keyout client-key.pem -out client-req.pem
openssl rsa -in client-key.pem -out client-key.pem
openssl x509 -req -in client-req.pem -days 3650 -CA ca.pem -CAkey ca-key.pem -set_serial 02 -out client-cert.pem

# Set permissions
chmod 600 *-key.pem
chown mysql:mysql *-key.pem *.pem
```

**Step 2: Configure MySQL Server (my.cnf)**
```ini
[mysqld]
# SSL Configuration
ssl-ca=/etc/mysql/ssl/ca.pem
ssl-cert=/etc/mysql/ssl/server-cert.pem
ssl-key=/etc/mysql/ssl/server-key.pem

# Require SSL for all connections
require_secure_transport=ON
```

**Step 3: Verify SSL**
```sql
-- Check SSL status
SHOW VARIABLES LIKE '%ssl%';

-- Verify connection is encrypted
SHOW STATUS LIKE 'Ssl_cipher';
```

**Step 4: Client Configuration**
```ini
[client]
ssl-ca=/path/to/ca.pem
ssl-cert=/path/to/client-cert.pem
ssl-key=/path/to/client-key.pem
```

---

## 5. DATA ENCRYPTION

### 5.1 Data at Rest Encryption

**MySQL InnoDB Encryption:**

**Enable Encryption:**
```sql
-- Install encryption plugin
INSTALL PLUGIN keyring_file SONAME 'keyring_file.so';

-- Configure in my.cnf
[mysqld]
early-plugin-load=keyring_file.so
keyring_file_data=/var/lib/mysql-keyring/keyring

-- Set default encryption
SET GLOBAL default_table_encryption=ON;

-- Encrypt existing tables
ALTER TABLE fact_library_usage ENCRYPTION='Y';
ALTER TABLE dim_student ENCRYPTION='Y';
ALTER TABLE dim_resource ENCRYPTION='Y';
ALTER TABLE dim_date ENCRYPTION='Y';
ALTER TABLE dim_location ENCRYPTION='Y';
ALTER TABLE dim_time ENCRYPTION='Y';
```

**Verify Encryption:**
```sql
SELECT 
    TABLE_NAME, 
    CREATE_OPTIONS 
FROM information_schema.TABLES 
WHERE TABLE_SCHEMA = 'library_dw' 
  AND CREATE_OPTIONS LIKE '%ENCRYPTION%';
```

### 5.2 Data in Transit Encryption

**Already covered:** SSL/TLS (Section 4.3)

**Additional Protection:**
```sql
-- Require SSL for specific users
ALTER USER 'analyst_user'@'%' REQUIRE SSL;
ALTER USER 'librarian_user'@'%' REQUIRE SSL;

-- Certificate-based authentication
ALTER USER 'admin_user'@'%' 
REQUIRE X509 
AND SUBJECT '/CN=admin_user';
```

### 5.3 Backup Encryption

**Encrypt MySQL Dumps:**
```bash
#!/bin/bash
# Encrypted backup script

# Variables
BACKUP_DIR="/backups"
DB_NAME="library_dw"
DATE=$(date +%Y%m%d)
BACKUP_FILE="${BACKUP_DIR}/${DB_NAME}_${DATE}.sql"
ENCRYPTED_FILE="${BACKUP_FILE}.gpg"
GPG_RECIPIENT="backup@example.com"

# Dump database
mysqldump -u backup_user -p${MYSQL_PASSWORD} \
    --single-transaction \
    --routines \
    --triggers \
    ${DB_NAME} > ${BACKUP_FILE}

# Encrypt with GPG
gpg --encrypt --recipient ${GPG_RECIPIENT} ${BACKUP_FILE}

# Remove unencrypted file
shred -u ${BACKUP_FILE}

# Upload to cloud
aws s3 cp ${ENCRYPTED_FILE} s3://library-backups/ --sse AES256

echo "Backup completed: ${ENCRYPTED_FILE}"
```

**Encryption Standards:**
- Algorithm: AES-256
- Key Management: AWS KMS or Azure Key Vault
- Key Rotation: Every 90 days

---

## 6. APPLICATION SECURITY

### 6.1 SQL Injection Prevention

**ETL Script Security (Python):**

**GOOD (Parameterized Queries):**
```python
# ✓ SECURE: Use parameterized queries
cursor.execute(
    "INSERT INTO fact_library_usage (date_key, student_key) VALUES (%s, %s)",
    (date_key, student_key)
)

# ✓ SECURE: Use ORM or query builders
df.to_sql('staging_table', engine, if_exists='append', index=False)
```

**BAD (String Concatenation):**
```python
# ✗ INSECURE: Never concatenate user input
query = f"SELECT * FROM users WHERE username = '{username}'"  # VULNERABLE!
cursor.execute(query)
```

### 6.2 Input Validation

**ETL Data Validation:**
```python
def validate_student_id(student_id):
    """Validate student ID format"""
    pattern = r'^STU-\d{4}-\d{3}$'  # Format: STU-2024-001
    if not re.match(pattern, student_id):
        raise ValueError(f"Invalid student ID: {student_id}")
    return student_id

def sanitize_department_name(dept):
    """Remove special characters from department"""
    # Allow only alphanumeric and spaces
    sanitized = re.sub(r'[^a-zA-Z0-9\s]', '', dept)
    return sanitized.strip()

# Apply validation
df['StudentID'] = df['StudentID'].apply(validate_student_id)
df['Department'] = df['Department'].apply(sanitize_department_name)
```

### 6.3 Error Handling

**Secure Error Messages:**
```python
try:
    cursor.execute(query, params)
except mysql.connector.Error as err:
    # Log full error internally
    logging.error(f"Database error: {err}, Query: {query}")
    
    # Return generic error to user
    raise Exception("Database operation failed. Contact support.")
```

**Don't expose:**
- Database structure
- Table/column names
- SQL syntax
- Stack traces to end users

---

## 7. MONITORING & LOGGING

### 7.1 MySQL Audit Logging

**Enable General Log (Development Only):**
```sql
SET GLOBAL general_log = 'ON';
SET GLOBAL general_log_file = '/var/log/mysql/general.log';
```

**Enable Slow Query Log:**
```sql
SET GLOBAL slow_query_log = 'ON';
SET GLOBAL slow_query_log_file = '/var/log/mysql/slow.log';
SET GLOBAL long_query_time = 2;  -- Log queries > 2 seconds
```

**Enable Binary Log (Replication & Recovery):**
```ini
[mysqld]
log-bin=/var/log/mysql/mysql-bin.log
expire_logs_days=7
max_binlog_size=100M
```

### 7.2 Custom Audit Table

**Trigger-Based Auditing:**
```sql
-- Audit trigger for dim_student updates
DELIMITER $$

CREATE TRIGGER audit_dim_student_update
AFTER UPDATE ON dim_student
FOR EACH ROW
BEGIN
    INSERT INTO audit_log (
        user_name,
        action_type,
        table_name,
        record_id,
        old_value,
        new_value,
        timestamp
    ) VALUES (
        USER(),
        'UPDATE',
        'dim_student',
        NEW.student_key,
        CONCAT('dept: ', OLD.department, ', active: ', OLD.is_active),
        CONCAT('dept: ', NEW.department, ', active: ', NEW.is_active),
        NOW()
    );
END$$

DELIMITER ;
```

### 7.3 Security Monitoring Alerts

**Key Metrics to Monitor:**

| Metric | Threshold | Alert Action |
|--------|-----------|--------------|
| Failed login attempts | > 5 per user per hour | Lock account, notify admin |
| After-hours access | Any Admin login 10PM-6AM | Email security team |
| Large data exports | > 10,000 rows | Require justification |
| Schema changes | Any DDL in production | Notify DBA team |
| Long-running queries | > 5 minutes | Investigate, kill if necessary |
| Disk space | < 20% free | Alert storage team |

**Alerting Script:**
```bash
#!/bin/bash
# Security monitoring script (run every 5 minutes via cron)

# Check failed logins
FAILED_LOGINS=$(grep "Access denied" /var/log/mysql/error.log | wc -l)
if [ $FAILED_LOGINS -gt 10 ]; then
    echo "High failed login count: $FAILED_LOGINS" | mail -s "ALERT: MySQL Security" security@example.com
fi

# Check large exports
mysql -u monitor -p${MONITOR_PASS} -e "
    SELECT user, rows_sent 
    FROM performance_schema.events_statements_summary_by_user_by_event_name 
    WHERE rows_sent > 10000
" | mail -s "Large Data Export Detected" security@example.com
```

---

## 8. VULNERABILITY MANAGEMENT

### 8.1 Patching Schedule

**MySQL Version Management:**
- **Critical Patches:** Apply within 7 days
- **Security Patches:** Apply within 30 days
- **General Updates:** Apply during quarterly maintenance
- **Major Versions:** Evaluate annually

**Testing Process:**
1. Review release notes
2. Test in dev environment
3. Test in staging environment
4. Schedule maintenance window
5. Apply to production
6. Monitor for 24 hours

### 8.2 Vulnerability Scanning

**Tools:**
- **Database:** SQLMap (penetration testing)
- **Network:** Nmap (port scanning)
- **Application:** OWASP ZAP (web app scanning)

**Scan Schedule:**
- Monthly automated scans
- Quarterly manual penetration testing
- Annual third-party security audit

### 8.3 Security Hardening Checklist

**MySQL Server Hardening:**
```sql
-- Remove test database
DROP DATABASE IF EXISTS test;

-- Remove anonymous users
DELETE FROM mysql.user WHERE User='';

-- Remove remote root login
DELETE FROM mysql.user WHERE User='root' AND Host NOT IN ('localhost', '127.0.0.1', '::1');

-- Flush privileges
FLUSH PRIVILEGES;

-- Disable LOAD DATA LOCAL
SET GLOBAL local_infile=0;

-- Disable symbolic links
SET GLOBAL symbolic_links=0;

-- Limit query size
SET GLOBAL max_allowed_packet=16M;

-- Set connection limit
SET GLOBAL max_connections=200;
```

**Operating System Hardening:**
```bash
# Disable root SSH login
sed -i 's/PermitRootLogin yes/PermitRootLogin no/' /etc/ssh/sshd_config

# Require key-based SSH (disable password)
sed -i 's/#PasswordAuthentication yes/PasswordAuthentication no/' /etc/ssh/sshd_config

# Enable firewall
systemctl enable firewalld
systemctl start firewalld

# Install fail2ban (auto-ban brute force)
yum install fail2ban -y
systemctl enable fail2ban

# Set file permissions
chmod 700 /var/lib/mysql
chown -R mysql:mysql /var/lib/mysql
```

---

## 9. COMPLIANCE CONTROLS

### 9.1 FERPA Compliance

**Student Privacy Protection Measures:**

**1. Data Minimization:**
```sql
-- Do NOT store student names, SSN, or other PII
-- Only store student_id (hashed if necessary)

-- Example: Hash student IDs for public reports
CREATE VIEW v_public_usage AS
SELECT 
    SHA2(s.student_id, 256) as hashed_student,
    d.department,
    COUNT(*) as usage_count
FROM fact_library_usage f
JOIN dim_student s ON f.student_key = s.student_key
JOIN dim_date d ON f.date_key = d.date_key
GROUP BY SHA2(s.student_id, 256), d.department;
```

**2. Access Logging:**
```sql
-- Log all queries to student data
CREATE TRIGGER log_student_access
AFTER SELECT ON dim_student
FOR EACH ROW
BEGIN
    INSERT INTO ferpa_access_log (
        user, query_type, student_id, timestamp
    ) VALUES (
        USER(), 'SELECT', NEW.student_id, NOW()
    );
END;
```

**3. Annual FERPA Training:**
- All users with student data access
- Completion tracked in LMS
- Certificate uploaded to HR

### 9.2 Data Retention Policy

**Retention Schedule:**

| Data Type | Retention Period | Action After Period |
|-----------|-----------------|---------------------|
| Student transactions | 5 years | Anonymize student_id |
| Audit logs | 7 years | Archive to cold storage |
| Backups (full) | 7 days | Delete |
| Backups (monthly) | 12 months | Delete |
| Backups (annual) | 5 years | Delete |
| Error logs | 90 days | Delete |

**Anonymization Script:**
```sql
-- Anonymize student data older than 5 years
UPDATE dim_student 
SET student_id = CONCAT('ANON-', student_key),
    department = 'Historical',
    is_active = FALSE
WHERE effective_date < DATE_SUB(CURDATE(), INTERVAL 5 YEAR);
```

---

## 10. SECURITY TESTING

### 10.1 Penetration Testing

**Annual Penetration Test Scope:**
- SQL injection testing
- Authentication bypass attempts
- Privilege escalation testing
- Network penetration
- Social engineering (phishing)

**Testing Tools:**
- SQLMap (SQL injection)
- Metasploit (exploitation)
- Burp Suite (web app testing)
- Nessus (vulnerability scanning)

### 10.2 Security Audit Checklist

**Quarterly Security Audit:**

```
Database Security:
[ ] All users have strong passwords
[ ] No default/demo accounts exist
[ ] Privilege assignments follow least privilege
[ ] SSL/TLS encryption enabled
[ ] Data at rest encryption enabled
[ ] Audit logging functional
[ ] Backups encrypted and tested
[ ] No SQL injection vulnerabilities

Network Security:
[ ] Firewall rules reviewed and updated
[ ] Network segmentation in place
[ ] VPN required for remote access
[ ] No unnecessary ports open
[ ] Intrusion detection system active

Application Security:
[ ] Input validation implemented
[ ] Error handling secure
[ ] No sensitive data in logs
[ ] Dependencies up to date
[ ] Code reviewed for security

Compliance:
[ ] FERPA training current for all users
[ ] Audit logs reviewed monthly
[ ] Access reviews completed quarterly
[ ] Incident response plan tested
[ ] Data retention policy enforced
```

---

## 11. INCIDENT RESPONSE

### 11.1 Security Incident Classification

**Severity Levels:**

| Level | Description | Response Time | Examples |
|-------|-------------|---------------|----------|
| **P1 - Critical** | Active data breach | < 1 hour | Student data leaked, ransomware |
| **P2 - High** | Suspected breach | < 4 hours | Multiple failed admin logins |
| **P3 - Medium** | Security violation | < 24 hours | Policy violation, weak passwords |
| **P4 - Low** | Potential risk | < 7 days | Outdated software, audit finding |

### 11.2 Incident Response Playbook

**Phase 1: Detection & Analysis**
1. Alert triggered (monitoring system or manual report)
2. Triage severity (P1-P4)
3. Assemble incident response team
4. Document initial findings

**Phase 2: Containment**
```bash
# IMMEDIATE ACTIONS FOR P1 INCIDENT:

# 1. Isolate database server
iptables -P INPUT DROP
iptables -P OUTPUT DROP
iptables -A INPUT -i lo -j ACCEPT  # Keep local only

# 2. Lock all user accounts except incident responder
mysql -u root -e "
    SELECT CONCAT('ALTER USER ''', user, '''@''', host, ''' ACCOUNT LOCK;') 
    FROM mysql.user 
    WHERE user NOT IN ('root', 'incident_response')
" | mysql -u root

# 3. Take snapshot of current state
mysqldump --all-databases > /forensics/pre-cleanup-$(date +%s).sql

# 4. Preserve evidence
cp /var/log/mysql/* /forensics/logs/
cp /var/lib/mysql/mysql-bin.* /forensics/binlogs/
```

**Phase 3: Eradication**
1. Identify root cause (vulnerability, compromised account)
2. Remove malicious code/backdoors
3. Patch vulnerabilities
4. Reset all compromised passwords

**Phase 4: Recovery**
```bash
# Restore from last known good backup
mysql -u root library_dw < /backups/library_dw_20240131.sql

# Apply transaction logs up to incident time
mysqlbinlog /backups/mysql-bin.000001 | mysql -u root

# Unlock legitimate accounts
mysql -u root -e "ALTER USER 'analyst_user'@'%' ACCOUNT UNLOCK;"

# Re-enable network access (with new firewall rules)
iptables -F
/etc/init.d/firewall restart
```

**Phase 5: Lessons Learned**
1. Incident report (what, when, who, how, impact)
2. Root cause analysis
3. Corrective actions implemented
4. Process improvements
5. Training updates

### 11.3 Communication Plan

**Internal Communication:**
- IT Team: Slack channel #security-incidents (immediate)
- Management: Email (within 2 hours of P1/P2)
- Legal: Phone call (within 4 hours if student data)
- All Staff: Email (after containment, if necessary)

**External Communication:**
- Students (if PII exposed): Written notice within 72 hours
- Regulatory: Report to Dept of Education if FERPA violation
- Law Enforcement: If criminal activity suspected

---

## 12. APPENDICES

### Appendix A: Security Configuration Files

**my.cnf (Production Settings):**
```ini
[mysqld]
# Basic Settings
port=3306
socket=/var/lib/mysql/mysql.sock
datadir=/var/lib/mysql

# Security Settings
require_secure_transport=ON
local_infile=0
symbolic_links=0
skip-name-resolve

# SSL/TLS
ssl-ca=/etc/mysql/ssl/ca.pem
ssl-cert=/etc/mysql/ssl/server-cert.pem
ssl-key=/etc/mysql/ssl/server-key.pem

# Encryption
early-plugin-load=keyring_file.so
keyring_file_data=/var/lib/mysql-keyring/keyring
default_table_encryption=ON

# Password Policy
validate_password.policy=STRONG
validate_password.length=12
default_password_lifetime=90

# Connections
max_connections=200
max_user_connections=5
max_connect_errors=5

# Timeouts
interactive_timeout=1800
wait_timeout=600

# Logging
log-error=/var/log/mysql/error.log
slow_query_log=ON
slow_query_log_file=/var/log/mysql/slow.log
long_query_time=2
log-bin=/var/log/mysql/mysql-bin.log

# Performance
innodb_buffer_pool_size=2G
innodb_log_file_size=256M
```

### Appendix B: Security Scripts

**Daily Security Check Script:**
```bash
#!/bin/bash
# /usr/local/bin/security_check.sh

LOGFILE="/var/log/security_checks.log"
EMAIL="security@example.com"

echo "=== Security Check - $(date) ===" >> $LOGFILE

# Check for weak passwords
mysql -u root -e "
    SELECT user, host 
    FROM mysql.user 
    WHERE plugin IN ('mysql_native_password') 
    OR length(authentication_string) < 40
" >> $LOGFILE

# Check for users without password expiration
mysql -u root -e "
    SELECT user, host, password_lifetime 
    FROM mysql.user 
    WHERE password_lifetime IS NULL
" >> $LOGFILE

# Check for overprivileged users
mysql -u root -e "
    SELECT user, host 
    FROM mysql.user 
    WHERE Super_priv='Y' OR Create_user_priv='Y'
" >> $LOGFILE

# Send report
cat $LOGFILE | mail -s "MySQL Security Check - $(date +%Y-%m-%d)" $EMAIL
```

### Appendix C: Security Checklist

**Pre-Production Security Checklist:**
```
[ ] SSL/TLS enabled and tested
[ ] Data at rest encryption enabled
[ ] Strong password policy configured
[ ] Default accounts removed
[ ] Firewall rules configured
[ ] Audit logging enabled
[ ] Backup encryption configured
[ ] RBAC roles created and assigned
[ ] Network segmentation implemented
[ ] Monitoring and alerting configured
[ ] Incident response plan documented
[ ] Security testing completed
[ ] FERPA compliance verified
[ ] User training completed
[ ] Documentation finalized
```

---

## DOCUMENT CONTROL

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 0.1 | 2024-01-15 | Security Team | Initial draft |
| 1.0 | 2024-02-01 | Security Team | Final version |

**Approvals:**

| Role | Name | Signature | Date |
|------|------|-----------|------|
| CISO | __________ | __________ | ______ |
| DBA Manager | __________ | __________ | ______ |
| IT Director | __________ | __________ | ______ |

**Classification:** Internal Use Only  
**Next Review:** August 2026

---

**END OF SECURITY IMPLEMENTATION GUIDE**
