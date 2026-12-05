# Malawi FiscalGuard: Data Dictionary

## 1. Table Definitions

### 1.1 `users`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | VARCHAR(36) | PRIMARY KEY | UUID identifier |
| `email` | VARCHAR(255) | UNIQUE, INDEX, NOT NULL | Institutional login email |
| `password_hash` | VARCHAR(255) | NOT NULL | Salted PBKDF2-HMAC-SHA256 hash |
| `full_name` | VARCHAR(255) | NOT NULL | User's full name |
| `role` | VARCHAR(50) | NOT NULL | Administrator, Analyst, Investigator, Auditor |
| `is_active` | BOOLEAN | DEFAULT TRUE, NOT NULL | Account status flag |
| `created_at` | TIMESTAMP (UTC) | DEFAULT NOW, NOT NULL | Creation timestamp |
| `last_login_at`| TIMESTAMP (UTC) | NULLABLE | Most recent successful login |

### 1.2 `businesses`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | VARCHAR(36) | PRIMARY KEY | UUID identifier |
| `business_reference` | VARCHAR(50) | UNIQUE, INDEX, NOT NULL | Taxpayer TPIN reference |
| `display_name` | VARCHAR(255) | NOT NULL | Commercial trade or company name |
| `business_category` | VARCHAR(100) | NOT NULL | Industry classification |
| `registration_reference` | VARCHAR(100) | NULLABLE | Official Registrar General ref |

### 1.3 `imports`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | VARCHAR(36) | PRIMARY KEY | UUID identifier |
| `original_filename` | VARCHAR(255) | NOT NULL | Uploaded filename |
| `file_checksum` | VARCHAR(64) | INDEX, NOT NULL | SHA-256 batch checksum |
| `uploaded_by` | VARCHAR(36) | FOREIGN KEY (users.id) | Submitting user ID |
| `total_rows` | INTEGER | DEFAULT 0, NOT NULL | Total rows submitted |
| `accepted_rows` | INTEGER | DEFAULT 0, NOT NULL | Rows passed to transactions |
| `rejected_rows` | INTEGER | DEFAULT 0, NOT NULL | Quarantined malformed rows |
| `processing_status` | VARCHAR(50) | DEFAULT 'Pending', NOT NULL | Pending, Processing, Completed, Failed |

### 1.4 `transactions`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | VARCHAR(36) | PRIMARY KEY | UUID identifier |
| `import_id` | VARCHAR(36) | FOREIGN KEY (imports.id) | Originating import batch |
| `business_id` | VARCHAR(36) | FOREIGN KEY (businesses.id) | Linked taxpayer entity |
| `invoice_number` | VARCHAR(100) | INDEX, NOT NULL | Taxpayer invoice number |
| `transaction_date` | TIMESTAMP (UTC) | INDEX, NOT NULL | Invoice issuance date |
| `taxable_amount` | NUMERIC(16, 2) | NOT NULL | Stated net taxable base (MWK) |
| `vat_amount` | NUMERIC(16, 2) | NOT NULL | Stated VAT amount (MWK) |
| `total_amount` | NUMERIC(16, 2) | NOT NULL | Stated invoice total (MWK) |
| `currency` | VARCHAR(10) | DEFAULT 'MWK', NOT NULL | Currency code |
| `payment_reference` | VARCHAR(100) | NULLABLE | Bank voucher reference |
| `payment_amount` | NUMERIC(16, 2) | NULLABLE | Settled payment amount (MWK) |
| `validation_status` | VARCHAR(50) | DEFAULT 'Valid', NOT NULL | Valid, Flagged, Quarantine |

### 1.5 `anomaly_alerts`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | VARCHAR(36) | PRIMARY KEY | UUID identifier |
| `transaction_id` | VARCHAR(36) | FOREIGN KEY (transactions.id) | Flagged transaction |
| `detection_method`| VARCHAR(50) | NOT NULL | Deterministic Rule, Machine Learning |
| `anomaly_type` | VARCHAR(100) | INDEX, NOT NULL | Specific statutory violation or outlier |
| `risk_score` | FLOAT | INDEX, NOT NULL | Calibrated risk (0.0 to 100.0) |
| `risk_level` | VARCHAR(20) | INDEX, NOT NULL | Low, Medium, High, Critical |
| `explanation` | TEXT | NOT NULL | Human-readable diagnostic description |
| `evidence_json` | TEXT | NULLABLE | Structured parameters and variances |
| `alert_status` | VARCHAR(50) | DEFAULT 'New', NOT NULL | New, Investigating, Resolved, Dismissed |

### 1.6 `investigations`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | VARCHAR(36) | PRIMARY KEY | UUID identifier |
| `alert_id` | VARCHAR(36) | FOREIGN KEY (anomaly_alerts.id) | Root anomaly alert |
| `case_reference` | VARCHAR(50) | UNIQUE, INDEX, NOT NULL | E.g. INV-2026-4021 |
| `assigned_to` | VARCHAR(36) | FOREIGN KEY (users.id) | Assigned investigator |
| `status` | VARCHAR(50) | DEFAULT 'New', NOT NULL | New, Under Review, Escalated, Resolved, Dismissed |
| `priority` | VARCHAR(20) | DEFAULT 'Medium', NOT NULL | Low, Medium, High, Urgent |
| `findings` | TEXT | NULLABLE | Investigator findings text |
| `resolution` | TEXT | NULLABLE | Resolution outcome justification |

### 1.7 `audit_logs`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | VARCHAR(36) | PRIMARY KEY | UUID identifier |
| `actor_id` | VARCHAR(36) | FOREIGN KEY (users.id) | User initiating action |
| `action` | VARCHAR(100) | INDEX, NOT NULL | Event verb (e.g. USER_LOGIN, IMPORT_UPLOAD) |
| `entity_type` | VARCHAR(50) | INDEX, NOT NULL | Target entity type |
| `entity_id` | VARCHAR(100) | NULLABLE | Target entity primary key |
| `timestamp` | TIMESTAMP (UTC) | DEFAULT NOW, NOT NULL | Immutable event timestamp |
| `metadata_json` | TEXT | NULLABLE | Contextual diff / telemetry payload |
