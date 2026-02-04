# Backup & Recovery Plan
## Library Data Warehouse - Business Continuity & Disaster Recovery

**Document Version:** 1.0  
**Effective Date:** February 2026  
**Classification:** Internal - IT Operations  
**Owner:** Database Administration Team

---

## Table of Contents

1. Executive Summary
2. Backup Strategy
3. Recovery Procedures
4. Testing & Validation
5. Roles & Responsibilities
6. Recovery Time Objectives
7. Disaster Scenarios
8. Maintenance & Review
9. Appendices

---

## 1. EXECUTIVE SUMMARY

### 1.1 Purpose
This document defines the backup and disaster recovery procedures for the Library Data Warehouse system to ensure business continuity and data protection.

### 1.2 Scope
**Covered Systems:**
- Library Data Warehouse (MySQL database)
- ETL processing scripts
- Dashboard configurations
- Documentation and procedures

**Out of Scope:**
- Source operational systems (separate backup strategy)
- User workstations
- Network infrastructure

### 1.3 Key Metrics

| Metric | Target | Current Status |
|--------|--------|----------------|
| **RTO** (Recovery Time Objective) | 4 hours | ✓ Achievable |
| **RPO** (Recovery Point Objective) | 1 hour | ✓ Achievable |
| **Backup Success Rate** | 99% | ✓ Monitored |
| **Recovery Test Success Rate** | 100% | ✓ Quarterly |
| **Backup Retention** | 7 years (audit logs) | ✓ Implemented |

### 1.4 Business Impact

**System Unavailability Impact:**

| Duration | Business Impact | Severity |
|----------|----------------|----------|
| 0-1 hour | Minimal - Users wait | Low |
| 1-4 hours | Moderate - Reports delayed | Medium |
| 4-8 hours | High - Board meeting impact | High |
| > 8 hours | Critical - Compliance issues | Critical |

**Data Loss Impact:**

| Data Lost | Business Impact | Severity |
|-----------|----------------|----------|
| < 1 hour | Acceptable - Re-run ETL | Low |
| 1-24 hours | Moderate - Manual recovery | Medium |
| 1-7 days | High - Significant effort | High |
| > 7 days | Critical - May be irrecoverable | Critical |

---

## 2. BACKUP STRATEGY

### 2.1 Backup Types

#### 2.1.1 Full Backup

**What:** Complete copy of entire database

**When:** Daily at 2:00 AM (low usage period)

**Method:** `mysqldump` with full schema and data

**Storage:** Local + Cloud (AWS S3 or Azure Blob)

**Retention:** 7 days (rolling)

**Script:**
```bash
#!/bin/bash
# /usr/local/bin/backup_full.sh

# Configuration
DB_NAME="library_dw"
BACKUP_DIR="/backups/full"
DATE=$(date +%Y%m%d_%H%M%S)
BACKUP_FILE="${BACKUP_DIR}/${DB_NAME}_full_${DATE}.sql"
LOG_FILE="/var/log/mysql/backup.log"

# Start backup
echo "[$(date)] Starting full backup" >> $LOG_FILE

# Perform dump
mysqldump \
    --user=backup_user \
    --password=${MYSQL_BACKUP_PASSWORD} \
    --host=localhost \
    --single-transaction \
    --routines \
    --triggers \
    --events \
    --flush-logs \
    --master-data=2 \
    ${DB_NAME} > ${BACKUP_FILE}

# Check success
if [ $? -eq 0 ]; then
    echo "[$(date)] Full backup completed: ${BACKUP_FILE}" >> $LOG_FILE
    
    # Compress
    gzip ${BACKUP_FILE}
    
    # Encrypt
    gpg --encrypt --recipient backup@example.com ${BACKUP_FILE}.gz
    
    # Upload to cloud
    aws s3 cp ${BACKUP_FILE}.gz.gpg s3://library-dw-backups/full/ \
        --storage-class STANDARD_IA \
        --server-side-encryption AES256
    
    # Verify upload
    if [ $? -eq 0 ]; then
        echo "[$(date)] Cloud upload successful" >> $LOG_FILE
    else
        echo "[$(date)] ERROR: Cloud upload failed" >> $LOG_FILE
        echo "Backup upload failed for ${DB_NAME}" | mail -s "BACKUP ALERT" dba@example.com
    fi
    
    # Remove local files older than 7 days
    find ${BACKUP_DIR} -name "*.sql.gz.gpg" -mtime +7 -delete
    
else
    echo "[$(date)] ERROR: Full backup failed" >> $LOG_FILE
    echo "Full backup failed for ${DB_NAME}" | mail -s "CRITICAL: BACKUP FAILED" dba@example.com
fi
```

**Cron Schedule:**
```bash
# /etc/crontab entry
0 2 * * * root /usr/local/bin/backup_full.sh
```

#### 2.1.2 Incremental Backup

**What:** Binary log files (captures all changes)

**When:** Every 1 hour

**Method:** Copy mysql-bin.* files

**Storage:** Local + Cloud

**Retention:** 72 hours

**Script:**
```bash
#!/bin/bash
# /usr/local/bin/backup_incremental.sh

BINLOG_DIR="/var/lib/mysql"
BACKUP_DIR="/backups/incremental"
DATE=$(date +%Y%m%d_%H%M%S)

# Flush logs to create new bin log file
mysql -u backup_user -p${MYSQL_BACKUP_PASSWORD} -e "FLUSH LOGS;"

# Copy bin logs (excluding current)
for binlog in ${BINLOG_DIR}/mysql-bin.[0-9]*; do
    if [ -f "$binlog" ]; then
        # Skip if it's the current active log
        if [ "$binlog" != "$(mysql -u backup_user -p${MYSQL_BACKUP_PASSWORD} -e "SHOW MASTER STATUS\G" | grep File | awk '{print $2}')" ]; then
            cp $binlog ${BACKUP_DIR}/
            gzip ${BACKUP_DIR}/$(basename $binlog)
        fi
    fi
done

# Upload to cloud
aws s3 sync ${BACKUP_DIR}/ s3://library-dw-backups/incremental/ --exclude "*" --include "*.gz"

# Remove old incremental backups (> 72 hours)
find ${BACKUP_DIR} -name "mysql-bin.*.gz" -mtime +3 -delete
```

**Cron Schedule:**
```bash
0 */1 * * * root /usr/local/bin/backup_incremental.sh
```

#### 2.1.3 Snapshot Backup (Cloud/VM)

**What:** Filesystem-level snapshot (if using cloud VM)

**When:** Daily before full backup (1:30 AM)

**Method:** AWS EBS snapshot or Azure VM snapshot

**Retention:** 30 days

**Script (AWS Example):**
```bash
#!/bin/bash
# /usr/local/bin/backup_snapshot.sh

INSTANCE_ID="i-1234567890abcdef0"
VOLUME_ID="vol-049df61146c4d7901"
DATE=$(date +%Y%m%d)

# Create snapshot
SNAPSHOT_ID=$(aws ec2 create-snapshot \
    --volume-id ${VOLUME_ID} \
    --description "Library DW Daily Snapshot ${DATE}" \
    --tag-specifications "ResourceType=snapshot,Tags=[{Key=Name,Value=LibraryDW-${DATE}},{Key=Type,Value=Automated}]" \
    --query 'SnapshotId' \
    --output text)

echo "Created snapshot: ${SNAPSHOT_ID}"

# Wait for completion
aws ec2 wait snapshot-completed --snapshot-ids ${SNAPSHOT_ID}

# Delete snapshots older than 30 days
OLD_SNAPSHOTS=$(aws ec2 describe-snapshots \
    --owner-ids self \
    --filters "Name=volume-id,Values=${VOLUME_ID}" "Name=tag:Type,Values=Automated" \
    --query "Snapshots[?StartTime<='$(date -d '30 days ago' --iso-8601)'].SnapshotId" \
    --output text)

for snap in $OLD_SNAPSHOTS; do
    aws ec2 delete-snapshot --snapshot-id $snap
    echo "Deleted old snapshot: $snap"
done
```

### 2.2 Backup Schedule Summary

| Backup Type | Frequency | Time | Retention | Storage Location |
|-------------|-----------|------|-----------|------------------|
| Full Database | Daily | 2:00 AM | 7 days | Local + S3 Standard-IA |
| Incremental (binlog) | Hourly | Every hour | 72 hours | Local + S3 Standard |
| VM Snapshot | Daily | 1:30 AM | 30 days | AWS EBS / Azure |
| Monthly Archive | Monthly | 1st Sunday | 12 months | S3 Glacier |
| Annual Archive | Yearly | Jan 1 | 7 years | S3 Deep Archive |

### 2.3 Backup Verification

**Automated Verification (Daily):**
```bash
#!/bin/bash
# /usr/local/bin/verify_backup.sh

BACKUP_FILE=$(ls -t /backups/full/*.sql.gz | head -1)

# Decompress
gunzip -c $BACKUP_FILE > /tmp/verify_backup.sql

# Test import to temp database
mysql -u backup_user -p${MYSQL_BACKUP_PASSWORD} -e "CREATE DATABASE IF NOT EXISTS backup_verify;"
mysql -u backup_user -p${MYSQL_BACKUP_PASSWORD} backup_verify < /tmp/verify_backup.sql

# Verify table counts
PROD_TABLES=$(mysql -u backup_user -p${MYSQL_BACKUP_PASSWORD} library_dw -e "SHOW TABLES;" | wc -l)
BACKUP_TABLES=$(mysql -u backup_user -p${MYSQL_BACKUP_PASSWORD} backup_verify -e "SHOW TABLES;" | wc -l)

if [ $PROD_TABLES -eq $BACKUP_TABLES ]; then
    echo "Backup verification SUCCESS: Table count matches ($PROD_TABLES)" | mail -s "Backup Verified" dba@example.com
else
    echo "Backup verification FAILED: Table count mismatch (Prod: $PROD_TABLES, Backup: $BACKUP_TABLES)" | mail -s "ALERT: Backup Verification Failed" dba@example.com
fi

# Cleanup
mysql -u backup_user -p${MYSQL_BACKUP_PASSWORD} -e "DROP DATABASE backup_verify;"
rm /tmp/verify_backup.sql
```

### 2.4 Backup Monitoring

**Key Metrics Dashboard:**
- Backup success rate (last 30 days)
- Backup file size trend
- Backup duration trend
- Failed backup alerts
- Cloud upload status
- Storage utilization

**Alerting Rules:**
```sql
-- Check if backup ran in last 25 hours
SELECT 
    CASE 
        WHEN TIMESTAMPDIFF(HOUR, MAX(backup_timestamp), NOW()) > 25 
        THEN 'ALERT: No backup in 25+ hours'
        ELSE 'OK'
    END as status
FROM backup_log;
```

---

## 3. RECOVERY PROCEDURES

### 3.1 Recovery Scenarios

#### Scenario 1: Single Table Corruption

**Situation:** One table corrupted, others intact

**Impact:** LOW  
**RTO:** 30 minutes  
**RPO:** < 1 hour

**Recovery Steps:**
```sql
-- Step 1: Identify corrupted table
CHECK TABLE fact_library_usage;

-- Step 2: Drop corrupted table
DROP TABLE fact_library_usage;

-- Step 3: Extract table from backup
-- (On separate server or temp database)
mysql -u root -p backup_temp < /backups/full/library_dw_full_20240201.sql

-- Step 4: Export just the needed table
mysqldump -u root -p backup_temp fact_library_usage > fact_library_usage.sql

-- Step 5: Import to production
mysql -u root -p library_dw < fact_library_usage.sql

-- Step 6: Verify data
SELECT COUNT(*) FROM fact_library_usage;
SELECT MAX(date_key) FROM fact_library_usage;

-- Step 7: Apply incremental changes (from binlog)
mysqlbinlog /backups/incremental/mysql-bin.000042 | mysql -u root -p library_dw
```

#### Scenario 2: Complete Database Loss

**Situation:** Entire database corrupted or deleted

**Impact:** HIGH  
**RTO:** 2-4 hours  
**RPO:** < 1 hour

**Recovery Steps:**
```bash
#!/bin/bash
# Full database recovery procedure

echo "=== DISASTER RECOVERY STARTED: $(date) ==="

# Step 1: Stop application access
echo "Step 1: Blocking application access..."
iptables -A INPUT -p tcp --dport 3306 -j DROP

# Step 2: Drop damaged database
echo "Step 2: Dropping damaged database..."
mysql -u root -p -e "DROP DATABASE IF EXISTS library_dw;"

# Step 3: Create fresh database
echo "Step 3: Creating fresh database..."
mysql -u root -p -e "CREATE DATABASE library_dw CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"

# Step 4: Restore from latest full backup
echo "Step 4: Restoring from full backup..."
LATEST_BACKUP=$(ls -t /backups/full/*.sql.gz.gpg | head -1)
gpg --decrypt $LATEST_BACKUP | gunzip | mysql -u root -p library_dw

# Verify full backup restore
TABLE_COUNT=$(mysql -u root -p library_dw -e "SHOW TABLES;" | wc -l)
echo "Tables restored: $TABLE_COUNT"

# Step 5: Apply incremental backups (bin logs)
echo "Step 5: Applying incremental changes..."
for binlog in /backups/incremental/mysql-bin.*.gz; do
    gunzip -c $binlog | mysqlbinlog - | mysql -u root -p library_dw
    echo "Applied: $binlog"
done

# Step 6: Verify data integrity
echo "Step 6: Verifying data integrity..."
mysql -u root -p library_dw -e "
    SELECT 'fact_library_usage' as table_name, COUNT(*) as row_count FROM fact_library_usage
    UNION ALL
    SELECT 'dim_student', COUNT(*) FROM dim_student
    UNION ALL
    SELECT 'dim_resource', COUNT(*) FROM dim_resource;
"

# Step 7: Restore application access
echo "Step 7: Restoring application access..."
iptables -D INPUT -p tcp --dport 3306 -j DROP

# Step 8: Notify stakeholders
echo "Step 8: Sending notifications..."
echo "Database recovery completed at $(date). Please verify functionality." | mail -s "Database Restored" team@example.com

echo "=== DISASTER RECOVERY COMPLETED: $(date) ==="
```

#### Scenario 3: Ransomware Attack

**Situation:** Files encrypted by malware

**Impact:** CRITICAL  
**RTO:** 4-6 hours  
**RPO:** Depends on last clean backup

**Recovery Steps:**
1. **Isolate infected system** (disconnect network)
2. **Identify last clean backup** (before encryption)
3. **Scan backups for malware** (ensure not infected)
4. **Build fresh server** (from clean OS image)
5. **Restore database** (from verified clean backup)
6. **Harden security** (patch vulnerabilities)
7. **Monitor closely** (for 48 hours post-recovery)

**Prevention:**
- Air-gapped backups (offline storage)
- Immutable backups (AWS S3 Object Lock)
- Regular malware scans
- Network segmentation

#### Scenario 4: Data Center Failure

**Situation:** Primary data center unavailable

**Impact:** CRITICAL  
**RTO:** 8-12 hours  
**RPO:** 1-4 hours

**Recovery Steps:**
```bash
# Activate DR site (cloud region or secondary data center)

# 1. Provision new database server
aws ec2 run-instances --image-id ami-12345 --instance-type m5.large ...

# 2. Download latest backup from S3
aws s3 cp s3://library-dw-backups/full/latest.sql.gz.gpg .

# 3. Restore database
gpg --decrypt latest.sql.gz.gpg | gunzip | mysql -u root -p library_dw

# 4. Update DNS or load balancer to point to DR site
aws route53 change-resource-record-sets --hosted-zone-id Z123456 ...

# 5. Resume operations
```

---

## 4. TESTING & VALIDATION

### 4.1 Test Schedule

| Test Type | Frequency | Duration | Success Criteria |
|-----------|-----------|----------|------------------|
| **Backup Restore Test** | Monthly | 2 hours | 100% data restored |
| **Disaster Recovery Drill** | Quarterly | 4 hours | RTO < 4 hours achieved |
| **Failover Test** | Quarterly | 1 hour | < 5 min downtime |
| **Backup Verification** | Daily | 15 min | Automated, 100% success |
| **Annual DR Test** | Yearly | 8 hours | Full scenario, documented |

### 4.2 Monthly Restore Test Procedure

**Objective:** Verify backups are restorable and complete

**Steps:**
```bash
#!/bin/bash
# Monthly restore test (non-production environment)

TEST_SERVER="db-test.example.com"
TEST_DATABASE="library_dw_restore_test"
BACKUP_FILE=$(ls -t /backups/full/*.sql.gz | head -1)
DATE=$(date +%Y%m%d)

echo "=== Backup Restore Test: $DATE ===" | tee -a restore_test_${DATE}.log

# 1. Prepare test environment
ssh $TEST_SERVER "mysql -u root -p -e 'DROP DATABASE IF EXISTS $TEST_DATABASE; CREATE DATABASE $TEST_DATABASE;'"

# 2. Transfer backup
scp $BACKUP_FILE $TEST_SERVER:/tmp/

# 3. Restore
ssh $TEST_SERVER "gunzip -c /tmp/$(basename $BACKUP_FILE) | mysql -u root -p $TEST_DATABASE"

# 4. Validate
ssh $TEST_SERVER "mysql -u root -p $TEST_DATABASE -e '
    SELECT \"Table Count\" as Metric, COUNT(*) as Value 
    FROM information_schema.tables 
    WHERE table_schema=\"$TEST_DATABASE\"
    UNION ALL
    SELECT \"Fact Records\", COUNT(*) FROM $TEST_DATABASE.fact_library_usage
    UNION ALL
    SELECT \"Students\", COUNT(*) FROM $TEST_DATABASE.dim_student;
'" | tee -a restore_test_${DATE}.log

# 5. Compare with production
PROD_COUNT=$(mysql -u root -p library_dw -e "SELECT COUNT(*) FROM fact_library_usage;" | tail -1)
TEST_COUNT=$(ssh $TEST_SERVER "mysql -u root -p $TEST_DATABASE -e 'SELECT COUNT(*) FROM fact_library_usage;'" | tail -1)

if [ "$PROD_COUNT" -eq "$TEST_COUNT" ]; then
    echo "TEST PASSED: Record counts match ($PROD_COUNT)" | tee -a restore_test_${DATE}.log
else
    echo "TEST FAILED: Record count mismatch (Prod: $PROD_COUNT, Test: $TEST_COUNT)" | tee -a restore_test_${DATE}.log
fi

# 6. Cleanup
ssh $TEST_SERVER "mysql -u root -p -e 'DROP DATABASE $TEST_DATABASE;'"
ssh $TEST_SERVER "rm /tmp/$(basename $BACKUP_FILE)"

# 7. Email report
cat restore_test_${DATE}.log | mail -s "Backup Restore Test - $DATE" dba@example.com
```

### 4.3 Quarterly DR Drill

**Objective:** Practice full disaster recovery under time pressure

**Scenario:** Simulate complete production database failure

**Participants:**
- DBA Team (lead recovery)
- IT Operations (infrastructure)
- Application Team (test functionality)
- Management (decision making)

**Timeline:**
```
00:00 - Incident declared
00:15 - Assessment complete
00:30 - Recovery plan activated
02:00 - Database restored
03:00 - Applications tested
03:30 - Users notified
04:00 - Production resumed
```

**Success Metrics:**
- RTO < 4 hours: ✓ or ✗
- RPO < 1 hour: ✓ or ✗
- All critical functions operational: ✓ or ✗
- Stakeholders informed timely: ✓ or ✗

**Post-Drill:**
- Lessons learned document
- Process improvements identified
- Training gaps addressed
- Plan updated

---

## 5. ROLES & RESPONSIBILITIES

### 5.1 Backup Responsibilities

| Role | Responsibilities |
|------|-----------------|
| **DBA Lead** | • Backup strategy design<br>• Script development<br>• Escalation point |
| **DBA Team** | • Daily backup monitoring<br>• Monthly restore tests<br>• Backup troubleshooting |
| **IT Operations** | • Infrastructure (storage, network)<br>• VM snapshot management<br>• Cloud resource management |
| **Security Team** | • Backup encryption keys<br>• Access control<br>• Audit compliance |
| **Application Team** | • ETL script backups<br>• Configuration backups<br>• Functional testing post-recovery |

### 5.2 Recovery Responsibilities

| Scenario | Primary | Secondary | Notified |
|----------|---------|-----------|----------|
| Single table corruption | DBA on-call | DBA Lead | IT Manager |
| Multiple table issues | DBA Lead | Senior DBA | CTO |
| Complete DB loss | DBA Lead + IT Ops | Vendor Support | CTO, CIO |
| Data center failure | DR Team Lead | All DBAs | Executive Team |

### 5.3 Contact List

**On-Call Rotation:**
```
Week of Feb 5:  DBA 1 (555-0101)
Week of Feb 12: DBA 2 (555-0102)
Week of Feb 19: DBA 3 (555-0103)
Week of Feb 26: DBA 1 (555-0101)
```

**Escalation Path:**
1. On-Call DBA (respond within 15 min)
2. DBA Lead (if not resolved in 30 min)
3. IT Manager (if not resolved in 1 hour)
4. CTO (if P1 incident or > 2 hours)

---

## 6. RECOVERY TIME OBJECTIVES

### 6.1 RTO/RPO by System Component

| Component | RTO | RPO | Priority |
|-----------|-----|-----|----------|
| Fact Table | 2 hours | 30 min | P1 (Critical) |
| Dimension Tables | 2 hours | 1 hour | P1 (Critical) |
| Staging Tables | 4 hours | 6 hours | P2 (High) |
| Aggregate Tables | 6 hours | 12 hours | P3 (Medium) |
| Audit Logs | 8 hours | 1 hour | P2 (High) |
| ETL Scripts | 1 hour | 24 hours | P2 (High) |
| Documentation | 24 hours | 7 days | P4 (Low) |

### 6.2 Business Function Recovery Priority

**Priority 1 (Resume within 2 hours):**
- Executive dashboard access
- Monthly reporting queries
- Compliance reporting

**Priority 2 (Resume within 4 hours):**
- Department dashboards
- Ad-hoc analyst queries
- ETL processing

**Priority 3 (Resume within 8 hours):**
- Historical trend analysis
- Data quality monitoring
- Training environments

**Priority 4 (Resume within 24 hours):**
- Development/test environments
- Documentation systems

---

## 7. DISASTER SCENARIOS

### 7.1 Natural Disasters

**Scenarios:**
- Earthquake
- Flood
- Fire
- Power outage (extended)

**Mitigation:**
- Cloud backups (geographically distributed)
- DR site in different region
- Offline backup copies
- Generator backup power

**Recovery Strategy:**
- Activate cloud-based DR environment
- Restore from latest S3 backup
- Redirect users to DR site
- Return to primary when safe

### 7.2 Cyber Attacks

**Scenarios:**
- Ransomware
- SQL injection (data corruption)
- Insider threat (malicious deletion)
- DDoS (availability)

**Mitigation:**
- Immutable backups (Object Lock)
- Air-gapped backups (offline)
- Principle of least privilege
- Network segmentation

**Recovery Strategy:**
- Identify attack vector
- Restore from pre-attack backup
- Patch vulnerabilities
- Enhance monitoring

### 7.3 Human Error

**Scenarios:**
- Accidental `DROP DATABASE`
- Incorrect `UPDATE` without `WHERE`
- Schema change breaks application
- Backup deletion

**Mitigation:**
- Require confirmation for destructive operations
- Test schema changes in dev first
- Backup retention policy
- Audit logging

**Recovery Strategy:**
- Identify scope of damage
- Restore affected objects
- Apply point-in-time recovery
- Review procedures to prevent recurrence

---

## 8. MAINTENANCE & REVIEW

### 8.1 Backup Maintenance Tasks

**Daily:**
- [ ] Verify backup completion
- [ ] Check backup file sizes
- [ ] Review error logs
- [ ] Monitor storage capacity

**Weekly:**
- [ ] Review backup success rate
- [ ] Clean up old local backups
- [ ] Verify cloud sync status
- [ ] Test restore of one table

**Monthly:**
- [ ] Full restore test
- [ ] Storage cost review
- [ ] Backup script review
- [ ] Update documentation

**Quarterly:**
- [ ] DR drill execution
- [ ] Contact list update
- [ ] RTO/RPO validation
- [ ] Backup strategy review

**Annually:**
- [ ] Full DR scenario test
- [ ] Vendor contract review
- [ ] Capacity planning
- [ ] Policy update

### 8.2 Document Review Schedule

This document shall be reviewed and updated:
- Annually (scheduled review)
- After any disaster recovery event
- After significant system changes
- When RTO/RPO targets change
- When backup technology changes

**Next Scheduled Review:** August 2026

---

## 9. APPENDICES

### Appendix A: Backup Scripts

All backup scripts are stored in:
- **Local:** `/usr/local/bin/backup_*.sh`
- **Git Repo:** `https://github.com/university/library-dw-backups`
- **Documentation:** `/usr/share/doc/mysql-backups/`

### Appendix B: Recovery Checklists

**Quick Recovery Checklist (Laminated card for DBAs):**
```
[ ] 1. Assess damage scope
[ ] 2. Notify manager
[ ] 3. Block user access (if needed)
[ ] 4. Identify recovery point
[ ] 5. Restore from backup
[ ] 6. Apply incremental (binlogs)
[ ] 7. Verify data integrity
[ ] 8. Resume user access
[ ] 9. Document incident
[ ] 10. Post-mortem meeting
```

### Appendix C: Backup Storage Locations

| Backup Type | Primary Location | Secondary Location | Tertiary Location |
|-------------|-----------------|-------------------|------------------|
| Full Daily | `/backups/full` | S3 `library-dw-backups/full/` | - |
| Incremental | `/backups/incremental` | S3 `library-dw-backups/incr/` | - |
| Monthly Archive | S3 Standard-IA | S3 Glacier | Tape (offsite) |
| Annual Archive | S3 Glacier Deep Archive | Tape (vault) | - |
| VM Snapshots | AWS EBS Snapshots | - | - |

### Appendix D: Compliance Requirements

**Data Retention (FERPA):**
- Student transaction data: 5 years minimum
- Audit logs: 7 years minimum
- Backup audit trail: 7 years

**Encryption Requirements:**
- Backups in transit: TLS 1.2+
- Backups at rest: AES-256
- Key management: AWS KMS or HSM

### Appendix E: Acronyms

| Acronym | Definition |
|---------|------------|
| **RTO** | Recovery Time Objective - Maximum acceptable downtime |
| **RPO** | Recovery Point Objective - Maximum acceptable data loss |
| **DR** | Disaster Recovery |
| **BC** | Business Continuity |
| **PITR** | Point-In-Time Recovery |
| **S3** | Amazon Simple Storage Service |
| **EBS** | Elastic Block Store (AWS) |

---

## DOCUMENT CONTROL

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 0.1 | 2024-01-20 | DBA Team | Initial draft |
| 1.0 | 2024-02-01 | DBA Team | Final approved version |

**Approvals:**

| Role | Name | Signature | Date |
|------|------|-----------|------|
| DBA Manager | __________ | __________ | ______ |
| IT Director | __________ | __________ | ______ |
| CIO | __________ | __________ | ______ |
| Risk Management | __________ | __________ | ______ |

**Distribution:**
- DBA Team (all members)
- IT Operations
- IT Management
- Security Team
- Risk Management

**Classification:** Internal Use Only  
**Next Review:** August 2026

---

**END OF BACKUP & RECOVERY PLAN**
